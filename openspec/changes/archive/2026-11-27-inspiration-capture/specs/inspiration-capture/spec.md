# inspiration-capture Specification

## Purpose

给输入侧补「内容级收集箱」：用户把还没定行程的攻略链接 / 文字片段先囤起来（幂等去重 +
规则标签），规划时一次性解析成站点候选供勾选。零凭证、零 LLM、解析不联网；
链接类没有正文时诚实返回「需要贴正文」，不猜测、不自动建行程。

## ADDED Requirements

### Requirement: 收集内容（幂等）

系统 SHALL 提供 `POST /capture/clips`：接受 `kind` ∈ {link, text, note}、`title`、
`body`（≤4000 字）、`url`（≤1000 字，kind=link 时必填）；按 `dedup_key`
（URL 归一化优先，否则正文前 200 字归一化 + sha256）与 `(user_id, dedup_key)` 唯一约束幂等：
同一用户重复提交相同内容 SHALL 返回 `created=false` 与既有条目，不得报错、不得产生第二行。

#### Scenario: 重复收集同一链接

- **WHEN** 用户两次提交同一篇攻略链接（第二次仅 `utm_source` 不同）
- **THEN** 第二次返回 `created=false`，数据库仍只有一行，`total` 不变

#### Scenario: 超长正文被拒

- **WHEN** 提交 `body` 长度 5000 的条目
- **THEN** 返回 422（字段校验），不入库

### Requirement: 收集箱列表与删除

系统 SHALL 提供 `GET /capture/clips`（按 `created_at` 倒序、支持 `tag` 筛选、`offset/limit`
分页、owner 隔离）与 `DELETE /capture/clips/{clip_id}`（他人或不存在的 id 返回 404）。
每条 SHALL 返回 `tags`（规则标签，最多 3 个 + `uncategorized` 兜底）与 `imported_count`。

#### Scenario: 按标签筛选

- **WHEN** 用户请求 `GET /capture/clips?tag=food`
- **THEN** 只返回 tags 含 `food` 的自己条目

#### Scenario: 越权删除

- **WHEN** 用户 A 删除用户 B 的 clip id
- **THEN** 返回 404，B 的条目不变

### Requirement: 从收集箱解析为候选（只读）

系统 SHALL 提供 `POST /capture/clips/parse`（body: `clip_ids[]`），返回
`candidates` / `needs_paste` / `skipped` 三段：
- `kind=note|text`（或 kind=link 且 `body` 非空）SHALL 复用 `note_import` / `social_import`
  纯解析得到站点候选（复用 `_INJECTION_RE` 敌意剥离）；
- `kind=link` 且无 `body` SHALL 进 `needs_paste`（附 `clip_id` 与 `url`），不得猜测地点；
- 端点 SHALL NOT 写库、不得创建行程、不得发起任何网络请求；
- 他人的 clip id SHALL 进 `skipped`，不泄露内容。

#### Scenario: 文本条目解析出候选

- **WHEN** 用户对一条含「宽窄巷子、人民公园」的 text 条目调用 parse
- **THEN** 返回 2 条 candidates，且数据库中没有任何新行程或新地点行

#### Scenario: 纯链接条目不猜

- **WHEN** 用户对一条只有 url、没有正文的 link 条目调用 parse
- **THEN** 返回 `needs_paste` 含该 `clip_id`，`candidates` 为空

### Requirement: 标签规则与隐私边界

标签 SHALL 由规则词表生成（`classify_capture_tags`，零 LLM，最多 3 个 + `uncategorized`）；
系统 SHALL NOT 抓取用户提交的 URL（收集与解析两步均不联网）；外部内容 SHALL 只作为结构化
字段（schema 白名单），不得进入提示词或指令通道。

#### Scenario: 无关键词条目

- **WHEN** 提交正文「下次记得问问朋友」
- **THEN** 该条目 tags 为 `["uncategorized"]`
