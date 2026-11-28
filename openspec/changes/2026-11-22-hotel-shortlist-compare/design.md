# Design

## Context

- 既有资产：
  - `search_hotels(city, query, limit)`（`agent/tools.py:486`）— 高德 POI 真数据，POI 含 `{name, type, lat, lng, estimated_cost, rating, source, geocoded}`；
  - `estimate_hotel_cost(name, city)`（`budget_service`）— 城市基准价×档位估算（11-10 price-realism：高德 cost 对酒店是人均消费非房价，酒店维持基准估算口径）；
  - `_parse_amap_rating`（tools.py）— 评分透传，0<r≤5 才展示（`HotelRecommend.vue` 已有芯片）；
  - `HotelRecommend.vue` — 候选卡（评分芯片 + 口径脚注「评分来自高德 POI；房费为城市类目参考价估算」）；
  - `day_optimizer._haversine_km` — 距离计算同源。
- 缺口：无「按天按站 3 选并排对比」形态（TripBriefing 把酒店问题拆成逐日可决策的短名单）。
- 约束（硬边界）：零凭证 / 不接真实价（11-10 关单结论不动摇）/ `basis=estimate` 如实标注 / 无数据 available=false 不编造。

## Goals / Non-Goals

- **Goals**：每酒店站的 ≤3 候选并排对比卡（星级/评分/估算价位/距当日站点距离）。
- **Non-Goals**：接 Agoda/真实价 API；点评聚合；预订闭环；把对比卡接进预算重算；自动选酒店。

## Decisions

### D1. 聚合端点 owner + share token 双路径（与 quality-report 同信任语义）
`GET /trips/{id}/hotel-shortlist`（owner JWT）+ `GET /trips/share/{token}/hotel-shortlist`（免登录只读）。候选池 = 行程酒店占位站城市 → `search_hotels` 城市级检索；若占位站已含明确酒店名，则以该酒店为基准排序（同名优先）。

### D2. 每站 ≤3 家 + 距离列
输出结构：`{stops: [{day_number, stop_id, city, candidates: [≤3 家]}]}`。每家候选距离 = 到当日非酒店站点质心的 haversine（0 站点时省略距离列，不编造）。

### D3. 诚实口径
`estimated_cost` 恒为估算（`basis=estimate`）；`rating` 仅 0<r≤5 展示；候选池空 / search_hotels 失败 → `available=false` + 明说查不到。**不接 Agoda/Booking 真实价**（11-10 price-realism 关单记录在案）。

### D4. 前端并排对比卡
升级 `HotelRecommend.vue` 或新组件：每站一张对比卡（顶行星级/评分 chips + 价位列 + 距离列 + 「以实际为准」脚注）。不加预订按钮（维持中立跳转定位）。