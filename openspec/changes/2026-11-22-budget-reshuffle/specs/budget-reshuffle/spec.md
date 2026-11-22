# budget-reshuffle Specification

## Purpose

给行程加「预算内重排」：给定预算上限，用确定性排序内核把超预算站点降级/替换（替代候选优先、
压缩时长次之、提删建议兜底），复用 reorder-commit 原子落库。零 LLM、零外部 API、
不放宽任何 Gate，预算摘要保持 `basis=estimate` 诚实标注。

## ADDED Requirements

### Requirement: 预算内重排

系统 SHALL 提供预算内重排动作：输入预算上限，对行程执行「预算优先」确定性重排——超预算站点
优先以同类低价替代（换站不删站），其次压缩时长档（与 TimeGate 对齐），两者都不足时产出
提删站建议 warning（不自动删站）。总估算成本 ≤ 上限或重排无法显著降预算（≥5% 或超限）时
SHALL 不落库（返回 `unchanged=true`，与 day_optimizer「已是最优」同构）。

#### Scenario: 超预算重排

- **WHEN** 行程总估算 1200 元、预算上限 1000 元（超 20%），其中某高价站有同类低价替代
- **THEN** 重排后 `budget_after ≤ 1000`、`dropped_or_replaced` 含该站替换记录、`warnings` 含说明

#### Scenario: 预算内不动作

- **WHEN** 行程总估算 ≤ 预算上限（或重排收益 < 5%）
- **THEN** 返回 `unchanged=true`，不落库不破坏现排程

#### Scenario: 替换不足时提建议

- **WHEN** 某站既无低价替代、压缩也不足
- **THEN** 不自动删站，产出 warning + 建议（进 `plan.warnings`）

### Requirement: 原子落库与 Gate 不放松

重排 SHALL 复用 `reorder_service.commit_reorder`（DrivingGate 前置 + 预算重算 + 原子提交 +
版本保留）；任何硬约束违反（如自驾）SHALL 返回 400 且不破坏现排程（与 `optimize-order`
同一失败语义）。

#### Scenario: 自驾硬约束

- **WHEN** 行程含自驾约束，重排导致违反 DrivingGate
- **THEN** 400 + 内联提示，现排程不变

### Requirement: 诚实预算口径

`budget_after` / `dropped_or_replaced` 成本均 SHALL 为估算值并标注 `basis=estimate`
（与 export 预算口径一致），绝不伪装实价。

#### Scenario: 预算标注

- **WHEN** 重排成功并返回 `budget_after`
- **THEN** 响应含 `basis=estimate` 标注，前端提示「重排后预算：¥X（估算）」