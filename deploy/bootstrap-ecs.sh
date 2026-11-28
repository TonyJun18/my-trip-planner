#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# my-trip-planner · 全新 ECS 初始化脚本（幂等：重复执行只会补齐缺的部分）
#
# 做什么（共 8 步，每步都打印进度）：
#   1. 时区 → Asia/Shanghai
#   2. 基础包：curl / ca-certificates / jq（apt 系统另装 gnupg，用于装 docker 源密钥）
#   3. Docker Engine + compose plugin（阿里云 docker-ce 镜像源）+ 当前用户加入 docker 组
#   4. /etc/docker/daemon.json：json-file 日志轮转（10m × 3）+ 国内 registry mirror
#   5. 部署目录 + backups/ 子目录（默认 /opt/my-trip-planner，权限 750）
#   6. 防火墙「建议」：只放行 22/80/443 —— 只打印命令，不代改（需人确认）
#   7. ACR 登录指引（凭证由人在终端输入，脚本不存任何密码）
#   8. pg_dump 每日备份定时任务（/etc/cron.d/mytrip-backup，03:30，保留 7 天）
#
# 刻意不做：装宝塔、改防火墙、登录镜像仓库、写任何真实 IP / 域名 / 密码。
#   脚本里所有 <ECS_IP> / <ACR_REGISTRY> / <ACR_PASSWORD> 都是占位符。
#
# 用法：
#   scp deploy/bootstrap-ecs.sh root@<ECS_IP>:/root/
#   ssh root@<ECS_IP> 'bash /root/bootstrap-ecs.sh'
#   # 非 root 登录时： ssh <user>@<ECS_IP> 'sudo DEPLOY_DIR=/opt/my-trip-planner bash /root/bootstrap-ecs.sh'
#
# 可覆盖的环境变量（不设就用括号里的默认值）：
#   DEPLOY_DIR=/opt/my-trip-planner   部署目录（docker-compose.prod.yml / .env / deploy.sh 放这里）
#   ALIYUN_MIRROR=mirrors.aliyun.com  系统包与 docker-ce 的镜像站
#   REGISTRY_MIRROR=（空）            Docker Hub 加速地址；留空 = 不配（自行按可用性填）
#   DOCKER_LOG_MAX_SIZE=10m           单容器日志文件上限
#   DOCKER_LOG_MAX_FILE=3             单容器日志保留份数
#   BACKUP_KEEP_DAYS=7                备份保留天数
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

DEPLOY_DIR="${DEPLOY_DIR:-/opt/my-trip-planner}"
ALIYUN_MIRROR="${ALIYUN_MIRROR:-mirrors.aliyun.com}"
REGISTRY_MIRROR="${REGISTRY_MIRROR:-}"
DOCKER_LOG_MAX_SIZE="${DOCKER_LOG_MAX_SIZE:-10m}"
DOCKER_LOG_MAX_FILE="${DOCKER_LOG_MAX_FILE:-3}"
BACKUP_KEEP_DAYS="${BACKUP_KEEP_DAYS:-7}"

DAEMON_JSON=/etc/docker/daemon.json
BACKUP_SCRIPT=/usr/local/bin/mytrip-backup.sh
CRON_FILE=/etc/cron.d/mytrip-backup

TOTAL_STEPS=8
STEP=0
step() {
    STEP=$((STEP + 1))
    printf '\n\033[1;36m==> [%d/%d] %s\033[0m\n' "$STEP" "$TOTAL_STEPS" "$*"
}
info() { printf '    - %s\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }
die() {
    printf '\033[1;31m[x] %s\033[0m\n' "$*" >&2
    exit 1
}

# ── 前置检查 ────────────────────────────────────────────────────────────────
[ "$(id -u)" -eq 0 ] || die "需要 root 权限：ssh root@<ECS_IP> 'bash bootstrap-ecs.sh'，或 sudo bash bootstrap-ecs.sh"

# 要把谁加进 docker 组：sudo 调用时是原用户，直接 root 登录时就是 root
TARGET_USER="${SUDO_USER:-root}"

if command -v apt-get >/dev/null 2>&1; then
    PKG_MGR=apt
elif command -v dnf >/dev/null 2>&1; then
    PKG_MGR=dnf
elif command -v yum >/dev/null 2>&1; then
    PKG_MGR=yum
else
    die "未识别的包管理器（需要 apt-get / dnf / yum 之一）"
fi
# shellcheck source=/dev/null
OS_ID="$(. /etc/os-release && printf '%s' "${ID:-unknown}")"

info "部署目录   : ${DEPLOY_DIR}"
info "包管理器   : ${PKG_MGR}（发行版 ID=${OS_ID}）"
info "入 docker 组: ${TARGET_USER}"

# ── 1. 时区 ─────────────────────────────────────────────────────────────────
step "时区 → Asia/Shanghai"
if command -v timedatectl >/dev/null 2>&1; then
    timedatectl set-timezone Asia/Shanghai || warn "timedatectl 失败，回退到直接改 /etc/localtime"
fi
if [ "$(readlink -f /etc/localtime 2>/dev/null || true)" != "/usr/share/zoneinfo/Asia/Shanghai" ]; then
    ln -snf /usr/share/zoneinfo/Asia/Shanghai /etc/localtime
    printf 'Asia/Shanghai\n' >/etc/timezone
fi
info "当前时间：$(date '+%F %T %Z')"

# ── 2. 基础包 ───────────────────────────────────────────────────────────────
step "基础包（curl / ca-certificates / jq）"
case "$PKG_MGR" in
apt)
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq curl ca-certificates jq gnupg >/dev/null
    ;;
dnf)
    dnf install -y -q curl ca-certificates jq >/dev/null
    ;;
yum)
    yum install -y -q curl ca-certificates jq >/dev/null
    ;;
esac
info "curl $(curl --version | head -1 | awk '{print $2}') / $(jq --version)"

# ── 3. Docker Engine + compose plugin ───────────────────────────────────────
step "Docker Engine + compose plugin（镜像源 ${ALIYUN_MIRROR}）"
if command -v docker >/dev/null 2>&1; then
    info "已安装，跳过安装步骤：$(docker --version)"
else
    case "$PKG_MGR" in
    apt)
        case "$OS_ID" in
        ubuntu | debian) : ;;
        *) die "apt 系统但 ID=${OS_ID}：阿里云 docker-ce 源只覆盖 ubuntu/debian，请手工安装 Docker" ;;
        esac
        # shellcheck source=/dev/null
        CODENAME="$(. /etc/os-release && printf '%s' "${VERSION_CODENAME:-}")"
        [ -n "$CODENAME" ] || die "读不到 VERSION_CODENAME，无法生成 apt 源，请手工安装 Docker"
        install -d -m 0755 /etc/apt/keyrings
        curl -fsSL "https://${ALIYUN_MIRROR}/docker-ce/linux/${OS_ID}/gpg" |
            gpg --dearmor -o /etc/apt/keyrings/docker-ce.gpg
        chmod 0644 /etc/apt/keyrings/docker-ce.gpg
        printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker-ce.gpg] https://%s/docker-ce/linux/%s %s stable\n' \
            "$(dpkg --print-architecture)" "$ALIYUN_MIRROR" "$OS_ID" "$CODENAME" \
            >/etc/apt/sources.list.d/docker-ce.list
        apt-get update -qq
        apt-get install -y -qq \
            docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
        ;;
    dnf | yum)
        # 阿里云 docker-ce 源按 CentOS 大版本分目录（7/8/9），而 $releasever 在
        # Alibaba Cloud Linux 上会解析成 3 之类不存在的目录 → 这里显式映射后写死 baseurl。
        # shellcheck source=/dev/null
        REL_VER="$(. /etc/os-release && printf '%s' "${VERSION_ID:-}")"
        REL_VER="${REL_VER%%.*}"
        case "$OS_ID" in
        centos | rhel | rocky | almalinux) REPO_DIR="$REL_VER" ;;
        alinux | alios) case "$REL_VER" in 3) REPO_DIR=8 ;; *) REPO_DIR=7 ;; esac ;;
        *) REPO_DIR=8 ;;
        esac
        info "docker-ce 源目录：centos/${REPO_DIR}（发行版 ${OS_ID} ${REL_VER}）"
        cat >/etc/yum.repos.d/docker-ce.repo <<REPO
[docker-ce-stable]
name=Docker CE Stable - ${OS_ID} ${REL_VER}
baseurl=https://${ALIYUN_MIRROR}/docker-ce/linux/centos/${REPO_DIR}/\$basearch/stable
enabled=1
gpgcheck=1
gpgkey=https://${ALIYUN_MIRROR}/docker-ce/linux/centos/gpg
REPO
        if ! "$PKG_MGR" install -y -q \
            docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null; then
            die "docker 安装失败：检查网络/源；也可改用官方脚本（见附录 B）：curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"
        fi
        ;;
    esac
fi
systemctl enable --now docker >/dev/null 2>&1 || service docker start
info "docker  $(docker --version)"
info "compose $(docker compose version --short 2>/dev/null || printf '未就绪（检查 docker-compose-plugin）')"

if getent group docker >/dev/null 2>&1; then
    if id -nG "$TARGET_USER" 2>/dev/null | tr ' ' '\n' | grep -qx docker; then
        info "${TARGET_USER} 已在 docker 组"
    else
        usermod -aG docker "$TARGET_USER"
        info "已把 ${TARGET_USER} 加入 docker 组（重新登录 SSH 才生效；当前会话继续用 sudo）"
    fi
fi

# ── 4. daemon.json：日志轮转 + 镜像加速 ─────────────────────────────────────
step "/etc/docker/daemon.json（日志轮转 ${DOCKER_LOG_MAX_SIZE} × ${DOCKER_LOG_MAX_FILE} + registry mirror）"
install -d -m 0755 /etc/docker
DESIRED_JSON="$(jq -n \
    --arg max_size "$DOCKER_LOG_MAX_SIZE" \
    --arg max_file "$DOCKER_LOG_MAX_FILE" \
    --arg mirror "$REGISTRY_MIRROR" \
    '{ "log-driver": "json-file",
       "log-opts": { "max-size": $max_size, "max-file": $max_file },
       "registry-mirrors": (if $mirror == "" then [] else [$mirror] end) }')"

if [ -f "$DAEMON_JSON" ] &&
    diff -q <(jq -S . "$DAEMON_JSON" 2>/dev/null) <(printf '%s\n' "$DESIRED_JSON" | jq -S .) >/dev/null 2>&1; then
    info "已是目标内容，跳过重启"
else
    if [ -f "$DAEMON_JSON" ]; then
        CP_BACKUP="${DAEMON_JSON}.bak.$(date +%s)"
        cp -a "$DAEMON_JSON" "$CP_BACKUP"
        warn "已存在不同的 daemon.json，原文件备份到 ${CP_BACKUP}"
    fi
    printf '%s\n' "$DESIRED_JSON" >"$DAEMON_JSON"
    chmod 0644 "$DAEMON_JSON"
    jq . "$DAEMON_JSON" >/dev/null # 语法自检：坏 JSON 会让 docker 起不来
    systemctl restart docker
    info "已写入并重启 docker"
fi
info "当前 registry-mirrors：$(jq -c '."registry-mirrors"' "$DAEMON_JSON")"

if [ -z "$REGISTRY_MIRROR" ]; then
    warn "未配置 Docker Hub 加速地址（REGISTRY_MIRROR 为空）。拉取 docker.io 官方镜像在国内可能很慢。"
    warn "重跑时指定即可：REGISTRY_MIRROR=https://<你的加速地址> bash bootstrap-ecs.sh"
    warn "（阿里云 ACR 会给实例加速器地址，形如 https://<随机串>.mirror.aliyuncs.com，在 ACR 控制台可查）"
fi

# ── 5. 部署目录 ─────────────────────────────────────────────────────────────
step "部署目录 ${DEPLOY_DIR}（含 backups/，权限 750）"
install -d -m 0750 "$DEPLOY_DIR"
install -d -m 0750 "${DEPLOY_DIR}/backups"
chown "$TARGET_USER" "$DEPLOY_DIR" "${DEPLOY_DIR}/backups"
stat -c '    - %A %U:%G %n' "$DEPLOY_DIR" "${DEPLOY_DIR}/backups"

# ── 6. 防火墙提示（只打印，不代改）──────────────────────────────────────────
step "防火墙建议（只放行 22 / 80 / 443；本步不修改任何规则）"
FW_FOUND=0
if command -v firewall-cmd >/dev/null 2>&1 && firewall-cmd --state >/dev/null 2>&1; then
    FW_FOUND=1
    info "检测到 firewalld 正在运行。确认后执行："
    info "  firewall-cmd --permanent --add-service=ssh"
    info "  firewall-cmd --permanent --add-service=http"
    info "  firewall-cmd --permanent --add-service=https"
    info "  firewall-cmd --reload"
fi
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q '^Status: active'; then
    FW_FOUND=1
    info "检测到 ufw 已启用。确认后执行："
    info "  ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp"
fi
if [ "$FW_FOUND" -eq 0 ]; then
    info "本机未检测到运行中的 firewalld / ufw（ECS 默认由安全组挡在外面）"
fi
warn "ECS 控制台「安全组」必须放行 22 / 80 / 443。"
warn "8080 不要对公网开放：那是 compose 里前端在 127.0.0.1 上的端口，只给宝塔反代用。"

# ── 7. ACR 登录指引（不执行、不存凭证）──────────────────────────────────────
step "ACR 登录指引（凭证由你输入，脚本不落盘任何密码）"
info "1) ACR 控制台 → 访问凭证 → 设置「固定密码」（长期有效，不是阿里云账号密码）"
info "2) 在 ECS 上执行（把尖括号换成真实值）："
info "     echo '<ACR_PASSWORD>' | docker login <ACR_REGISTRY> -u '<ACR_USERNAME>' --password-stdin"
info "3) <ACR_REGISTRY> 取 ACR 实例详情页顶部地址，必须与 GitHub Secret ACR_REGISTRY、"
info "   ${DEPLOY_DIR}/.env 里的 IMAGE_REGISTRY 完全一致（同地域建议用 VPC 内网地址，不计公网流量）"
info "4) 登录态写在 /root/.docker/config.json；换机/重装才需要重做"
if [ -f /root/.docker/config.json ]; then
    info "（已存在 /root/.docker/config.json，说明曾经登录过某个镜像仓库）"
fi

# ── 8. pg_dump 每日备份 ─────────────────────────────────────────────────────
step "pg_dump 每日备份（${CRON_FILE}，03:30，保留 ${BACKUP_KEEP_DAYS} 天）"
# pg_dump 不装在宿主机上：直接用 db 容器里的那份（版本与库一致，最不容易出兼容问题）
cat >"$BACKUP_SCRIPT" <<EOF
#!/usr/bin/env bash
# 由 deploy/bootstrap-ecs.sh 生成（重跑会覆盖，不要手改）
set -euo pipefail
DEPLOY_DIR='${DEPLOY_DIR}'
KEEP_DAYS='${BACKUP_KEEP_DAYS}'
BACKUP_DIR="\${DEPLOY_DIR}/backups"
STAMP="\$(date +%F)"
TARGET="\${BACKUP_DIR}/mytrip_\${STAMP}.dump"
PARTIAL="\${TARGET}.partial"

mkdir -p "\${BACKUP_DIR}"
cd "\${DEPLOY_DIR}"
# -T 关 TTY，保证二进制流不被污染；POSTGRES_USER/DATABASE 由 db 容器自己提供
docker compose -f docker-compose.prod.yml exec -T db sh -c 'exec pg_dump -U "\$POSTGRES_USER" -d "\$POSTGRES_DB" -Fc' >"\${PARTIAL}"
if [ ! -s "\${PARTIAL}" ]; then
    echo "备份失败：dump 为空（db 容器没起？）" >&2
    rm -f "\${PARTIAL}"
    exit 1
fi
mv -f "\${PARTIAL}" "\${TARGET}"
find "\${BACKUP_DIR}" -name 'mytrip_*.dump' -mtime "+\${KEEP_DAYS}" -delete
echo "备份完成 \${TARGET}"
EOF
chmod 0755 "$BACKUP_SCRIPT"
bash -n "$BACKUP_SCRIPT"
info "已生成 ${BACKUP_SCRIPT}"

NEW_CRON="# my-trip-planner 每日数据库备份（由 deploy/bootstrap-ecs.sh 生成）
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
30 3 * * * root ${BACKUP_SCRIPT} >> /var/log/mytrip-backup.log 2>&1"
if [ -f "$CRON_FILE" ] && [ "$(cat "$CRON_FILE")" = "$NEW_CRON" ]; then
    info "${CRON_FILE} 已是目标内容，跳过"
else
    printf '%s\n' "$NEW_CRON" >"$CRON_FILE"
    chmod 0644 "$CRON_FILE"
    chown root:root "$CRON_FILE"
    info "已写入 ${CRON_FILE}"
fi
if systemctl is-active --quiet crond 2>/dev/null || systemctl is-active --quiet cron 2>/dev/null; then
    info "cron 服务在运行"
else
    warn "cron 服务似乎没在运行：systemctl enable --now crond（或 cron）"
fi
info "手工试跑一次备份：${BACKUP_SCRIPT}（需 .env 与 compose 文件已就位、db 容器已起）"

# ── 收尾 ────────────────────────────────────────────────────────────────────
cat <<'EOF'

────────────────────────────────────────────────────────────────────────────
ECS 初始化完成。剩下的步骤（脚本故意不做，需要你确认/提供凭证）：

  1. 安全组放行 22 / 80 / 443；8080 保持不对公网开放
  2. 本机防火墙（如启用了 firewalld/ufw）按上面第 6 步打印的命令手工放行
  3. 把三个文件放到部署目录：
       scp docker-compose.prod.yml .env.prod deploy/deploy.sh root@<ECS_IP>:/opt/my-trip-planner/
       ssh root@<ECS_IP> 'cd /opt/my-trip-planner && mv .env.prod .env && chmod 600 .env && chmod +x deploy.sh'
     （.env 的值从 .env.prod.example 抄，JWT_SECRET 用 openssl rand -hex 32 生成）
  4. 登录 ACR（上面第 7 步的命令）
  5. 首次发布：./deploy.sh <tag>（或让 GitHub Actions 的 CD 流水线跑）
  6. 宝塔：建站 + 反向代理到 http://127.0.0.1:8080（/api 与 /ws 分开写，
     /ws 必须带 Upgrade / Connection "upgrade"）+ Let's Encrypt 证书 + 强制 HTTPS
  7. 冒烟：curl -s http://127.0.0.1:8080/api/v1/health  → {"status":"ok",...}
     再验证一次备份：/usr/local/bin/mytrip-backup.sh
  8. 详细说明见仓库 deploy/README.md（§3 首次上线 / §4 宝塔 / §6 备份 / §8 迁移）
────────────────────────────────────────────────────────────────────────────
EOF
