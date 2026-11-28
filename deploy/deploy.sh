#!/usr/bin/env bash
# ── my-trip-planner · ECS 部署脚本（幂等）──────────────────────────────────
#
# 用法:
#   ./deploy.sh <IMAGE_TAG>
#
# 流程（任一步失败都不会把线上搞成半新半旧）:
#   0. 预检：docker / compose 可用、.env 齐全、compose 配置合法
#   1. 确保 db 容器在跑且 pg_isready（首次部署也适用；幂等）
#   2. docker compose pull backend frontend       —— 拉不到就退出，线上不受影响
#   3. 一次性容器跑 alembic upgrade head          —— 迁移失败即退出，不切流量
#   4. docker compose up -d --no-deps backend frontend
#   5. 健康检查 20 次 × 3s，请求 http://127.0.0.1:8080/api/v1/health，期望 200
#   6. 失败 → 自动回滚到上一个 tag（docker inspect 或 .env 的 IMAGE_TAG），退出码非 0
#   7. 成功 → 把新 tag 写回 .env（下次回滚目标），清理 168h 前的旧镜像
#
# 设计取舍:
#   - 迁移与切流量分离：先迁移后 up。迁移是向后兼容的（只加列/加表），旧容器照常跑；
#     迁移一旦失败就停下，线上仍是旧版本 —— 不会出现「新代码 + 旧 schema」。
#   - 不用 `up -d --build`：生产不在服务器上构建，只拉 ACR 镜像（同地域内网更快）。
#   - 全程 -T / 无交互：CI 通过 SSH 调用时没有 TTY。
#   - 所有日志带时间戳前缀，SSH 调用时也能在 GitHub Actions 里对上时序。
#
# 依赖：bash 4+、docker + docker compose v2、curl 或 wget 之一（二选一都无则退回容器内探测）
# 环境：脚本所在目录（或其上一级）必须有 docker-compose.prod.yml，且同目录有 .env

set -euo pipefail

HEALTH_URL="http://127.0.0.1:8080/api/v1/health"
HEALTH_RETRIES=20
HEALTH_INTERVAL=3
HEALTH_BODY_FILE="${TMPDIR:-/tmp}/mytrip-health-body.$$"

# ── 日志 ────────────────────────────────────────────────────────────────
log() {
  printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

die() {
  log "ERROR: $*"
  exit 1
}

# 给外部命令的输出逐行加时间戳前缀（保持 pipefail 的退出码语义）
stamp() {
  while IFS= read -r line || [[ -n "$line" ]]; do
    printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$line"
  done
}

# shellcheck disable=SC2329  # 由 trap 间接调用
cleanup_tmp() {
  rm -f "$HEALTH_BODY_FILE"
}
trap cleanup_tmp EXIT

# ── 路径解析：兼容两种布局 ───────────────────────────────────────────────
#   A) 扁平（推荐 / 与 CD 工作流一致）: DEPLOY_DIR/{docker-compose.prod.yml,deploy.sh,.env}
#   B) 仓库布局:                        <repo>/{docker-compose.prod.yml,.env,deploy/deploy.sh}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/docker-compose.prod.yml" ]]; then
  ROOT="$SCRIPT_DIR"
elif [[ -f "$SCRIPT_DIR/../docker-compose.prod.yml" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
else
  log "ERROR: 找不到 docker-compose.prod.yml（期望与脚本同目录，或在上一级目录）"
  exit 2
fi

COMPOSE_FILE="$ROOT/docker-compose.prod.yml"
ENV_FILE="$ROOT/.env"

# ── 参数 ────────────────────────────────────────────────────────────────
TAG="${1:-}"

if [[ -z "$TAG" ]]; then
  cat >&2 <<'USAGE'
用法: ./deploy.sh <IMAGE_TAG>

  IMAGE_TAG  = GitHub Actions 里 ${{ github.sha }} 的前 12 位（也可用 latest 应急）
示例:
  ./deploy.sh 5ccfdc9a1b2c
  ./deploy.sh latest
USAGE
  exit 2
fi

if [[ ! "$TAG" =~ ^[A-Za-z0-9._-]+$ ]]; then
  die "非法的 IMAGE_TAG: '$TAG'（只允许字母数字 . _ -）"
fi

# ── .env 读取（只取值，不 source：避免 bash 把 JSON 数组的引号剥掉）──────────
read_env_value() {
  local key="$1" value=""
  [[ -f "$ENV_FILE" ]] || return 1
  value="$(sed -n "s/^[[:space:]]*${key}[[:space:]]*=[[:space:]]*//p" "$ENV_FILE" | tail -n 1)"
  value="$(printf '%s' "$value" | tr -d '\r')"
  # 去掉成对的首尾引号
  value="${value%\"}"
  value="${value#\"}"
  value="${value%\'}"
  value="${value#\'}"
  printf '%s' "$value"
}

env_or_default() {
  local key="$1" default="$2" value=""
  value="$(read_env_value "$key" || true)"
  printf '%s' "${value:-$default}"
}

# ── compose 包装：把本次要用的 IMAGE_TAG 注入（环境变量优先于 .env 里的同名项）──
ACTIVE_TAG="$TAG"
compose() {
  IMAGE_TAG="$ACTIVE_TAG" docker compose \
    --project-directory "$ROOT" \
    -f "$COMPOSE_FILE" \
    --env-file "$ENV_FILE" \
    "$@"
}

# ── 当前运行中的 tag（回滚目标）──────────────────────────────────────────
detect_current_tag() {
  local img="" tag=""
  # 用 label 过滤，不依赖 compose 变量插值（.env 里 IMAGE_TAG 可能是空的）
  img="$(docker ps \
    --filter 'label=com.docker.compose.service=backend' \
    --filter 'label=com.docker.compose.project=my-trip-planner' \
    --format '{{.Image}}' 2>/dev/null | head -n 1 || true)"
  if [[ -n "$img" ]]; then
    tag="${img##*:}"
    # tag 里若还有 '/'，说明取到的是镜像名而非 tag（例如无 tag 或 digest），不采信
    if [[ -n "$tag" && "$tag" != */* ]]; then
      printf '%s' "$tag"
      return 0
    fi
  fi
  # 回退：.env 里的 IMAGE_TAG
  tag="$(read_env_value IMAGE_TAG || true)"
  printf '%s' "${tag:-}"
}

# ── 健康探测：优先 curl，其次 wget，都没有则进容器内用 python 探 ─────────────
probe_health() {
  local code="000"
  : >"$HEALTH_BODY_FILE" 2>/dev/null || true
  if command -v curl >/dev/null 2>&1; then
    code="$(curl -sS -o "$HEALTH_BODY_FILE" -w '%{http_code}' --max-time 5 "$HEALTH_URL" 2>/dev/null || true)"
  elif command -v wget >/dev/null 2>&1; then
    code="$(wget -q -O "$HEALTH_BODY_FILE" --timeout=5 "$HEALTH_URL" 2>/dev/null \
      && printf '200' || printf '000')"
  else
    code="$(compose exec -T backend python -c \
      "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8090/api/v1/health',timeout=5).status)" \
      2>/dev/null | tail -n 1 || true)"
  fi
  printf '%s' "${code:-000}"
}

# 200 且（能读到 body 时）status 必须是 ok —— /health 在 DB 故障时仍返回 200 + degraded
health_body_ok() {
  if [[ ! -s "$HEALTH_BODY_FILE" ]]; then
    log "提示：未能读取健康检查响应体，仅按 HTTP 200 判定"
    return 0
  fi
  if grep -q '"status"[[:space:]]*:[[:space:]]*"ok"' "$HEALTH_BODY_FILE"; then
    return 0
  fi
  log "健康检查响应体非 ok: $(tr -d '\n' <"$HEALTH_BODY_FILE" | cut -c1-300)"
  return 1
}

wait_healthy() {
  local i code
  for ((i = 1; i <= HEALTH_RETRIES; i++)); do
    code="$(probe_health)"
    if [[ "$code" == "200" ]] && health_body_ok; then
      log "健康检查通过（第 ${i}/${HEALTH_RETRIES} 次，HTTP 200）"
      log "响应体: $(tr -d '\n' <"$HEALTH_BODY_FILE" | cut -c1-300)"
      return 0
    fi
    log "健康检查未通过（第 ${i}/${HEALTH_RETRIES} 次，HTTP ${code}），${HEALTH_INTERVAL}s 后重试"
    sleep "$HEALTH_INTERVAL"
  done
  return 1
}

# ── 把 tag 写回 .env（供下次回滚 / 手动 up 使用）──────────────────────────
persist_tag() {
  local tag="$1" tmp
  [[ -f "$ENV_FILE" ]] || {
    log "提示：$ENV_FILE 不存在，跳过 IMAGE_TAG 回写"
    return 0
  }
  if grep -qE '^[[:space:]]*IMAGE_TAG[[:space:]]*=' "$ENV_FILE"; then
    tmp="$(mktemp)"
    sed -E "s|^[[:space:]]*IMAGE_TAG[[:space:]]*=.*|IMAGE_TAG=${tag}|" "$ENV_FILE" >"$tmp"
    # 用 > 覆盖而不是 mv：保留 .env 原有权限与属主
    cat "$tmp" >"$ENV_FILE"
    rm -f "$tmp"
  else
    printf '\nIMAGE_TAG=%s\n' "$tag" >>"$ENV_FILE"
  fi
  log "已把 IMAGE_TAG=${tag} 写回 $ENV_FILE"
}

# ── 数据库就绪 ──────────────────────────────────────────────────────────
ensure_db() {
  local user db i
  user="$(env_or_default POSTGRES_USER postgres)"
  db="$(env_or_default POSTGRES_DB my_trip_planner)"

  log "确保 db 容器运行（首次部署也走这一步，幂等）"
  compose up -d --no-deps db 2>&1 | stamp

  for ((i = 1; i <= 30; i++)); do
    if compose exec -T db pg_isready -U "$user" -d "$db" >/dev/null 2>&1; then
      log "数据库就绪（pg_isready 第 ${i} 次）"
      return 0
    fi
    sleep 2
  done
  die "数据库 60s 内未就绪，中止部署（线上未发生任何变更）"
}

# ── 回滚 ────────────────────────────────────────────────────────────────
rollback() {
  if [[ -z "$PREV_TAG" ]]; then
    log "无法回滚：没有可用的上一个 tag（首次部署且 .env 无 IMAGE_TAG）"
    log "请人工处理：docker compose -f $COMPOSE_FILE logs --tail=200 backend"
    return 1
  fi
  log "开始回滚到上一个 tag: ${PREV_TAG}"
  ACTIVE_TAG="$PREV_TAG"
  # compose up 在本地缺镜像时会自动 pull，够用；失败也不掩盖（下面会再健康检查一次）
  if ! compose up -d --no-deps backend frontend 2>&1 | stamp; then
    log "回滚时重新拉起容器失败（镜像 ${PREV_TAG} 可能已被清理），需要人工介入"
    return 1
  fi
  if wait_healthy; then
    log "回滚成功：当前运行 tag=${PREV_TAG}"
    printf 'ROLLBACK_RESULT rolled_back=yes tag=%s health=ok\n' "$PREV_TAG"
    return 0
  fi
  log "回滚后健康检查仍失败 —— 需要人工介入（数据库/配置问题，不是镜像版本问题）"
  printf 'ROLLBACK_RESULT rolled_back=attempted tag=%s health=failed\n' "$PREV_TAG"
  return 1
}

# ── 主流程 ──────────────────────────────────────────────────────────────
main() {
  log "==== my-trip-planner 部署开始 ===="
  log "部署目录: $ROOT"
  log "目标 tag: $TAG"

  # 0. 预检
  command -v docker >/dev/null 2>&1 || die "未找到 docker（见 deploy/bootstrap-ecs.sh）"
  docker info >/dev/null 2>&1 || die "docker daemon 不可用（sudo systemctl start docker）"
  docker compose version >/dev/null 2>&1 || die "未找到 docker compose v2 插件"
  [[ -f "$COMPOSE_FILE" ]] || die "缺少 $COMPOSE_FILE"
  [[ -f "$ENV_FILE" ]] || die "缺少 $ENV_FILE（模板见 .env.prod.example，只写键不写值上传）"

  ACTIVE_TAG="$TAG"
  compose config -q || die "docker-compose.prod.yml 与 .env 组合校验失败（通常是 .env 缺必填项）"
  log "配置校验通过（docker compose config -q）"

  PREV_TAG="$(detect_current_tag)"
  log "上一个运行中的 tag: ${PREV_TAG:-<无，首次部署>}"

  # 1. 数据库
  ensure_db

  # 2. 拉镜像（失败则线上零变更）
  log "拉取镜像: backend / frontend @ ${TAG}"
  compose pull backend frontend 2>&1 | stamp || die "镜像拉取失败：检查 ACR 登录状态与 tag 是否存在（线上未发生任何变更）"

  # 2.1 确认两个镜像确实落到了本地（防止 config 与实际不一致）
  local img missing=0
  while IFS= read -r img; do
    case "$img" in
      *my-trip-planner-backend:* | *my-trip-planner-frontend:*)
        if ! docker image inspect "$img" >/dev/null 2>&1; then
          log "错误：本地缺少镜像 $img"
          missing=1
        fi
        ;;
    esac
  done < <(compose config --images 2>/dev/null || true)

  if [[ "$missing" -ne 0 ]]; then
    die "镜像不完整，中止（线上未发生任何变更）"
  fi
  log "镜像已就绪（backend + frontend @ ${TAG}）"

  # 3. 迁移（迁移失败 → 不切流量）
  log "执行数据库迁移：alembic upgrade head（一次性容器）"
  compose run --rm --no-deps -T backend sh -c \
    'if [ -x .venv/bin/alembic ]; then exec .venv/bin/alembic upgrade head; else exec uv run alembic upgrade head; fi' \
    2>&1 | stamp || die "迁移失败，已中止；线上仍运行 ${PREV_TAG:-旧版本}（未切换）"

  log "迁移完成"

  # 4. 切换应用容器
  log "重启应用容器到新镜像"
  compose up -d --no-deps backend frontend 2>&1 | stamp

  # 5. 健康检查
  log "健康检查 ${HEALTH_URL}（最多 ${HEALTH_RETRIES} 次，间隔 ${HEALTH_INTERVAL}s）"
  if wait_healthy; then
    persist_tag "$TAG"
    log "清理 168h 前未被使用的镜像"
    docker image prune -f --filter "until=168h" 2>&1 | stamp || log "镜像清理失败（不影响部署结果）"
    log "==== 部署成功：tag=${TAG}（上一版 ${PREV_TAG:-无}）===="
    printf 'DEPLOY_RESULT deploy_ok tag=%s previous=%s health=ok\n' "$TAG" "${PREV_TAG:-none}"
    exit 0
  fi

  # 6. 失败 → 回滚
  log "健康检查连续 ${HEALTH_RETRIES} 次未通过 —— 触发自动回滚"
  log "新版本容器最近日志（用于定位原因）:"
  if [[ -n "$ACTIVE_TAG" ]]; then
    compose logs --tail=100 backend 2>&1 | stamp || true
  fi
  rollback || true
  log "==== 部署失败：tag=${TAG} 未生效，请人工检查 ===="
  printf 'DEPLOY_RESULT deploy_failed tag=%s previous=%s health=failed\n' "$TAG" "${PREV_TAG:-none}"
  exit 1
}

main "$@"
