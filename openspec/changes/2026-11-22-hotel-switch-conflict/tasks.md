# Tasks — hotel-switch-conflict

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 纯函数（hotel_switch_service）

- [ ] 1.1 **失败测试** `backend/tests/test_hotel_switch.py`：
  ①`detect_same_day_hotels`：同一天 ≥2 个 hotel 类站点 → 换宿日；每晚一酒店（多日）→ 非换宿日；
  ②顺序颠倒（入住排前、退房排后）→ warning（suggestion 交换顺序）；顺序正确 → 无 warning；
  ③两酒店坐标都有且 `_haversine_km > 40` → warning（预留交通/换就近）；距离 ≤40 → 无 warning；
  ④两酒店无坐标 → 跳过距离/衔接检查（诚实沉默）；
  ⑤换宿日白天非酒店站点 ≥3 且间距 >40km → 衔接 warning；<3 站 → 无衔接 warning；
  ⑥正常行程（无同日双酒店）→ 零输出（不误报）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_hotel_switch.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/hotel_switch_service.py`——`detect_same_day_hotels` + `check_hotel_switch(plan)`（三档，复用 `_haversine_km`）。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_hotel_switch.py -q` 全绿

## 2. 质检链路接入

- [ ] 2.1 **失败测试**：`check_hotel_switch` 进 plan.warnings + 质检 trace；FinalizePlanStep 注入；revise 修订重算（调整顺序后 warning 消失）；quality_report 聚合（并入 time_gate 或独立 section）。运行确认 Red
- [ ] 2.2 最小实现：pipeline / revise_service / quality_report 接线（与 geo_sanity 同位置）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 前端透出

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（hotelSwitchTitle、orderSwappedMsg、tooFarMsg、tightDayMsg、hotelSwitchBasisNote 等约 6–8 键），`npm run check:i18n` 通过
- [ ] 3.2 质检卡 hotel-switch 片段（warning 列表 + basis 标注 + suggestion；无换宿日不渲染）。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：构造同日双酒店顺序颠倒行程 → 质检卡显示顺序 warning；正常行程不显示

## 4. 端到端验证

- [ ] 4.1 真机：规划含换宿日行程（顺序颠倒/距离过远）→ 质检卡 warning；修订交换顺序 → warning 消失
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive hotel-switch-conflict` + `docs/night-build-todo.md` 登记完成项