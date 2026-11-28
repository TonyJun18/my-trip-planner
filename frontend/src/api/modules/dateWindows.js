import http from '../http'

// ── 弹性日期窗口（flexible-date §3，2026-11-28） ─────────────────────────────
// 后端契约（backend/app/api/v1/planner.py 的 DateWindowOut / DateWindowListOut）：
//   GET /planner/date-windows?destination=&duration_days=&month=YYYY-MM&limit=1..3
//     → { items: DateWindowOut[], total: number }
//   DateWindowOut = { start, end, label, reason, season, basis:'rule_based',
//                     confidence:'high'|'low' }
//   month 落在过去 / 格式非法 → 后端返回**空列表**（不是错误）→ 前端显示降级文案。
// 登录必需、纯读取（不写库、不发起外部请求）。
// silent：失败时不弹全局错误，弹层内显示「请直接选日期」。
export const listDateWindows = ({ destination, durationDays, month, limit = 3 } = {}) =>
  http
    .get('/planner/date-windows', {
      params: {
        destination,
        duration_days: durationDays || undefined,
        month: month || undefined,
        limit,
      },
      silent: true,
    })
    .then((r) => r.data)
