# Proposal

## Why

Dople 把「偏好调查 → 旅行者画像 → 付费 Trip Project（跨行程复用）」做成付费点（dopletech.com guides，2026-11）。我们现状：`preference_service.infer_preferences`（`services/preference_service.py:67`）+ `profile_service.profile_for_request`（L187，懒计算写回 `inferred_preferences_json`）+ 画像注入（`planning_service`）**全部在 main**——画像只会被「读」，没有「行程后反馈」写回（评分/去过/打卡/跳过 → 更新偏好置信）的闭环。

本 change 是 11-22 竞品分析 G2（`task-preference-feedback-eval`）的评估结论落地：评估通过，可行最小版为「行中/行后信号（rating/visited/check/skip/delay）→ 规则式偏好增量 → 注入下次规划请求」，带防污染口径（单次信号权重上限、可清除）。零凭证、零 LLM，复用 `_append_signal` / `_record_behavior` 行为记忆链路（`profile_service.py:58/90`）。

## What Changes

- 后端规则式信号消化（零 LLM）：
  - 新 `services/preference_feedback_service.py`：
    - `digest_signals(profile, signals)` 纯函数——把行中/行后信号（`rating` ≥4 分 + 去过、`check`、`delay`、`skip`）按**站点类型/时段/目的地主题**映射为偏好增量（如「多次 check 同类 POI → 该类 weight+」、「skip 某类 → 该类 weight-」）；
    - 防污染口径：单次信号权重上限（如 ±0.1）、同一信号去重（幂等指纹）、可整体清除（`DELETE` 重置）；
    - 增量合并进 `inferred_preferences_json`（与既有 `infer_preferences` 输出结构一致），**声明字段（ProfileIn 手动 PUT）永不覆盖**（工程约定 6）。
  - 钩子：`rating_service.upsert_rating`（评分 + 去过时）/ `live_service._check_stop_core`（check）/ `_skip_stop_core`（skip）/ `_delay_today_core`（delay）→ 调 `record_feedback_signal`（失败静默，绝不阻断行中操作——与 `_record_event` 同款 try/except）。
  - 注入：`profile_for_request` 读 `inferred_preferences_json` 时把反馈增量并入（既有注入点不动）。
- 前端：PreferencesView（用户菜单「旅行偏好」）增「反馈偏好」区块——展示已沉淀的偏好增量 + basis 标注 + 一键清除；i18n zh/en 键。
- **不做**：LLM 自由总结偏好；跨用户画像；把反馈当硬约束（只是权重）；实时价格/外部 API。

## Capabilities

### New Capabilities

- `preference-feedback`: 行程后偏好沉淀闭环——行中/行后信号规则式写回偏好画像（带防污染口径与清除），注入下次规划请求。

### Modified Capabilities

<!-- 无：preference_service / profile_service 注入只读不动，本能力在写回侧新增 -->

## Impact

- **后端**：新 `services/preference_feedback_service.py`；`rating_service.py` / `live_service.py` 挂钩子（各 1–2 行，try/except 包裹）；测试 `tests/test_preference_feedback.py`。
- **前端**：`PreferencesView.vue` 反馈区块 + `api/modules/profile.js` 封装 + i18n（约 8–10 键 ×2）。
- **零破坏**：全部增量；`profile_for_request` 既有返回形状不变；既有 1231 测试零回归。
- **依赖**：零新依赖。