# 质检与排程真实度实施计划（trip-gap-audit / hotel-switch-conflict / open-slot）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给行程增加三道确定性质检——结构缺口审计（空白天/未覆盖的夜/缺返程/段间无衔接）、同日换酒店冲突检查、开放时段占位（留白时段不被硬塞 + 占用检查）。

**Architecture:** 三个纯函数规则库（与 `geo_sanity` / `repeat_detector` / `time_validation` 同构）：`trip_gap` 独立成为质检第 7 类 gate（`GATE_KEYS` 六→七）；`hotel_switch` 与 `open_slot` 并入 `time_gate` issues（避免 GATE_KEYS 膨胀、前端只扩 timegate 片段）；`pipeline.FinalizePlanStep` + `revise_service.build_recompute_gates` 双接线；`open_slot` 另作为 `PlanRequest` 字段注入生成上下文约束排程。

**Tech Stack:** Python 3.13 / FastAPI / SQLAlchemy async；Vue3 + Element Plus + vue-i18n。

**Spec:** 三个 change 的 spec.md + tasks.md 为 binding authority：
- `openspec/changes/2026-11-22-trip-gap-audit/{spec,tasks}.md`
- `openspec/changes/2026-11-22-hotel-switch-conflict/{spec,tasks}.md`
- `openspec/changes/2026-11-22-open-slot/{spec,tasks}.md`

## Global Constraints

- 零 LLM、零外部 API：所有新规则均为确定性纯函数，单测覆盖；数据不足 → 沉默（不编造、不告警）。
- 诚实口径：gate 缺失 → `checked=false` 绝不假装通过；无缺口 → 零输出。
- 后端测试必须 `cd backend` 后 `.venv/bin/python -m pytest` 运行（仓库根跑会 rootdir 认错）。
- 前端 i18n 新键必须 zh-CN.js 与 en-US.js 双侧齐，`npm run check:i18n` 零失败。
- **GATE_KEYS 六→七类：只新增 `trip_gap`**（hotel_switch / open_slot 并入 `time_gate` issues，不新增 gate——避免前端 QualityReportPanel 每类一徽标的膨胀）。
- 复用既有常量与同源实现：酒店/交通占位判定（`stop_type=="hotel"` 或名称含「酒店/民宿」；`is_transfer` 或名称含「交通占位」）、`day_optimizer._haversine_km`（距离）、`solver_service.MAX_ADJACENT_KM=40`（换宿距离阈值同源）。
- open_slot 阈值：`flexibility=fixed` 重叠即 warning；`flexible` 站点靠留白边缘 ±30min 不误报；`day_offset` 越界忽略（诚实沉默）。
- plan JSON 内嵌新字段（零 schema 演进）：`trip_gap` gate / warnings；`open_slots` 是唯一例外（PlanRequest 增字段，向后兼容默认空）。
- open-slot 为 **M 规模拆 2 夜**：夜 1 = 后端（schema + 排程约束 + 质检）；夜 2 = 前端 PlanWizard + 修订链路 + 端到端。

## Review Focus

1. **结构缺口误伤单日游**：1 日行程无酒店站 → 不产出 uncovered_night（当日往返是常态）；交通占位站豁免 empty_day（Task 1 测试锁住）。
2. **换宿日误伤每晚一酒店**：每天 ≤1 个 hotel 的多日行程 → 零输出；两酒店无坐标 → 跳过距离/衔接检查（Task 3 测试锁住）。
3. **open_slot 缺省零变化**：未传 `open_slots` → 排程与质检行为与既有完全一致（Task 4 测试锁住）。
4. **revise 重算一致性**：修订后 `build_recompute_gates` 对三条新规则全部重算（移除离群/补酒店/移出留白 → warning 消失）（Task 2/4 测试锁住）。
5. **GATE_KEYS 回归**：`test_quality_report` 七类断言跟随，hotel_switch/open_slot 的 issue 计入 time_gate 的 warning_count 不另立 gate（Task 2 用测试锁住）。

---

### Task 1: trip_gap_service 纯函数（第 7 类 gate 内核）

**Files:**
- Create: `backend/app/services/trip_gap_service.py`
- Test: `backend/tests/test_trip_gap_service.py`

**Interfaces:**
- Consumes: `plan.days[].stops[].{name, stop_type, is_transfer}`；`plan.multi_city.segments`（多城段，可选）。
- Produces:
  - `audit_trip_gaps(plan: dict) -> list[dict]` — 四类缺口 CritiqueIssue 形状：`{issue, suggestion, basis:"rule_based", day_number?}`（`empty_day` / `uncovered_night` / `missing_transfer` / `no_return`）。
  - `check_plan_trip_gap(plan: dict, *, locale: str = "zh-CN") -> dict` — gate 契约：`{passed, warning_count, issues, basis:"rule_based"}`（与 `check_plan_geo_gate` 同形状）。

- [ ] **Step 1: 写失败测试**（`test_trip_gap_service.py`）
  ①空白天：第 2 天无任何非交通站点 → `empty_day`；②未覆盖的夜：3 日行程第 1 天结束为非酒店站且次日有站点、当天无酒店 → `uncovered_night`；③缺返程：单程无回程 → `no_return`；多城段末段终点 ≠ 出发地 → `no_return`；④段间无衔接：多城段间无交通占位 → `missing_transfer`；⑤单日（1 天）无酒店 → 不产出 uncovered_night；⑥交通占位站（`is_transfer`/名称含「交通占位」）豁免 empty_day；⑦无缺口行程 → 零输出。

- [ ] **Step 2: 运行确认 Red**
  Run: `cd backend && .venv/bin/python -m pytest tests/test_trip_gap_service.py -x` — Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 `trip_gap_service.py`**
  四类缺口 + 豁免 + 单日不查；CritiqueIssue 中文 suggestion（locale 走 `normalize_locale`，与 geo_sanity 同款）。

- [ ] **Step 4: 运行确认 Green**
  Run: `.venv/bin/python -m pytest tests/test_trip_gap_service.py -q` — Expected: 全绿

- [ ] **Step 5: Commit**
  `git add backend/app/services/trip_gap_service.py backend/tests/test_trip_gap_service.py && git commit -m "feat(gap): trip-gap-audit 四类缺口纯函数审计"`

### Task 2: trip_gap 链路接线（gate / revise / quality_report / property_qa / 前端）

**Files:**
- Modify: `backend/app/agent/pipeline.py:463-650`（FinalizePlanStep，geo_gate 之后加 trip_gap 段，仿 time_gate 段 568-596）
- Modify: `backend/app/services/revise_service.py:563-630`（`build_recompute_gates` 增加 `trip_gap`）
- Modify: `backend/app/services/quality_report_service.py:25-35`（`GATE_KEYS` 追加 `"trip_gap"`）
- Modify: `backend/app/services/property_qa_service.py`（预警汇总纳入 trip_gap）
- Modify: `backend/tests/test_quality_report.py` + `test_trip_gap_service.py`（append gate 断言）
- Modify: `frontend/src/components/QualityReportPanel.vue` + 质检卡（timegate-card 区域）+ `frontend/src/locales/zh-CN.js` / `en-US.js`

**Interfaces:**
- Consumes: Task 1 的 `check_plan_trip_gap(plan, locale)`。
- Produces: `plan["trip_gap"]`（gate 形状）；`plan.warnings` 追加；trace step + artifact；`qualityReport.gate.trip_gap` i18n 键。

- [ ] **Step 1: 写失败测试**（append `test_trip_gap_service.py`）
  ①pipeline FinalizePlanStep 后 plan 含 `trip_gap` gate（checked+issues）；②`build_quality_report` GATE_KEYS 含 `trip_gap` 且聚合 warning_count；③revise 重算：补酒店后 uncovered_night warning 消失；④property_qa 预警汇总含 trip_gap issues；⑤`test_quality_report` 既有断言跟随七类不破坏。

- [ ] **Step 2: 运行确认 Red**（`pytest tests/test_trip_gap_service.py tests/test_quality_report.py -x`）

- [ ] **Step 3: 最小实现**（pipeline / revise / GATE_KEYS / property_qa 四处接线，与 geo_gate 同位置同形状）

- [ ] **Step 4: 运行确认 Green**
  Run: `.venv/bin/python -m pytest tests/test_trip_gap_service.py tests/test_quality_report.py -q`

- [ ] **Step 5: 前端**：QualityReportPanel 自动随 `GATE_KEYS` 渲染第 7 类徽标（title_key `qualityReport.gate.trip_gap`，需加 i18n 键）；质检卡 timegate 区域加 trip_gap 片段（warning 列表 + basis 标注 + suggestion；无缺口不渲染）。i18n zh/en 双侧（约 6–8 键）。

- [ ] **Step 6: 验证**：`cd frontend && npm run build` + `npm run check:i18n` 通过；后端全量 `pytest -q` 零失败

- [ ] **Step 7: Commit**（前后端分开两个 commit，`feat(gap): trip-gap 接入质检七类 + 前端透出`）

### Task 3: hotel_switch_service 纯函数 + 并入 time_gate（夜 1）

**Files:**
- Create: `backend/app/services/hotel_switch_service.py`
- Test: `backend/tests/test_hotel_switch.py`
- Modify: `backend/app/agent/pipeline.py:568-596`（time_gate 计算后合并 `check_hotel_switch(plan)` issues——`time_gate["issues"] += ...`）
- Modify: `backend/app/services/revise_service.py:576-596`（同位置合并）

**Interfaces:**
- Consumes: `plan.days[].stops[].{name, stop_type, lat, lng}`。
- Produces:
  - `detect_same_day_hotels(days: list[dict]) -> list[dict]` — 换宿日列表 `{day_number, hotels: [stop...]}`。
  - `check_hotel_switch(plan: dict, *, locale: str = "zh-CN") -> list[dict]` — CritiqueIssue 列表（顺序颠倒 / 距离过远 / 衔接过紧三档；**返回 issues 列表**供 time_gate 合并，不是独立 gate）。

- [ ] **Step 1: 写失败测试**（`test_hotel_switch.py`）①每晚一酒店 → 零输出；②同天双酒店顺序颠倒 → 顺序 warning；③顺序正确 → 无 warning；④两酒店间距 >40km 且均有坐标 → 距离 warning；≤40 → 无；⑤无坐标 → 跳过距离/衔接（诚实沉默）；⑥换宿日白天 ≥3 站且间距 >40km → 衔接 warning；<3 站 → 无。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现 `hotel_switch_service.py`**（复用 `_haversine_km`；酒店判定与 `_guess_type` 同源；距离阈值 40 = `MAX_ADJACENT_KM`）

- [ ] **Step 4: 运行确认 Green**（`pytest tests/test_hotel_switch.py -q`）

- [ ] **Step 5: 接入 time_gate**（pipeline + `build_recompute_gates`：time_gate issues 合并 hotel_switch issues，warning_count 随之更新；frontend timegate 片段自动透出——不新增 gate）

- [ ] **Step 6: 验证**：后端全量 `pytest -q` 零失败（重点 `test_time_validation` / `test_quality_report` 不破坏）

- [ ] **Step 7: Commit**（`feat(hotel): 同日换宿三档冲突检查并入 time_gate`）

### Task 4: open_slot schema + 排程约束 + 占用检查并入 time_gate（夜 1）

**Files:**
- Modify: `backend/app/schemas/agent.py:28`（PlanRequest 增 `open_slots: list[OpenSlot] = []` + OpenSlot schema：`{day_offset, start, end, flexibility: Literal["fixed","flexible"], preferred_tags: list[str] ≤3}`）
- Create: `backend/app/services/open_slot_validation.py`
- Test: `backend/tests/test_open_slot.py`
- Modify: `backend/app/agent/pipeline.py`（生成上下文注入 open_slots——仿 `dietary` 做法，`_planner_user_text` 或 context 段；time_gate 合并 open_slot issues）
- Modify: `backend/app/services/revise_service.py:576-596`（同位置合并）

**Interfaces:**
- Consumes: `PlanRequest.open_slots`；`plan.days[].stops[].{name, lat, lng, estimated_cost?}`。
- Produces:
  - `OpenSlot` pydantic 模型（schemas/agent.py 导出）。
  - `check_open_slot_issues(plan: dict, *, locale: str = "zh-CN") -> list[dict]` — 占用留白时段的 CritiqueIssue 列表（供 time_gate 合并）。

- [ ] **Step 1: 写失败测试**（`test_open_slot.py`）①PlanRequest 带 open_slots 校验通过；②缺省 → 空列表零变化；③排程表示：open_slot 时段不出现任何站点（生成上下文注入后）；④占用检测：站点时间与 fixed 留白重叠 → warning（basis=rule_based + suggestion 移出）；不重叠 → 无；⑤flexible ±30min 边缘不误报；fixed 重叠即 warning；⑥day_offset 越界忽略不报错。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现**（OpenSlot schema + open_slot_validation 纯函数 + pipeline 上下文注入 + time_gate 合并）

- [ ] **Step 4: 运行确认 Green**（`pytest tests/test_open_slot.py -q`）+ 全量 `pytest -q` 零失败

- [ ] **Step 5: Commit**（`feat(slot): open_slot 结构化留白 + 占用检查`）

### Task 5: 前端 PlanWizard 留白时段 + 修订链路（夜 2）

**Files:**
- Modify: `frontend/src/views/PlanWizard.vue`（「留白时段」折叠区：时间段选择 + 自由度 + 偏好类别 chips ≤3 → 提交 `open_slots`）
- Modify: `frontend/src/locales/zh-CN.js` / `en-US.js`（约 8–10 键 ×2）
- Modify: `frontend/src/api/modules/planner.js`（提交 payload 透传 open_slots）

**Interfaces:**
- Consumes: Task 4 的 `PlanRequest.open_slots` 契约。
- Produces: 前端提交 `open_slots: [{day_offset, start, end, flexibility, preferred_tags}]`。

- [ ] **Step 1: i18n**（zh/en 双侧键 + `npm run check:i18n` 通过）
- [ ] **Step 2: PlanWizard 折叠区**（时间段选择 + 自由度 chips + 偏好类别 chips；松弛档提示「可留白」不强制）+ `npm run build` 通过
- [ ] **Step 3: 手动验证**：松弛档配置 14:00-16:00 留白 → 生成后该时段无站点；手动加站到留白 → 质检卡 timegate 片段出现占用 warning

### Task 6: 端到端验证 + 归档（三 change）

- [ ] **Step 1: 真机验证**（三 change 各自的 acceptance）：
  - trip-gap：缺酒店夜的行程 → 质检卡 uncovered_night + 质检报告七类；修订补酒店后消失。
  - hotel-switch：同日双酒店顺序颠倒 → timegate 片段顺序 warning；交换后消失。
  - open-slot：带留白规划 → 该时段无站点；修订加站 → 占用 warning；flexible 边缘不误报。
- [ ] **Step 2: 后端全量**：`cd backend && .venv/bin/python -m pytest -q` 全绿（TZ=UTC）
- [ ] **Step 3: 前端全量**：`cd frontend && npm run build` + `npm run check:i18n` 通过
- [ ] **Step 4: 归档**：三个 change 逐一 `openspec archive trip-gap-audit` / `openspec archive hotel-switch-conflict` / `openspec archive open-slot` + `docs/night-build-todo.md` 登记三项完成