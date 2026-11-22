# Proposal

## Why

Fortrip 主打「city order + transit legs + pacing as one route」+ 专属 Transport Optimizer，Stardrift 也是多城一条龙（11-15 竞品分析 §1.1/§1.3）。我们已有 `multi_city.apply_multi_city`（`services/multi_city.py:103`，按天均分到有序城市段 + 段间交通占位规则估算）+ `day_optimizer`（日内最近邻）+ `solver_service`（硬约束）——但**没有「调整城市顺序 / 交通组合」的城市级优化动作**（现有 solver/day_optimizer 是日内站点级）。

本 change 是 11-15 竞品分析 §3.2（`task-multicity-optimizer-eval`）的立项落地：评估通过，最小版 = 城市级重排（复用 day_optimizer 贪心 + DrivingGate 语义）+ 段间衔接质检（到港 vs 首站开放，联动 time_validation）。**规模 M（拆 2 夜）**。

## What Changes

- 城市级优化纯函数：新 `services/city_optimizer.py`（与 day_optimizer 同构）——
  - `optimize_city_order(days)`：对多城段行程，按「衔接成本」贪心重排城市顺序（段间大交通 + 首站开放时间 + 段内站点密度加权）；单城/无多城段 → 不动作；
  - 段间衔接质检：`check_city_links(plan)`——到港时间 vs 下段首站开放时间（`time_validation` 联动），衔接过紧 → warning（`basis=rule_based`）。
- 落库：`POST /trips/{id}/optimize-multicity`（复用 reorder-commit 原子管线 + DrivingGate 前置；城市顺序变更 = 段重排 + 段内日期跟随）。
- 质检接入：`check_city_links` 进 `plan.warnings` + 质检 trace（与 geo_sanity 同位置）。
- 前端：行前 Tab「优化城市顺序」按钮（仅多城段行程显示；≥2 城且只有省时 > 阈值才动作，失败 400 内联提示）。
- **不做**：自动改城市集合（只重排已有城市）；跨城段合并；接真实大交通价格。

## Capabilities

### New Capabilities

- `multicity-optimizer`: 城市级重排与段间衔接质检——多城段行程按衔接成本重排城市顺序 + 到港 vs 首站开放 warning。

### Modified Capabilities

<!-- 无：multi_city.apply_multi_city / day_optimizer 保持（城市级是其上层调度） -->

## Impact

- **后端**：新 `services/city_optimizer.py`；`api/v1/reorder_commit.py` 增端点；`pipeline.py`/`revise_service` 质检注入；测试 `tests/test_city_optimizer.py`。
- **前端**：行前 Tab 按钮 + i18n（约 6–8 键 ×2）。
- **零破坏**：单城行程零变化；多城段默认不动作（只有显著省时 ≥阈值 才变更）；既有测试零回归。
- **依赖**：零新依赖。
- **规模**：M（拆 2 夜：夜 1 = 纯函数 + 质检；夜 2 = 端点 + 前端 + 端到端）。