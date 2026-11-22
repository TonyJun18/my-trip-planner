# Proposal

## Why

Stardrift Pro 盯价 / Mindtrip Personal Assistant 盯价 =「主动值提醒」两个新实证（11-15 §3.3）。`task-price-alert-eval`（10-10）已评估**免费价格提醒 API 不存在**并降级为行程内事件通知——本 change **不推翻该结论**，补一个零凭证中间档：对用户**已录入的预订金额**（booking 表 `amount`，11-14 已持久化）做「价格台账 + 变动提醒」（不接外部实时价，只对用户自己录入的金额做基线/变更检测，复用 trip_events 链路）。

本 change 是 11-15 竞品分析 §3.3（`task-price-watch-mini-eval`）的立项落地：评估通过，最小档。

## What Changes

- 纯函数：新 `services/price_watch_service.py`——
  - `baseline_amounts(bookings)`：从台账提取每条预订的 `{booking_id, title, kind, amount, basis=user_entered}` 基线；
  - `detect_changes(baseline, current)`：同 booking_id 金额变更（改价/取消重建）→ 产出 `price.changed` 事件（old/new/delta，`basis=user_entered` 诚实标注）；
  - `price_watch_snapshot(trip)`：当前价格快照（合计 + 按 kind 汇总 + `last_updated`），供前端台账透出。
- 事件：`EVENT_TYPES` 注册 `price.changed`；金额更新（`update_booking_status`/`upsert_booking` 落 amount）时检测差额 → 落事件（幂等：同 booking_id 同 old→new 变化只一条）。
- API：`GET /trips/{id}/price-watch`（owner + share token 双路径只读）返回快照；前端 BookingPanel/台账区「价格台账」行（合计 + 最近变动）。
- **不做**：接外部实时价 API（10-10 关单结论保持）；定时爬价；LLM 波动分析；跨币种自动折算（复用多币种 amount_base 已有）。

## Capabilities

### New Capabilities

- `price-watch-mini`: 价格台账与变动提醒——对用户录入的预订金额做基线 + 变更事件（`price.changed`），零凭证、诚实标注。

### Modified Capabilities

<!-- 无：booking 金额已持久化（11-14），本 change 只消费它 -->

## Impact

- **后端**：新 `services/price_watch_service.py` + `event_service.EVENT_TYPES` 注册 `price.changed` + `api/v1/trips.py` 或 bookings 路由增 GET；测试 `tests/test_price_watch.py`。
- **前端**：BookingPanel 价格台账行 + i18n（约 6–8 键 ×2）。
- **零破坏**：全部增量；金额持久化已在（11-14）；既有测试零回归。
- **依赖**：零新依赖。