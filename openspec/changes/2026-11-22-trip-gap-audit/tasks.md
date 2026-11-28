# Tasks — trip-gap-audit

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 纯函数（audit_trip_gaps）

- [ ] 1.1 **失败测试** `backend/tests/test_trip_gap_service.py`：
  ①空白天：某天无任何非交通站点 → `empty_day` 缺口（CritiqueIssue 形状 + suggestion + basis=rule_based）；
  ②未覆盖的夜：多日行程某天结束非酒店站且次日还有站点 → `uncovered_night`；
  ③缺返程：单程行程无回程说明 → `no_return`；多城段末段终点 ≠ 出发地 → `no_return`；
  ④段间无衔接：多城段之间无交通占位 → `missing_transfer`；
  ⑤单日行程（1 天）不查 uncovered_night；
  ⑥无缺口行程 → 零输出（不误报）；
  ⑦交通占位豁免（is_transfer/「交通占位」名称）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_trip_gap_service.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/trip_gap_service.py`——`audit_trip_gaps(plan)` 纯函数（四类缺口 + 豁免 + 单日不查）。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_trip_gap_service.py -q` 全绿

## 2. 质检链路接入（GATE_KEYS → 七类）

- [ ] 2.1 **失败测试**：①`quality_report_service.GATE_KEYS` 含 `trip_gap`；②`build_quality_report` 聚合 trip_gap（checked=true + issues）；③pipeline FinalizePlanStep 后 plan 含 `trip_gap` gate + warnings 追加 + trace；④revise_service 修订重算后 trip_gap 更新（补酒店后 warning 消失）；⑤property_qa 预警汇总含 trip_gap。运行确认 Red
- [ ] 2.2 最小实现：`quality_report_service.GATE_KEYS` 七类 + 聚合；`pipeline.py` / `revise_service.py` 注入（与 geo_sanity 同位置）；`property_qa_service` 汇总。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败（重点确认六类 gate 既有断言不破坏）

## 3. 前端透出

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（gapSectionTitle、emptyDayMsg、uncoveredNightMsg、missingTransferMsg、noReturnMsg、gapBasisNote 等约 6–8 键），`npm run check:i18n` 通过
- [ ] 3.2 质检卡 trip_gap 片段（缺口列表 + basis 标注 + suggestion；无缺口不渲染）；QualityReportPanel 七类徽标。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：构造空白天/未覆盖夜行程 → 质检卡显示缺口；正常行程不显示

## 4. 端到端验证

- [ ] 4.1 真机：规划一个缺酒店夜的行程 → 质检卡出现 uncovered_night warning；修订补上酒店后消失；质检报告显示七类
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive trip-gap-audit` + `docs/night-build-todo.md` 登记完成项