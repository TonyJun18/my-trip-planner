# Proposal

## Why

后端「人工兜底评审队列」在 2026-10-28 就已落地并入 main：`services/escalation_service.py`
（`escalate_from_quality` 三信号 finalized / passed=false / degraded + `escalation_summary`
摘要截断 5 条 + `list_escalations` owner 隔离）、`api/v1/trips_escalations.py`
（`GET /escalations`，声明在 `/{trip_id}` 之前防吞）、`models/trip.py` 的派生属性
`Trip.escalated`（`schemas/trip.py:134` 透出）、`tests/test_escalation.py` 15 例全绿。

但**前端零接线**：`grep -ri escalat frontend/src` 命中 0（2026-11-20 竞品分析 §五核验在案，
本 change 复跑同样为 0）。用户看不到「这条行程建议人工复核」的任何信号 → 人工兜底能力
对用户等于不存在，质检闭环缺最后一环（检出 → 建议 → **交人**）。

竞品证据：Layla 被 Expedia 收购后主打「AI 规划 + 真人 Travel Expert 代订」
（€100/人/晚起，2026-11-18 / 11-20 分析）；携程 Trip.Planner 把复杂需求交人工定制师
（2026-11-19 全球伙伴峰会）。我们不接代订（11-08 中立立场已决裁），但「低置信行程
交人看」这一环我们有后端无入口——这正是 11-20 §四.3 判断的「真实差距集中在前端接线
而非后端内核」。

## What Changes

- **纯函数（可测）**：新增 `frontend/src/utils/escalationView.js`——
  `escalationReasonLabel(reason, t)`（后端真实三值 `finalized` / `low_confidence` / `degraded`
  + 兼容键 `critic_failed` / 未知原因原样返回）、
  `escalationIssueLines(item, max=5)`（issues 截断 + 空值兜底）、
  `filterEscalations(items, { reason })`（按原因筛选，未知原因返回空数组而不是全量）。
  > 2026-11-28 按后端实测校正：原文写「finalized / critic_failed / degraded / unknown 四态映射」，
  > 把 `critic_failed` 当真实取值且漏了 `low_confidence`。后端
  > `escalation_service.escalation_summary` 只产出 `finalized` / `low_confidence` / `degraded`，
  > 全仓 `grep critic_failed` 在后端零命中，`critic_failed` 仅为前端兼容键。
- **列表页徽标**：`views/TripListView.vue` 行程卡「需复核」徽标（数据源 `TripOut.escalated`，
  零新请求；无该字段的老响应不渲染）。
- **详情页提示条**：新增 `components/trip-detail/EscalationNotice.vue`——挂在工作台质检卡
  之后、`exportEl` **之外**（交互提示不进 PDF/截图），展示 reason 标签 / summary /
  issues（≤5）/ score + `basis` 诚实标注 + 「自托管功能：系统不会自动找人」文案。
- **评审队列页**：新增 `views/EscalationsView.vue` + 路由 `/escalations` + 用户菜单入口，
  `api/modules/escalations.js` 封装 `GET /trips/escalations`（分页 + 空态 + 未登录跳登录）。
- **后端**：不改逻辑。仅新增一个**契约回归**测试 `tests/test_escalation_contract.py`，
  锁住前端依赖的载荷形状（`items[].{trip_id,title,destination}` +
  `items[].quality.{reason,summary,issues,score}` + `total` + `TripOut.escalated` 存在），
  防止后端重构静默打穿前端。
  > 2026-11-28 按后端实测校正：原文把载荷写成扁平 `items[].{trip_id,title,reason,summary,issues,score}`，
  > 实际 `EscalationOut` 把摘要嵌在 `quality` 下（`backend/app/schemas/escalation.py:9-28`）。
- **不做**：通知 / 邮件 / 站内信（不假装有人处理）；「标记已处理 / 指派」写操作
  （需处理人语义与状态表，本期只读）；自动改行程；后端新端点（既有 `/escalations` 已分页）。

## Capabilities

### New Capabilities

- `escalation-review`: 需人工复核行程的只读展示——列表徽标、详情提示条、评审队列页，
  纯前端消费既有 `GET /trips/escalations` 与 `TripOut.escalated`，零凭证零新后端逻辑。

### Modified Capabilities

- 无。既有 `quality-report` / `decision-drop-reason` 等能力保持不动（提示条只是读质检结果）。

## Impact

- **前端**：`src/api/modules/escalations.js`、`src/utils/escalationView.js`(+ `.test.js`)、
  `src/components/trip-detail/EscalationNotice.vue`、`src/views/EscalationsView.vue`、
  `src/views/TripListView.vue`、`src/views/TripDetailView.vue`、`src/router`（1 条路由）、
  `src/App.vue`（用户菜单 1 项）；i18n `escalation.*` 约 12–14 键 ×2。
- **后端**：零逻辑改动；新增 `backend/tests/test_escalation_contract.py`。
- **零破坏**：列表徽标依赖既有派生字段，老响应缺字段时不渲染；详情提示条在导出区之外。
- **零新依赖**（沿用 vue / element-plus / vitest 既有栈）。
