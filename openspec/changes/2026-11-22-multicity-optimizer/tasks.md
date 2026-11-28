# Tasks — multicity-optimizer

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。
> 规模 M（拆 2 夜）：夜 1 = 纯函数 + 质检；夜 2 = 端点 + 前端 + 端到端。

## 夜 1 · 纯函数（city_optimizer）

- [ ] 1.1 **失败测试** `backend/tests/test_city_optimizer.py`：
  ①多城段（3 段，当前序衔接成本高）→ `optimize_city_order` 返回更优序（总衔接省时 ≥ 阈值 15%）；
  ②单城 / 无多城段 → 不动作（unchanged）；
  ③当前序已最优（省时 <15%）→ unchanged（与 day_optimizer「已是最优」同构）；
  ④`check_city_links`：到港 vs 下段首站开放过紧 → warning（CritiqueIssue 形状 + basis=rule_based + suggestion）；衔接充足 → 无 warning；
  ⑤段间无交通占位 → missing link 也算衔接过紧。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_city_optimizer.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/city_optimizer.py`——`optimize_city_order(days)` 衔接成本贪心 + `check_city_links(plan)` 直接复用 `_transfer_minutes`/time_validation。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_city_optimizer.py -q` 全绿

## 夜 1 · 质检链路

- [ ] 2.1 **失败测试**：`check_city_links` 进 plan.warnings + 质检 trace；pipeline FinalizePlanStep 注入（多城段才产出）；revise 修订重算。运行确认 Red
- [ ] 2.2 最小实现：pipeline / revise_service 接线（与 geo_sanity 同位置）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 夜 2 · API + 前端

- [ ] 3.1 **失败测试**（API 层）：`POST /trips/{id}/optimize-multicity`（多城段）→ 200 + 新段序 + 衔接摘要；单城 → 400/unchanged；DrivingGate 违反 → 400 不破坏现排程；owner 隔离 404；落库后可读（reorder 版本保留）。运行确认 Red
- [ ] 3.2 最小实现：`api/v1/reorder_commit.py` 增端点（复用 commit_reorder）。运行 3.1 确认 Green
- [ ] 3.3 前端：行前 Tab「优化城市顺序」按钮（仅 segments ≥2 显示，loading 防重，400 内联提示）+ i18n（约 6–8 键 ×2）。验证：`cd frontend && npm run build` + `npm run check:i18n`
- [ ] 3.4 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 零失败

## 夜 2 · 端到端

- [ ] 4.1 真机：多城段行程点「优化城市顺序」→ 段序更新 + 衔接摘要；单城行程按钮不显示；自驾行程 400 不破坏排程
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive multicity-optimizer` + `docs/night-build-todo.md` 登记完成项