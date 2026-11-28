# Tasks — open-slot

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。
> 规模 M（拆 2 夜）：夜 1 = 后端；夜 2 = 前端 + 修订链路 + 端到端。

## 夜 1 · 后端

- [ ] 1.1 **失败测试** `backend/tests/test_open_slot.py`：
  ①PlanRequest 带 open_slots（day_offset/start/end/flexibility/preferred_tags）→ 校验通过；
  ②缺省 open_slots（未传）→ 默认空列表，零变化；
  ③排程表示：open_slot 时段不出现任何站点（该 day 站点序列不含留白时段）；
  ④质检占用：某 day 站点时间与 open_slot 重叠 → warning（CritiqueIssue 形状 + basis=rule_based + suggestion 建议移出）；不重叠 → 无 warning；
  ⑤flexibility=flexible → 站点靠近留白边缘（±30min）不算占用；fixed → 重叠即 warning；
  ⑥day_offset 越界（超出天数）→ 忽略不报错（诚实沉默）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_open_slot.py -x` 确认 Red
- [ ] 1.2 最小实现：`schemas/agent.py` 增 OpenSlot + PlanRequest.open_slots；`pipeline.py` 排程表示（留白时段不参与调度）；`time_validation` 增 open_slot 占用检查纯函数。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_open_slot.py -q` 全绿

## 夜 1 · 质检链路

- [ ] 2.1 **失败测试**：open_slot 占用 warning 进 plan.warnings + 质检 trace；revise 修订重算（手动加站到留白 → warning 出现；移除 → 消失）。运行确认 Red
- [ ] 2.2 最小实现：质检链路接入（与 time_gate 同通道），revise_service 重算钩子。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 夜 2 · 前端

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（openSlotTitle、slotStart、slotEnd、flexibilityFixed/Flexible、preferredTags、slotConflictMsg 等约 8–10 键），`npm run check:i18n` 通过
- [ ] 3.2 PlanWizard「留白时段」折叠区（时间段选择 + 自由度 + 偏好类别 chips ≤3）→ 提交带 open_slots；松弛档提示可留白（不强制）。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：松弛档行程配置 14:00-16:00 留白 → 生成后该时段无站点；手动加站到留白 → 质检卡出现占用 warning

## 夜 2 · 端到端

- [ ] 4.1 真机：带 open_slots 规划 → 留白时段无站点；修订加站到留白 → warning 透出；flexible 边缘不误报
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive open-slot` + `docs/night-build-todo.md` 登记完成项