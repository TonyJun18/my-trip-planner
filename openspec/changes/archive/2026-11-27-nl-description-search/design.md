# Design

## Context

既有资产（逐条核验在案）：

- `backend/app/services/note_import.py:53` `_INJECTION_RE`——敌意输入剥离（「忽略以上内容」/
  角色扮演 / system prompt / 注入 等特征），`parse_note(text)` 是纯规则管线（`MAX_TEXT_LENGTH=20000`、
  `MAX_CANDIDATES=50`），`NoteStopCandidate.dedup_key` 给出本仓库「归一化去重键」范式。
- `backend/app/services/inspiration_service.py:46` `DESTINATIONS`——23 个目的地的
  `name` / `tags` / `best_season` / `budget_tier` / `suggested_days` 知识库（纯规则、零凭证）。
- `backend/app/schemas/agent.py:48` `PlanRequest`——目标字段清单：
  `destination` / `departure` / `trip_type` / `start_date` / `end_date` / `travelers` / `budget` /
  `preferences` / `dietary` / `questions` / `pace` / `cities` / `open_slots`。
- `frontend/src/views/PlanWizard.vue`——表单内部存 key（`trip_type` / `pace` / `preferences`），
  提交时映射为稳定中文契约值；`qaDefs` / `qaAnswers` 承载主动提问。
- `backend/app/api/v1/planner.py`——规划提交端点所在 router（新端点同文件）。

缺口：没有任何「一句话 → 表单字段」的解析层（`grep -ri "parse_description\|nl_parse"`
零命中）。

硬边界：零 LLM / 不写库 / 不自动提交 / 只认显式表达（不猜） / 敌意输入按数据剥离。

## Goals / Non-Goals

- **Goals**：①把口语化句子里的目的地/天数/预算/人数/节奏/兴趣/性质识别成字段；
  ②明示 `recognized` / `missing`，让用户知道还要补什么；③敌意输入安全；④可单测（参数化句式）。
- **Non-Goals**：日期解析（交给 `flexible-date` 与用户）；LLM 兜底；多轮追问（`/chat` 已有）；
  自动提交；跨语言（zh/en 句式规则各一套即可，不做 7 语种）。

## Decisions

### D1. 规则解析（纯函数），LLM 明确不做

一句话里的字段都是封闭集合（城市 ∈ 知识库 + 后缀模式、天数 ∈ 数字 + 中文数字、
预算 ∈ 数字 + 单位、人数 ∈ 数字 + 量词 + 3 条固定短语、节奏/兴趣/性质 ∈ 词表），
规则可覆盖绝大多数表达且**可断言**。LLM 解析会引入编造（用户没说的预算被「合理推断」出来）
与成本，且与「确定性规则优先于 LLM」的工程约定冲突。

### D2. 只填能确定的，其余进 `missing`

`recognized` 形如 `{"destination": "成都", "days": 3, "budget": 3000, "travelers": 2}`；
`missing` 是未识别字段名列表（本 change 恒含 `start_date` / `end_date`，因为日期不解析）。
前端把 `missing` 渲染成「还需你选：日期」，避免用户以为表单已经完整。

### D3. 目的地识别两道闸门

1. 先锚定 `DESTINATIONS[].name`（精确 + 别名拆分：「京都 · 大阪」拆成 `京都` / `大阪`，
   命中后取知识库原名保证与 `inspiration` 一致）；
2. 再退化到后缀匹配（`X市|X县|X岛|X山|X古镇`），命中后取匹配串原文。
两道都不命中 → 不填 `destination`（进 `missing`），**绝不猜**「他大概想去南方」。

### D4. 数字与中文数字统一，越界不猜

`_CN_NUM = {一:1,...,十:10}`；天数 1–14、预算 0–200000、人数 1–20 之外的值一律丢弃进
`warnings`（例如「100 天」不填 14，也不悄悄截断）。货币符号只认 ¥/￥/元；`$`/`€` 进 `warnings`
（本仓库默认 CNY，跨币种属记账侧能力，不在预填范围）。

### D5. 敌意剥离复用 `note_import._INJECTION_RE`

先按行剔除命中行，再解析；输入截断 1000 字（超长 API 层 422）。返回值只含白名单字段，
外部文本绝不进入提示词（本 change 甚至不调 LLM，风险面仅剩字段污染）。

## 备选方案与被否理由

### 被否 A：LLM 解析（DeepSeek 一句话 → JSON 字段）

否决理由：①编造风险最高（用户没说的预算/人数会被「补全」），而这是**起点输入**，错一处
后面全程跑偏；②不可单测、不可复现，回归无法断言；③多一次 token 成本（quota 软提示之外的新开销）。
若将来做，必须是「LLM 只提候选 + 规则校验 + 用户确认」且标注 `basis=llm`——作为独立 change。

### 被否 B：复用 `note_import` / `social_import` 管线做「一句话解析」

否决理由：那两个管线的输出是**站点候选**（`NoteStopCandidate`：地点名 + 类型 + 时长），
目标是「并入行程」；本需求输出的是**请求字段**（天数/预算/人数/节奏），语义与结构都不同。
复用只会让两边都变形（例如把「3 天」当成一个地点名）。

### 被否 C：解析成功后直接提交规划

否决理由：预填是「帮你少打字」，不是「替你决定」。误识别（例如把「预算三千」识别成 3000 人）
若直接开跑会产生一次完整失败规划与 token 浪费；且用户失去检查机会，与两阶段 HITL 的
既有交互哲学（`trip_edit_tool` 预览 → 确认）不一致。

### 被否 D：前端正则解析（不落后端）

否决理由：①无法单测（无 vue-test-utils，只能靠手点）；②规则需要与 `PlanRequest` 的
schema 校验同口径（天数 1–14、预算 ≥0、人数 ≥1），放后端可以复用 pydantic 边界并统一
维护；③未来 `/chat` 或其他入口也要用同一解析器。
