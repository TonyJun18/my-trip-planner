# Design

## Context

- 既有实现（11-20 落地，commit c35b4c3/663c6d6）：
  - `TripBooking.free_cancel_deadline`（DATE, nullable）；
  - `booking_service.scan_cancel_deadline_reminders(bookings, *, today, already_reminded)`（`services/booking_service.py:361`）——窗口 `(today, today+3]`、仅 pending/confirmed、已截止不产出、无 deadline 不产出、`already_reminded` 集合幂等；
  - `booking.cancel_deadline` 事件已注册（EVENT_TYPES，11-20 连同 booking.confirmed/cancelled 一起注册）；
  - 台账倒计时 `cancel_deadline_days`（BookingOut）+ 前端三态徽标。
- 缺口：无 24h 第二时点（Everway「3 days and 24 hours」双时点，11-21 G1）。
- 约束（硬边界）：零凭证 / 零 LLM / 不编造 / 幂等（同窗口各只一次）/ 复用既有事件与通知链路。

## Goals / Non-Goals

- **Goals**：第二时点（deadline == tomorrow，24h 内）幂等提醒 + `reminder_kind` 区分 + 前端文案区分。
- **Non-Goals**：短信/邮件主动推送；改 3 天窗口；接外部 API；deadline 进状态机；取消动作。

## Decisions

### D1. 第二时点 = deadline == tomorrow（24h 内）
与既有「今天算最后一天不提醒」口径一致：deadline == today+1（明天）→ 24h 内，产出 `reminder_kind=twenty_four_hour` 提醒；deadline ≤ today → 仍不产出（过期不补记）。3 天窗口保持不变（`reminder_kind=three_day`）。

### D2. 幂等集合升级为 (booking_id, reminder_kind) 指纹
`already_reminded: set[str]` 改为接受 `set[tuple[str, str]]`（向后兼容：纯 set[str] 时自动包一层）。两个时点各只提醒一次，且**双时点互不抑制**（3 天提醒过不影响 24h 再提醒）。

### D3. 事件 payload 扩展
`booking.cancel_deadline` payload 增 `reminder_kind` + `days_left`；前端事件流/日卡文案区分「还剩 3 天」vs「明天最后一天」。payload 向后兼容（旧事件无 reminder_kind → 按 three_day 展示）。

### D4. 不做主动推送
维持「事件流 + WS/未读红点」被动通道（11-20 D2 决策不动摇），不新增 cron/邮件/短信基建。