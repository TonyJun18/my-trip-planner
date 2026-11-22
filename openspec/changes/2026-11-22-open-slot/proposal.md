# Proposal

## Why

Butter Agent 把「开放时段占位」（open slot，如「2–4pm around Shibuya」）做成 2026 新入局者明确差异化——规划层需要表达「未定型时间」：用户在规划时显式声明「这段留白、这段自由、这段想找某类店」，而不是被排程硬塞满。我们现状：`pace=relaxed`（`schemas/agent.py:48`，紧凑/均衡/松弛三档）只是节奏倾向（松弛档收紧每日站点上限 + 强制留白），`plan_b._relaxed_variant`（`services/plan_b.py:114`）是过满日变体——**均不是「用户显式声明留白时段」的结构化占位**（grep `open_slot` 零命中）。

本 change 是 11-15 竞品分析 §3.1（`task-open-slot-eval`）的立项落地：评估通过，最小版 = 在 PlanRequest 增「开放时段占位」（时间段 + 自由度 + 偏好类别，无固定 POI）→ 排程/质检/修订链路表示（不打破 DrivingGate/TimeGate 确定性约束）。**规模 M（拆 2 夜）**。若实现中评估不过（打破确定性约束）→ 记录降级关单（与 task-guest-trial 同构）。

## What Changes

- 后端：
  - `PlanRequest` 增可选 `open_slots: list[OpenSlot]`（`time_range`（如 14:00-16:00）+ `flexibility`（固定/弹性）+ `preferred_tags`（可选偏好类别，如「咖啡馆」）+ `day_offset`）；`OpenSlot` schema。
  - 排程表示：给定 day 的 open_slot 时段不做站点硬排（该时段不出现在站点序列，属「结构化留白」）；与 TimeGate `MAX_STOPS_PER_DAY` 从「排满」变「预留留白」不冲突。
  - 质检/修订：open_slot 时段内若有站点 → warning（`basis=rule_based`，建议移出）；修订链路保持（用户手动加站到留白时段 → warning 提示）。
- 前端：PlanWizard 增「留白时段」配置（时间段 + 自由度 + 偏好类别 chips）→ 提交带上 `open_slots`；i18n zh/en。
- **不做**：把 open_slot 当硬约束拒绝（warning + 提示）；自动往留白塞站；跨日开放时段。

## Capabilities

### New Capabilities

- `open-slot`: 开放时段占位——用户显式声明留白时段，排程不硬塞站点、质检对占用留白的站点出 warning。

### Modified Capabilities

<!-- 无：pace 三档保持，open_slot 是 pace 之上的结构化补充 -->

## Impact

- **后端**：`schemas/agent.py`（PlanRequest + OpenSlot）+ `services/pipeline.py`（排程表示）+ `time_validation`/质检（占用 warning）+ 修订链路；测试 `tests/test_open_slot.py`。
- **前端**：PlanWizard 留白时段配置 + i18n（约 8–10 键 ×2）。
- **零破坏**：open_slots 可选、默认无（零变化）；既有排程/质检测试零回归。
- **依赖**：零新依赖。
- **规模**：M（拆 2 夜：夜 1 = 后端 schema + 排程表示 + 质检；夜 2 = 前端配置 + 修订链路 + 端到端）。