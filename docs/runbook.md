# 运维手册（Runbook）

> **当前线上**：服务器 `38.76.173.143`（`ssh fn-xiaoji-a`，Ubuntu 22.04 x86_64，密钥 `~/.ssh/fireneb_ed25519`），域名 `https://notes.sigxor.cn`，健康检查 `https://notes.sigxor.cn/api/health`，管理后台 `https://notes.sigxor.cn/admin/`（Vue 静态前端在 nginx `/var/www/signote/admin`，后端只提供 `/api/*` 纯接口）。
>
> 要点：服务端为自包含单文件（服务器未安装 .NET）；环境文件 `/etc/signote/signote.env`（unit 通过 `SIGXORNOTE_SERVER_ENV_FILE` 加载）；nginx 由 systemd 管理（配置 `/etc/nginx/sites-available/notes.sigxor.cn`）；服务器没有 `sqlite3` 命令，数据库操作统一用 `python3` 的 `sqlite3` 模块。
>
> 所有命令默认在仓库根目录 `sigxor-note` 下执行；部署配置与凭据都在根目录 `.env`（已 gitignore，不提交仓库），模板见 `.env.example`。远端命令也可以直接 SSH 登录后执行。

## 1. 服务管理

```bash
# 状态 / 启停 / 重启（远端）
systemctl status signote-server --no-pager
systemctl restart signote-server
systemctl stop signote-server
systemctl start signote-server
systemctl is-enabled signote-server      # 应为 enabled

# 仓库内快捷方式（读取 .env 中的 DEPLOY_* 凭据）
python scripts/ssh_exec.py "systemctl status signote-server --no-pager"
python scripts/deploy.py --restart-only  # 重启 + 健康检查
```

> 不要用 `pkill` / `nohup` 手工拉起服务；统一走 systemd，保证开机自启与日志归集。

## 2. 日志

```bash
# 服务日志（journald）
python scripts/ssh_exec.py "journalctl -u signote-server -n 100 --no-pager"
python scripts/ssh_exec.py "journalctl -u signote-server -f"
python scripts/ssh_exec.py "journalctl -u signote-server --since '2026-12-25' --no-pager"

# 备份日志
python scripts/ssh_exec.py "tail -n 50 /var/log/signote-backup.log"
```

## 3. 健康检查

```bash
# 公网（本地执行）
curl -sS https://notes.sigxor.cn/api/health
# 期望：{"ok":true,"name":"SigxorNote Server","version":"0.4.0","allowRegistration":true}

# 服务器本机
python scripts/ssh_exec.py "curl -sS http://127.0.0.1:5180/api/health"
```

`/api/health` 的 `version` 字段来自程序集版本（`VERSION`），可据此确认线上部署版本。

## 4. 升级部署

```bash
# 1) 修改代码后先跑测试：make test

# 2) 一键构建 + 部署（本地发布自包含服务端 + 构建 admin-ui/dist → 上传 → 备份旧二进制
#    → 写入 env / systemd unit → 重启 → 健康检查 → 安装备份 cron → 上传管理后台
#    → 维护 nginx 配置并 reload → 校验公网健康检查与 /admin/）
python scripts/deploy.py

# 3) 本地验证
curl -sS https://notes.sigxor.cn/api/health
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--skip-build` | 跳过本地构建（服务端 `publish-server.ps1 -SelfContained` 与 `admin-ui` 的 `npm run build`），用已有产物部署 |
| `--skip-server` | 不更新服务端二进制（只更新配置 / 管理后台前端 / nginx） |
| `--skip-admin` | 不更新管理后台前端 |
| `--dry-run` | 只打印部署计划，不连接服务器、不构建 |
| `--restart-only` | 只重启服务并做健康检查 |

- 部署脚本会把旧二进制备份到 `/opt/signote/backup/<二进制名>.<时间戳>`（例如 `SigxorNote.Server.<时间戳>`，保留最近 5 个），旧前端备份为 `/opt/signote/backup/admin-ui-<时间戳>.tar.gz`（保留最近 5 个），旧 nginx 配置备份为 `/opt/signote/backup/notes.sigxor.cn.<时间戳>`。
- 服务器没有 .NET SDK，**构建必须在本地完成**，远端只运行自包含单文件程序。
- `.env` 中的 `REMOTE_*` / `PROD_*` 是线上路径与管理员账号；不要误用 `.env` 中的 `SIGXORNOTE_SERVER_*`（那是本地开发配置，deploy.py 不读取）。

### 回滚到上一个二进制

```bash
python scripts/ssh_exec.py "ls -lt /opt/signote/backup/"
# 选择要回滚的备份，例如 SigNote.Server.20261225-195159（线上二进制路径以 .env 的 REMOTE_BIN 为准）
python scripts/ssh_exec.py "cp -a /opt/signote/backup/SigNote.Server.20261225-195159 /opt/signote/SigNote.Server.new && chmod 755 /opt/signote/SigNote.Server.new && mv -f /opt/signote/SigNote.Server.new /opt/signote/SigNote.Server && systemctl restart signote-server && sleep 1 && curl -fsS http://127.0.0.1:5180/api/health"
```

管理后台回滚：

```bash
python scripts/ssh_exec.py "rm -rf /var/www/signote/admin && mkdir -p /var/www/signote/admin && tar -xzf /opt/signote/backup/admin-ui-<时间戳>.tar.gz -C /var/www/signote && chown -R root:root /var/www/signote/admin"
```

> 二进制回滚不会回滚 SQLite 数据结构。若新版本改了表结构，需要同时恢复数据备份（见下节）。

## 5. 备份与恢复

### 自动备份

- 脚本：`/opt/signote/backup.sh`（由 `scripts/deploy.py` 维护，用 `python3` 的 `sqlite3` 模块做在线热备 + 打包 `blobs/`）
- 计划任务：`/etc/cron.d/signote-backup`，每日 03:30 执行（`ENABLE_BACKUP=0` 可关闭）
- 输出：`/var/backups/signote/signote-backup-YYYYMMDD-HHMMSS.tar.gz`，保留 7 天（`BACKUP_KEEP_DAYS`）
- 日志：`/var/log/signote-backup.log`

```bash
# 手动立即备份
python scripts/ssh_exec.py "/opt/signote/backup.sh && ls -lh /var/backups/signote/"

# 下载备份到本地
python scripts/ssh_exec.py --download /var/backups/signote/signote-backup-YYYYMMDD-HHMMSS.tar.gz ./signote-backup.tar.gz
```

### 恢复

```bash
# 1) 在服务器上解包到临时目录并检查
python scripts/ssh_exec.py "rm -rf /tmp/signote-restore && mkdir -p /tmp/signote-restore && tar -xzf /var/backups/signote/<备份文件>.tar.gz -C /tmp/signote-restore && ls -la /tmp/signote-restore"

# 2) 停服务 → 替换数据 → 修正属主 → 启动 → 健康检查
python scripts/ssh_exec.py "systemctl stop signote-server && rm -rf /var/lib/signote/signote-server.db* /var/lib/signote/blobs && cp -a /tmp/signote-restore/signote-server.db /tmp/signote-restore/blobs /var/lib/signote/ && chown -R signote:signote /var/lib/signote && rm -rf /tmp/signote-restore && systemctl start signote-server && sleep 1 && curl -fsS http://127.0.0.1:5180/api/health"
```

> 恢复会丢失备份时间点之后的同步数据，执行前尽量先做一次当前数据备份。

### 清空全部数据（谨慎）

```bash
python scripts/ssh_exec.py "systemctl stop signote-server && rm -rf /var/lib/signote/signote-server.db* /var/lib/signote/blobs && mkdir -p /var/lib/signote/blobs && chown -R signote:signote /var/lib/signote && systemctl start signote-server && sleep 1 && curl -fsS http://127.0.0.1:5180/api/health"
```

## 6. 配置变更

配置集中在仓库根目录 `.env`（只在本机，已 gitignore），改完执行 `python scripts/deploy.py --skip-build` 生效（脚本会重写远端 `/etc/signote/signote.env` 与 systemd unit，并重启服务）。

| 配置 | 说明 | 当前值 |
|---|---|---|
| `APP_BIND_ADDRESS` | 应用监听地址 | `127.0.0.1`（只给 nginx 反代） |
| `APP_PORT` | 应用监听端口 | `5180` |
| `ALLOW_REGISTRATION` | 是否开放注册（`0` 关闭） | `1` |
| `TOKEN_DAYS` | 登录令牌有效天数 | `30` |
| `PROD_ADMIN_USER` / `PROD_ADMIN_PASSWORD` | 线上管理员账号（启动时自动创建 / 提升并同步密码） | `admin` / 见 `.env` |
| `BACKUP_KEEP_DAYS` | 每日备份保留天数（默认 7） | `7` |
| `ENABLE_BACKUP` | 是否安装每日备份 cron（默认 1） | `1` |
| `ENABLE_NGINX` | 是否维护 nginx 站点配置（默认 1） | `1` |
| `MEMORY_MAX` | systemd 可选内存上限（留空不限制） | 空 |

- 关闭注册：把 `ALLOW_REGISTRATION=0` 后 `python scripts/deploy.py --skip-build`（已有账号仍可登录同步）；也可在管理后台实时开关。
- 仅改 env 不想重新上传二进制时，可编辑远端 `/etc/signote/signote.env` 后 `systemctl restart signote-server`，但请同步更新本地 `.env`，避免下次部署被覆盖。

## 7. 账号与数据查询

服务器没有 `sqlite3` 命令，用 `python3` 的 `sqlite3` 模块查询：

```bash
# 查看表与统计
python scripts/ssh_exec.py "python3 -c \"import sqlite3; c=sqlite3.connect('/var/lib/signote/signote-server.db'); print('users', c.execute('select count(*) from users').fetchone()[0], 'spaces', c.execute('select count(*) from spaces').fetchone()[0], 'files', c.execute('select count(*) from files').fetchone()[0])\""

# 查看用户列表
python scripts/ssh_exec.py "python3 -c \"import sqlite3; c=sqlite3.connect('/var/lib/signote/signote-server.db'); [print(r) for r in c.execute('select username, is_admin, disabled, created_at from users')]\""

# 查看同步空间
python scripts/ssh_exec.py "python3 -c \"import sqlite3; c=sqlite3.connect('/var/lib/signote/signote-server.db'); [print(r) for r in c.execute('select id, name, rev, created_at from spaces')]\""

# 数据目录体积
python scripts/ssh_exec.py "du -sh /var/lib/signote /var/backups/signote"
```

> 日常用户管理走管理后台 `https://notes.sigxor.cn/admin/`（管理员账号见 `.env` 的 `PROD_ADMIN_USER` / `PROD_ADMIN_PASSWORD`）：可新建 / 禁用 / 重置密码 / 设为管理员 / 删除用户与空间、实时开关注册。管理员密码由 `PROD_ADMIN_PASSWORD` 控制，修改后重新部署即可同步生效（旧令牌自动吊销）。

## 8. nginx 相关

- 当前线上 nginx 由 systemd 管理（`systemctl status nginx`），站点配置 `/etc/nginx/sites-available/notes.sigxor.cn`（软链到 `sites-enabled/`），由 `scripts/deploy.py` 生成维护；证书 `/etc/letsencrypt/live/notes.sigxor.cn/`。
- 规则：`/admin/` 静态托管 `/var/www/signote/admin`（`/admin` 301 补斜杠、入口 `index.html` 不缓存、`assets/` 缓存 7 天，SPA 回退）；`/api/` 反代 `http://127.0.0.1:5180`；根路径 302 跳转 `/admin/`；80 端口 301 跳转 HTTPS，保留 `/.well-known/acme-challenge/` 供 Let's Encrypt 续期。
- 手工校验与重载：
  ```bash
  python scripts/ssh_exec.py "nginx -t && systemctl reload nginx"
  ```
- 若手工改过站点配置，下次 `scripts/deploy.py` 会按 `.env` + 模板重写（旧配置备份在 `/opt/signote/backup/notes.sigxor.cn.<时间戳>`），请同步修改 `scripts/deploy.py` 中的 `nginx_conf_content`。

## 9. 常见故障排查

| 现象 | 排查 / 处理 |
|---|---|
| `https://notes.sigxor.cn/api/health` 返回 502 | 应用没起来：`systemctl status signote-server`、`journalctl -u signote-server -n 100`；检查 `ss -tlnp \| grep 5180` 是否在听 |
| 返回 404 且是 nginx 页面 | nginx 配置未加载或路径不对：确认 `/etc/nginx/sites-enabled/notes.sigxor.cn` 软链存在、`nginx -t` 通过并已 reload |
| 外网直连 `38.76.173.143:5180` 超时 | 正常：服务只监听 `127.0.0.1:5180`，公网统一走 `https://notes.sigxor.cn` |
| 服务启动即退出，日志提示端口占用 | `ss -tlnp \| grep 5180` 找占用进程；通常是手工启动的残留进程，结束它后 `systemctl restart signote-server` |
| 同步大文件失败 / 413 | 客户端单文件上限 8MB；nginx `client_max_body_size 70m`、服务端 64MB 已匹配；超过 8MB 的文件本来就不参与同步 |
| 登录提示 401 `invalid_token` | 令牌过期（默认 30 天）或已在别处登出，重新登录即可 |
| 注册提示 403 `registration_disabled` | `ALLOW_REGISTRATION=0`，需要开放则改 `.env` 后重新部署，或在管理后台开启 |
| 磁盘告警 | `df -h /`、`du -sh /var/lib/signote /var/backups/signote`；清理旧日志/旧备份，必要时缩短 `BACKUP_KEEP_DAYS` |
| 内存超限被杀（OOM） | `journalctl -u signote-server` 看是否触发限制；如确实不够可在 `.env` 设置 / 调大 `MEMORY_MAX` 重新部署 |
| 改了服务器上文件但服务没生效 | 单文件程序在 `/var/lib/signote/.net` 有解压缓存（`DOTNET_BUNDLE_EXTRACT_BASE_DIR`），正常重启会自动更新；极端情况下停服务后删除 `/var/lib/signote/.net` 再启动 |
| 备份脚本失败 | 手动执行 `/opt/signote/backup.sh` 看报错；确认 `python3` 存在、`/var/backups/signote` 可写、`/etc/cron.d/signote-backup` 存在且 cron 服务运行 |

## 10. 服务器上其它服务注意事项

- 服务器上还跑着多个站点（`sites-enabled/` 下若干域名），改 nginx 或全局配置时注意不要影响其它站点；`deploy.py` 只维护 `notes.sigxor.cn` 自己的配置文件。
- `/etc/signote/signote.env` 含管理员明文密码，权限保持 `640 root:signote`。
- 不要随意重启与 SigxorNote（同步服务端）无关的服务。
