/**
 * 人工兜底评审队列——前端可测逻辑（escalation-review，2026-11-27）
 *
 * 背景：后端 `escalation_service` 早已派生「需人工复核」信号并有队列端点
 * （`GET /trips/escalations`），但前端零接线 → 能力对用户不存在。本文件只放
 * 可单测的纯逻辑（原因标签 / issues 截断 / 原因筛选 / 从 plan.quality 派生原因），
 * 组件退化为渲染壳（参照 utils/mapLinks.js 范式）。
 *
 * 口径（诚实优先）：
 * - 未知 reason → 原样显示（不猜测语义），筛选时返回空数组（不回退全量）；
 * - 空 reason → 空串，由调用方决定是否渲染；
 * - 「系统不会自动找人」：本模块不产生任何通知/写操作。
 */

/**
 * 已知原因键。
 *
 * - `finalized` / `low_confidence` / `degraded`：后端 `escalation_service.escalation_summary`
 *   的真实产出（low_confidence 对应 `quality.passed === false`）；
 * - `critic_failed`：规格（openspec 2026-11-27-escalation-review-frontend）约定的同义键，
 *   后端当前不产出，保留映射以兼容规格与历史载荷。
 */
export const KNOWN_ESCALATION_REASONS = ['finalized', 'critic_failed', 'low_confidence', 'degraded']

/**
 * reason → i18n 文案。
 *
 * @param {string|null|undefined} reason 后端 reason 原值
 * @param {(key: string) => string} t vue-i18n 的 t 函数
 * @returns {string} 文案 / 未知值原文 / 空值 ''
 */
export function escalationReasonLabel(reason, t) {
  if (!reason) return ''
  const key = String(reason)
  if (!KNOWN_ESCALATION_REASONS.includes(key)) return key
  return typeof t === 'function' ? t(`escalation.reason.${key}`) : key
}

/**
 * 问题列表截断（默认最多 5 条）。
 *
 * 入参可以是队列项（`items[].quality` 摊平后），也可以是 `plan.quality`——
 * 两者都只有 `issues` 数组这一处依赖。缺失 / 非数组 → 空数组（不编造原因）。
 */
export function escalationIssueLines(item, max = 5) {
  const issues = item && Array.isArray(item.issues) ? item.issues : []
  if (!Number.isFinite(max) || max <= 0) return []
  return issues.slice(0, Math.floor(max))
}

/**
 * 按原因筛选（前端纯函数，队列页用；单用户量级 ≤ 数百条，不需要 SQL）。
 *
 * - 无 reason / 空串 → 返回全部（保持原顺序）；
 * - 未知 reason → 空数组（**不得**回退全量，否则用户以为「筛完就这些」）；
 * - items 非数组 → 空数组。
 */
export function filterEscalations(items, { reason } = {}) {
  const list = Array.isArray(items) ? items : []
  if (!reason) return list.slice()
  if (!KNOWN_ESCALATION_REASONS.includes(reason)) return []
  return list.filter((it) => it && it.reason === reason)
}

/**
 * 从 `plan.quality` 派生原因（详情页提示条用；详情页没有 per-trip reason 字段）。
 *
 * 与后端 `escalation_service.escalation_summary` 同优先级：
 * `finalized` > `passed === false`（low_confidence）> `degraded`。
 * 未命中 → null（表示不升级，调用方不渲染提示条）。
 *
 * 注意：`degraded` 目前没有任何代码写入 quality（后端也只有防御性分支），
 * 因此真实数据下通常是前两种；保留以防后端补齐。
 */
export function escalationReasonOf(quality) {
  if (!quality) return null
  if (quality.finalized) return 'finalized'
  if (quality.passed === false) return 'low_confidence'
  if (quality.degraded) return 'degraded'
  return null
}

/** 缺失值兜底：null 而非 undefined（模板里 undefined 会渲染成空串，破坏「无数据」判断） */
const orNull = (v) => (v === undefined || v === '' ? null : v)

/**
 * 触发时间 → 本地可读时间（`YYYY-MM-DD HH:mm`）。
 *
 * 后端给的是 `plan.created_at.isoformat()`（带微秒与时区，如
 * `2026-11-27T14:45:30.963433+00:00`）——直接渲染会把微秒甩到界面上。
 * 解析不了就原样返回（不显示「Invalid Date」）。
 */
export function escalationTimeText(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

/**
 * 问题条目 → 单行文案。
 *
 * 后端 `plan.quality.issues` 是 Critic 的结构化 issue（`{severity, message, suggestion, day_number}`），
 * 而历史/兼容载荷里也可能是纯字符串。统一成可渲染文本，取不到就返回空串
 * （不把 JSON 直接甩到界面上）。
 */
export function escalationIssueText(issue) {
  if (!issue) return ''
  if (typeof issue === 'string') return issue
  if (typeof issue === 'object') return issue.message || issue.suggestion || ''
  return ''
}

/**
 * 队列项归一化：后端 `EscalationOut` 把 reason/summary/issues/score 嵌在 `quality` 下
 * （`backend/app/schemas/escalation.py`），而展示层按行消费 → 摊平一层。
 *
 * 兼容性：已经是扁平形状的载荷（规格文字描述的格式 / 未来后端改扁平）原样接受，
 * 不会丢字段；`quality` 整个缺失时按「无摘要」处理（reason/summary/score = null，
 * issues = []），绝不臆造原因。入参为 null 也不抛错（列表脏数据场景）。
 */
export function mapEscalationItem(raw) {
  const row = raw || {}
  const q = row.quality && typeof row.quality === 'object' ? row.quality : row
  return {
    trip_id: orNull(row.trip_id),
    title: orNull(row.title),
    destination: orNull(row.destination),
    start_date: orNull(row.start_date),
    end_date: orNull(row.end_date),
    budget: orNull(row.budget),
    escalated_at: orNull(row.escalated_at),
    reason: orNull(q.reason),
    summary: orNull(q.summary),
    issues: Array.isArray(q.issues) ? q.issues : [],
    score: q.score === undefined ? null : q.score,
  }
}
