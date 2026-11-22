# 评估记录 · task-preference-feedback-eval · 2026-11-22

> 来源：docs/nightly/competitive-analysis/2026-11-22.md §三 G2（Dople「偏好调查 → 付费 Trip Project」跨行程复用付费化）
> 结论：**评估通过，已立项 OpenSpec change `2026-11-22-preference-feedback`（待实现）**

## 缺口核验（代码在案）

- `preference_service.infer_preferences`（backend/app/services/preference_service.py:67）——行为记忆 → 推断偏好（inferred_preferences_json，_SOURCE=rule_based）；
- `profile_service.profile_for_request`（L187）——懒计算写回推断 + 画像注入 planning_service（**只读**）；
- `profile_service._append_signal`（L90）——行为记忆追加 + MAX_BEHAVIOR_SIGNALS=100 滚动裁剪；
- `live_service._check_stop_core` / `_skip_stop_core` / `_delay_today_core`——行中信号入口（_record_event try/except 降级模式可复用）；
- `rating_service.upsert_rating`（services/rating_service.py:40）——评分 1–5 + visited「我去过」。
- **缺口**：无「行程后反馈」写回闭环（画像只被读，check/skip/delay/rating 不会更新偏好置信）。

## 方案对比

| 方案 | 内容 | 结论 |
|---|---|---|
| A（采用） | 行中/行后信号（rating≥4+visited / check / skip / delay）→ 规则式偏好增量（digest_signals 纯函数，权重上限 + 指纹幂等 + 可清除）→ 合并进 inferred_preferences_json → 注入下次规划 | 零凭证零 LLM，防污染口径，复用 _append_signal 链路 |
| B | LLM 自由总结偏好 | 成本 + 不可控，违反确定性优先 |
| C | 跨用户画像 / 社交偏好 | 隐私 + 超出范围 |

## 边界（诚实口径）

- 单次信号权重上限 SIGNAL_WEIGHT_CAP=0.1，累计有界；同信号指纹幂等；
- 声明与观察分离：手动 PUT 永不覆盖推断段（工程约定 6）；
- 钩子失败静默（与 _record_event 同款），绝不阻断行中操作与评分；
- 反馈只是权重倾向，不是硬约束。

## 验收路径

OpenSpec change `2026-11-22-preference-feedback`（TDD：纯函数 → 钩子 → 前端透出 + 一键清除 → 端到端）。