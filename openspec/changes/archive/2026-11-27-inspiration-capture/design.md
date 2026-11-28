# Design

## Context

既有资产（逐条核验在案）：

- `backend/app/models/trip.py:256` `FavoriteSpot`——地点级收集箱（`name` / `name_key` /
  `stop_type` / `lat` / `lng` / `description` / `estimated_cost` / `source_platform` /
  `source_snippet`，`uq_favorite_spots_user_name`）。**无 url / 正文 / 标签**。
- `backend/app/api/v1/trips_favorite_spots.py` + `services/favorite_spots_service.py` +
  `favorite_spots_route_service.py`——批量收藏（≤50，幂等 `collected/skipped`）、列表、删除、
  一键成路线；`schemas/favorite_spots.py` 给出仓库的收藏类载荷形状（白名单字段）。
- `backend/app/services/note_import.py:68` `NoteStopCandidate`（name/stop_type/description/
  estimated_cost/estimated_duration_minutes/source_lines/dedup_key）与 `_INJECTION_RE` 敌意剥离；
  `social_import.parse_social` 同构。
- `backend/app/services/link_import.py`——会**抓取** URL（stdlib urllib + SSRF 防护）并只取
  og:title/description；`frontend/src/components/ImportDialog.vue` 已有候选勾选区与五个 Tab。
- alembic head = `b2c3d4e5f6a8`（2026-11-27 实测 `.venv/bin/python -m alembic heads`）。

缺口：Mindtrip 式「内容级收集（文章/视频/Pin + 分类）」无对应表与端点；现有 collect-first 只到地点。

硬边界：零凭证 / 零 LLM / 不抓第三方页面 / 外部内容只作数据（防注入）/ 绝不自动建行程。

## Goals / Non-Goals

- **Goals**：①内容（链接 / 正文）可持久囤积并幂等去重；②规则标签分类；③规划时一次性解析为
  候选供勾选；④link 类无正文时诚实说「需要贴正文」而不是猜。
- **Non-Goals**：抓取页面正文；视频解析（Reels/TikTok，零凭证不做）；LLM 分类与摘要；
  自动并入行程；富媒体（图片二进制存储，超出现有存储边界）；跨设备同步以外的新基础设施。

## Decisions

### D1. 独立表 `content_clips`，不复用 `favorite_spots`

两个实体语义不同：地点级是「一个可排程的站点」（有 stop_type/坐标/时长，能直接进排程），
内容级是「一段还没解析的素材」（有 url/正文/标签，不能排程）。混表会让 `name_key` 唯一约束
失去意义（同名内容条目会互相挤掉），也会让 `favorite_spots_route_service` 的「一键成路线」
读到不可排程的行。两表并存、各自幂等键。

### D2. 幂等键 `dedup_key`：URL 归一化优先，正文摘要兜底

- `kind=link`：`normalize_capture_url`（去 `utm_*`/`fbclid`/`gclid` 查询参数、去尾斜杠、host 小写）
  后取字符串做 key；
- `kind=text|note`：正文取前 200 字，去空白 + 小写 + sha256 前 16 位；
- 唯一约束 `(user_id, dedup_key)` → 重复提交返回 `created=false`（与 favorite-spots
  的 `collected/skipped` 报告同风格，不报错）。

### D3. `parse` 只读解析，`link` 类无正文时返回 `needs_paste`

`POST /capture/clips/parse` 输入 `clip_ids`，输出：
`{ candidates: [{name, stop_type, description, source_clip_id, dedup_key}], needs_paste: [{clip_id, url}], skipped: [...] }`。
- `kind=note|text` → `note_import.parse_note` / `social_import.parse_social` 纯解析（复用
  `_INJECTION_RE` 敌意剥离）；
- `kind=link`：若 `body` 非空 → 对 body 解析；若只有 url → 进 `needs_paste`（提示用户把正文贴进来），
  **不发起任何网络请求**（与 `link_import` 的抓取路径显式区分，避免反爬/SSRF 面）。
- 端点不写库、不建行程：候选交给前端勾选，落库仍走既有 `/trips/{id}/...` 通道。

### D4. 规则标签，零 LLM

`classify_capture_tags(text)` 用关键词表（美食：吃/餐厅/小吃/咖啡/夜市…；景点：景点/公园/博物馆/
寺…；住宿：酒店/民宿/青旅…；交通：高铁/航班/租车…；夜生活；购物）→ 最多 3 个标签 + 永远含
`uncategorized` 兜底。可单测、可审计、零成本；LLM 分类明确不做（编造标签会污染筛选）。

### D5. 迁移防御式幂等 + conftest TRUNCATE

本仓库踩过 `create_all` 先建表导致 `DuplicateTable`（`c2d4e6f8a0b2` 事故），迁移必须
`has_table` / `get_indexes` 先查后建；`backend/tests/conftest.py` 的 TRUNCATE 清单要加
`content_clips`，否则跨测试命中脏快照（`flight_deal_snapshots` 同款坑）。

## 备选方案与被否理由

### 被否 A：给 `capture` 加「抓页面正文」能力（复用 `link_import` 抓取）

否决理由：①小红书 / IG / TikTok 分享页反爬大概率挡（10-23/10-27 评估已记录，`link_import`
只对公开可读页有效）；②抓取引入 SSRF 面与外部依赖稳定性；③抓取成功也无法可靠结构化
（`link_import` 只拿 og:title/description）。因此收集箱只存「用户给的文本/链接」，
解析时**不联网**，把「贴正文」做成交互提示（`needs_paste`）——诚实且零风险。

### 被否 B：扩展 `favorite_spots` 表加 `url` / `body` / `tags` 列

否决理由：`favorite_spots` 的行会进「一键成路线」（`favorite_spots_route_service`），
内容条目没有 stop_type/坐标/时长，会污染排程输入；且 `(user_id, name_key)` 唯一约束下
同名内容条目会互相吞掉。语义与约束都不匹配，独立表更干净。

### 被否 C：不做持久化，每次导入时临时粘一段

否决理由：这正是当前形态（六通道导入都是 trip-first 一次性解析）。Mindtrip 的差异化在于
「随时随地收集、之后一次性筛选」——没有持久化就没有「先囤后规划」，本项等于不做。

### 被否 D：LLM 自动摘要 + 自动分类 + 自动生成候选

否决理由：违反仓库「确定性规则优先于 LLM」与「诚实口径」两条工程约定：标签错配会污染
筛选，摘要编造会误导勾选；且增加每次收集的 token 成本（quota 软提示之外的新开销）。
