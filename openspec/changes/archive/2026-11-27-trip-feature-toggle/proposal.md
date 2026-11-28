# Proposal

## Why

TREK 5.2.0（开源自托管标杆，2026-11-23 发布）把 **per-trip addons** 做成标配：
「trip owner 按行程逐个开关 Lists / Costs / Documents / Collab / Road trip / Tours」
（GitHub release v5.2.0，2026-11-26 竞品分析 §一.2 / §三 G3）。

我们的功能是**全量暴露**的：一趟行程的详情页固定带着费用与分摊（`ExpensePanel`）、
预订台账（`BookingPanel`）、协作与分享（`share_token` / `edit_token` / 投票）、
行后故事卡（`StoryCardGenerator` / `PassportPanel`）——没有「只要行程」的形态。
`grep` 全仓无 per-trip 开关（11-26 §五 核验在案）。

对自托管 / 隐私敏感用户这是真问题：想用行程但不想让财务模块出现在屏幕上、不想让协作入口存在、
不想被同伴看到费用；现在的唯一做法是「别用这个模块」，而模块照样占位、入口照样可点。
功能面还在膨胀（frames 市集 11-14、servicing 通勤/入住/折扣、capture 收集箱、多币种记账），
不收口只会越来越重。

缺口一句话：缺的是「**按行程的模块开关**」，不是「全站 feature flag」（后者已有，语义不同）。

## What Changes

- **模型 / 迁移**：`Trip` 增 `settings: Mapped[dict | None] = mapped_column(JSON, nullable=True)`
  （可空 JSONB，老行程 NULL = 全部默认开启）；alembic 迁移 `add_trip_settings`
  （**防御式幂等**：`has_column` 先查后加，down_revision = 落地时 `alembic heads`，当前 `b2c3d4e5f6a8`）。
- **纯函数**：`services/trip_settings_service.py`——
  `normalize_settings(raw)`（白名单 4 键 `expenses|bookings|collab|story`，缺省 true，未知键丢弃并计入
  `ignored`）、`merge_settings(current, patch)`（浅合并）、`is_enabled(settings, key)`。
- **API**：`GET /trips/{id}/settings`（owner，返回生效值 + `defaults_applied` 标记）、
  `PUT /trips/{id}/settings`（owner，部分更新，白名单外键 422）。**协作开关的后端语义**：
  `collab=false` 时 `POST /trips/{id}/share` 与「开放受邀编辑」SHALL 返回 409 + 明确文案
  （不静默失败）；**已签发**的分享/编辑令牌不自动吊销（文档与 UI 明说，owner 可去分享设置撤销）。
- **前端**：`components/trip-detail/TripSettingsPanel.vue`（4 个开关 + 说明文案）挂在
  「更多 / 工具」入口；`TripDetailView.vue` 按开关隐藏 `ExpensePanel` / `BookingPanel` /
  协作入口（分享按钮、投票区）/ `StoryCardGenerator`+`PassportPanel`；`ShareView` 只读侧
  同样按开关隐藏（同伴看到的形态与 owner 一致）。i18n `tripSettings.*` 约 16 键 ×2。
- **不做**：删除或归档被关闭模块的数据（开关只影响展示与入口）；自动吊销已发链接；
  多租户/组织级策略；把开关做成权限（不是 RBAC）；按开关改排程或质检。

## Capabilities

### New Capabilities

- `trip-feature-toggle`: 按行程的模块开关（expenses / bookings / collab / story）——
  白名单键 + 缺省全开 + 数据不删；`collab=false` 时后端拒绝签发新分享/编辑令牌（409），
  已签发令牌需 owner 主动撤销；owner 与同伴视角一致。

### Modified Capabilities

- `collab`（既有分享/受邀编辑能力）：签发入口增加「协作开关关闭 → 409」的前置判断，
  既有令牌与只读消费行为不变。

## Impact

- **后端**：`models/trip.py`（+1 列）、`services/trip_settings_service.py`、`api/v1/trips_crud.py`
  或新 `api/v1/trip_settings.py`（端点注册在 `/{trip_id}` 之后但路径更具体，需按仓库约定放置）、
  `schemas/trip_settings.py`、`api/v1/trips_share.py`（签发前置 409）、1 个 alembic 迁移。
- **测试**：`backend/tests/test_trip_settings.py`（纯函数 + 服务 + API + 签发 409，约 14–18 例）；
  `conftest` 无需改（复用 trips 表，新列随建表）。
- **前端**：`TripSettingsPanel.vue`、`TripDetailView.vue`、`ShareView.vue`、`api/modules/tripSettings.js`、
  i18n 约 16 键 ×2。
- **零破坏**：老行程 `settings=NULL` → 全开（既有一切行为不变）；`collab` 关闭是新增前置分支，
  既有签发流程在开关全开时路径完全一致。
