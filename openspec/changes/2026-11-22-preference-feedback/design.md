# Design

## Context

- 既有资产：
  - `preference_service.infer_preferences(behavior_memory_json)`（`services/preference_service.py:67`）— 行为记忆 → 推断偏好（`inferred_preferences_json`，`_SOURCE=rule_based`）；
  - `profile_service._append_signal(profile, signal)`（L90）— 信号追加 + `MAX_BEHAVIOR_SIGNALS=100` 滚动裁剪；
  - `profile_service.profile_for_request(db, user_id)`（L187）— 懒计算并写回推断（声明段之后）；
  - `live_service._check_stop_core`（check）/ `_skip_stop_core`（skip）/ `_delay_today_core`（delay）— 行中信号入口（`_record_event` 同款 try/except 降级模式）；
  - `rating_service.upsert_rating`（`services/rating_service.py:40`）— 评分（1–5）+「我去过」visited 标记。
- 缺口：画像只会被「读」，无「行程后反馈」写回闭环。
- 约束（硬边界）：零凭证 / 零 LLM / 防污染（单次权重上限、可清除、同信号幂等）/ 声明与观察分离（手动 PUT 不覆盖推断）/ 失败静默绝不阻断行中操作。

## Goals / Non-Goals

- **Goals**：check/skip/delay/rating+visited 信号 → 规则式偏好增量 → 合并进 `inferred_preferences_json` → 注入下次规划；PreferencesView 展示 + 一键清除。
- **Non-Goals**：LLM 自由总结；跨用户画像；反馈当硬约束；实时价格；自动清除（仅手动）。

## Decisions

### D1. 复用行为记忆链路，增量合并到推断偏好
信号先走 `_append_signal`（行为记忆有界），`digest_signals` 纯函数在 `profile_for_request` 读路径上把**新信号**（按签名去重）映射为偏好增量并入 `inferred_preferences_json`。**声明字段永不覆盖**（工程约定 6）。与 `infer_preferences` 输出结构一致，前端 basis=rule_based 标注。

### D2. 信号 → 偏好映射规则（确定性）
- `check` / `rating≥4` + visited：站点类型（attraction/food/hotel…）权重 +；目的地主题（城市/标签）+；
- `skip`：该站类型权重 −；`delay`：节奏信号（紧凑→ 需松弛，权重微量 −）。
- 单次信号权重上限 `SIGNAL_WEIGHT_CAP=0.1`；同一信号幂等（payload 指纹：trip_id+stop_id+kind+date）。

### D3. 钩子失败静默
`rating_service.upsert_rating` 与 `live_service` 三处核心函数后挂 `record_feedback_signal`，try/except 包裹（与 `_record_event` L386 同款），绝不阻断行中操作与评分。

### D4. 前端透出 + 一键清除
PreferencesView「反馈偏好」区块（增量列表 + basis 标注 + 清除按钮 → `DELETE /profile/preferences/feedback` 重置推断段）。不新增独立设置页。