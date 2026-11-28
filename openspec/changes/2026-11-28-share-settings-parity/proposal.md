# Proposal — share-settings-parity

## Why

per-trip 模块开关（`trips.settings`，白名单四键 `expenses|bookings|collab|story`）已在
trip-feature-toggle 落地，并对**所有者视角**生效：`GET/PUT /api/v1/trips/{id}/settings`
（`backend/app/api/v1/trips_settings.py`）、`services/trip_settings_service.py:68`
`normalize_settings`（缺省全开）、`collab=false` 时签发端点 409 `collab_disabled`
（`services/trip_settings_service.py:163-174`）。

但**分享视角没有拿到这份开关**：

- `TripOut`（`backend/app/schemas/trip.py:115-137`）无 `settings` 字段；
- `SharedTripOut`（`backend/app/schemas/share.py:157-164`）只加 `budget_summary`，同样无 `settings`；
- 免登录分享页也没有 settings 端点可查。

后果：所有者关掉「费用」后，**分享出去的同伴页仍然显示费用台账 / 预算汇总**；关掉「协作」后，
同伴页仍显示投票区与评论区（`frontend/src/views/ShareView.vue:178-184` 只能写成
「`trip.settings` 缺失时一律视为全开」的防御式接线，恒为 true）。开关在同伴视角失效，
等于 trip-feature-toggle 的跨视角一致性没有达成——这是**真实产品缺口**，不是重构偏好。

上一张卡（前端 trip-feature-toggle §4）实测确认了这一点并把风险留在
`utils/tripSettings.js` 头注释与 ShareView 行内注释里。

## What Changes

- `TripOut` 与 `SharedTripOut` 增加 **只读派生字段** `settings: dict[str, bool]`
  （完整四键，缺省全开），由 `normalize_settings` 的同一套语义产出 → 所有者详情页与
  同伴分享页**口径一致**（不允许一边有默认值一边没有）。
- 「费用」关闭时，分享页不再渲染预算/费用块（`ShareView.vue` 用 `hiddenModules` 过滤）。
- 「协作」关闭时沿用现有 `collabVisible` 行为（本轮把「防御式接线」改成「依赖真实字段」）。
- 建立 OpenSpec 规格 `share-settings-parity`，把「既有分享链接在开关变化后如何表现」写成
  明文契约：**开关变化不吊销既有令牌，链接照旧可读，内容按最新开关渲染**（复用 trip-feature-toggle
  design D2 的既有产品决定，不新增吊销语义）。

## Non-Goals

- 不重做权限模型：不改令牌签发/校验语义（`ShareToken` / `edit_token` / 访问密码 / gate 全不动）。
- 不吊销既有链接：`collab=false` 只影响新签发（已有行为），本轮不引入自动吊销。
- 不新增免登录 settings 端点：开关随行程详情一起下发，避免多一次往返与新的越权面。
- 不做缓存/ETag 专项优化；不改 `export` 脱敏、不改排程/质检/预算计算。
- 不动 `docs/**` 与 `docs/night-build-todo.md`（登记由编排侧做）。

## Capabilities

### New Capabilities

- `share-settings-parity`: 分享视角与所有者视角的 per-trip 模块开关一致性（只读派生字段
  + 分享页按隐藏模块渲染 + 既有链接不失效）。

### Modified Capabilities

<!-- 无：trip-feature-toggle 的既有 spec 语义不变，本轮只补「谁能读到这份设置」这一层 -->

## Impact

- **后端**：`backend/app/schemas/trip.py`（`TripOut.settings` 派生字段）、
  `backend/app/schemas/share.py`（`SharedTripOut` 继承即得）、
  `backend/app/services/trip_settings_service.py`（如需导出归一化入口，只加导出，不改语义）。
- **前端**：`frontend/src/views/ShareView.vue`（按 `hiddenModules` 隐藏费用块）、
  `frontend/src/utils/tripSettings.js`（新增同伴视角可见性纯函数 + 单测）。
- **测试**：`backend/tests/test_share_settings_parity.py`、`frontend/src/utils/tripSettings.test.js`（扩）。
- **契约面**：`GET /trips/{id}` 与 `GET /trips/share/{token}`、`GET /trips/edit/{token}` 的
  响应新增 `settings` 四键——**新增字段，向后兼容**（旧客户端忽略未知字段）。
- **零迁移**：`trips.settings` 列已存在，本轮不新增表/列。
