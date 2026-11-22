# Proposal

## Why

Everway 把免费取消截止提醒做成**双时点**：「Get a reminder 3 days **and 24 hours** before your hotel's free-cancellation deadline」（everway.ai/features 明示，2026-11-21 竞品分析 §一.2）。我们 11-20 落地的 `free-cancel-deadline` 是 `(today, today+3]` **单窗口**（`services/booking_service.py:358` `CANCEL_DEADLINE_REMIND_DAYS=3`，`scan_cancel_deadline_reminders` L361）——截止前 3 天提醒一次后，最后 24 小时没有第二道提醒，密度上有真实差距（11-21 G1）。

本 change 是 11-21 竞品分析 G1（`task-cancel-reminder-24h`）的立项落地：评估通过，最小版 = 在既有单窗口基础上补 **24 小时第二次时点**（幂等、不重复触发、复用既有事件/通知链路与 `already_reminded` 幂等集合）。零凭证、零 LLM、纯函数扩展。

## What Changes

- 纯函数扩展：`scan_cancel_deadline_reminders` 增加第二时点——除 `(today, today+3]` 窗口外，deadline == tomorrow（24h 内）的条目也产出提醒；标记 `reminder_kind`（`three_day` / `twenty_four_hour`）区分两次提醒。
- 幂等：`already_reminded` 集合语义从「booking_id 集合」扩展为「(booking_id, reminder_kind) 指纹集合」，保证同窗口/同时点各只提醒一次、双时点各不互相抑制。
- 事件：复用既有 `booking.cancel_deadline` 事件类型（EVENT_TYPES 已注册），payload 带 `reminder_kind` + `days_left`（24h 时点为 1），前端可区分展示。
- 前端：台账倒计时徽标不变（已有正/零/负三态）；提醒事件流文案可区分「还剩 3 天可免费取消」vs「明天是最后一天」；i18n zh/en。
- **不做**：接外部取消政策 API；自动取消动作；deadline 进状态机判定；短信/邮件主动推送（维持事件流/WS 通道）；修改 3 天窗口本身。

## Capabilities

### New Capabilities

- `cancel-reminder-24h`: 免费取消截止提醒双时点——24h 第二时点幂等提醒，复用既有事件链路，`basis=rule_based` 诚实口径。

### Modified Capabilities

<!-- 无：free-cancel-deadline 能力保持，本 change 是在其内部加第二时点 -->

## Impact

- **后端**：`services/booking_service.py`（`scan_cancel_deadline_reminders` 纯函数扩展 + `reminder_kind` 字段）+ 可能 `schemas/booking.py`（提醒输出）；测试 `tests/test_free_cancel_deadline.py` 扩展（第二时点 / 幂等 / 双时点互不抑制）。
- **前端**：事件流文案区分 + i18n（约 4–6 键 ×2）。
- **零破坏**：单窗口语义保留（24h 与原 3 天窗口重叠部分仅多一次提醒）；既有 1231 测试零回归。
- **依赖**：零新依赖。