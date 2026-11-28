# Design

## Context

- 既有资产：
  - `stop_type=hotel`（`solver_service._DEFAULT_DURATION` 含 hotel，`tools.py` `search_hotels` 类型）；
  - `day_optimizer._haversine_km`（距离计算同源）；
  - `booking_rhythm._HOTEL_CANCEL_CHECK_DAYS=7`（台账取消检查，非排程表达）；
  - `geo_sanity` / `repeat_detector` 质检纯函数范式（CritiqueIssue 形状 + plan.warnings + gate + trace）。
- 证据：Rhyme 差评「12 日退房 + 12 日入住无法安排」（11-17 §3.3）。
- 约束（硬边界）：零凭证 / 零 LLM / 不编造（距离只在两站都有坐标时算）/ 顺序颠倒与过远是 warning 不是硬错误。

## Goals / Non-Goals

- **Goals**：同日双酒店识别 + 顺序/距离/衔接三档 warning + 质检透出。
- **Non-Goals**：自动改排程；接真实距离 API；LLM；预订动作；跨日换宿（正常两晚不同酒店不告警）。

## Decisions

### D1. 识别「换宿日」= 同一天 ≥2 个 hotel 类站点
`detect_same_day_hotels(days)`：`stop_type == "hotel"` 或名称含「酒店/民宿/客栈/宾馆」（与 `_guess_type` 同源），同一天内 ≥2 个 → 换宿日。仅换宿日进入检查（普通多日每晚一酒店不告警）。

### D2. 三档确定性检查
1. **顺序**：退房（第一个 hotel）应在入住（第二个 hotel）之前；颠倒 → warning（suggestion 交换顺序）；
2. **距离**：两酒店坐标都有，且 `_haversine_km > 40`（与 `MAX_ADJACENT_KM` 同档）→ warning（预留交通/换就近）；
3. **衔接**：换宿日白天非酒店站点 ≥3 且两酒店间距 > 40km → warning（行李/衔接过紧，建议简化白天行程）。
无坐标 → 跳过距离/衔接检查（诚实沉默）。

### D3. 质检接入
`check_hotel_switch(plan)` 进 `plan.warnings` + 质检 trace（basis=rule_based）；接入 FinalizePlanStep / revise_service / quality_report（并入 time_gate issues 或独立 section，实现时选定，前端质检卡透出）。

### D4. 前端
质检卡 hotel-switch 片段（warning 列表 + basis 标注 + suggestion；无换宿日/无 warning 不渲染）。i18n zh/en。