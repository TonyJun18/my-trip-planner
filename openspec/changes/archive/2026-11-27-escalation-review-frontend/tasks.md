# Tasks — escalation-review-frontend

> TDD 执行顺序：先失败测试（Red），再最小实现（Green），最后回归。前端单测用项目既有
> vitest（`frontend/src/utils/mapLinks.test.js` 为先例）；`npm test` = `vitest run`。
>
> **执行记录（2026-11-27，看板卡 `t_cca7586a`）**
> - 3.1 / 3.2（新增 `backend/tests/test_escalation_contract.py`）与 4.3（`openspec archive` +
>   `docs/night-build-todo.md` 登记）与本卡硬约束「不碰 `backend/**`、不动 `docs/**`、不 commit」
>   直接冲突 → 当时**未执行**，交由编排侧收口（理由与替代覆盖见卡内 comment）。
> - 其余条目全部完成。**注意**：`GET /trips/escalations` 的真实载荷是
>   `items[].quality.{reason,summary,issues,score}`（嵌套），且 reason 实际值为
>   `finalized / low_confidence / degraded`；前端按真实契约实现（`mapEscalationItem` 负责摊平），
>   `critic_failed` 仅作为兼容键保留。
>
> **2026-11-28 按后端实测校正（看板卡 `t_d760ca85`）**
> - 3.1 / 3.2 已由契约测试卡补做：`backend/tests/test_escalation_contract.py` 6 例全绿，
>   按**真实嵌套形状**锁定载荷，并显式断言 `reason` 只会是
>   `finalized / low_confidence / degraded`、**永不出现 `critic_failed`**。
> - 本文件里原先「扁平载荷」「`critic_failed` 当作真实枚举」的表述已按实测改正（见各条）。
> - 4.3 仍待编排侧执行（归档 + `docs/night-build-todo.md` 登记）。

## 1. 纯函数 `utils/escalationView.js`

- [x] 1.1 **失败测试** `frontend/src/utils/escalationView.test.js`（vitest）：
  ①`escalationReasonLabel(reason, t)` 对真实三值 `finalized` / `low_confidence` / `degraded`
  分别返回对应 i18n 文案（t 用桩函数）；`critic_failed` 仅作**兼容键**（后端不产出）也要求有映射
  ——「2026-11-28 按后端实测校正」：原文把 `critic_failed` 与另两值并列为真实来源，且漏了
  `low_confidence`；
  ②未知 reason `'weird'` 返回原文 `'weird'`（不返回空串、不返回「未知」以外的猜测）；
  ③`escalationIssueLines(item, 5)` 截断超过 5 条的 issues、空 issues 返回 `[]`、`issues` 缺失不抛错；
  ④`filterEscalations(items, { reason: 'degraded' })` 只返回 degraded；
  ⑤`filterEscalations(items, { reason: 'nope' })` 返回 `[]`（不得回退全量）；
  ⑥无 `reason` 参数时返回全部（保持原顺序）。
  运行 `cd frontend && npx vitest run src/utils/escalationView.test.js` 确认 Red（模块不存在）
- [x] 1.2 最小实现 `frontend/src/utils/escalationView.js`：三个纯函数 + `KNOWN_ESCALATION_REASONS`
  常量（真实三值 `finalized` / `low_confidence` / `degraded` + 兼容键 `critic_failed`）。
  「2026-11-28 按后端实测校正」：原文写成三值 `finalized` / `critic_failed` / `degraded`，
  既把 `critic_failed` 当真实值又漏了 `low_confidence`。运行 1.1 确认 Green
- [x] 1.3 专项回归：`cd frontend && npx vitest run src/utils/escalationView.test.js -q` 全绿

## 2. API 封装与列表徽标

- [x] 2.1 **失败测试**：`frontend/src/utils/escalationView.test.js` 增用例——`mapEscalationItem(raw)`
  （新增纯函数）对缺 `score`/`issues` 的原始项返回 `{ score: null, issues: [] }` 而非 `undefined`，
  且保留 `trip_id/title/reason/summary` 原值。运行确认 Red
- [x] 2.2 最小实现：`frontend/src/api/modules/escalations.js`（`listEscalations({offset,limit})`
  走 `http.get('/trips/escalations')`，沿用 `silent` 约定）+ `mapEscalationItem` 实现；
  `views/TripListView.vue` 行程卡增「需复核」徽标（`v-if="trip.escalated"`，无字段不渲染）。
  运行 2.1 确认 Green
- [x] 2.3 前端构建与 i18n：`cd frontend && npm run build` 通过；`npm run check:i18n` 通过
  （`escalation.badge` / `escalation.reason.*` 等键 zh/en 双侧齐）

## 3. 详情页提示条 + 评审队列页

- [x] 3.1 **失败测试** `backend/tests/test_escalation_contract.py`（契约回归，锁前端依赖的载荷）：
  ①`GET /trips/escalations` 200 时 `items[]` 含 `trip_id/title/destination`，且
  `reason/summary/issues/score` 嵌在 **`items[].quality`** 下（真实形状，不是扁平行）；
  ②`total` 为 int 且 `len(issues) <= 5`；③未登录 401；④`GET /trips` 的每一 `TripOut` 含
  `escalated` 布尔；⑤escalated 行程的 `reason` 落在真实枚举
  `{finalized, low_confidence, degraded}` 且**不得出现 `critic_failed`**；⑥空队列 → `{items: [], total: 0}`。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_escalation_contract.py -x`——**字段齐全
  则本步直接 Green（属回归锁定，不是新实现，须在 PR 说明）**；任一字段缺失即 Red。
  **已执行（2026-11-28 契约测试卡 `t_d760ca85`）：6 例全绿（2.56s），后端零改动。**
  「2026-11-28 按后端实测校正」：原文 ① 把载荷写成扁平 `items[].reason/summary/issues/score`，
  实际是 `items[].quality.{reason,summary,issues,score}`（`schemas/escalation.py:9-28`）。
- [x] 3.2 最小实现（仅当 3.1 Red 才产生后端改动；否则本步无代码）：缺字段时补 `EscalationOut`/`TripOut` 序列化
  **已执行（2026-11-28）：3.1 全绿，后端零改动，本步无代码产出。**
- [x] 3.3 `components/trip-detail/EscalationNotice.vue`（reason/summary/issues≤5/score/basis/
  只读说明）+ `TripDetailView.vue` 挂载（质检卡之后、`exportEl` 之外）+ 自带 `@media print` 隐藏；
  `views/EscalationsView.vue` + 路由 `/escalations`（登录守卫）+ `App.vue` 用户菜单入口。
  验证：`cd frontend && npm run build` 通过 + `npm run check:i18n` 通过
- [x] 3.4 手动三态：①escalated 行程详情显示提示条且不进 PDF（导出后目视确认）；
  ②列表徽标只出现在 escalated 行程；③`/escalations` 空态与有数据两态正确

## 4. 端到端验证与归档

- [x] 4.1 真机：用一个 `passed=false` 的行程（或临时 monkeypatch Critic 失败）走通
  「列表徽标 → 详情提示条 → 队列页」三入口；未登录访问 `/escalations` 跳登录
- [x] 4.2 全量回归：`cd backend && .venv/bin/python -m pytest -q` 零失败；
  `cd frontend && npm test` + `npm run build` 通过
- [ ] 4.3 归档：全部 tracked 完成后 `openspec archive escalation-review-frontend`，
  并在 `docs/night-build-todo.md` 登记完成
  **【未执行】硬约束「不动 `docs/**`、不 git commit / 不切分支」——归档与登记由编排侧执行。**
