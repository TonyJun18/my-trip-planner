import http from '../http'

// ── 灵感收集箱（inspiration-capture §4：内容级 collect-first）─────────────
// 与 `/trips/favorite-spots`（地点级收集箱）**不是一回事**：这里囤的是「还没解析的素材」
// （链接 / 文本片段，带规则标签），地点级囤的是「可直接排程的站点」。
//
// 真实契约（2026-11-28 核对，backend/app/api/v1/capture_clips.py + schemas/capture.py）：
//   POST   /capture/clips          → 首次 201 + created=true；幂等命中 200 + created=false
//   GET    /capture/clips?tag&offset&limit → { items, total }（total 是筛选后总数）
//   DELETE /capture/clips/{id}     → 204；他人 / 不存在 → 404
//   POST   /capture/clips/parse    → { candidates, needs_paste, skipped }（只读，不落库）
export const createCaptureClip = (payload) =>
  http.post('/capture/clips', payload).then((r) => r.data)

export const listCaptureClips = (params = {}) =>
  http.get('/capture/clips', { params }).then((r) => r.data)

export const removeCaptureClip = (clipId) =>
  http.delete(`/capture/clips/${clipId}`).then((r) => r.data)

// ⚠️ `needs_paste` 是列表（`[{clip_id, url}]`），不是 bool；`skipped[].reason` ∈ not_owner|not_found
export const parseCaptureClips = (clipIds) =>
  http.post('/capture/clips/parse', { clip_ids: clipIds }).then((r) => r.data)
