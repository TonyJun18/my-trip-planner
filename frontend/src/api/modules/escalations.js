import http from '../http'

// ── 人工兜底评审队列（escalation-review 前端接线，2026-11-27） ────────────────
// 后端契约（backend/app/api/v1/trips_escalations.py）：
//   GET /trips/escalations?offset=&limit=  →  { items: EscalationOut[], total: int }
//   EscalationOut = { trip_id, title, destination, start_date, end_date, budget,
//                     escalated_at, quality: { reason, summary, issues, score } }
//   reason ∈ finalized / low_confidence / degraded（后端当前实际产出，见 escalation_service.py）
// 登录必需（owner 隔离）；只读，不发通知、不写状态。
//
// 不加 silent：这是队列页的主数据请求，失败要经全局 toast 让用户知道；
// 401 也必须走 http.js 拦截器的「清会话 + 跳登录」通路（silent 只跳过 toast，
// 但队列页不需要这条旁路，保持默认行为更安全）。
export const listEscalations = ({ offset = 0, limit = 50 } = {}) =>
  http.get('/trips/escalations', { params: { offset, limit } }).then((r) => r.data)
