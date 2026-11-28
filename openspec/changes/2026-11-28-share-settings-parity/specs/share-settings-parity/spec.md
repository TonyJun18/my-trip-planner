# share-settings-parity Specification

## Purpose

让 per-trip 模块开关（`trips.settings` 四键 `expenses|bookings|collab|story`）在**分享视角**
与所有者视角表现一致：开关关闭的模块在对外的行程详情响应里同样被标记为关闭，同伴页据此
不渲染该模块；缺省（未设置）一律视为全开；开关变化不吊销既有分享链接。

## ADDED Requirements

### Requirement: 行程详情响应携带归一化开关

`GET /trips/{id}`（所有者）、`GET /trips/share/{token}`、`GET /trips/edit/{token}`
的响应 SHALL 携带 `settings` 字段，且 SHALL 是**完整四键布尔映射**
（`expenses|bookings|collab|story`），由 `normalize_settings` 同义产出一致口径。

#### Scenario: 所有者关闭费用后同伴页同步为关闭

- **WHEN** 所有者 `PUT /trips/{id}/settings` 设 `{"expenses": false}`，随后访客用该行程的
  分享令牌请求 `GET /trips/share/{token}`
- **THEN** 响应 `settings.expenses == false`，其余三键为 `true`；分享页不渲染费用/预算块

#### Scenario: 未设置 settings 的老行程缺省全开

- **WHEN** 行程 `trips.settings IS NULL`（老数据，零迁移），访客用分享令牌请求详情
- **THEN** 响应 `settings == {expenses: true, bookings: true, collab: true, story: true}`，
  分享页行为与今天完全一致（零回归）

#### Scenario: 开关变化不吊销既有分享链接

- **WHEN** 分享令牌已签发，之后所有者把 `collab` 从 `true` 改为 `false`
- **THEN** `GET /trips/share/{token}` 仍返回 **200**（链接不失效），且响应 `settings.collab == false`
  ——内容按最新开关渲染，但令牌本身不被吊销；`collab=false` 只拦**新签发**
  （`POST /trips/{id}/share` → 409 `collab_disabled`）

### Requirement: 分享页按隐藏模块渲染

分享页（`ShareView`）SHALL 依据响应里的 `settings` 隐藏被关闭模块的对应区块，
判定逻辑 SHALL 复用 `utils/tripSettings.js` 的纯函数，且 `settings` 缺失时 SHALL 视为全开。

#### Scenario: 关闭费用与协作

- **WHEN** 分享详情返回 `settings = {expenses: false, collab: false, bookings: true, story: true}`
- **THEN** 分享页不渲染预算/费用区块与站点费用 chip，也不渲染投票区与评论区；
  每日行程正文、地图、质检报告照常渲染（开关不误伤其他模块）

### Requirement: 非成员读不到开关

`settings` SHALL 只对所有者本人与持有有效分享/受邀令牌的访客可见；其他登录用户请求
`GET /trips/{id}` 或 `GET /trips/{id}/settings` SHALL 沿用既有 owner 隔离语义返回
**404 `trip_not_found`**，未登录 SHALL 返回 401。

#### Scenario: 其他用户越权

- **WHEN** 用户 B 请求用户 A 的 `GET /trips/{A_trip}/settings`
- **THEN** 404 `trip_not_found`（不泄露「该行程存在」也不返回任何开关值）
