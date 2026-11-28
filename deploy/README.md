# ── 部署手册：my-trip-planner ─────────────────────────────────────────────
#
# 本文档覆盖两条互不干扰的路径：
#   A. 开发 / 演示：仓库根的 docker-compose.yml（本地一键 build）→ 见文末「附录 A」
#   B. 生产（阿里云 ECS + 宝塔 + ACR）：docker-compose.prod.yml + deploy/deploy.sh
#      + GitHub Actions CD → 就是下面 §1 起的主体内容
#
# 生产关键约束（先看这个，能解释后面所有设计取舍）：
#   1. ECS 在中国大陆、域名已备案；**80/443 由宝塔面板站点占用并由宝塔管证书**，
#      所以 compose 里的前端只监听 127.0.0.1:8080，公网流量走「宝塔站点 → 反代 8080」。
#   2. 镜像由 CI 构建推 ACR，服务器只 pull（同地域走 VPC 内网地址，不计公网流量）。
#   3. schema 只走 alembic；迁移在「切换流量之前」由 deploy.sh 用一次性容器显式执行。
#   4. 只有 production 一套环境。

## 1. 生产拓扑

```
                  公网 443（宝塔 SSL，自动续期）
浏览器 ──────────────────────────────> 宝塔 nginx 站点
                                          │  /            → 127.0.0.1:8080
                                          │  /api/        → 127.0.0.1:8080（frontend nginx 再转 backend:8090）
                                          │  /ws/         → 127.0.0.1:8080（Upgrade 头必须逐层透传）
                                          ▼
                            ┌──────────────────────────────┐
                            │ frontend 容器（nginx:80）     │  仅 127.0.0.1:8080
                            │  ├─ SPA 静态资源              │
                            │  ├─ /api/  → backend:8090     │
                            │  └─ /ws/   → backend:8090     │
                            └──────────────┬───────────────┘
                                           │ compose 内部网络
                            ┌──────────────▼───────────────┐
                            │ backend 容器（uvicorn 单进程）│  无对外端口
                            └──────────────┬───────────────┘
                            ┌──────────────▼───────────────┐
                            │ db 容器（postgres:17-alpine） │  无对外端口
                            │ 数据在 named volume pgdata    │
                            └──────────────────────────────┘
```

要点：

- **backend / db 都没有 `ports`**，从公网无法直连；唯一入口是 127.0.0.1:8080。
- 容器名/卷名固定：项目名 `my-trip-planner` → 容器 `my-trip-planner-backend-1`、卷 `my-trip-planner_pgdata`。
  **改项目名 = 换数据卷 = 丢数据**，不要改 `name:`。
- 日志轮转 `json-file max-size=10m max-file=3`（ECS 系统盘通常 40G，不限制会被日志塞满）。

## 2. CD 流水线（`.github/workflows/deploy.yml`）

| 项 | 值 |
|---|---|
| 触发 | push 到 `main`（忽略 `docs/**`、`**.md`）+ 手动 `workflow_dispatch` |
| 并发 | `group: production`，`cancel-in-progress: false`（发布排队，不互相踩） |
| 镜像 tag | `${{ github.sha }}` 前 12 位，另外同时打 `latest` |
| 镜像名 | `<ACR_REGISTRY>/<ACR_NAMESPACE>/my-trip-planner-backend:<tag>`、`...-frontend:<tag>` |
| 缓存 | `type=gha`，backend/frontend 各自 scope |
| 部署 | `appleboy/ssh-action` → `cd $DEPLOY_DIR && ./deploy.sh <tag12>` |
| 失败 | deploy.sh 自动回滚并 `exit 1` → 整个 job 失败（GitHub 会按你的通知设置告警）|

`deploy.sh` 内部顺序（**每一步失败都不会留下「新代码 + 旧 schema」**）：

```
预检 → 确保 db 就绪 → pull 镜像 → 【一次性容器 alembic upgrade head】→ up -d backend frontend
     → 健康检查 20×3s（HTTP 200 且 status=ok）
         ├─ 通过 → 回写 .env 的 IMAGE_TAG → 清理 168h 前镜像 → 打印 DEPLOY_RESULT deploy_ok
         └─ 失败 → 自动滚回上一个 tag → 打印 ROLLBACK_RESULT → exit 1
```

### 为什么迁移不在容器启动时自动跑

后端镜像的默认 CMD 是 `alembic upgrade head && uvicorn ...`（开发版一键 up 用得上）。
生产两条问题：

1. **`up -d` 会先起新容器再跑迁移**，迁移失败时新容器已经接管流量 → 线上半新半旧；
2. 回滚时新 schema 已在库里，旧镜像启动又跑一遍迁移，问题被掩盖。

所以 `docker-compose.prod.yml` 里给 backend 覆盖了 `command:`（只起 uvicorn），
迁移由 `deploy.sh` 在切换流量**之前**单独执行：失败就停下，线上继续跑旧版本。

### 为什么前端只绑 127.0.0.1

宝塔已经独占 80/443 并负责证书。若 compose 里绑 `0.0.0.0:8080`：
① 和宝塔抢不到 80/443 却把 HTTP 明文服务暴露到公网；② 绕过了 HTTPS 与 WAF。

## 3. 首次上线（最短步骤序列）

> 前提：ECS 已装宝塔、域名已备案并解析到 ECS；本地已装 docker（用于本地构建验证，可选）；
> 仓库已 push 到 GitHub 且有 Actions 权限。

```bash
# ── 1. ECS：装 docker / 建目录 / 时区 / 防火墙提示 / 备份定时任务（脚本幂等，可重跑）
scp deploy/bootstrap-ecs.sh root@<ECS_IP>:/root/
ssh root@<ECS_IP> 'bash /root/bootstrap-ecs.sh'      # 8 步明细见 §3.1；不想跑脚本就看附录 B

# ── 2. ACR：创建命名空间 + 固定密码
#    ACR 控制台 → 命名空间：新建（例如 mytrip）
#    ACR 控制台 → 访问凭证：设置固定密码（得到 ACR_USERNAME / ACR_PASSWORD）

# ── 3. GitHub：配置 Secrets（清单见 §7）
#    Settings → Secrets and variables → Actions → New repository secret

# ── 4. 本地：生成生产 .env（只填值，不提交）
cp .env.prod.example .env.prod            # 按注释逐项填：IMAGE_REGISTRY/IMAGE_NAMESPACE/POSTGRES_PASSWORD/JWT_SECRET/CORS_ORIGINS
#    JWT_SECRET 用：openssl rand -hex 32

# ── 5. ECS：把三个文件放到 DEPLOY_DIR（默认 /opt/my-trip-planner，扁平布局）
scp docker-compose.prod.yml .env.prod deploy/deploy.sh root@<ECS_IP>:/opt/my-trip-planner/
ssh root@<ECS_IP> 'cd /opt/my-trip-planner && mv .env.prod .env && chmod 600 .env && chmod +x deploy.sh && ls -l'

# ── 6. ECS：ACR 登录（**已自动化，无需手工执行**）
#    CD workflow 的 SSH 段会用 GitHub Secrets 里的 ACR_REGISTRY/ACR_USERNAME/ACR_PASSWORD
#    在远端自动 `docker login --password-stdin`，凭证落到 /root/.docker/config.json。
#    只有想在**不跑 CD** 的情况下手工拉镜像时，才需要手动登一次：
# ssh root@<ECS_IP> 'echo "<ACR_PASSWORD>" | docker login <ACR_REGISTRY> -u <ACR_USERNAME> --password-stdin'

# ── 7. 首次发布（两种任选其一）
#    (a) 本地先推一次镜像：GitHub → Actions → CD · Deploy → Run workflow（推荐，走完整链路）
#    (b) 或手工在 ECS 上跑（先把某个 tag 推到 ACR，或直接用 latest）：
ssh root@<ECS_IP> 'cd /opt/my-trip-planner && ./deploy.sh latest'

# ── 8. 宝塔：建站 + 反代 + 证书（配置样例见 §4）
#    网站 → 添加站点（域名，纯静态/PHP 均可，不选数据库）
#    → 站点设置 → 反向代理 → 新增：目标 URL http://127.0.0.1:8080，发送域名 $host
#    → 配置文件里补 /ws/ 的 Upgrade 头（§4）→ 保存
#    → SSL → Let's Encrypt 申请证书 → 开「强制 HTTPS」→ 打开「自动续签」

# ── 9. 冒烟
curl -sI https://<你的域名>/api/v1/health          # 期望 200
curl -s  https://<你的域名>/api/v1/health          # 期望 {"status":"ok",...}
# 浏览器打开 https://<你的域名> → 注册 → 登录 → 建一个「明天出发」的行程（行前 tab 才能看到机票卡）
```

### 3.1 `deploy/bootstrap-ecs.sh` 做了什么（8 步，幂等可重跑）

| 步 | 动作 | 副作用 / 需要人确认的地方 |
|---|---|---|
| 1 | 时区 → `Asia/Shanghai`（`timedatectl`，失败回退改 `/etc/localtime`） | 改系统时区 |
| 2 | 装基础包 `curl` / `ca-certificates` / `jq`（apt 系统另装 `gnupg`，用于装 docker 源密钥） | 走系统包仓库 |
| 3 | Docker Engine + compose plugin（阿里云 `docker-ce` 镜像源，支持 apt/dnf/yum）+ 当前用户入 `docker` 组 | 装包 + `systemctl enable --now docker`；入组需重新登录 SSH |
| 4 | 写 `/etc/docker/daemon.json`：`json-file` + `10m × 3` 日志轮转 + registry mirror | **会重启 docker**；已有不同内容时先备份成 `daemon.json.bak.<时间戳>` |
| 5 | 建 `${DEPLOY_DIR}`（默认 `/opt/my-trip-planner`）与 `backups/`，权限 750 | 只建目录 |
| 6 | 防火墙：检测到 firewalld/ufw 就**打印**放行 22/80/443 的命令 | **不代改**，需要你确认后自己执行 |
| 7 | 打印 ACR 登录命令 | **不执行登录、不落盘任何密码** |
| 8 | 写 `/usr/local/bin/mytrip-backup.sh` + `/etc/cron.d/mytrip-backup`（每日 03:30，保留 7 天） | 新增一条 root cron；`pg_dump` 在 **db 容器里**跑，宿主机不用装 |

- 需要 root：`ssh root@<ECS_IP> 'bash bootstrap-ecs.sh'`，或 `sudo bash bootstrap-ecs.sh`
  （用 sudo 时把 `$SUDO_USER` 加进 docker 组，而不是 root）。
- 可覆盖的环境变量：`DEPLOY_DIR`、`ALIYUN_MIRROR`、`REGISTRY_MIRROR`（Docker Hub 加速地址，
  留空=不配）、`DOCKER_LOG_MAX_SIZE`(10m)、`DOCKER_LOG_MAX_FILE`(3)、`BACKUP_KEEP_DAYS`(7)。
  例：`REGISTRY_MIRROR=https://<你的加速地址> bash bootstrap-ecs.sh`。
- 脚本**不做**：装宝塔、改防火墙、登录镜像仓库、写任何真实 IP / 域名 / 密码（全是 `<占位符>`）。
- 静态校验：`bash -n deploy/bootstrap-ecs.sh` + `shellcheck -S style`（均无告警）；
  **未在真实 ECS 上执行过**，首次上线请逐步看输出（见 §10 第 11 条）。

## 4. 宝塔站点反代配置样例

宝塔「站点设置 → 反向代理」生成的基础配置只代理 `/`，**WebSocket 会在这一层被掐掉**。
把站点配置文件（`/www/server/panel/vhost/nginx/<域名>.conf`）里的代理段改成下面这样
（或直接在「反向代理 → 配置文件」里编辑）：

```nginx
# ── 前端（SPA + 静态资源）──────────────────────────────
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 50m;          # 截图/图片导入、小红书封面（宝塔默认 50m 通常够）
    proxy_read_timeout 300s;           # 规划任务可能 60~120s
    proxy_send_timeout 300s;
}

# ── 后端 API（长任务，超时要放大）──────────────────────
location /api/ {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Prefix /api;
    client_max_body_size 50m;
    proxy_read_timeout 300s;
}

# ── WebSocket（规划任务推送 / 协作实时同步）★ 必须带 Upgrade 头 ★
location /ws/ {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;      # ← 缺这行 = 握手 403/400，前端静默退化成轮询
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 3600s;         # 长连接，别用 300s 一刀切
    proxy_send_timeout 3600s;
}
```

另需（宝塔面板里直接开）：

- 站点设置 → **gzip**：开（前端 JS/CSS 体积能降 70%）。
- 站点设置 → **SSL**：Let's Encrypt，开「强制 HTTPS」和「自动续签」。
  证书续期由宝塔的定时任务负责，CD 不参与；证书过期是唯一会让全站 HTTPS 挂掉的高频风险。
- 若开了宝塔「网站防火墙/WAF」，确认它不拦 `/ws/` 与 `Upgrade` 请求。

自检命令（在任意有公网的机器上）：

```bash
curl -sI https://<你的域名>/api/v1/health | head -1     # HTTP/2 200
curl -s  https://<你的域名>/api/v1/health               # {"status":"ok",...}
# WebSocket 握手（101 = 通）。token 用一个真实登录后的 JWT：
curl -s -o /dev/null -w '%{http_code}\n' \
  -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  "https://<你的域名>/ws/planner/tasks/<task_id>?token=<JWT>"
# 期望 101（没 token 时 401/4401 也说明「路由通了」，说明 Upgrade 头过了）
```

## 5. 回滚手册

### 5.1 自动回滚（CD 内建）

健康检查 20 次都不过 → `deploy.sh` 自动把 `IMAGE_TAG` 换回上一个运行中的 tag，
重新 `up -d`，然后打印：

```
ROLLBACK_RESULT rolled_back=yes tag=<旧tag> health=ok
DEPLOY_RESULT deploy_failed tag=<新tag> previous=<旧tag> health=failed
```

并以 `exit 1` 结束 → GitHub Action 变红。

### 5.2 手动回滚（自动回滚也失败时）

```bash
ssh root@<ECS_IP>
cd /opt/my-trip-planner

# 1) 看现在跑的是哪个 tag
docker ps --filter 'label=com.docker.compose.service=backend' --format '{{.Image}}'

# 2) 看可回滚的候选（.env 里的 IMAGE_TAG 是「上次成功部署」的 tag）
grep IMAGE_TAG .env

# 3) 回到指定 tag（不重新迁移，最快）
IMAGE_TAG=<旧tag> docker compose -f docker-compose.prod.yml up -d --no-deps backend frontend

# 4) 或走完整流程（会再跑一次 alembic upgrade head，幂等）：
./deploy.sh <旧tag>

# 5) 验证
curl -s http://127.0.0.1:8080/api/v1/health
```

> ⚠️ **回滚只回代码，不回 schema**。迁移必须写成「向后兼容」（只加表/加列/加索引，
> 不删不改语义），旧镜像才能在新 schema 上正常跑。若某次迁移确实破坏兼容性：
> 先 `pg_dump` 备份 → `alembic downgrade -1` → 再回滚镜像。**永远先备份**。

### 5.3 回滚窗口

`deploy.sh` 每次成功后会清理 168h（7 天）前未被使用的镜像。也就是说：
**7 天内发布过的版本本地都还在**，可直接回滚；更早的 tag 需要 ACR 里还有该 tag
（`docker compose pull` 会自动拉回来，只要 ACR 没清理）。

## 6. 备份手册

### 6.1 每日自动备份（`/etc/cron.d/mytrip-backup`）

由 `deploy/bootstrap-ecs.sh` 写入两个文件；手工版等价内容：

```cron
# /etc/cron.d/mytrip-backup  —— 每日 03:30 跑备份脚本（保留 7 天由脚本自己裁）
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
30 3 * * * root /usr/local/bin/mytrip-backup.sh >> /var/log/mytrip-backup.log 2>&1
```

```bash
# /usr/local/bin/mytrip-backup.sh（脚本生成，勿手改；重跑 bootstrap 会覆盖）
set -euo pipefail
DEPLOY_DIR='/opt/my-trip-planner'
KEEP_DAYS='7'
BACKUP_DIR="${DEPLOY_DIR}/backups"
STAMP="$(date +%F)"
TARGET="${BACKUP_DIR}/mytrip_${STAMP}.dump"
PARTIAL="${TARGET}.partial"

mkdir -p "${BACKUP_DIR}"
cd "${DEPLOY_DIR}"
# -T 关 TTY，保证二进制流不被污染；POSTGRES_USER/DATABASE 由 db 容器自己提供
docker compose -f docker-compose.prod.yml exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' >"${PARTIAL}"
if [ ! -s "${PARTIAL}" ]; then
    echo "备份失败：dump 为空（db 容器没起？）" >&2
    rm -f "${PARTIAL}"
    exit 1
fi
mv -f "${PARTIAL}" "${TARGET}"
find "${BACKUP_DIR}" -name 'mytrip_*.dump' -mtime "+${KEEP_DAYS}" -delete
echo "备份完成 ${TARGET}"
```

- 先写 `.partial` 再 `mv`：`pg_dump` 失败时**不会留下一个 0 字节的假备份**（否则 7 天后
  真正的备份被裁掉、只剩空文件，恢复时才发现）。cron 会因非零退出把错误记进
  `/var/log/mytrip-backup.log`。
- `-Fc` = 自定义格式（压缩、可选择性恢复），恢复用 `pg_restore`。
- `pg_dump` 跑在 db 容器里 → 版本与库一致，宿主机不需要装 postgres 客户端。
- 验证 cron 生效：`ls -lh /opt/my-trip-planner/backups/`，第二天应有 `mytrip_YYYY-MM-DD.dump`；
  也可以不等 cron，直接手工跑一次 `/usr/local/bin/mytrip-backup.sh`。

### 6.2 恢复演练（恢复到**新库**，不动生产库）

```bash
ssh root@<ECS_IP>
cd /opt/my-trip-planner
DB=my_trip_planner_verify
DUMP=backups/mytrip_2026-11-28.dump          # 换成实际文件（`ls backups/` 看）

docker compose -f docker-compose.prod.yml exec -T db createdb -U postgres "$DB"
docker compose -f docker-compose.prod.yml exec -T db pg_restore -U postgres -d "$DB" --no-owner < "$DUMP"

# 抽查数据量与最新行
docker compose -f docker-compose.prod.yml exec -T db psql -U postgres -d "$DB" -c \
  "select (select count(*) from trips) as trips, (select count(*) from users) as users;"
docker compose -f docker-compose.prod.yml exec -T db psql -U postgres -d "$DB" -c \
  "select max(created_at) from trips;"

# 演练完清理
docker compose -f docker-compose.prod.yml exec -T db dropdb -U postgres "$DB"
```

> 备份在本机磁盘上 → **整盘损坏会一起丢**。资金允许时建议再加一条同步到 OSS
> （`ossutil cp` 到私有 bucket，保留 30 天）。本期未做。

## 7. 密钥清单（只写键名，不写值）

### 7.1 GitHub → Settings → Secrets and variables → Actions

| Secret | 从哪拿 | 说明 |
|---|---|---|
| `ACR_REGISTRY` | ACR 控制台 → 命名空间/概览页给出的地址 | **跨地域部署（如 ECS 在北京、ACR 个人版在杭州）只能用公网地址**，走公网计流量；只有 ACR 与 ECS 同地域时才填 `-vpc.` 内网地址。本仓生产实例用的是 `registry.cn-hangzhou.aliyuncs.com`（个人版标准入口，已验证可解析） |
| `ACR_NAMESPACE` | ACR 控制台 → 命名空间 | 与 `.env` 的 `IMAGE_NAMESPACE` 必须一致 |
| `ACR_USERNAME` | ACR 控制台 → 访问凭证 → 设置固定密码 | 不是阿里云账号密码 |
| `ACR_PASSWORD` | 同上 | 「固定密码」，不过期 |
| `DEPLOY_HOST` | ECS 控制台 → 公网 IP 或已备案域名 | 不要写进仓库 |
| `DEPLOY_USER` | 你自己创建/使用的 SSH 用户 | 需在 docker 组（`id <user>` 能看到 docker） |
| `DEPLOY_SSH_KEY` | 本地 `ssh-keygen -t ed25519 -f ~/.ssh/mytrip_deploy` 的**私钥全文**，公钥追加到 ECS `~/.ssh/authorized_keys` | 用专门的部署密钥，别用个人主钥 |
| `DEPLOY_DIR` | 自己定，默认 `/opt/my-trip-planner` | 里面要有 `deploy.sh` + `docker-compose.prod.yml` + `.env` |
| `DEPLOY_PORT`（可选） | 改过 SSH 端口才填 | 不填默认 22 |

### 7.2 ECS 上 `DEPLOY_DIR/.env`（模板：`.env.prod.example`）

必填：`IMAGE_REGISTRY`、`IMAGE_NAMESPACE`、`IMAGE_TAG`、`POSTGRES_PASSWORD`、`JWT_SECRET`、`CORS_ORIGINS`
按需：`DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `AMAP_API_KEY` / `TAVILY_API_KEY`
默认：`POSTGRES_USER`、`POSTGRES_DB`、`ENV`、`DEBUG`、`LOG_LEVEL`、`TZ`、`XHS_PUBLISH_MODE=manual`

> `AUTO_CREATE_ALL` 在 prod compose 里已写死 `false`（不从 `.env` 读），保留在模板里只是给
> 非 compose 场景参考；别指望在 `.env` 里改它来开关生产建表（见 §8）。

> `chmod 600 .env`；`POSTGRES_PASSWORD` 只用字母数字（`@ : / #` 会破坏 `DATABASE_URL`）。
> `JWT_SECRET` 一旦更换，所有已登录用户失效。

### 7.3 宝塔面板里要配的

- 站点域名 + Let's Encrypt 证书 + 强制 HTTPS + 自动续签
- 反向代理到 `http://127.0.0.1:8080`（含 §4 的 `/api/`、`/ws/` 段）
- gzip 开启
- 「网站防火墙」放行 `/ws/` 与 `Upgrade` 请求

## 8. 数据库迁移说明

- **alembic 是唯一的 schema 演进路径**：迁移文件在 `backend/alembic/versions/`。
  每次发布由 `deploy.sh` 在切流量前跑 `alembic upgrade head`（一次性容器、`-T` 无 TTY）。
- 容器启动**不再**自动迁移：`docker-compose.prod.yml` 覆盖了 backend 的 `command:`，
  只起 uvicorn。代价是「迁移忘了跑」不会自愈 —— 但 CD 每次都跑，手工 `up -d` 时才需注意。
- `AUTO_CREATE_ALL=false`：生产**关闭**启动期 `create_all`，避免「alembic 说已迁移、
  create_all 又按模型建表」的双头演进。开关实现在 `backend/app/core/database.py:bootstrap_schema()`：
  - `true`（代码默认值，保持本地开发/CI 行为）→ 启动时 `Base.metadata.create_all`；
  - `false` → **不碰 schema**，只做一次 `SELECT 1` 连接校验（连不上直接启动失败，不会带着坏库对外服务）。
  `docker-compose.prod.yml` 里这一行是**写死的 `"false"`**，不从 `.env` 取值（生产 schema 不该被
  一个开关改掉）；`.env.prod.example` 里的 `AUTO_CREATE_ALL=false` 只是给「手工 `docker run`
  同一个镜像」等非 compose 场景参考，对 prod compose **无效**。
- ⚠️ 首次上线若库是「手工建过表、但没有 `alembic_version` 表」的老库：`alembic upgrade head`
  会从第一版开始重放迁移，可能撞 `DuplicateTable`。处理顺序二选一：
  1. **推荐**：新库直接让 alembic 建（`upgrade head` + `alembic stamp head` 一次到位），
     旧数据用 `pg_restore --data-only` 导进新库，再 `upgrade head` 补结构；
  2. 保库升级：先 `alembic stamp <与现状最接近的 revision>` 把版本号对齐，再 `upgrade head`
     只跑剩下的增量，跑完用 `\d <表名>` 抽查关键列。
- 手工查看迁移状态：

```bash
cd /opt/my-trip-planner
IMAGE_TAG=$(grep -E '^IMAGE_TAG=' .env | cut -d= -f2) \
  docker compose -f docker-compose.prod.yml run --rm --no-deps -T backend \
  sh -c '[ -x .venv/bin/alembic ] && exec .venv/bin/alembic current || exec uv run alembic current'
```

## 9. 常用运维

```bash
cd /opt/my-trip-planner
docker compose -f docker-compose.prod.yml ps                       # 三服务状态
docker compose -f docker-compose.prod.yml logs -f --tail=200 backend
docker compose -f docker-compose.prod.yml restart backend          # ⚠️ 丢在途规划任务
docker compose -f docker-compose.prod.yml exec backend sh          # 进容器
docker compose -f docker-compose.prod.yml exec db psql -U postgres -d my_trip_planner
docker images | grep my-trip-planner                               # 本机可用 tag（回滚候选）
df -h /                                                            # 磁盘（日志/镜像/备份占位）
docker system df                                                   # 镜像与卷占用
```

## 10. 已知限制与风险（诚实清单）

1. **单进程 uvicorn + 内存任务队列**：每次发布/重启会丢掉正在进行的规划任务（前端表现为
   「任务消失」，需重新发起）。要扩多副本必须先做外部队列（Redis/Celery），不能简单加 `--workers`。
2. **发布有秒级断流**：`up -d` 会重启 backend，通常在 3~10s。没有蓝绿/滚动（单机单副本的必然结果）。
3. **回滚不回 schema**：见 §5.2 ⚠️。迁移必须向后兼容。
4. **镜像清理窗口 7 天**：超窗口的回滚依赖 ACR 里还留着该 tag。
5. **备份只在 ECS 本机**：整盘故障会连备份一起丢，未做异地/OSS 同步。
6. **证书续期由宝塔负责**：pipeline 不感知证书状态；证书过期 → 全站 HTTPS 挂，需人工/宝塔告警。
7. **compose 文件与 deploy.sh 本身不走 CD**：CD 只同步镜像。改了
   `docker-compose.prod.yml` / `deploy/deploy.sh` 后必须手动 scp 到 DEPLOY_DIR 再发布。
   （进阶：把 DEPLOY_DIR 做成 `git clone` 的仓库，在 ssh script 里先 `git fetch && git reset --hard`，
   但那样每次发布都会动工作目录，本期未采用。）
8. **`.env` 里的 JSON 数组**：`CORS_ORIGINS` 必须写成 `["https://域名"]`（带方括号和双引号），
   写成裸域名不会报错但会拦掉所有跨域请求。
9. **`/api/v1/health` 在 DB 故障时返回 200 + `degraded`**：所以 `deploy.sh` 在 200 之外
   额外校验响应体 `"status":"ok"`，避免「数据库没连上却判定部署成功」。
10. **未做**：多副本/蓝绿、发布后自动冒烟（只做了 /health + 前端首页）、回滚告警推送
    （依赖 GitHub 通知）、ACR 镜像保留策略（建议在 ACR 控制台配「保留最近 30 个 tag」）。
11. **本手册的脚本未在真实 ECS 上执行过**（开发机无 ECS 环境）：`deploy.sh` /
    `docker-compose.prod.yml` 已做 `bash -n`、`shellcheck`、`docker compose config -q` 与
    amd64 镜像的运行时冒烟；`deploy/bootstrap-ecs.sh` 只做了 `bash -n` + `shellcheck -S style`
    （装包 / 改 daemon.json / 写 cron 这类动作没法在开发机上真跑）。首次上线请按 §3 逐条走，
    并留意每一步的输出。

---

# 附录 A · 开发 / 演示版（docker-compose.yml）

> 仓库根的 `docker-compose.yml` 是**本地一键部署**版本：`docker compose up -d --build`
> 直接 build，前端暴露 `8080` 对公网、db 暴露 `5433` 便于本机调试，后端镜像启动时自带
> `alembic upgrade head`。它与生产版**互不引用**，改了其中一个不影响另一个。

```
浏览器 ── :8080 ──> nginx (frontend) ── /api ──> backend:8090 ──> db:5432 (postgres:17)
```

```bash
cp .env.example .env          # JWT_SECRET 必须改成随机值
docker compose up -d --build
curl -s http://localhost:8080/api/v1/health
docker compose config -q      # 配置合法
```

已知限制（演示版）：无 HTTPS、单进程、任务队列在内存、db 端口对宿主暴露。

> ⚠️ **Apple Silicon 本机实测坑（2026-11-28，与本仓库代码无关）**：在 macOS arm64 上
> `docker build` 出的后端镜像，容器内 `import jwt`（会加载 `cryptography` 的 Rust 扩展
> `_rust`）直接 `Fatal Python error: Illegal instruction`（exit 132），backend 容器反复重启。
> 同一份 `uv.lock`（cryptography 50.0.1）在**宿主机 venv** 里正常，`--platform linux/amd64`
> 构建的镜像在容器里也正常 → 属 Docker Desktop(arm64) + cryptography Rust wheel 的环境问题。
> 绕法：本机验证时用 `docker build --platform linux/amd64` / `DOCKER_DEFAULT_PLATFORM=linux/amd64`。
> 生产不受影响：GitHub Actions 的 `ubuntu-latest` 构建的是 amd64 镜像。

# 附录 B · 不跑 bootstrap 脚本时的手工初始化

```bash
# 1) 时区与基础包
timedatectl set-timezone Asia/Shanghai
apt-get update && apt-get install -y curl ca-certificates jq

# 2) Docker（阿里云镜像源）
curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun
systemctl enable --now docker
usermod -aG docker "$(id -un)"      # 重新登录生效

# 3) 日志轮转（避免塞满 40G 系统盘）
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" },
  "registry-mirrors": ["https://<你的镜像加速地址>"]
}
JSON
systemctl restart docker

# 4) 部署目录
mkdir -p /opt/my-trip-planner/backups && chmod 750 /opt/my-trip-planner

# 5) 防火墙（只放 22/80/443；KEEP 宝塔自己的规则）
firewall-cmd --permanent --add-service=ssh --add-service=http --add-service=https && firewall-cmd --reload
# 或 ufw allow 22,80,443/tcp

# 6) 备份定时任务：见 §6.1
```
