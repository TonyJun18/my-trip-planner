# Tasks — flexible-date

> TDD 执行顺序：先失败测试（Red），再最小实现（Green），最后回归。
> 后端命令：`cd backend && .venv/bin/python -m pytest tests/test_date_windows.py -x`。

## 1. 纯函数 `suggest_date_windows`

- [x] 1.1 **失败测试** `backend/tests/test_date_windows.py`（纯函数段）：
  ①确定性命中 `best_season`：`destination="三亚"`、`today=date(2026,12,1)`、`duration_days=3`
  → 全部窗口落在 12–2 月，`confidence="high"`，`end-start = 2 天`；
  ②`best_season="all"` 的目的地 → 窗口覆盖「当前季节 + 下一季节」；
  ③跨年：`today=date(2026,11,20)` + winter 目的地 → 存在 `end.year == 2027` 的窗口且日期合法；
  ④周六对齐：每个窗口 `start.weekday() == 5`（周六）；
  ⑤`start > today` 且 `start >= today + 7 天`（不给「明天就走」的不可执行建议）；
  ⑥未知目的地 → `confidence="low"` 且 `reason` 含「建议自行核实」；
  ⑦`limit=2` → 恰好 2 条；`limit=3` 默认 → ≤3 条；结果按 `start` 升序；
  ⑧`month_hint="2027-02"` → 窗口全在 2027-02；
  ⑨`duration_days=14` → `end-start=13`；
  ⑩同一入参连续两次调用输出完全相等（确定性）。
  运行确认 Red（模块不存在）
- [x] 1.2 最小实现 `backend/app/services/date_window_service.py`：`_SEASON_MONTHS` +
  `suggest_date_windows(...)`（复用 `inspiration_service.DESTINATIONS` 的 `best_season` /
  `suggested_days`，不复制知识库）。运行 1.1 确认 Green
- [x] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_date_windows.py -q` 全绿

## 2. API 端点

- [x] 2.1 **失败测试**（API 段，追加到 `tests/test_date_windows.py`）：
  ①`GET /planner/date-windows?destination=三亚&duration_days=3` 200，形状 `{items,total}`，
  `items[].basis == "rule_based"`；②未登录 401；③`duration_days=30` → 422；
  ④`month=2026-13` → 422；⑤`limit=5` → 422；⑥端点不写库（调用前后 `trip`/`plan_task` 计数不变）。
  运行确认 Red（端点不存在）
- [x] 2.2 最小实现：`backend/app/api/v1/planner.py` 增 `GET /planner/date-windows` +
  `DateWindowOut` / `DateWindowListOut` schema（`month` 用正则校验）。运行 2.1 确认 Green
- [x] 2.3 后端全套回归：`.venv/bin/python -m pytest -q` 零失败

## 3. 前端 + i18n

- [x] 3.1 **失败测试** `frontend/src/utils/dateWindows.test.js`（vitest）：
  ①`windowRangeText({start,end}, fmt)` 生成「M月D日 – M月D日」且跨年时补年份；
  ②`seasonLabel(season, t)` 四态映射 + 未知季节回退原文；
  ③`pickWindowDefaults(items)` 返回第一项或 `null`（空列表不抛错）。
  运行 `cd frontend && npx vitest run src/utils/dateWindows.test.js` 确认 Red
- [x] 3.2 最小实现：`frontend/src/utils/dateWindows.js`、`frontend/src/api/modules/dateWindows.js`
  （`http.get('/planner/date-windows', { silent: true })`）、`views/PlanWizard.vue` 日期区
  「还没定日期」按钮 + 窗口弹层（点击预填 `start_date`/`end_date`，不提交）。
  运行 3.1 确认 Green
- [x] 3.3 构建与 i18n：`npm run build` + `npm run check:i18n` 通过（`dateWindow.*` zh/en 双侧齐）
- [x] 3.4 手动：选三亚 + 3 天 → 点「还没定日期」→ 3 个窗口渲染 → 「用这个」预填 → 手动改
  `end_date` → 提交成功；断网/接口失败时弹层显示降级文案且手填不受影响

## 4. 端到端与归档

- [ ] 4.1 真机：完整走一次「未定日期 → 建议窗口 → 规划成功」，确认 plan 的日期与所选窗口一致
- [ ] 4.2 全量回归：`cd backend && .venv/bin/python -m pytest -q` + `cd frontend && npm test && npm run build`
- [ ] 4.3 归档：`openspec archive flexible-date` + `docs/night-build-todo.md` 登记完成
