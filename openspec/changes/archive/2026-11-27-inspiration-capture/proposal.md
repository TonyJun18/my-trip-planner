# Proposal

## Why

Mindtrip 2026-11-12 把「灵感捕获」做成应用内标配：**直接在 App 里分享文章 / IG / TikTok /
YouTube / Google Pin 图并自动分类，随时随地收集旅行灵感**（品橙旅游 via 腾讯新闻 11-12，
2026-11-27 竞品分析 §一.3）。我们的输入侧已有六通道（note / screenshot / email / link /
social + PWA share_target），但语义全部是**「解析 → 候选 → 勾选并入某条行程」**（trip-first）：
没有「先囤着、慢慢规划」的持久化容器。

已有的 collect-first 底座只到**地点级**：`FavoriteSpot`（`models/trip.py:256`，
user + name_key 唯一，`POST /favorite-spots/batch` / GET / DELETE，2026-11-10 落地）。它的字段是
`name/stop_type/lat/lng/description/source_platform/source_snippet`——**没有 url、没有正文、
没有分类标签**，装不下「一篇攻略 / 一段文字 / 一个视频链接」。也就是说：用户看到一篇
小红书攻略、一条 Reels、一段聊天里复制的地点清单，**现在只能立刻解析并入行程，或者丢掉**。

缺口：缺的是「内容级收集箱」，不是「更多导入通道」（2026-11-27 §三 G1 判重结论）。

## What Changes

- **后端模型**：新增 `models/content_clip.py` → `content_clips` 表（`id` / `user_id` /
  `kind` ∈ {link, text, note} / `title` / `body`(≤4000) / `url`(≤1000) / `source_platform`
  / `tags`(JSON 数组，规则标签) / `dedup_key` / `imported_count` / `created_at`，
  `UniqueConstraint(user_id, dedup_key)` 幂等）。alembic 迁移（**防御式幂等**：`has_table` 先查后建，
  down_revision = 落地时的 `alembic heads`，当前为 `b2c3d4e5f6a8`）。
- **纯函数**：`services/content_clip_service.py`——
  `normalize_capture_url(url)`（去 utm_* / 去尾斜杠 / 小写 host）、
  `capture_dedup_key(kind, url, body)`（URL 优先归一化；否则取正文前 200 字归一化 + sha256 前 16 位）、
  `classify_capture_tags(text)`（规则词表：美食/景点/住宿/交通/夜生活/购物，零 LLM）、
  `parse_clips_to_candidates(clips)`（复用 `note_import.parse_note` / `social_import.parse_social`
  纯解析，**只读不落库**；`kind=link` 且无正文 → 返回 `needs_paste` 诚实状态，不猜）。
- **API**：`api/v1/capture_clips.py`——`POST /capture/clips`（幂等：重复提交返回
  `created=false`）、`GET /capture/clips?tag=&offset=&limit=`、`DELETE /capture/clips/{clip_id}`
  （越权 404）、`POST /capture/clips/parse`（body: `clip_ids[]` → 候选 + `needs_paste` 清单，
  **绝不写库、绝不自动建行程**）。路由注册在 `trips_crud` 之前（沿用仓库防吞约定）。
- **前端**：`api/modules/capture.js` 封装；`views/FavoritesView.vue` 增「灵感收集箱」区块
  （与「收藏行程」「收集箱（地点）」并列）：新增条目表单（链接 / 正文 + 可选标题）、
  标签 chips 筛选、删除、空态；`components/ImportDialog.vue` 增「从收集箱导入」入口
  （选中 clips → `/capture/clips/parse` → 候选进既有勾选区 → 勾选后并入行程，复用现有候选渲染）。
  i18n `capture.*` 约 16–18 键 ×2。
- **不做**：抓取 URL 页面正文（反爬 / SSRF / 抓取成本，见 design 被否 A）；LLM 自动分类与摘要
  （零 LLM 口径）；自动把收集内容变成行程（必须用户勾选）；把内容级字段塞进 `favorite_spots`
  （语义污染，见 design 被否 B）。

## Capabilities

### New Capabilities

- `inspiration-capture`: 内容级灵感收集箱——链接/文本片段先囤积（幂等去重 + 规则标签），
  规划时一次性解析为站点候选供勾选；零凭证零 LLM，link 类无正文时诚实返回 `needs_paste`。

### Modified Capabilities

- 无。`favorite-spots`（地点级收集箱）保持不动，两者并存：地点进「收集箱」，内容进「灵感收集箱」。

## Impact

- **后端**：新 `models/content_clip.py`、`services/content_clip_service.py`、
  `api/v1/capture_clips.py`、`schemas/capture.py`、1 个 alembic 迁移；`api/v1/__init__.py` 与
  `models/__init__.py` 注册各 1 行。
- **测试**：`tests/test_capture_clips.py`（纯函数 + 服务层 + API，约 18–22 例）；`conftest.py`
  TRUNCATE 清单需加 `content_clips`（否则跨测试脏数据）。零破坏（新表新端点）。
- **前端**：`api/modules/capture.js`、`FavoritesView.vue`、`ImportDialog.vue`、i18n 约 17 键 ×2。
- **零新依赖**（纯 stdlib + 既有 FastAPI/SQLAlchemy/vue）。
