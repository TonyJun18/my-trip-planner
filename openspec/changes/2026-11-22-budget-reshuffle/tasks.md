# Tasks — budget-reshuffle

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 纯函数（apply_budget_cap）

- [ ] 1.1 **失败测试** `backend/tests/test_budget_reshuffle.py`：
  ①超预算行程（总估算 > 上限 20%）→ 返回重排后 `budget_after ≤ 上限`、`dropped_or_replaced` 审计列表、`warnings`；
  ②预算内行程（≤ 上限）→ 不重排（`unchanged=true`，与 optimize-order「已是最优」同构）；
  ③替代候选降级：某站超预算 → 同类低价替代进 `dropped_or_replaced`（换站不删站）；
  ④压缩时长档：高价高时长站 → 更短替代或移后（与 TimeGate 对齐）；
  ⑤提删站建议：替换与压缩都不足 → warning + 建议（不自动删）；
  ⑥无坐标/无成本数据站 → 保守不重排。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_budget_reshuffle.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/budget_reshuffle.py`——`apply_budget_cap(plan, budget_cap)` 纯函数（复用 `_candidate_score` 成本权重 + plan_b 候选池兜底）。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_budget_reshuffle.py -q` 全绿

## 2. API 端点（POST /trips/{id}/budget-reshuffle）

- [ ] 2.1 **失败测试**（API 层）：`budget_cap` 缺省 422；超预算 → 200 + `budget_after`/`dropped_or_replaced`；预算内 → `unchanged=true`；自驾硬约束违反 → 400（不破坏现排程）；owner 隔离（他人 404）；落库后可读取（reorder 版本保留）。运行确认 Red
- [ ] 2.2 最小实现：`api/v1/reorder_commit.py` 增 `POST /trips/{id}/budget-reshuffle`（复用 `commit_reorder` 原子管线）+ `schemas` 增 `BudgetReshuffleIn/Out`。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 前端入口

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（budgetReshuffleTitle、budgetAfter、unchangedHint、capInputPlaceholder 等约 6–8 键），`npm run check:i18n` 通过
- [ ] 3.2 `api/modules/trips.js`：`budgetReshuffle(tripId, budgetCap)` 封装；TripDetailView 工具区「按预算重排」按钮（弹输入框设上限）→ 成功刷新 + 「重排后预算：¥X」/ `unchanged` 提示；400 内联提示。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：超预算行程点「按预算重排」→ 预算摘要更新、审计列表可见；预算内行程 → 「已是最优」提示

## 4. 端到端验证

- [ ] 4.1 真机：构造超预算行程（调用 `apply_budget_cap` 预览）→ 前端点「按预算重排」→ 落库 + 预算摘要透出；自驾行程触发 400 不破坏排程
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive budget-reshuffle` + `docs/night-build-todo.md` 登记完成项