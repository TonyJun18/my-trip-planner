# Design

## Context

- 既有资产：
  - `TripBooking.amount`（11-14 task-booking-ledger-minors 持久化，`booking_service.py` upsert/update 落库，`model_fields_set` 区分未传/清空）；
  - `event_service.EVENT_TYPES`（booking.* 三事件已注册，11-20）；
  - `compute_balance`（多币种 amount_base，11-09）——跨币种合计已有；
  - `export_service` 预算口径（basis=estimate）。
- 证据：Stardrift Pro 盯价 / Mindtrip PTA（11-15 §3.3）；10-10 price-alert-eval 已关「免费真实价 API 不存在」→ 本档接「用户录入金额」零凭证基线。
- 约束（硬边界）：零凭证 / 不接外部实时价 / 只对用户录入金额做基线变更（诚实标注 basis=user_entered）/ 不推翻 10-10 关单结论。

## Goals / Non-Goals

- **Goals**：价格台账快照 + `price.changed` 事件（金额变更检测）+ 前端台账行。
- **Non-Goals**：外部实时价；定时爬价；LLM 波动分析；跨币种自动折算（复用 amount_base）。

## Decisions

### D1. 基线 = 用户录入金额（basis=user_entered）
`baseline_amounts` 从台账提取每条 `{booking_id, title, kind, amount, basis=user_entered}`。Null/未录金额条目不进基线（不编造）。

### D2. 变更检测 = 同 booking_id 金额 diff
`detect_changes` 对比当前台账与基线：同 booking_id 金额 old→new 变化 → 产出 `price.changed` 事件（old/new/delta + `basis=user_entered`）。幂等：同 booking_id 同 old→new 变化只一条事件（payload 指纹）。

### D3. 触点在金额落库处
`update_booking_status` / `upsert_booking` 落 amount 后，比较该条目前值 → 有变则 `record_event`（try/except 失败静默，与 `_record_event` 同款）。`EventTypes` 注册 `price.changed`。

### D4. 快照端点双路径
`GET /trips/{id}/price-watch`（owner JWT）+ `GET /trips/share/{token}/price-watch`（免登录只读）：返回 `{total, by_kind, items: [{booking_id, title, kind, amount, changed_vs_baseline}], last_updated}`。share 路径脱敏（金额保留但 booking 无凭证——export 脱敏契约复用）。

### D5. 前端
BookingPanel 顶部「价格台账」行（合计 + 最近 `price.changed` 高亮 + 「以实际为准」口径）；可选折叠。i18n zh/en。