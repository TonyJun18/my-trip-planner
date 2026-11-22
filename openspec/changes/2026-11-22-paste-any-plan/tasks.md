# Tasks — paste-any-plan

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 解析纯函数（parse_pasted_plan）

- [ ] 1.1 **失败测试** `backend/tests/test_paste_plan.py`：
  ①多日骨架：`Day 1 / Day 2` 分段 + 时间前缀 + 地点行 → `{days:[{day_number, stops}]}` 按天分组；
  ②中文天标记：`第1天 / 第一天 / D1 / 次日` 同识别；
  ③时间前缀：`09:00 / 9am / 上午 / 下午` 提取到 time；纯地点行（无时间）→ time=None；
  ④英文地点行：`Visit the West Lake`（动词前缀剥离 + 英文地名收尾词）→ name=West Lake；
  ⑤敌意输入：注入 HTML/脚本 → `_INJECTION_RE` 剥离（与 note_import 同款）；
  ⑥无天标记 → 单日归并；unknown_lines 单列候选；
  ⑦超长文本（>10k chars）→ 422（端点层）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_paste_plan.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/paste_plan_service.py`——`parse_pasted_plan(text)`（敌意剥离 + 天标记 + 行分类 + 类型推断复用）。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_paste_plan.py -q` 全绿

## 2. API 端点（parse，不落库）

- [ ] 2.1 **失败测试**（API 层）：`POST /trips/paste-plan/parse` 已登录 → 200 候选骨架；未登录 401；超长 422；恶意注入文本 → 剥离后正常返回（敌意输入处理）。
  运行确认 Red
- [ ] 2.2 最小实现：`api/v1/paste_plan.py` 路由（登录必需，先于 trips 注册防吞）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 前端「粘贴已有行程」Tab

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（pastePlanTitle、parseHint、dayGroupLabel、unknownLinesLabel、mergeIntoPrefill 等约 8–10 键），`npm run check:i18n` 通过
- [ ] 3.2 `api/modules/discovery.js` 封装 `parsePastedPlan`；ImportDialog 增「粘贴已有行程」Tab（textarea + 解析 → 按天分组候选 checkbox 默认全选 → 勾选「并入预填」跳 PlanWizard 预填 stops 骨架 / 「创建草稿行程」）。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：粘贴一段 Day1/Day2 计划 → 按天分组候选呈现；勾选并入 → PlanWizard 预填；unknown_lines 单列可见

## 4. 端到端验证

- [ ] 4.1 真机：粘贴真实多日攻略（含时间前缀）→ 解析正确、勾选并入预填；注入文本被剥离；不落库（无行程副作用）
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive paste-any-plan` + `docs/night-build-todo.md` 登记完成项