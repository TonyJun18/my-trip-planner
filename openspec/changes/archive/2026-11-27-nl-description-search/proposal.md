# Proposal

## Why

Expedia Group Fall 2026（2026-10-28 官宣，30+ 功能）在 Vrbo / Hotels.com 铺开 **Natural Language
Search**——用自然语言描述住宿需求（「海滩边的房子、厨房齐全、有户外聚会空间」）代替固定筛选框，
并明确为**群组规划场景**设计（2026-11-23 竞品分析 §一.2）；Highlights 把「一句话（或 2000 字符内
笔记/清单）→ 逐日行程、≤2 次追问、40 秒出稿」做成起点范式（11-23 §一.3）；
KAYAK Ask AI 的对话入口也是单 prompt 出逐日行程（11-23 §一.1）。

我们的规划入口是**结构化长表单**：目的地 / 双日期 / 人数 / 预算 / 偏好 chips / 饮食 / 节奏 /
主动提问——表达力强但起点摩擦高；六通道导入（note/screenshot/email/link/social + share_target）
解决的是「**贴已有内容**」，不是「用一句话说需求」。用户手里有一句话（「下个月想去成都吃三天，
预算三千，两个人，别太赶」）时，我们没有任何入口把它变成表单预填。

缺口一句话：缺「**自然语言描述 → 规划请求预填**」的规则解析层，不是缺「导入通道」也不是缺「LLM 对话」。

## What Changes

- **纯函数**：新增 `services/nl_plan_parse.py`——
  `parse_plan_description(text) -> {fields, recognized, missing, warnings, basis}`：
  - `destination`：先锚定 `inspiration_service.DESTINATIONS` 的 23 个目的地名（含「京都 · 大阪」
    这类复合名拆分），再退化为「X 市 / X 县 / X 岛 / X 山」后缀匹配；
  - `days`：「3 天 / 三天 / 五日游 / 一周」→ 1–14 整数（越界不猜，进 `missing`）；
  - `budget`：「预算 3000 / 人均 2k / 1.5 万」→ 数值（元），带币种符号只认 ¥/￥/元，其它进 `warnings`；
  - `travelers`：「2 人 / 3 位 / 一家三口 / 情侣 / 独自」→ 整数（只认显式表达与 3 条固定短语）；
  - `pace`：紧凑/赶一点 → compact；轻松/别太累/慢慢玩 → relaxed；其余不填；
  - `interests`：美食/博物馆/自然/夜景/亲子/购物/古镇/徒步 → 词表命中（≤6）；
  - `trip_type`：亲子/蜜月/商务/探亲 → 五选一；
  - 全程复用 `note_import._INJECTION_RE` 做敌意剥离（先按行剔除再解析），输入截断 1000 字；
  - 返回值 `recognized` / `missing` 明示哪些字段识别到、哪些没识别到，**绝不编造**，`basis="rule_based"`。
- **API**：`POST /planner/parse-description`（登录必需；`text` 1–1000 字，超长 422）——
  纯读取：不写库、不建行程、不调 LLM，只回预填建议。
- **前端**：`api/modules/planParse.js`；`views/PlanWizard.vue` 表头顶部折叠框「用一句话描述」
  （placeholder 给示例句）→「识别并预填」→ 把识别到的字段写进表单 + 显示「已识别：成都 / 3 天 /
  ¥3000 / 2 人」「未识别：日期，请手动选择」chips；**不自动提交**（用户确认后自己点「开始规划」）。
  i18n `nlParse.*` 约 12–14 键 ×2。
- **不做**：LLM 解析（编造 / 不可测 / 成本）；把该入口做成聊天式对话（`/chat` 已有）；
  自动提交规划；识别日期（日期交给 `flexible-date` 的建议窗口与用户手填）。

## Capabilities

### New Capabilities

- `nl-plan-parse`: 自然语言描述 → `PlanRequest` 字段预填的确定性规则解析（目的地/天数/预算/
  人数/节奏/兴趣/出行性质），带 `recognized` / `missing` / `basis=rule_based` 诚实标注，
  零 LLM、不写库、不自动提交。

### Modified Capabilities

- 无。`PlanRequest` 契约不变（预填只是前端写值）。

## Impact

- **后端**：新 `services/nl_plan_parse.py`、`api/v1/planner.py` 增 1 个 POST 端点、
  `schemas/plan_parse.py`（`PlanParseIn` / `PlanParseOut`）；复用 `note_import._INJECTION_RE` 与
  `inspiration_service.DESTINATIONS`，零新依赖、零新数据源。
- **测试**：`backend/tests/test_nl_plan_parse.py`（纯函数约 20 例，参数化中英文句式 + 敌意输入 +
  API 4 例）。
- **前端**：`api/modules/planParse.js`、`PlanWizard.vue` 折叠框 + 预填映射、i18n 约 13 键 ×2。
- **零破坏**：新端点；表单字段仍由用户确认提交；既有 `plan_submitted` 埋点时机不变。
