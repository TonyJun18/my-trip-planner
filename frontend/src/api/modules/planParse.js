import http from '../http'

// ── 一句话描述 → 表单预填（nl-description-search §3，2026-11-28） ─────────────
// 后端契约（backend/app/schemas/plan_parse.py）：
//   POST /planner/parse-description  { text: string(1–1000) }
//     → { fields: {...}, recognized: string[], missing: string[], warnings: string[],
//         basis: 'rule_based' }
//   `recognized` / `missing` 是**字段名列表**，值只在 `fields` 里；
//   日期恒在 missing（不由本接口解析）；只读、不写库、不建行程。
// 登录必需：调用方需先判断 isLoggedIn（silent 只跳过 toast，401 仍会清会话跳登录）。
// silent：解析失败在折叠框内降级提示，不弹全局错误、不影响手填。
export const parseDescription = (text) =>
  http.post('/planner/parse-description', { text }, { silent: true }).then((r) => r.data)
