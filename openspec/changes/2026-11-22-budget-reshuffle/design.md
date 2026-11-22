# Design

## Context

- 既有资产：
  - `solver_service.rank_candidates(days)`（`services/solver_service.py:103`）— 确定性排序内核（`_candidate_score` L92：时长/评分/距离加权）；
  - `solver_service.check_hard_constraints(plan)`（L153）— `MAX_DAY_DURATION_MINUTES=600` / `MAX_ADJACENT_KM=40.0` 硬约束；
  - `solver_service.repair_violations(plan)`（L199）— 有限修复（`REPAIR_MAX_ROUNDS=3`）；
  - `day_optimizer`（11-08）— 日内最近邻贪心 + `POST /trips/{id}/days/{day_id}/optimize-order`；
  - `reorder_service.commit_reorder`（`services/reorder_service.py:32`）— 原子落库 + DrivingGate 前置 + 预算重算 + 版本保留；
  - `budget_service` — `estimate_hotel_cost` / 日均估算口径（`basis=estimate`）。
- 缺口：无「超预算 → 按预算重排」的显式动作（预算 = 估算 + warning，无约束求解入口）。
- 约束（硬边界）：零凭证 / 零 LLM / 不编造（预算仍是估算，`basis=estimate` 标注）/ 不放宽任何 Gate / 不自动改日期与城市段。

## Goals / Non-Goals

- **Goals**：预算上限输入 → 「预算优先」确定性重排（替代候选降级）→ reorder 原子落库 → 重排后预算摘要透出。
- **Non-Goals**：接实时价格 API；重跑 LLM 规划；预算当硬约束拒绝；自动改日期/城市段；预算组学（多人/多币种分摊重排）。

## Decisions

### D1. 重排内核 = solver 排序 + 成本权重，不新建算法
`solver_service.rank_candidates` 的 `_candidate_score` 已做时长/评分/距离加权；`apply_budget_cap` 在其评分里加**成本项**（估算成本超过日均预算阈值的候选降权；同类低价替代优先），本质是「同一内核、不同权重档」。与 11-08 `optimize-order`「只有省 ≥1% 才变更」的保守主义一致：**只有重排能显著降预算（≥5% 或超限）才落库**，否则返回「已是最优」。

### D2. 落库复用 reorder_service.commit_reorder（与 optimize-order 同交互位）
`POST /trips/{id}/budget-reshuffle` 与 `POST /trips/{id}/days/{day_id}/optimize-order` 同安全区：DrivingGate 前置（自驾硬约束违反 → 400，不破坏现排程）+ 预算重算 + 原子提交 + 版本保留。**不放宽任何 Gate**。失败语义同 optimize-order：400 + 内联提示。

### D3. 「预算优先」档 = 上层过滤 + 替代候选降级
超预算处理三档（按优先级）：
1. 同类低价替代（plan_b 变体 / 候选池兜底）— 换站不删站；
2. 压缩时长档（烈日/高价高时长站 → 更短替代或移后）— 与 TimeGate 对齐；
3. 提删站建议（不建议自动删，产出 warning + 建议进 `plan.warnings`）。
产出 `dropped_or_replaced` 审计列表 + `budget_after` 摘要（`basis=estimate`）。

### D4. 前端入口与「优化顺序」并存
同一工具区（日卡或工具箱），「按预算重排」按钮仅在**可交互设定预算上限**时显示（默认用 `plan.budget` 估算总价，弹输入框改上限）。成功 → 刷新 + 「重排后预算：¥X」；400 → 内联提示。

### D5. 诚实口径
预算仍是估算（`basis=estimate`，与 export 预算口径一致），重排不改变「预算 = 估算 + warning」的既有口径；`budget_after` 不伪装成实价。