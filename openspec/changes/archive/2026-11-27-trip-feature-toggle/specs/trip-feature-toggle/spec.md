# trip-feature-toggle Specification

## Purpose

给每个行程加一组模块开关（费用 / 预订 / 协作 / 行后故事）：缺省全开、老行程零变化、
关闭只影响展示与新签令牌、不删数据、不吊销既有链接；owner 与同伴视角一致；
`collab=false` 时后端拒绝签发新分享/编辑令牌（409）而不是静默失败。

## ADDED Requirements

### Requirement: 行程设置读写

系统 SHALL 提供 `GET /trips/{trip_id}/settings`（owner）与 `PUT /trips/{trip_id}/settings`
（owner，部分更新）。设置 SHALL 为白名单四键 `expenses` / `bookings` / `collab` / `story`
的布尔映射；缺失键与 `settings=NULL` SHALL 一律视为 `true`（缺省全开）。
白名单外的键 SHALL 返回 422；非 owner SHALL 返回 404（沿用 owner 隔离口径）。

#### Scenario: 老行程默认全开

- **WHEN** 查询一条从未设置过的行程（`settings IS NULL`）
- **THEN** 返回四键全为 `true`，响应含 `defaults_applied=true`

#### Scenario: 部分更新

- **WHEN** `PUT {"expenses": false}`
- **THEN** 只有 `expenses` 变 `false`，其余三键保持原值，响应为合并后的完整四键

#### Scenario: 未知键被拒

- **WHEN** `PUT {"expense": false}`（拼写错误）
- **THEN** 返回 422，数据库不变（不得静默丢弃）

### Requirement: 前端按开关隐藏模块

`TripDetailView` SHALL 按开关整块隐藏对应模块：`expenses` → `ExpensePanel`、
`bookings` → `BookingPanel`、`collab` → 分享/受邀编辑入口与投票区、`story` →
`StoryCardGenerator` 与 `PassportPanel`。`ShareView`（免登录消费端）SHALL 呈现与 owner
一致的可见形态。关闭的模块 SHALL NOT 渲染空壳，且行程设置面板 SHALL 说明「数据仍保留，
重新打开即可见」。

#### Scenario: 关闭费用后同伴也看不到

- **WHEN** owner 关闭 `expenses` 后把分享链接发给同伴
- **THEN** owner 详情页与同伴 `ShareView` 均不渲染费用模块

#### Scenario: 重新打开数据还在

- **WHEN** owner 关闭再重新打开 `expenses`
- **THEN** 此前记录的费用条目完整可见（未被删除）

### Requirement: 协作关闭时拒绝签发新令牌

`collab=false` 时，分享令牌与受邀编辑令牌的**签发**端点 SHALL 返回 409 并携带
`collab_disabled` 错误码与文案；**已签发**令牌 SHALL 继续有效（只读消费行为不变），
UI SHALL 明示「已发出的链接仍可访问，如需收回请到分享设置撤销」。

#### Scenario: 关闭后无法新签

- **WHEN** `collab=false` 时调用 `POST /trips/{id}/share`
- **THEN** 返回 409，行程的 `share_token` 不变（不生成新令牌）

#### Scenario: 既有链接不失效

- **WHEN** 行程已有 `share_token` 后 owner 关闭 `collab`
- **THEN** 既有分享链接仍可打开只读页面（不 404/410）

### Requirement: 数据与边界

开关 SHALL NOT 删除或归档任何模块数据；SHALL NOT 改变排程、质检、导出内容（导出仍含既有
数据段）；SHALL NOT 与全站 `feature_flags`（env kill switch）混用或互相覆盖。

#### Scenario: 导出不受影响

- **WHEN** `expenses=false` 时导出 JSON
- **THEN** 导出内容与开关全开时一致（数据未被裁剪），开关只影响页面展示
