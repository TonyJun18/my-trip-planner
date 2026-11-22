# multicity-optimizer Specification

## Purpose

给多城段行程加「城市级重排 + 段间衔接质检」：按衔接成本贪心重排城市顺序（复用
day_optimizer 保守主义：只有总衔接省时 ≥15% 才变更），段间到港 vs 首站开放过紧产出
warning（`basis=rule_based`）。零 LLM、不自动改城市集合、复用 reorder 原子管线。

## ADDED Requirements

### Requirement: 城市级重排

系统 SHALL 对多城段行程（`plan.multi_city.segments` ≥2）提供 `optimize_city_order(days)`
纯函数：按相邻段衔接成本（`_transfer_minutes` 估算大交通 + 下段首站开放等待 + 段内站点密度）
贪心选择更优城市序；**只有总衔接省时 ≥ 阈值（15%）才返回新序**，否则 `unchanged=true`
（与 day_optimizer「已是最优」同构）。单城 / 无多城段 SHALL 不动作。

#### Scenario: 多城段重排

- **WHEN** 3 段行程当前序衔接成本高（如先远后近）
- **THEN** 返回更优城市序（省时 ≥15%），或 unchanged

#### Scenario: 单城不动作

- **WHEN** 行程为单城
- **THEN** 不动作（无城市级变化）

### Requirement: 段间衔接质检

系统 SHALL 提供 `check_city_links(plan)`：段间到港时间（上段末站交通占位到达）vs
下段首站开放时间（time_validation），衔接过紧（到港 ≤ 首站开放 - 缓冲）→ warning
（`basis=rule_based`，suggestion 建议调整段序或首站）；段间无交通占位也算衔接过紧。
进 `plan.warnings` + 质检 trace；修订重算（revise_service 钩子）。

#### Scenario: 衔接过紧

- **WHEN** 上海段末班 21:00 到港，杭州段首站 09:00 开放（次日不变）
- **THEN** 若衔接间隔不足 → 产出 1 条 warning（suggestion 建议调整）

### Requirement: 保守落库

城市重排 SHALL 复用 `commit_reorder` 原子管线（DrivingGate 前置，违反 → 400 不破坏
现排程）；重排后返回新段序 + 衔接摘要 + `unchanged` 标志；owner 隔离 404。

#### Scenario: 自驾硬约束

- **WHEN** 自驾约束下重排违反 DrivingGate
- **THEN** 400 + 内联提示，现排程不变