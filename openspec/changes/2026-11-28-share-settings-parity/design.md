# Design — share-settings-parity

## D1 字段形态：只读派生，不做存储映射

`TripOut.settings` / `SharedTripOut.settings` 都是**响应层派生字段**，不是新的存储字段
（先例：`TripOut.escalated`、`StopOut.visit_start/visit_end`）。

- 取值来自 `trips.settings`（可空 JSON），经 `services/trip_settings_service.normalize_settings`
  归一化成**完整四键**；`NULL` / 缺键 / 非布尔值 → `true`（缺省全开）。
- 归一化放在 schema 的 `field_validator(mode="before")`：ORM 的 `settings=None` 直接进
  校验器，输出永远是四键布尔，**owner 与同伴两侧同一份代码**，不可能一边有默认值一边没有。
- 写入路径不受影响：`TripCreate` / `TripUpdate` 没有 settings 字段，`POST/PATCH/PUT /trips`
  不会因为新增响应字段而接受 settings（写入口仍只有 `PUT /trips/{id}/settings`）。

**为什么不新增免登录 settings 端点**：分享页第一次请求就要按开关决定渲染什么，多一次往返
既慢又多一个越权面；而 settings 属于「行程展示配置」，与 `budget_summary` 同级，跟着详情下发
最自然。

## D2 权限语义：谁来读得到 settings

| 主体 | 路径 | 结果 |
|---|---|---|
| owner | `GET /trips/{id}` | 200，含 `settings` 四键 |
| owner | `GET/PUT /trips/{id}/settings` | 200（不变） |
| 其他登录用户 | `GET /trips/{id}` / `/settings` | **404 `trip_not_found`**（沿用 `trip_service.get_trip` 的 owner 隔离） |
| 未登录 | `GET /trips/{id}` | 401（不变） |
| 持 share token 的访客 | `GET /trips/share/{token}` | 200，含 `settings`——**这是本轮的目的**：同伴页必须知道哪些模块被关掉 |
| 持 edit token 的受邀者 | `GET /trips/edit/{token}` | 200，含 `settings`（与 share 同源同形） |
| 无 token / 无效 token / 密码未过 | 分享端点 | 404（token 不存在）或 403 `share_password_required`（不变） |

`settings` 是**展示开关**，不含金额、凭证、个人信息，因此对持令牌访客下发不扩大敏感面：
它只比原响应多「哪几个模块被关了」。

## D3 既有令牌与开关变化

沿用 trip-feature-toggle design D2 的既有产品决定，本轮**不改**：

- 开关变化**不吊销**已签发的 share / edit 令牌，链接照旧可读（200）；
- 同一链接下次请求即按**最新** settings 渲染（无服务端缓存、无 ETag，天然实时）；
- `collab=false` 只拦**新签发**（409 `collab_disabled`），不影响既有链接的只读访问，
  也不影响既有链接上的评论/投票接口可用性（评论投票本轮不做开关门禁——与
  trip-feature-toggle 现状一致，属未来任务，写进遗留风险）。

## D4 前端：同伴视角复用 owner 侧纯函数

`ShareView.vue` 已有 `collabVisible`（`effectiveSettings(trip.settings).collab`）。
本轮把它从「防御式接线」升级为「依赖真实字段」，并补齐 `expenses`：

- `settings` 缺失（旧后端 / 离线缓存）→ 一律全开（零行为变化，不炸老链接）；
- `expenses=false` → 不渲染预算/费用卡与站点费用 chip，头图预算 pill 也隐藏（费用模块整体）；
- `bookings` / `story` → 分享页当前没有对应面板，保留判定函数（未来面板接上即生效），
  **不发明新 UI**。
- 判定逻辑放 `utils/tripSettings.js` 纯函数（`shareModuleVisible` / `shareHiddenPanels`），
  单测覆盖三种输入（全开 / 关闭 / 脏值），组件只做 `v-if`。

## D5 明确不做

- 不在分享页做 settings 的写入入口（同伴不能改主人的开关）；
- 不做「同伴视角开关变更实时推送」（WS 已有 collab 频道，但 settings 变更事件属独立任务）；
- 不给 `export`（PDF/长图/JSON）加开关过滤——导出是所有者主动行为，口径另立。

## Risks

1. **旧分享链接的缓存页**：前端若命中旧响应（无 `settings`）→ 全开渲染（与今天一致），
   不会白屏；刷新即恢复正常。
2. **`settings` 出现在 `TripListOut`**（列表继承了 `TripOut`）：列表页多四个布尔，payload 增
   约 60 字节/条，可接受；如需裁剪属后续优化。
3. **评论/投票未受 `collab=false` 门禁**：开关关闭后既有链接仍可评论投票——与 trip-feature-toggle
   的既定范围一致，本轮不改，登记为遗留风险。
