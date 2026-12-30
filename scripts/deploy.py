#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SigxorNote 同步服务端一键部署 / 升级脚本

读取仓库根目录 .env 中的部署配置（DEPLOY_* / REMOTE_* / PROD_* 等，真实环境变量优先），流程：
  1. 本地发布 Linux 自包含单文件服务端（scripts/publish-server.ps1 -SelfContained）
     并构建管理后台前端（admin-ui/dist）
  2. SSH 登录 → 准备用户与目录 → 备份旧二进制 → 上传 .new 原子替换
  3. 写入 /etc/signote/signote.env（640，root:signote）与 systemd unit
  4. daemon-reload → enable → restart → 本机健康检查 /api/health
  5. 安装每日备份（python3 sqlite3 热备 + blobs，cron 03:30）
  6. 上传 admin-ui/dist 到 /var/www/signote/admin（先备份旧前端）
  7. 维护 nginx 站点配置（/etc/nginx/sites-available/<domain>），nginx -t 后 reload
     并用 --resolve 校验公网 https://<domain>/api/health 与 /admin/

用法：
  python scripts/deploy.py                 # 构建并部署全部（服务端 + 管理后台）
  python scripts/deploy.py --skip-build    # 直接用已有产物部署
  python scripts/deploy.py --skip-admin    # 不更新管理后台前端
  python scripts/deploy.py --skip-server   # 不更新服务端二进制（只更新配置 / 前端）
  python scripts/deploy.py --dry-run       # 只打印计划，不连接服务器
  python scripts/deploy.py --restart-only  # 只重启服务并做健康检查

依赖：Python 3.8+，paramiko
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import urllib.error
from urllib.parse import urlparse

try:
    import paramiko  # noqa: F401  (deploy_common 会做友好提示)
except ImportError:
    sys.exit("缺少依赖 paramiko，请先安装：pip install paramiko")

import deploy_common as common

REPO_ROOT = common.REPO_ROOT
LOCAL_SERVER_BIN = os.path.join(REPO_ROOT, "publish", "server", "linux-x64", "SigxorNote.Server")
LOCAL_ADMIN_DIST = os.path.join(REPO_ROOT, "admin-ui", "dist")


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# 本地构建
# ---------------------------------------------------------------------------
def build_server():
    script = os.path.join(REPO_ROOT, "scripts", "publish-server.ps1")
    if not os.path.isfile(script):
        raise RuntimeError(f"未找到发布脚本：{script}")
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        raise RuntimeError("未找到 pwsh / powershell，无法调用 publish-server.ps1")
    log("==> 本地发布 Linux 自包含单文件服务端 ...")
    r = subprocess.run(
        [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-SelfContained"],
        cwd=REPO_ROOT,
    )
    if r.returncode != 0:
        raise RuntimeError("本地发布失败（publish-server.ps1）")


def build_admin():
    admin_dir = os.path.join(REPO_ROOT, "admin-ui")
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("未找到 npm，无法构建管理后台前端")
    if not os.path.isdir(os.path.join(admin_dir, "node_modules")):
        log("==> 安装管理后台依赖（npm install）...")
        r = subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=admin_dir)
        if r.returncode != 0:
            raise RuntimeError("npm install 失败")
    log("==> 本地构建管理后台前端（admin-ui/dist）...")
    r = subprocess.run([npm, "run", "build"], cwd=admin_dir)
    if r.returncode != 0:
        raise RuntimeError("管理后台构建失败（npm run build）")


# ---------------------------------------------------------------------------
# SSH 工具
# ---------------------------------------------------------------------------
class Remote:
    def __init__(self, ssh):
        self.ssh = ssh
        self.sftp = ssh.open_sftp()

    def run(self, cmd, check=True, quiet=False, timeout=300):
        _, stdout, stderr = self.ssh.exec_command(cmd, timeout=timeout)
        out = stdout.read().decode("utf-8", "replace").strip()
        err = stderr.read().decode("utf-8", "replace").strip()
        rc = stdout.channel.recv_exit_status()
        combined = "\n".join(x for x in (out, err) if x)
        if not quiet:
            if out:
                log(out)
            if err and (rc != 0 or not check):
                log("[stderr] " + err)
        if check and rc != 0:
            raise RuntimeError(f"远端命令失败（rc={rc}）：{cmd}\n{combined}")
        return rc, combined

    def read_file(self, remote_path):
        try:
            with self.sftp.open(remote_path, "rb") as f:
                return f.read().decode("utf-8", "replace")
        except IOError:
            return None

    def write_file(self, remote_path, content, mode="644", owner=None):
        tmp = remote_path + ".tmp"
        with self.sftp.open(tmp, "wb") as f:
            f.write(content.encode("utf-8"))
        cmd = f"chmod {mode} '{tmp}'"
        if owner:
            cmd += f" && chown {owner} '{tmp}'"
        cmd += f" && mv -f '{tmp}' '{remote_path}'"
        self.run(cmd, quiet=True)

    def write_if_changed(self, remote_path, content, mode="644", owner=None, backup_path=None, backup_mode="600"):
        cur = self.read_file(remote_path)
        if cur == content:
            return False
        if cur is not None and backup_path:
            self.run(
                f"mkdir -p '{os.path.dirname(backup_path)}' && cp -a '{remote_path}' '{backup_path}' && "
                f"chmod {backup_mode} '{backup_path}'",
                quiet=True,
            )
        self.write_file(remote_path, content, mode=mode, owner=owner)
        return True

    def close(self):
        try:
            self.sftp.close()
        finally:
            self.ssh.close()


# ---------------------------------------------------------------------------
# 远端文件模板
# ---------------------------------------------------------------------------
def env_content(c):
    lines = [
        "# SigxorNote 同步服务端生产配置（由 scripts/deploy.py 维护，systemd 通过 SIGXORNOTE_SERVER_ENV_FILE 加载）",
        f"SIGXORNOTE_SERVER_URL=http://{c['bind']}:{c['port']}",
        f"SIGXORNOTE_SERVER_DATA={c['data']}",
        f"SIGXORNOTE_SERVER_ALLOW_REGISTRATION={c['allow_registration']}",
        f"SIGXORNOTE_SERVER_TOKEN_DAYS={c['token_days']}",
    ]
    if c["admin_user"] and c["admin_password"]:
        lines.append(f"SIGXORNOTE_SERVER_ADMIN_USER={c['admin_user']}")
        lines.append(f"SIGXORNOTE_SERVER_ADMIN_PASSWORD={c['admin_password']}")
    lines += [
        "ASPNETCORE_ENVIRONMENT=Production",
        "DOTNET_EnableDiagnostics=0",
    ]
    return "\n".join(lines) + "\n"


def unit_content(c):
    workdir = os.path.dirname(c["bin"]).replace("\\", "/")
    extract_dir = c["data"].rstrip("/") + "/.net"
    lines = [
        "[Unit]",
        "Description=SigxorNote Sync Server (ASP.NET Core + SQLite)",
        "After=network-online.target",
        "Wants=network-online.target",
        "",
        "[Service]",
        "Type=simple",
        f"User={c['user']}",
        f"Group={c['user']}",
        f"WorkingDirectory={workdir}",
        f"Environment=SIGXORNOTE_SERVER_ENV_FILE={c['env']}",
        f"Environment=DOTNET_BUNDLE_EXTRACT_BASE_DIR={extract_dir}",
        f"ExecStart={c['bin']}",
        "Restart=on-failure",
        "RestartSec=3",
        "LimitNOFILE=65536",
        "",
        "# 安全加固",
        "NoNewPrivileges=true",
        "PrivateTmp=true",
        "ProtectSystem=strict",
        "ProtectHome=true",
        f"ReadWritePaths={c['data']}",
    ]
    if c["memory_max"]:
        lines.append(f"MemoryMax={c['memory_max']}")
    lines += [
        "",
        "[Install]",
        "WantedBy=multi-user.target",
        "",
    ]
    return "\n".join(lines)


def backup_script_content(c):
    tmpl = """#!/bin/bash
# SigxorNote 数据备份（由 scripts/deploy.py 维护）
set -euo pipefail
DATA_DIR="__DATA__"
DB_NAME="__DB_NAME__"
BACKUP_DIR="__BACKUP__"
KEEP_DAYS=__KEEP_DAYS__
ts=$(date +%Y%m%d-%H%M%S)
mkdir -p "$BACKUP_DIR"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# 服务器没有 sqlite3 命令，用 python3 的 sqlite3 模块做在线热备（WAL 安全）
python3 - "$DATA_DIR/$DB_NAME" "$tmp/$DB_NAME" <<'PY'
import sqlite3
import sys

src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
dst.close()
src.close()
PY
if [ -d "$DATA_DIR/blobs" ]; then
    cp -a "$DATA_DIR/blobs" "$tmp/blobs"
fi
tar -czf "$BACKUP_DIR/signote-backup-$ts.tar.gz" -C "$tmp" .
find "$BACKUP_DIR" -name 'signote-backup-*.tar.gz' -mtime +"$KEEP_DAYS" -delete
echo "$(date '+%F %T') backup ok: $BACKUP_DIR/signote-backup-$ts.tar.gz"
"""
    return (
        tmpl.replace("__DATA__", c["data"])
        .replace("__DB_NAME__", c["db_name"])
        .replace("__BACKUP__", c["backup_dir"])
        .replace("__KEEP_DAYS__", str(c["backup_keep_days"]))
    )


def nginx_conf_content(c):
    admin_dist = c["admin_dist"].rstrip("/")
    admin_path = "/" + os.path.basename(admin_dist)
    admin_root = os.path.dirname(admin_dist)
    tmpl = """# %(domain)s - SigxorNote sync server + Vue admin UI
# 管理后台静态文件：%(admin_dist)s（https://%(domain)s%(admin_path)s/）
# 纯接口反代：/api/ -> http://%(bind)s:%(port)s（systemd 服务 %(service)s.service）
# 由 scripts/deploy.py 维护
server {
    listen 80;
    listen [::]:80;
    server_name %(domain)s;

    # Let's Encrypt HTTP-01 校验与证书续期
    location ^~ /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name %(domain)s;

    ssl_certificate %(ssl_dir)s/fullchain.pem;
    ssl_certificate_key %(ssl_dir)s/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    # 服务端单文件上限 64MB，这里留出余量
    client_max_body_size 70m;

    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    # 根路径跳转到管理后台
    location = / {
        return 302 %(admin_path)s/;
    }

    # 补全 %(admin_path)s 的尾斜杠，保证相对路径资源按 %(admin_path)s/ 解析
    location = %(admin_path)s {
        return 301 %(admin_path)s/;
    }

    # 入口 HTML 不缓存，确保发版后立即加载新的哈希资源
    location = %(admin_path)s/index.html {
        root %(admin_root)s;
        expires -1;
    }

    # Vue 管理后台（admin-ui 构建产物）
    location %(admin_path)s/ {
        root %(admin_root)s;
        index index.html;
        try_files $uri $uri/ %(admin_path)s/index.html;
    }

    # 带哈希的静态资源长缓存
    location %(admin_path)s/assets/ {
        root %(admin_root)s;
        try_files $uri =404;
        expires 7d;
    }

    # SigxorNote.Server 纯 JSON 接口
    location /api/ {
        proxy_pass http://%(bind)s:%(port)s;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }
}
"""
    return tmpl % {
        "domain": c["domain"],
        "admin_dist": admin_dist,
        "admin_path": admin_path,
        "admin_root": admin_root,
        "bind": c["bind"],
        "port": c["port"],
        "service": c["service"],
        "ssl_dir": c["ssl_dir"],
    }


# ---------------------------------------------------------------------------
# 部署步骤
# ---------------------------------------------------------------------------
def prepare_remote(remote, c):
    log("==> 准备用户与目录")
    remote.run(
        f"id -u {c['user']} >/dev/null 2>&1 || "
        f"useradd --system --home-dir {c['data']} --create-home --shell /usr/sbin/nologin {c['user']}",
        quiet=True,
    )
    remote.run(
        f"mkdir -p '{os.path.dirname(c['bin'])}' '{os.path.dirname(c['env'])}' '{c['data']}' '{c['backup_root']}'",
        quiet=True,
    )
    remote.run(f"chown -R {c['user']}:{c['user']} '{c['data']}' && chmod 750 '{c['data']}'", quiet=True)


def upload_server(remote, c):
    local_bin = LOCAL_SERVER_BIN
    if not os.path.isfile(local_bin):
        raise RuntimeError(f"本地二进制不存在：{local_bin}（先执行发布或去掉 --skip-build）")
    log("==> 上传服务端二进制（.new 原子替换）")
    tmp_remote = c["bin"] + ".new"
    remote.sftp.put(local_bin, tmp_remote)
    size = remote.run(f"stat -c %s '{tmp_remote}'", quiet=True)[1]
    remote.run(f"chmod 755 '{tmp_remote}' && chown root:root '{tmp_remote}'", quiet=True)
    rc, _ = remote.run(f"test -f '{c['bin']}'", check=False, quiet=True)
    if rc == 0:
        ts = time.strftime("%Y%m%d-%H%M%S")
        remote.run(
            f"cp -a '{c['bin']}' '{c['backup_root']}/SigxorNote.Server.{ts}' && "
            f"ls -1t '{c['backup_root']}'/SigxorNote.Server.* | tail -n +6 | xargs -r rm -f",
            quiet=True,
        )
        log(f"   已备份旧版本 -> {c['backup_root']}/SigxorNote.Server.{ts}")
    remote.run(f"mv -f '{tmp_remote}' '{c['bin']}' && chown root:root '{c['bin']}'", quiet=True)
    log(f"   已上传 {local_bin}（{int(size) / 1024:.0f} KiB）-> {c['bin']}")


def write_config(remote, c):
    log("==> 写入环境文件与 systemd unit")
    ts = time.strftime("%Y%m%d-%H%M%S")
    env_changed = remote.write_if_changed(
        c["env"], env_content(c), mode="640", owner=f"root:{c['user']}",
        backup_path=f"{c['backup_root']}/signote.env.{ts}", backup_mode="600",
    )
    log(f"   环境文件 {c['env']}：{'已更新' if env_changed else '无变化'}")
    unit_path = f"/etc/systemd/system/{c['service']}.service"
    unit_changed = remote.write_if_changed(
        unit_path, unit_content(c), mode="644", owner="root:root",
        backup_path=f"{c['backup_root']}/{c['service']}.service.{ts}", backup_mode="644",
    )
    log(f"   systemd unit {unit_path}：{'已更新' if unit_changed else '无变化'}")
    return unit_changed


def setup_backup(remote, c):
    if not c["enable_backup"]:
        log("==> 跳过每日备份（ENABLE_BACKUP=0）")
        return
    log("==> 安装每日备份（cron）")
    script_path = os.path.dirname(c["bin"]).replace("\\", "/") + "/backup.sh"
    cron_path = "/etc/cron.d/signote-backup"
    cron = (
        "SHELL=/bin/bash\n"
        "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n"
        f"30 3 * * * root {script_path} >> /var/log/signote-backup.log 2>&1\n"
    )
    remote.write_if_changed(script_path, backup_script_content(c), mode="700", owner="root:root")
    remote.write_if_changed(cron_path, cron, mode="644", owner="root:root")
    log(f"   每日 03:30 备份到 {c['backup_dir']}，保留 {c['backup_keep_days']} 天")


def upload_dir(sftp, local_dir, remote_dir):
    for root, dirs, files in os.walk(local_dir):
        rel = os.path.relpath(root, local_dir)
        rdir = remote_dir if rel == "." else remote_dir + "/" + rel.replace(os.sep, "/")
        try:
            sftp.mkdir(rdir)
        except IOError:
            pass
        for name in files:
            sftp.put(os.path.join(root, name), rdir + "/" + name)


def deploy_admin(remote, c):
    local_dist = LOCAL_ADMIN_DIST
    if not os.path.isfile(os.path.join(local_dist, "index.html")):
        log(f"==> [跳过] 未找到 {local_dist}/index.html（先执行 make admin-webui 或去掉 --skip-build）")
        return
    log("==> 部署管理后台前端")
    ts = time.strftime("%Y%m%d-%H%M%S")
    admin_dist = c["admin_dist"].rstrip("/")
    parent, base = os.path.dirname(admin_dist), os.path.basename(admin_dist)
    rc, _ = remote.run(f"test -d '{admin_dist}'", check=False, quiet=True)
    if rc == 0:
        remote.run(
            f"tar -czf '{c['backup_root']}/admin-ui-{ts}.tar.gz' -C '{parent}' '{base}' && "
            f"ls -1t '{c['backup_root']}'/admin-ui-*.tar.gz | tail -n +6 | xargs -r rm -f",
            quiet=True,
        )
        log(f"   已备份旧前端 -> {c['backup_root']}/admin-ui-{ts}.tar.gz")
    tmp = admin_dist + ".new"
    old = admin_dist + ".old"
    remote.run(f"rm -rf '{tmp}' && mkdir -p '{tmp}'", quiet=True)
    upload_dir(remote.sftp, local_dist, tmp)
    remote.run(
        f"chown -R root:root '{tmp}' && "
        f"find '{tmp}' -type d -exec chmod 755 {{}} + && find '{tmp}' -type f -exec chmod 644 {{}} +",
        quiet=True,
    )
    remote.run(
        f"rm -rf '{old}' && if [ -d '{admin_dist}' ]; then mv '{admin_dist}' '{old}'; fi && "
        f"mv '{tmp}' '{admin_dist}' && rm -rf '{old}'",
        quiet=True,
    )
    log(f"   已上传 {local_dist} -> {admin_dist}")


def deploy_nginx(remote, c):
    if not c["enable_nginx"]:
        log("==> 跳过 nginx 配置（ENABLE_NGINX=0）")
        return
    log("==> 维护 nginx 站点配置")
    conf = c["nginx_conf"]
    content = nginx_conf_content(c)
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup = f"{c['backup_root']}/{c['domain']}.{ts}"
    # 原配置被覆盖前先备份（与历史备份命名一致）
    cur = remote.read_file(conf)
    changed = False
    if cur != content:
        remote.run(f"mkdir -p '{os.path.dirname(conf)}'", quiet=True)
        if cur is not None:
            remote.run(f"cp -a '{conf}' '{backup}'", quiet=True)
            log(f"   已备份旧配置 -> {backup}")
        remote.write_file(conf, content, mode="644", owner="root:root")
        changed = True
        log(f"   已写入 {conf}")
    else:
        log(f"   {conf} 无变化")

    enabled = "/etc/nginx/sites-enabled/" + os.path.basename(conf)
    rc, _ = remote.run(f"test -e '{enabled}'", check=False, quiet=True)
    if rc != 0:
        remote.run(f"ln -sf '{conf}' '{enabled}'", quiet=True)
        changed = True
        log(f"   已启用站点 -> {enabled}")

    if changed:
        rc, out = remote.run("nginx -t", check=False, quiet=True)
        if rc != 0:
            if cur is not None:
                remote.run(f"cp -a '{backup}' '{conf}'", quiet=True)
                log("   已恢复旧 nginx 配置")
            raise RuntimeError(f"nginx 配置校验失败：\n{out}")
        remote.run("systemctl reload nginx", quiet=True)
        log("   nginx -t 通过并已 reload")

    domain, scheme = c["domain"], "https"
    rc, out = remote.run(
        f"curl -fsS -m 8 --resolve {domain}:443:127.0.0.1 {scheme}://{domain}/api/health",
        check=False, quiet=True,
    )
    if rc != 0 or '"ok":true' not in out.replace(" ", ""):
        raise RuntimeError(f"经 nginx 的公网健康检查失败：{out}")
    log(f"   反向代理健康检查通过：{out}")
    rc, code = remote.run(
        f"curl -sS -m 8 -o /dev/null -w '%{{http_code}}' --resolve {domain}:443:127.0.0.1 {scheme}://{domain}/admin/",
        check=False, quiet=True,
    )
    log(f"   管理后台 https://{domain}/admin/ 状态码：{code}")


def wait_health(remote, port, timeout=25):
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        rc, out = remote.run(
            f"curl -fsS -m 3 http://127.0.0.1:{port}/api/health", check=False, quiet=True
        )
        if rc == 0 and '"ok":true' in out.replace(" ", ""):
            return out
        last = out
        time.sleep(1)
    raise RuntimeError(f"健康检查失败（http://127.0.0.1:{port}/api/health）：{last}")


def check_public_health(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            body = resp.read().decode("utf-8", "replace")
            return resp.status, body
    except Exception as e:
        return None, str(e)


def build_config():
    domain = common.cfg("DOMAIN")
    public_url = common.cfg("PUBLIC_URL")
    if not domain and public_url:
        domain = urlparse(public_url).hostname or ""
    if not domain:
        raise RuntimeError("缺少 DOMAIN / PUBLIC_URL，请检查仓库根目录 .env")
    data_dir = common.cfg("REMOTE_DATA_DIR", "/var/lib/signote")
    remote_db = common.cfg("REMOTE_DB") or common.cfg("PROD_DB_PATH") or data_dir.rstrip("/") + "/signote-server.db"
    return {
        "domain": domain,
        "public_url": (public_url or f"https://{domain}").rstrip("/"),
        "health_url": common.cfg("HEALTH_URL", f"https://{domain}/api/health"),
        "admin_url": common.cfg("ADMIN_URL", f"https://{domain}/admin/"),
        "port": int(common.cfg("APP_PORT", "5180")),
        "bind": common.cfg("APP_BIND_ADDRESS", "127.0.0.1"),
        "bin": common.cfg("REMOTE_BIN", "/opt/signote/SigxorNote.Server"),
        "backup_root": common.cfg("REMOTE_BACKUP_DIR", "/opt/signote/backup"),
        "env": common.cfg("REMOTE_ENV_FILE", "/etc/signote/signote.env"),
        "data": data_dir,
        "db_name": os.path.basename(remote_db),
        "admin_dist": common.cfg("REMOTE_ADMIN_DIST", "/var/www/signote/admin"),
        "backup_dir": common.cfg("REMOTE_BACKUP_CRON_DIR", "/var/backups/signote"),
        "backup_keep_days": int(common.cfg("BACKUP_KEEP_DAYS", "7")),
        "nginx_conf": common.cfg("REMOTE_NGINX_CONF", f"/etc/nginx/sites-available/{domain}"),
        "ssl_dir": common.cfg("REMOTE_SSL_CERT_DIR", f"/etc/letsencrypt/live/{domain}"),
        "service": common.cfg("SERVICE_NAME", "signote-server"),
        "user": common.cfg("SERVICE_USER", "signote"),
        "allow_registration": common.cfg("ALLOW_REGISTRATION", "1"),
        "token_days": common.cfg("TOKEN_DAYS", "30"),
        "admin_user": common.cfg("PROD_ADMIN_USER", "").strip(),
        "admin_password": common.cfg("PROD_ADMIN_PASSWORD", ""),
        "memory_max": common.cfg("MEMORY_MAX", ""),
        "enable_backup": common.cfg("ENABLE_BACKUP", "1") == "1",
        "enable_nginx": common.cfg("ENABLE_NGINX", "1") == "1",
    }


def main():
    ap = argparse.ArgumentParser(description="部署 / 升级 SigxorNote 同步服务端")
    ap.add_argument("--skip-build", action="store_true", help="跳过本地构建（服务端 + 管理后台），使用已有产物")
    ap.add_argument("--skip-server", action="store_true", help="不更新服务端二进制")
    ap.add_argument("--skip-admin", action="store_true", help="不更新管理后台前端")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不连接服务器")
    ap.add_argument("--restart-only", action="store_true", help="只重启服务并健康检查")
    args = ap.parse_args()

    common.load_env()
    host, ssh_port, user, key, password = common.ssh_settings()
    if not host:
        raise RuntimeError("缺少 DEPLOY_HOST，请检查仓库根目录 .env")
    if not key and not password:
        raise RuntimeError("缺少 SSH 凭据：请在 .env 配置 DEPLOY_SSH_KEY（推荐）或 DEPLOY_PASSWORD")

    c = build_config()

    if args.dry_run:
        log("==> 部署计划（--dry-run）")
        log(f"   主机       : {user}@{host}:{ssh_port}（{'密钥 ' + key if key else '密码'}）")
        log(f"   服务端     : {c['bin']}")
        log(f"   管理后台   : {c['admin_dist']}")
        log(f"   本地产物   : {LOCAL_SERVER_BIN}（构建服务端：{'否' if args.skip_build else '是'}）")
        log(f"   本地前端   : {LOCAL_ADMIN_DIST}（构建前端：{'否' if args.skip_build else '是'}）")
        log(f"   数据目录   : {c['data']}（运行用户 {c['user']}）")
        log(f"   环境文件   : {c['env']}")
        log(f"   服务名     : {c['service']}.service，监听 {c['bind']}:{c['port']}")
        log(f"   公网入口   : {c['public_url']}（管理后台 {c['admin_url']}）")
        log(f"   nginx 配置 : {c['nginx_conf']}（维护：{'是' if c['enable_nginx'] else '否'}）")
        log(f"   每日备份   : {c['backup_dir']}（保留 {c['backup_keep_days']} 天，启用：{'是' if c['enable_backup'] else '否'}）")
        return 0

    if not args.restart_only and not args.skip_build:
        if not args.skip_server:
            build_server()
        if not args.skip_admin:
            build_admin()

    if not args.restart_only and not args.skip_server and not os.path.isfile(LOCAL_SERVER_BIN):
        raise RuntimeError(f"本地二进制不存在：{LOCAL_SERVER_BIN}（去掉 --skip-build 构建，或先执行 make publish-server ARGS=\"-SelfContained\"）")

    log(f"==> 连接 {user}@{host}:{ssh_port} ...")
    remote = Remote(common.connect_ssh())
    try:
        if not args.restart_only:
            prepare_remote(remote, c)
            if not args.skip_server:
                upload_server(remote, c)
            else:
                log("==> 跳过服务端二进制（--skip-server）")
            write_config(remote, c)

        log("==> 启动服务")
        remote.run(
            f"systemctl daemon-reload && systemctl enable {c['service']} >/dev/null && "
            f"systemctl restart {c['service']}",
            quiet=True,
        )
        health = wait_health(remote, c["port"])
        log(f"   健康检查通过：{health}")

        if not args.restart_only:
            setup_backup(remote, c)
            if not args.skip_admin:
                deploy_admin(remote, c)
            deploy_nginx(remote, c)

        log("==> 校验进程与监听")
        _, ps = remote.run(
            f"systemctl is-active {c['service']}; systemctl show -p MainPID --value {c['service']}",
            quiet=True,
        )
        log("   systemd: " + ps.replace("\n", " / "))
        _, listen = remote.run(
            f"ss -tlnp | grep -E ':{c['port']}\\b' || echo NOT_FOUND", quiet=True
        )
        log("   " + listen.replace("\n", "\n   "))
    finally:
        remote.close()

    status, body = check_public_health(c["health_url"])
    if status == 200:
        log(f"   公网健康检查通过：{body}")
    else:
        log(f"   [警告] 本机访问公网健康检查失败（{c['health_url']}）：{body}")

    log("\n========== 部署完成 ==========")
    log(f"  服务地址   : {c['public_url']}  （客户端「设置 → 云端备份」填写此地址）")
    log(f"  健康检查   : {c['health_url']}")
    log(f"  管理后台   : {c['admin_url']}")
    log(f"  内网监听   : http://{c['bind']}:{c['port']}（服务器本机）")
    log(f"  启动方式   : systemd（systemctl status {c['service']} / journalctl -u {c['service']} -f）")
    log(f"  数据目录   : {c['data']}（{c['db_name']} + blobs/）")
    if c["enable_backup"]:
        log(f"  自动备份   : 每日 03:30 -> {c['backup_dir']}（保留 {c['backup_keep_days']} 天，日志 /var/log/signote-backup.log）")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        log(f"[错误] {e}")
        sys.exit(1)
