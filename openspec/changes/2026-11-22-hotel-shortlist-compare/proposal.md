# Proposal

## Why

TripBriefing（boredom-at-work 2026-11-16 更新）把酒店推荐做成「每站 3 选 + 当日对应 Agoda 实价 + 税费口径」——多站行程的酒店问题被拆成**逐日可决策的短名单**，而不是一坨候选池。我们现状：`search_hotels`（`backend/app/agent/tools.py:486`，高德 POI 真数据，`estimated_cost` = `estimate_hotel_cost` 城市基准×档位估算 + `rating` 透传）与 `HotelRecommend.vue` 候选卡已存在，但**无「按天按站的并排对比」形态**——酒店候选池兜底在 main（11-10 price-realism 结论），缺的是对比卡。

本 change 是 11-22 竞品分析 G3（`task-hotel-shortlist-compare-eval`）的评估结论落地：评估通过，可行最小版为「候选酒店聚合 → 每站并排对比卡（星级/评分/估算价位/距当日站点距离）→ `basis=estimate` 如实标注，不接真实价」。零凭证、纯展示层增量（度假区后端聚合端点 + 前端对比卡）。

## What Changes

- 后端聚合端点：`GET /trips/{id}/hotel-shortlist`（owner + share token 双路径，与 quality-report 同信任语义）：
  - 输入：行程酒店占位站（`days[].stops[type=hotel]`，含城市）+ 当日非酒店站点坐标（算距离）；
  - 输出：每站 ≤3 家候选（`search_hotels` 城市级候选池兜底，若占位站已有明确酒店则候选池围绕该站），每家含 `name / rating（0<r≤5 才展示）/ estimated_cost（basis=estimate）/ distance_km（距当日站点质心 or 距该站）`；
  - 诚实口径：`basis=estimate` 标注、酒店维持城市基准×档位估算（11-10 结论不动摇）、不接 Agoda/真实价、无数据 `available=false` 明说查不到。
- 前端：`HotelRecommend.vue` 升级为并排对比卡（或新组件挂详情页「住宿推荐」面板旁）——星级/评分芯片 + 估算价位 + 距当日站点距离 + 「以实际为准」脚注；i18n zh/en。
- **不做**：接真实价格 API（11-10 price-realism 已关单）；点评聚合；预订闭环；把对比卡接进预算重算。

## Capabilities

### New Capabilities

- `hotel-shortlist-compare`: 每站酒店短名单对比——候选酒店聚合 + 并排对比卡（星级/评分/估算价位/距离），`basis=estimate` 如实标注。

### Modified Capabilities

<!-- 无：search_hotels / estimate_hotel_cost 保持不动，本能力是它们的展示层组合 -->

## Impact

- **后端**：新 `services/hotel_shortlist_service.py`（聚合纯函数 + 距离计算复用 `day_optimizer._haversine_km`）+ `api/v1/trips.py` 或独立路由增 GET 端点；测试 `tests/test_hotel_shortlist.py`。
- **前端**：`HotelRecommend.vue` 对比卡改版（或新 `HotelShortlistCompare.vue`）+ i18n（约 8–10 键 ×2）。
- **零破坏**：全部增量；既有 hotel 相关测试零回归。
- **依赖**：零新依赖。