# Design

## Context

- 既有资产：
  - `multi_city.apply_multi_city(plan, cities, locale)`（`services/multi_city.py:103`）——按天均分到有序城市段（segment），段间插交通占位（`_transfer_minutes` 规则估算），`plan.multi_city.segments`；
  - `day_optimizer`（11-08）——日内最近邻贪心 + `_haversine_km` + 首站锚定 + 「只有省 ≥1% 才变更」保守主义；
  - `solver_service.check_hard_constraints` / `repair_violations`（L153/199）；
  - `reorder_service.commit_reorder`（原子落库 + DrivingGate 前置 + 预算重算）；
  - `time_validation`（TimeGate 营业时间 / 到港 vs 首站开放可联动）。
- 缺口：无「城市级重排 / 交通组合优化」动作（solver/day_optimizer 是日内站点级，11-15 §3.2）。
- 约束（硬边界）：确定性优先 / 零 LLM / 不自动改城市集合 / 保守动作（显著省时才变更）/ 复用 reorder 原子管线。

## Goals / Non-Goals

- **Goals**：`optimize_city_order` 纯函数 + `check_city_links` 段间衔接质检 + 端点 + 行前按钮。
- **Non-Goals**：自动改城市集合；跨城段合并；真实大交通价格；与 budget-reshuffle 联动（独立）。

## Decisions

### D1. `optimize_city_order` 用「衔接成本」贪心（与 day_optimizer 同构）
候选序 = 相邻段衔接成本（`_transfer_minutes` 估算大交通 + 下段首站开放等待 + 段内站点密度）；贪心选最低成本序；**只有总衔接省时 ≥ 阈值（如 15%）才返回新序**，否则 unchanged（与 day_optimizer「已是最优」同构）。单城/无多城段 → 不动作。

### D2. `check_city_links(plan)` 段间衔接质检
到港时间（上段末站交通占位到达）vs 下段首站开放时间（time_validation）；衔接过紧（到港 ≤ 首站开放 - 缓冲）→ warning（`basis=rule_based`，suggestion 建议调整段序或首站）。进 plan.warnings + 质检 trace（与 geo_sanity 同位置）。

### D3. 落库端点 `POST /trips/{id}/optimize-multicity`
内部复用 `commit_reorder`（城市段重排 + 段内日期跟随），DrivingGate 前置，违反 → 400 不破坏现排程；成功 → 返回新段序 + 衔接摘要 + `unchanged` 标志。

### D4. 前端
行前 Tab「优化城市顺序」按钮（仅 `plan.multi_city.segments` ≥2 段显示；loading 防重；400 内联提示）。与「优化顺序」（日内）交互位一致。

### D5. 规模拆分（M）
夜 1：`city_optimizer` 纯函数 + `check_city_links` 质检 + 测试；夜 2：端点 + 前端按钮 + 端到端 + 全套回归。