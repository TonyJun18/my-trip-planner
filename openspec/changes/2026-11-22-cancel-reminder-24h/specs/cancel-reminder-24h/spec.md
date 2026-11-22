# cancel-reminder-24h Specification

## Purpose

给「免费取消截止提醒」补第二时点：除截止前 3 天窗口外，截止前 24 小时（deadline 为明天）
再提醒一次。幂等（双时点各只一次、互不抑制）、`basis=rule_based`、复用既有事件链路、
过期不补记。

## ADDED Requirements

### Requirement: 双时点提醒

系统 SHALL 在既有 3 天窗口（`(today, today+3]`，`reminder_kind=three_day`）之外，
对 deadline == tomorrow（24h 内）的条目产出第二次提醒（`reminder_kind=twenty_four_hour`，
`days_left=1`）。仅 status in (pending, confirmed) 且未取消的条目；deadline ≤ today
（已截止）或无 deadline SHALL 不产出（诚实口径，过期不补记、不编造）。

#### Scenario: 24 小时时点

- **WHEN** 酒店预订 free_cancel_deadline 为明天
- **THEN** 产出 `reminder_kind=twenty_four_hour`、`days_left=1` 提醒

#### Scenario: 已截止不补记

- **WHEN** deadline 为昨天
- **THEN** 两个时点均不产出提醒

### Requirement: 幂等与互不抑制

系统 SHALL 以 (booking_id, reminder_kind) 指纹幂等去重：同一时点只提醒一次；
两个时点 SHALL 互不抑制（3 天已提醒不影响 24h 再提醒）。旧调用方传 `set[str]`
（仅 booking_id）SHALL 自动兼容（按 three_day 语义包裹）。

#### Scenario: 双时点各自提醒

- **WHEN** 某条目 3 天窗口已提醒（already_reminded 含 (id, three_day)）且明天截止
- **THEN** 24h 时点仍产出提醒（不因 3 天已提醒而跳过）

### Requirement: 事件 payload 扩展

`booking.cancel_deadline` 事件 payload SHALL 携带 `reminder_kind` 与 `days_left`；
旧事件（无 reminder_kind）前端 SHALL 按 three_day 兜底展示，不报错。

#### Scenario: 事件携带时点

- **WHEN** 24h 时点提醒落事件
- **THEN** payload 含 `reminder_kind=twenty_four_hour` + `days_left=1`