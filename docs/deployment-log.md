# 部署记录

## 2026-12-30 运维脚本迁入仓库（无线上变更）

- 原独立运维工作空间 `sigxor-noteops` 退役，部署脚本与文档迁入本仓库：`scripts/deploy.py`、`scripts/ssh_exec.py`、`scripts/deploy_common.py`、`docs/runbook.md`、`docs/deployment-log.md`、`docs/ops-changelog.md`。
- 凭据与部署配置统一放在仓库根目录 `.env`（已 gitignore，模板见 `.env.example`），不再使用 `config/deploy.env` / `secrets/server-credentials.md`。
- `deploy.py` 按新服务器架构重写：SSH 密钥登录（`DEPLOY_SSH_KEY`）、`publish-server.ps1 -SelfContained` 自包含发布、上传 `admin-ui/dist` 到 `/var/www/signote/admin`、写入 `/etc/signote/signote.env` 与 systemd unit、python3 sqlite3 在线热备 cron、维护 `/etc/nginx/sites-available/<domain>` 并 `nginx -t && systemctl reload nginx`、校验 `https://<domain>/api/health` 与 `/admin/`。
- 本次未对线上服务器执行部署，仅验证 `--dry-run` 与 `ssh_exec.py` 只读命令。

## 2026-12-25 管理后台前后端分离部署（`notes.sigxor.cn`）

- 代码变更：管理后台改为独立 Vue 3 应用 `admin-ui/`；`SigNote.Server` 移除内嵌 `admin.html` 与 `/admin`、`/` 页面路由，改为纯 `/api/*` JSON 接口。
- 备份：旧二进制 `/opt/signote/backup/SigNote.Server.20261225-194354`；旧 nginx 配置 `/opt/signote/backup/notes.sigxor.cn.20261225-194354`；数据库与 blobs `/var/backups/signote/signote-backup-20261225-194354.tar.gz`。
- 服务端：本地 `scripts/publish-server.ps1 -SelfContained` 发布 0.4.0 自包含单文件（50.1 MB，SHA256 `cc1442d42540bc2ddb593716cdb86a469cb03f6a5146658f873303a65ca9e209`），上传为 `/opt/signote/SigNote.Server.new` 后原子替换并 `systemctl restart signote-server`。
- 前端：`admin-ui/dist` 上传到 `/var/www/signote/admin`（属主 root:root，目录 755、文件 644）。
- nginx：重写 `/etc/nginx/sites-available/notes.sigxor.cn`，保留 80 跳转与 HTTPS 证书配置；`/` 302 跳转 `/admin/`，`/admin` 301 补斜杠，`/admin/` 静态托管并支持 SPA 回退，`/admin/assets/` 缓存 7 天，`/api/` 反代 `http://127.0.0.1:5180`；`nginx -t` 通过后 `systemctl reload nginx`。
- 验证：`https://notes.sigxor.cn/api/health` 200（0.4.0）；`/admin/` 返回新 Vue 页面，JS/CSS 资源 200；服务端直连 `/`、`/admin` 均 404；公网管理员登录、总览、用户列表接口 200，错误凭据 401；生产库保持 1 用户 / 0 空间 / 0 文件。
- 回滚：恢复 `/opt/signote/backup/SigNote.Server.20261225-194354` 到 `/opt/signote/SigNote.Server`、恢复 `/opt/signote/backup/notes.sigxor.cn.20261225-194354` 到 nginx 配置，然后 `systemctl restart signote-server && nginx -t && systemctl reload nginx`；数据备份位于 `/var/backups/signote/signote-backup-20261225-194354.tar.gz`。

## 2026-12-25 升级部署（0.4.0，新服务器 `38.76.173.143`）

当前线上运行在新服务器 `38.76.173.143`（`ssh fn-xiaoji-a`，密钥 `~/.ssh/fireneb_ed25519`），域名 `https://notes.sigxor.cn`，nginx 由 systemd 管理（配置 `/etc/nginx/sites-available/notes.sigxor.cn`），服务器未安装 .NET，使用自包含单文件。

- 本地发布：`scripts/publish-server.ps1 -SelfContained` → `publish/server/linux-x64/SigNote.Server`（50.1 MB，版本 0.4.0）。
- 备份：旧二进制 `/opt/signote/backup/SigNote.Server.20261225-193644`；用 `python3` 的 `sqlite3` 模块热备数据库并打包 `blobs/` → `/var/backups/signote/signote-backup-20261225-193644.tar.gz`。
- 部署：上传到 `/opt/signote/SigNote.Server.new`（SHA256 `b84631a2...` 与本地一致）→ `chown root:root` / `chmod 755` → `mv -f` 原子替换 → `systemctl restart signote-server`。
- 验证：`https://notes.sigxor.cn/api/health` 返回 `{"ok":true,"name":"SigNote Server","version":"0.4.0","allowRegistration":true}`；`/admin` 200、根路径 302 跳转 `/admin`；服务 active + enabled，监听 `127.0.0.1:5180`；数据库 1 用户（admin）/ 0 空间 / 0 文件。
- 回滚：将 `/opt/signote/backup/SigNote.Server.20261225-193644` 复制为 `/opt/signote/SigNote.Server.new`，`chmod 755` 后 `mv -f` 覆盖并 `systemctl restart signote-server`。

## 2026-12-22 升级部署（管理后台 + 内容分类存储）

在首次部署基础上用 `python scripts/deploy.py` 升级到最新服务端代码（0.3.0）：

- 新增管理后台 `/admin`（`https://pengcunfu.com/signote/admin`）与 `/api/admin/*` 接口；`deploy.py` 支持 `ADMIN_USER` / `ADMIN_PASSWORD` 写入 `/etc/signote/signote-server.env`，已在 `config/deploy.env` 配置管理员 `admin@fireneb.com`。
- 服务端存储新增内容分类（`blobs/text|images|attachments`）与 `text_contents` 双副本，旧库启动时自动迁移（补齐 `users.is_admin` 等字段）。
- 修复管理后台在 `/signote/` 子路径下的可用性：根路径改为相对跳转 `admin`，管理页 API 请求按 `location.pathname` 拼接路径前缀；否则 `/signote/admin` 页面的 `/api/...` 请求会落到博客站点。
- 验证：健康检查 `version: 0.3.0`；`/signote/` 302 → `admin`、`/signote/admin` 200；管理员登录 / 总览正常；临时用户注册 → 登录 → 建空间 → 上传 / 拉取文本 → 非法路径 400 → 删除用户清理，全部通过；生产库最终仅保留管理员账号（0 空间 / 0 文件）；手动备份成功；博客 200。

## 2026-12-22 首次部署（SigNote Server 0.3.0）

### 目标

把 SigNote 同步服务端（`SigNote.Server`，ASP.NET Core + SQLite）部署到 `118.89.70.226`，装好运行环境并验证可用，留下可复用的部署脚本与运维记录。

### 服务器基线（部署前勘查）

- OS：Ubuntu 24.04 LTS（Noble），内核 6.8.0-71-generic，x86_64
- 规格：4 核 / 3.6 GiB 可用内存 / 9.9 GiB swap / 根分区 40G（部署前已用 80%，剩余约 7.7G）
- 时区：Asia/Shanghai，时间同步正常
- systemd 255；已有服务：宝塔面板（BT-Panel，32410）、宝塔 nginx 1.24.0（80/443/888，非 systemd 管理）、Go 博客（8088）、MySQL（3306/33060）、fireneb-ops-agent、tat_agent 等
- 未安装 .NET；Ubuntu 源（腾讯云镜像）已提供 `aspnetcore-runtime-10.0` 10.0.16
- 防火墙：UFW 启用，仅放行 20/21/22/80/443/888/8888/32410/39000:40000；`iptables` 另有宝塔/腾讯云链
- 域名：`pengcunfu.com` / `www.pengcunfu.com` 直接解析到本机，443 证书有效（Let's Encrypt/宝塔，SAN 含这两个域名）；`sigxor.top` / `sigxor.cn` 走 Cloudflare，未指向本机

### 关键决策

1. **框架依赖发布**：服务器直接用 apt 安装 `aspnetcore-runtime-10.0`（10.0.16），程序发布为 Linux x64 单文件（约 1.8 MB），与仓库 README 的默认方式一致。
2. **公网入口走 nginx 443 路径反代**：实测 UFW 放行 5180 后外网仍连接超时（腾讯云安全组未放行 5180），而 80/443 可用。服务器已有 `pengcunfu.com` 的 HTTPS 站点与有效证书，因此在宝塔 nginx 的 `extension/blog.fireneb.com/` 下新增独立配置 `signote.conf`，以 `location ^~ /signote/` 反代到 `127.0.0.1:5180`（`proxy_pass` 带尾斜杠剥离前缀，`client_max_body_size 64m` 匹配服务端 64MB 请求上限）。
3. **服务只监听 127.0.0.1:5180**：既然对外统一走 443，应用层不再绑定 `0.0.0.0`，减少暴露面；UFW 中临时添加的 5180 放行规则已删除。若以后在云安全组放行 5180 并希望直连，把 `config/deploy.env` 的 `BIND_ADDRESS` 改为 `0.0.0.0` 后重新部署即可。
4. **专用系统用户 + systemd 沙箱**：创建 `signote` 系统用户（nologin），数据目录 `/var/lib/signote`（750）；unit 开启 `ProtectSystem=strict`、`ProtectHome=true`、`PrivateTmp=true`、`NoNewPrivileges=true`、`ReadWritePaths=/var/lib/signote`、`MemoryMax=768M`。
5. **每日自动备份**：`/opt/signote/backup.sh` 用 `sqlite3 .backup` 热备数据库 + 打包 `blobs/`，cron 每日 03:30 执行，保留 7 天，输出到 `/var/backups/signote/`。

### 执行步骤

1. **本地发布**：在 `../SigNote` 执行 `scripts/publish-server.ps1`（等价 `make publish-server`），产物 `publish/server/linux-x64/SigNote.Server`（1.8 MB，版本 0.3.0）。
2. **安装运行时**（远端）：
   ```bash
   apt-get update -qq && apt-get install -y aspnetcore-runtime-10.0
   dotnet --list-runtimes
   # Microsoft.AspNetCore.App 10.0.16 / Microsoft.NETCore.App 10.0.16（/usr/lib/dotnet）
   ```
3. **部署**（本工作空间）：`python scripts/deploy.py --skip-build`，脚本完成：
   - 创建 `signote` 用户与 `/opt/signote`、`/etc/signote`、`/var/lib/signote`
   - SFTP 上传二进制到 `/opt/signote/SigNote.Server.new`，`chmod 755` 后原子 `mv` 替换
   - 写入 `/etc/signote/signote-server.env`（600）与 `/etc/systemd/system/signote-server.service`
   - `systemctl daemon-reload && systemctl enable signote-server && systemctl restart signote-server`
   - 本机健康检查 `http://127.0.0.1:5180/api/health`
   - 安装每日备份 cron
   - 写入 nginx 反代配置，`nginx -t` 通过后 `nginx -s reload`，本机带 `--resolve` 验证公网域名反代
4. **二次部署**：把监听地址收窄为 `127.0.0.1` 并清理 UFW 5180 规则后，重新执行 `python scripts/deploy.py --skip-build` 应用。

### 环境变量（`/etc/signote/signote-server.env`）

```
SIGNOTE_SERVER_URL=http://127.0.0.1:5180
SIGNOTE_SERVER_DATA=/var/lib/signote
SIGNOTE_SERVER_ALLOW_REGISTRATION=1
SIGNOTE_SERVER_TOKEN_DAYS=30
ASPNETCORE_ENVIRONMENT=Production
DOTNET_EnableDiagnostics=0
```

### 验证结果

| 验证项 | 结果 |
|---|---|
| `systemctl is-active signote-server` / `is-enabled` | active / enabled，主进程以 `signote` 用户运行，常驻内存约 25 MB |
| 本机监听 | `127.0.0.1:5180`（仅回环） |
| 公网健康检查 | `GET https://pengcunfu.com/signote/api/health` → 200 `{"ok":true,"name":"SigNote Server","version":"1.0.0","allowRegistration":true}` |
| 公网 POST | `POST https://pengcunfu.com/signote/api/auth/login`（错误凭据）→ 401 `invalid_credentials`，说明请求体与路由正常穿透 nginx |
| 博客回归 | `https://pengcunfu.com/` → 200，未受 nginx 变更影响 |
| 端到端接口冒烟（临时实例 127.0.0.1:5181 + 临时数据目录，测完清理） | 注册 → `/api/me` → 创建空间 → 上传 `notes/hello.md`（SHA-256 校验通过，cursor=1）→ 拉取返回文件内容 → 空间列表 fileCount=1 → 登录 → 非法路径 `../evil.md` 返回 400 `invalid_sync` → 登出，全部通过 |
| 备份脚本 | 手动执行 `/opt/signote/backup.sh` 成功生成 `/var/backups/signote/signote-backup-20261222-134705.tar.gz` |
| 生产库状态 | 0 用户 / 0 空间 / 0 文件（冒烟测试未污染生产库） |
| 磁盘 | 安装运行时后根分区 40G 已用 31G（81%），剩余约 7.5G |

### 客户端接入方式

1. 打开 SigNote 客户端 → 设置 → 同步
2. 服务器地址填：`https://pengcunfu.com/signote`
3. 首次使用点注册，输入用户名与密码（用户名 3–32 位，可用字母、数字、`_ - .`；密码至少 6 位）
4. 登录后创建或选择同步空间，绑定本地工作区文件夹即可

### 后续建议

- 为 SigNote 申请独立子域名（例如 `signote.sigxor.cn` 或 `signote.pengcunfu.com`）并签证书，替换目前挂在博客域名下的 `/signote/` 路径（更清晰，也不与博客耦合）。当前路径方案已验证可用，不阻塞使用。
- 在腾讯云安全组按需放行 5180 时，记得同步把 `BIND_ADDRESS` 改为 `0.0.0.0` 并恢复 UFW 放行；否则保持现状即可。
- 关注根分区剩余空间（当前约 7.5G）与 `/var/backups/signote` 增长。
