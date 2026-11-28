import http from '../http'

// ── 按行程模块开关（trip-feature-toggle §4）────────────────────────
// 真实契约（2026-11-28 核对）：
//   GET  /trips/{id}/settings → { expenses, bookings, collab, story, defaults_applied }
//   PUT  /trips/{id}/settings → 部分更新（只传要改的键；未知键后端 422）
// ⚠️ 是 **PUT** 不是 PATCH；owner 隔离口径同 /trips/{id}（非 owner → 404）。
// ⚠️ `GET /trips/{id}`（TripOut）不返回 settings，所以开关必须单独取这个端点。
export const getTripSettings = (tripId) =>
  http.get(`/trips/${tripId}/settings`).then((r) => r.data)

// patch 例：{ expenses: false }；响应是合并后的完整四键 + defaults_applied
export const updateTripSettings = (tripId, patch) =>
  http.put(`/trips/${tripId}/settings`, patch).then((r) => r.data)

// 关闭协作后签发端点返回 409 collab_disabled（backend/app/core/exceptions.py:72-76）。
// 判据固定为「状态码 409 + error.code」，不匹配后端中文文案（文案随时可能改）。
export const isCollabDisabledError = (e) =>
  e?.response?.status === 409 && e?.response?.data?.error?.code === 'collab_disabled'
