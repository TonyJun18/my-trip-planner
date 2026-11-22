# Tasks — cancel-reminder-24h

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 纯函数双时点（scan_cancel_deadline_reminders）

- [ ] 1.1 **失败测试**（append `backend/tests/test_free_cancel_deadline.py`）：
  ①deadline == tomorrow → 产出 `reminder_kind=twenty_four_hour`、`days_left=1`；
  ②deadline 在 (today, today+3] 内（非明天）→ 产出 `reminder_kind=three_day`；
  ③`already_reminded` 含 (booking_id, twenty_four_hour) → 24h 时点不重复；含 (booking_id, three_day) → 3 天时点不重复；**两者互不抑制**（3 天已提醒不影响 24h 再产出）；
  ④旧调用方传 `set[str]`（无 reminder_kind）→ 自动包一层，兼容不破坏；
  ⑤deadline ≤ today → 两时点均不产出（过期不补记）；无 deadline → 不产出。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_free_cancel_deadline.py -x` 确认 Red
- [ ] 1.2 最小实现：`scan_cancel_deadline_reminders` 增第二时点分支 + `reminder_kind` 字段 + 指纹幂等（兼容 set[str]）。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_free_cancel_deadline.py tests/test_booking_service.py -q` 全绿

## 2. 事件 payload 与调用方

- [ ] 2.1 **失败测试**：提醒落事件时 payload 含 `reminder_kind` + `days_left`；旧 payload（无 reminder_kind）读取不报错。运行确认 Red
- [ ] 2.2 最小实现：调用方（提醒扫描落事件处）透传 `reminder_kind`/`days_left`；`booking.cancel_deadline` 事件 payload 扩展（向后兼容）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 前端文案区分

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（reminderThreeDay / reminderTwentyFourHour 等约 4–6 键），`npm run check:i18n` 通过
- [ ] 3.2 事件流/日卡提醒文案按 `reminder_kind` 区分（无 reminder_kind → 按 three_day 兜底展示）。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：构造 deadline=明天 的条目 → 提醒文案「明天是最后一天」；deadline=2 天后 → 「还剩 2 天」

## 4. 端到端验证

- [ ] 4.1 真机：酒店预订回填 deadline=明天 → 事件流出现 `reminder_kind=twenty_four_hour` + 「明天是最后一天」；deadline=今天（已截止）→ 无提醒
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive cancel-reminder-24h` + `docs/night-build-todo.md` 登记完成项