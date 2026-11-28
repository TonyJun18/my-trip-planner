# Design

## Context

- 既有资产：
  - `quality_report_service.GATE_KEYS`（`services/quality_report_service.py:25`）= `quality / time_gate / repeat_gate / weather_gate / dynamic_facts / geo_gate` 六类，`build_quality_report(plan_data)` 纯函数聚合；
  - `geo_sanity.check_geo_sanity(plan)`（11-20）——质检纯函数范式（CritiqueIssue 形状 + plan.warnings + gate + trace）；
  - `repeat_detector`（11-14）——豁免机制范式（交通占位 is_transfer 豁免）；
  - `multi_city` 段结构（段间交通占位约定）；
  - 前端质检卡 timegate-card 片段 + `QualityReportPanel.vue`（11-14 落地，`WS_PLAN_KEYS` 含 qualityReport）。
- 缺口：无「结构缺口」确定性审计（空白天/未覆盖夜/缺返程/段间无衔接，grep 无对应服务，11-21 核验）。
- 约束（硬边界）：零凭证 / 零 LLM / 不编造 / 缺口是 warning 不是硬错误 / 复用 CritqueIssue 与 gate 契约。

## Goals / Non-Goals

- **Goals**：四类缺口纯函数审计 + 第七类 gate（trip_gap）+ 前端透出。
- **Non-Goals**：自动补交通/酒店占位；LLM 判断；缺口拒绝生成；外部数据。

## Decisions

### D1. 四类缺口纯函数（与 geo_sanity 同构）
`audit_trip_gaps(plan)`：
- `empty_day`：某天 stops 全为空（或只有交通占位）；
- `uncovered_night`：多日行程中某天结束（当天最后一个 stop）非酒店站，且次日还有站点（住宿缺失）；
- `missing_transfer`：段间缺衔接——多城段之间无交通占位站（参照 `multi_city` 段约定）；
- `no_return`：行程无返程交通——末段收尾不回出发地（单城：缺回程说明；多城：末段终点 ≠ 出发地）。
每类结构复用 `CritiqueIssue`（issue + suggestion），`basis=rule_based`。

### D2. 构造细节诚实化
- 酒店占位判定：`stop_type == "hotel"` 或名称含「酒店/民宿」；
- 交通占位判定：`is_transfer` 或名称含「交通占位」；
- 单日行程（1 天）不查 `uncovered_night`（当日往返无住宿需求是常态）；
- 无任何酒店站的 1 日行程不告警（避免误伤周边游）；
- **绝不编造**：只有数据不足的缺口不输出（如缺坐标不影响结构审计）。

### D3. 质检接入
GATE_KEYS 七类（trip_gap 加在 geo_gate 之后）；`pipeline` FinalizePlanStep / `revise_service` 重算 / `property_qa` 汇总——与 geo_sanity 同一批位置（复制其接线模式）。缺口进 `plan.warnings` + trace。

### D4. 前端
质检卡 trip_gap 片段（缺口列表 + basis 标注 + suggestion，无缺口不渲染）+ QualityReportPanel 七类徽标。i18n zh/en 键。