# Design

## Context

- 既有资产：
  - `pace` 三档（`schemas/agent.py:48`）——紧凑/均衡/松弛，松弛档收紧每日站点上限 + 强制留白；
  - `plan_b._relaxed_variant`（`services/plan_b.py:114`）——过满日变体（缺时间留白）；
  - `TimeGate MAX_STOPS_PER_DAY=5` / `MAX_PLAY_MINUTES_PER_DAY=480`（11-08 排程约束对齐）；
  - `revise_service` diff 原子应用 + `_recompute_budget`。
- 缺口：无「用户显式声明留白时段」的结构化占位（grep `open_slot` 零命中，11-15 §3.1）。
- 约束（硬边界）：确定性优先（不打破 DrivingGate/TimeGate）/ 零 LLM / 占位不是硬约束（warning 非拒绝）/ 零凭证。

## Goals / Non-Goals

- **Goals**：open_slots 字段 + 排程表示（留白时段不硬塞站）+ 占用 warning + PlanWizard 配置。
- **Non-Goals**：open_slot 硬约束拒绝；自动往留白塞站；跨日开放时段；与 pace 三档合并。

## Decisions

### D1. PlanRequest.open_slots（可选列表，OpenSlot schema）
```
OpenSlot { day_offset: int, start: "HH:MM", end: "HH:MM",
           flexibility: "fixed"|"flexible", preferred_tags: list[str] (≤3) }
```
`day_offset` 相对行程首日（0 起）。默认空列表（既有行为零变化）。

### D2. 排程表示：「结构化留白」
给定 day 的 open_slot 时段不参与站点调度（该时段在站点序列中不出现，属「用户保留」）。不新增 stop 类型（避免改 DaySchema/StopSchema 破坏既有契约），只在 plan 元信息携带 `open_slots` + 该 day 的 schedule 保持站点集合不变。

### D3. 质检占用检测
`time_validation`（或新 `open_slot_validation`）纯函数：某 day 的站点时间与 open_slot 重叠 → warning（`basis=rule_based`，suggestion「该时段为留白，建议移出」）。进 `plan.warnings` + 质检 trace（与 time_gate 同通道）。

### D4. 修订链路
用户手动向留白时段加站（revise 或 map 拖拽）→ 修订后重算 open_slot 占用 warning（复用 revise_service 重算钩子，与 geo/weather 同位置）。

### D5. 前端
PlanWizard「留白时段」折叠区：时间段选择（开始/结束）+ 自由度（固定/弹性）+ 偏好类别 chips（咖啡馆/购物/发呆 等 ≤3）→ 提交 `open_slots`。松弛档默认提示「可留白」，但不强制。

### D6. 规模拆分（M）
夜 1：后端（schema + 排程表示 + 质检占用 + 测试）；夜 2：前端（PlanWizard 配置 + 修订链路 + 端到端 + 全套回归）。