# hotel-switch-conflict Specification

## Purpose

给行程加「同日换酒店」表达与冲突检查：识别同一天 ≥2 个 hotel 站点的换宿日，按顺序/距离/衔接
三档产出确定性 warning（`basis=rule_based`）。零 LLM、不自动改排程、无坐标不编造、
普通多日每晚一酒店不误报。

## ADDED Requirements

### Requirement: 换宿日识别

系统 SHALL 识别「换宿日」= 同一天内 ≥2 个 hotel 类站点（`stop_type=hotel` 或名称含
酒店/民宿/客栈/宾馆）。普通多日行程每晚一酒店（每天 ≤1 个 hotel）SHALL 不识别为换宿日。

#### Scenario: 每晚一酒店不误报

- **WHEN** 3 日行程每天各 1 个酒店站
- **THEN** 无换宿日，零输出

### Requirement: 三档检查

换宿日 SHALL 按三档确定性检查（结构复用 `CritiqueIssue`，`basis=rule_based`）：
①**顺序**：退房（第一个 hotel）应在入住（第二个 hotel）之前，颠倒 → warning（建议交换顺序）；
②**距离**：两酒店都有坐标且 `_haversine_km > 40` → warning（建议预留交通 / 换就近酒店）；
③**衔接**：换宿日白天非酒店站点 ≥3 且两酒店间距 >40km → warning（行李/衔接过紧，建议简化）。
两酒店无坐标 SHALL 跳过距离/衔接检查（诚实沉默）。

#### Scenario: 顺序颠倒

- **WHEN** 同一天先排「B 酒店（入住）」后排「A 酒店（退房）」
- **THEN** 产出 1 条顺序 warning（suggestion 交换顺序）

#### Scenario: 距离过远

- **WHEN** 两酒店间距 60km 且均有坐标
- **THEN** 产出 1 条距离 warning

### Requirement: 质检链路接入

`check_hotel_switch(plan)` SHALL 进 `plan.warnings` + 质检 trace；pipeline FinalizePlanStep
与 revise_service 修订重算注入（与 geo_sanity 同位置）；quality_report 聚合透出。

#### Scenario: 修订重算

- **WHEN** 用户交换两酒店顺序后重新生成
- **THEN** 顺序 warning 消失（若已修正）