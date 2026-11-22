# 评估记录 · task-budget-reshuffle-eval · 2026-11-22

> 来源：docs/nightly/competitive-analysis/2026-11-22.md §三 G1（G8Trip「Set a limit → Vani reshuffles」+ Wonderplan 预算档仅筛选）
> 结论：**评估通过，已立项 OpenSpec change `2026-11-22-budget-reshuffle`（待实现）**

## 缺口核验（代码在案）

- `solver_service.rank_candidates`（backend/app/services/solver_service.py:103）+ `check_hard_constraints`（L153）+ `repair_violations`（L199）——确定性排序内核已在 main；
- `day_optimizer` + `POST /trips/{id}/days/{day_id}/optimize-order`（11-08 task-auto-optimize-cta）——日内优化入口已在；
- `reorder_service.commit_reorder`（services/reorder_service.py:32）——原子落库 + DrivingGate 前置 + 预算重算；
- `plan_b._budget_variant`（services/plan_b.py:167）——酒店经济档 ×0.7 预算变体已在（BUDGET_TIER_MULTIPLIER），可作替代候选降级同构参考；
- `budget_service`——`estimate_hotel_cost` / 日均估算口径（basis=estimate）。
- **缺口**：无「超预算 → 按预算重排」的显式动作（预算 = 估算 + warning，无约束求解入口）。

## 方案对比

| 方案 | 内容 | 结论 |
|---|---|---|
| A（采用） | 预算上限 → solver 排序加成本权重档 + plan_b 变体替代候选降级 → 复用 reorder-commit 原子落库 + budget_after 摘要（basis=estimate） | 零凭证零 LLM，复用既有内核，与 optimize-order 同交互位 |
| B | 接实时价格 API 重排 | 需凭证，与 11-10 price-realism 同构关单 |
| C | 重跑 LLM 规划适配预算 | 成本高、不确定性，违反确定性优先哲学 |

## 边界（诚实口径）

- 预算仍是估算（basis=estimate），不伪装实价；
- 重排只有「显著降预算（≥5% 或超限）」才落库，否则 unchanged=true（与 day_optimizer「已是最优」同构）；
- 自驾硬约束违反 → 400 不破坏现排程；
- 替换不足 → warning + 建议，不自动删站。

## 验收路径

OpenSpec change `2026-11-22-budget-reshuffle`（TDD：纯函数 → API → 前端 → 端到端）。