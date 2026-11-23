# trip-gap-audit Specification

## Purpose

给质检体系加第七类「结构缺口审计」：空白天 / 未覆盖的夜 / 缺返程 / 段间无衔接——
四类确定性缺口纯函数输出 warnings（`basis=rule_based`），进质检卡、质检报告与 trace；
缺口是 warning 不是硬错误；数据不足绝不编造。

## ADDED Requirements

### Requirement: 四类缺口审计

系统 SHALL 提供 `audit_trip_gaps(plan)` 纯函数，输出四类确定性结构缺口（结构复用
`CritiqueIssue`：issue + suggestion，`basis=rule_based`）：
- `empty_day`：某天无任何非交通站点（空白天）；
- `uncovered_night`：多日行程中某天结束（最后站点）非酒店站且次日还有站点（住宿缺失）；
- `missing_transfer`：多城段之间无交通占位（段间无衔接）；
- `no_return`：无返程交通（单程无回程说明 / 多城段末段终点 ≠ 出发地）。
无缺口行程 SHALL 零输出（不误报）。

#### Scenario: 空白天命中

- **WHEN** 行程第 2 天没有任何非交通站点
- **THEN** 产出 1 条 `empty_day` warning（suggestion 建议安排活动或删除空白天）

#### Scenario: 未覆盖的夜

- **WHEN** 3 日行程第 1 天结束站点为景点且第 2 天仍有站点，当天无酒店站
- **THEN** 产出 1 条 `uncovered_night` warning

### Requirement: 豁免与边界

交通占位站（`is_transfer` / 名称含「交通占位」）SHALL 豁免 `empty_day` 判定——仅含交通占位
（无实际游玩内容）的天 SHALL **不**视为空白天（赶路日是有效安排，不误伤）；`empty_day`
仅当某天 `stops` 完全为空时触发。单日行程（1 天）SHALL 不查 `uncovered_night`（当日往返
无住宿需求是常态）。

#### Scenario: 单日不误伤

- **WHEN** 1 日周边游行程无酒店站
- **THEN** 不产出 uncovered_night warning

### Requirement: 质检链路接入

`trip_gap` SHALL 成为质检第七类 gate（`GATE_KEYS` 增 `trip_gap`）；`build_quality_report`
聚合；`pipeline` 生成链路与 `revise_service` 修订重算注入（与 geo_sanity 同位置）；
`property_qa` 预警汇总纳入。缺口进 `plan.warnings` + trace。

#### Scenario: 修订重算

- **WHEN** 用户修订给某天补上酒店站后重新生成
- **THEN** `trip_gap` gate 重算，该 uncovered_night warning 消失（若已补上）