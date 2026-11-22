# Proposal

## Why

Everway「checks visa and passport rules for each traveller」（2026-11-20 竞品分析 G3）。我们零签证能力（全仓 grep visa 仅 `time_validation.py:5` 文案「签证」字样，11-20 §五核验在案）。与 `open-hours-real-eval`（10-28 关单）同构：**静态规则表 vs 真实官方源**的困境——中国护照免签/落地签/电子签静态库覆盖面大、官方政策更新需运营维护、误报风险高（签证政策变更直接导致行程翻车，比营业时间更严重）；官方签证 API 需凭证/资质大概率关单。

本 change 是 11-20 G3（`task-visa-rules-eval`）的评估立项：**主体是正式评估记录**（数据源矩阵 + 维护成本 + 误报风险 + 结论），大概率记降级关单（P3），但需要一份正式评估记录（候选池明文「大概率记降级关单但需正式评估记录」）。若评估意外发现低成本路线（如限定少数高价值国家 + 官方静态页人工维护），则记录可行最小版待用户立项。

## What Changes

- 评估产出 `docs/nightly/evaluations/task-visa-rules-eval-2026-11-22.md`：
  - 数据源矩阵：①静态规则库（中国护照免签/落地签/电子签列表——覆盖面大、政策更新需运营维护、误报风险高）；②官方签证 API（需凭证/资质）；③政府官网静态页人工维护（低覆盖高成本）；④同行方案参考（Everway 按旅行者检查——其实现方式与免责口径）；
  - 误报风险分析：签证政策变更 → 用户按错误豁免出行 → 行程翻车，比营业时间误报后果重一个量级；
  - 结论：大概率「评估不过，降级关单（维持现状）」或「限定小范围（如热门免签地）规则库，需用户立项」；
  - 诚实口径：即使做，也必须是「参考 + 以官方为准」提示（与 booking_rhythm `_OFFICIAL_HINT` 同构），绝不伪装成官方政策。
- **不做**（除非评估推翻）：实现签证规则库；接官方 API；前端签证入口。

## Capabilities

### New Capabilities

- `visa-rules-eval`: 签证/护照规则检查评估——正式评估记录（数据源矩阵 + 误报风险 + 结论），大概率降级关单。

### Modified Capabilities

<!-- 无：纯评估 change -->

## Impact

- **文档**：`docs/nightly/evaluations/task-visa-rules-eval-2026-11-22.md`（评估记录）。
- **决策**：评估记录 + todo 候选池标注（降级关单 或 可行最小版待立项）。
- **零破坏**：纯评估无 pytest/build 需求。