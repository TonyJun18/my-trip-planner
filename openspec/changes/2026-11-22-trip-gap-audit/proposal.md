# Proposal

## Why

Everway 把「行程缺口审计」做成独立 MCP skill：「Find what's missing — **empty days, uncovered nights, missing transfers, no return flight**」（everway-ai/everway-mcp-server AGENTS.md，2026-11-21 竞品分析 §一.2）。我们质检体系已有六类 gate（`quality / time_gate / repeat_gate / weather_gate / dynamic_facts / geo_gate`，`quality_report_service.GATE_KEYS`，11-14 落地）——覆盖时间/重复/天气/动态事实/地理一致性，但**无「结构缺口」确定性审计**：空白天、未覆盖的夜（无酒店站）、缺返程交通（首末城不回）、段间无衔接都不是现有 gate 的输出（grep backend/app/services 无对应服务，11-21 核验在案）。

本 change 是 11-21 竞品分析 G2（`task-trip-gap-audit-eval`）的立项落地：评估通过，最小版 = 纯函数读 plan days/stops（零凭证，与 `quality_report` 同构）→ 缺口清单 warnings + 质检卡/质检报告透出。可行性高（数据全部本地结构）。

## What Changes

- 纯函数：新 `services/trip_gap_service.py`（与 `geo_sanity`/`repeat_detector` 同构）——
  - `audit_trip_gaps(plan)` 输出四类确定性缺口：
    1. `empty_day`：某天无任何非交通站点（空白天）；
    2. `uncovered_night`：某天结束无酒店站（未覆盖的夜；多日行程中住宿缺失）；
    3. `missing_transfer`：段间无衔接（首末城不回 / 段间缺交通占位或不合理）；
    4. `no_return`：行程无返程交通（单一或多城段收尾不回出发地）。
  - 结构复用 `CritiqueIssue`（issue + suggestion），`basis=rule_based`，进 `plan.warnings` + 新 gate。
- 质检接入：`quality_report_service.GATE_KEYS` 六类 → 七类（增 `trip_gap`）；`build_quality_report` 聚合；`pipeline` 生成链路 / `revise_service` 修订重算注入（与 geo_sanity 同位置）；`property_qa` 预警汇总纳入。
- 前端：质检卡/质检报告 `trip_gap` 片段（缺口列表 + basis 标注 + 建议）；i18n zh/en。
- **不做**：接外部数据；LLM 判断缺口（防编造）；把缺口当硬错误拒绝（warning + 建议）；自动补交通/酒店占位。

## Capabilities

### New Capabilities

- `trip-gap-audit`: 行程结构缺口确定性审计——空白天/未覆盖的夜/缺返程/段间无衔接，`basis=rule_based` 纯函数输出 warnings 进质检。

### Modified Capabilities

- `quality-report`: GATE_KEYS 六类 → 七类（`trip_gap`），聚合报告与前端质检卡同步透出。

## Impact

- **后端**：新 `services/trip_gap_service.py`；`quality_report_service.py`（GATE_KEYS + 聚合）、`pipeline.py`/`revise_service.py`（注入）、`property_qa_service.py`（汇总）小改；测试 `tests/test_trip_gap_service.py`。
- **前端**：质检卡 `trip_gap` 片段 + QualityReportPanel 七类 + i18n（约 6–8 键 ×2）。
- **零破坏**：全部 warning 增量；既有六类 gate 断言不破坏。
- **依赖**：零新依赖。