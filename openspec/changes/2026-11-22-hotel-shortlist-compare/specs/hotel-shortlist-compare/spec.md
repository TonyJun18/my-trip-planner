# hotel-shortlist-compare Specification

## Purpose

给行程加「每站酒店短名单对比」：按酒店占位站聚合 ≤3 家候选（评分/估算价位/距当日站点距离），
并排对比卡呈现；`basis=estimate` 如实标注、无数据不编造、不接真实价。

## ADDED Requirements

### Requirement: 短名单聚合

系统 SHALL 对行程中每个酒店占位站（`days[].stops[type=hotel]`）聚合 ≤3 家候选（
`search_hotels` 城市级候选池兜底；占位站已含明确酒店名时同名优先排序）。每家候选含
`name`、`rating`（仅 0<r≤5 展示）、`estimated_cost`（`basis=estimate`）、`distance_km`
（到当日非酒店站点质心的 haversine；当日无站点则省略距离列）。

#### Scenario: 含酒店占位站

- **WHEN** 行程含杭州站（酒店占位）+ 当日 2 个景点站点
- **THEN** 短名单输出该站 ≤3 家候选，每家带评分/估算价位/距当日站点距离（basis=estimate）

#### Scenario: 同名优先

- **WHEN** 酒店占位站已有明确酒店名「西湖大酒店」
- **THEN** 候选池中同名酒店排第一

### Requirement: 诚实口径

候选池空或 `search_hotels` 失败时 SHALL 返回 `available=false` 并明说查不到（不编造）。
`estimated_cost` 恒为估算并标注 `basis=estimate`；不接 Agoda/Booking 真实价（
2026-11-10 price-realism 关单结论保持）。

#### Scenario: 无候选

- **WHEN** 行程无酒店占位站或候选池为空
- **THEN** `available=false` + 明说查不到（不猜不造）

### Requirement: 双路径只读

短名单 SHALL 支持 owner（JWT）与 share token（免登录只读）双路径，同 quality-report
信任语义；越权与无效 token SHALL 404。

#### Scenario: 分享只读

- **WHEN** 访客用有效 share token 访问
- **THEN** 200 返回短名单；他人 trip_id / 无效 token → 404