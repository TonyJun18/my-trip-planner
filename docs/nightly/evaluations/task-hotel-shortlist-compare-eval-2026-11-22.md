# 评估记录 · task-hotel-shortlist-compare-eval · 2026-11-22

> 来源：docs/nightly/competitive-analysis/2026-11-22.md §三 G3（TripBriefing「每站 3 选酒店 + 当日 Agoda 价 + 税费口径」）
> 结论：**评估通过，已立项 OpenSpec change `2026-11-22-hotel-shortlist-compare`（待实现）**

## 缺口核验（代码在案）

- `search_hotels`（backend/app/agent/tools.py:486）— 高德 POI 真数据，POI 含 `{name, type, lat, lng, estimated_cost, rating, source, geocoded}`；
- `estimate_hotel_cost`（budget_service）— 城市基准价×档位估算（11-10 price-realism 结论：高德 cost 对酒店是人均消费非房价，酒店维持基准估算口径）；
- `_parse_amap_rating`（tools.py）— 评分透传，0<r≤5 才展示（HotelRecommend.vue 已有芯片与口径脚注）；
- `HotelRecommend.vue` — 候选卡（评分芯片 + 「评分来自高德 POI；房费为城市类目参考价估算」脚注）；
- `day_optimizer._haversine_km` — 距离计算同源。
- **缺口**：无「按天按站 3 选并排对比」形态（酒店问题未拆成逐日可决策的短名单）。

## 方案对比

| 方案 | 内容 | 结论 |
|---|---|---|
| A（采用） | 聚合端点（owner + share 双路径）→ 每站 ≤3 家并排对比卡（星级/评分/估算价位/距离）+ basis=estimate 标注 | 零凭证纯展示层，复用 search_hotels + estimate_hotel_cost + HotelRecommend |
| B | 接 Agoda/Booking 真实价 | 需凭证/联盟，11-10 price-realism 已关单，维持结论不动摇 |
| C | 对比卡接进预算重算 | 超出范围（预算口径与展示层分离） |

## 边界（诚实口径）

- `estimated_cost` 恒为估算（basis=estimate），不伪装实价；
- `rating` 仅 0<r≤5 展示；候选池空 / search_hotels 失败 → available=false 明说查不到；
- 不加预订按钮（维持中立跳转定位）。

## 验收路径

OpenSpec change `2026-11-22-hotel-shortlist-compare`（TDD：纯函数 → API 双路径 → 前端对比卡 → 端到端）。