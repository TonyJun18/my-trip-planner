# Proposal

## Why

G8Trip「Set a limit and Vani reshuffles your plan to fit it」（boredom-at-work 2026-11-16 更新评测 + g8trip.com 官网）把「预算内重排」做成对话式 agent 的差异化；Wonderplan 的预算档仅做筛选、不做求解。我们现状：`budget_service` 有 `estimate_hotel_cost` / 日均估算口径，`solver_service.rank_candidates`（`services/solver_service.py:103`）+ `check_hard_constraints`（L153）+ `repair_violations`（L199）+ `day_optimizer`（11-08 `optimize-order`，POST `/trips/{id}/days/{day_id}/optimize-order`）与 `reorder_service.commit_reorder`（原子落库 + DrivingGate 前置 + 预算重算）**全部在 main**——「确定性排序内核」+「预算口径」+「原子落库」三块都齐，缺的只是 **「超预算 → 按预算重排」的显式动作**（当前预算 = 估算 + warning，无约束求解入口）。

本 change 是 11-22 竞品分析 G1（`task-budget-reshuffle-eval`）的评估结论落地：评估通过，可行最小版为「预算上限 → 候选排序『预算优先』档 + 替代候选降级 → 复用 reorder-commit 原子落库 + 重排后预算摘要透出」。零凭证、零 LLM、复用既有内核。

## What Changes

- 后端纯函数：`budget_service.apply_budget_cap(plan, budget_cap)`（或独立 `services/budget_reshuffle.py`，与 quality_report/geo_sanity 同构）：
  - 给定预算上限 → 生成「预算优先」排序档（复用 `solver_service.rank_candidates` 的 `_candidate_score` 排序内核，把候选的估算成本纳入评分）；
  - 超预算的站 → 降级为替代候选（`plan_b` 变体复用：优先换同类低价替代，其次压缩时长档，最后才提删站建议）；
  - 产出 `{days, budget_after, dropped_or_replaced, warnings}`，与 reorder-commit 契约对齐。
- 落库：新增 `POST /trips/{id}/budget-reshuffle`（`{budget_cap}`）→ 内部复用 `reorder_service.commit_reorder`（DrivingGate 前置 + 预算重算 + 原子提交，**不放宽任何 Gate**，与 `optimize-order` 同一交互位与同一失败语义：400 + 内联提示）。
- 前端：日卡「优化顺序」按钮旁（或同一工具区）加「按预算重排」（仅当 `plan.budget` 估算总价 > 用户输入上限或可交互设定上限时显示）→ 成功刷新 + 提示「重排后预算：¥X」；失败 400 内联提示不破坏现排程。
- 预算摘要：重排后透出 `budget_after`（诚实口径：仍是估算，`basis=estimate` 标注，与 export 预算口径一致）。
- **不做**：接实时价格 API；重新跑 LLM 规划（纯确定性重排）；把预算当硬约束拒绝（warning + 建议，不拦截）；自动改行程日期/城市段。

## Capabilities

### New Capabilities

- `budget-reshuffle`: 预算内重排——给定预算上限，用确定性排序内核把超预算站点降级/替换，复用 reorder-commit 原子落库，`basis=estimate` 诚实标注。

### Modified Capabilities

<!-- 无：solver_service / day_optimizer / reorder_service 保持不动，本能力是它们的调度层组合 -->

## Impact

- **后端**：`services/budget_reshuffle.py`（或 budget_service 增函数）+ `api/v1/reorder_commit.py` 增端点 + `schemas`；测试 `tests/test_budget_reshuffle.py`。
- **前端**：TripDetailView 日卡/工具区按钮 + `api/modules/trips.js` 封装 + i18n（约 6–8 键 ×2）。
- **零破坏**：全部增量；既有 solver/optimizer/reorder 测试零回归。
- **依赖**：零新依赖。