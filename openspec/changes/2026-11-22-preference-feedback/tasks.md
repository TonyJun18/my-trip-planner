# Tasks — preference-feedback

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 纯函数（digest_signals）

- [ ] 1.1 **失败测试** `backend/tests/test_preference_feedback.py`：
  ①`check` 同类 POI 2 次 → 该类 weight +0.2（单次 0.1 上限）；②`skip` 该类 → weight −0.1；③`rating≥4+visited` → type + 目的地主题 +；④同信号重复（同 trip_id+stop_id+kind+date 指纹）→ 幂等只计一次；⑤权重累计不超过 `SIGNAL_WEIGHT_CAP`；⑥清空（delete 重置）→ 推断段归位；⑦声明字段不受影响（手动 PUT 不覆盖）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_preference_feedback.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/preference_feedback_service.py`——`digest_signals(profile, signals)` 纯函数 + 指纹去重 + 权重上限 + `clear_feedback`。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_preference_feedback.py -q` 全绿

## 2. 钩子接线（rating / live）

- [ ] 2.1 **失败测试**：`upsert_rating`（rating=5 + visited）→ 画像推断段出现该类型增量；`check_stop` → 增量 +；`skip_stop` → 增量 −；`delay_today` → 节奏信号；钩子异常（mock 抛错）→ 行中操作/评分仍成功（失败静默）。运行确认 Red
- [ ] 2.2 最小实现：`rating_service.upsert_rating` + `live_service` 三处核心函数后挂 `record_feedback_signal`（try/except 与 `_record_event` 同款）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 前端透出

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（feedbackSectionTitle、feedbackBasisNote、clearFeedback、clearedHint 等约 8–10 键），`npm run check:i18n` 通过
- [ ] 3.2 `api/modules/profile.js`：`getFeedbackPreferences` / `clearFeedbackPreferences` 封装；`PreferencesView.vue` 增「反馈偏好」区块（增量列表 + basis=rule_based 标注 + 一键清除 + 空态）。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：行中打几次卡/跳过后打开「旅行偏好」→ 反馈增量可见；点清除 → 增量归位

## 4. 端到端验证

- [ ] 4.1 真机：规划前先 check 2 个美食站 → 新行程规划请求偏好注入含美食权重；PreferencesView 清除后重新规划 → 增量消失
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive preference-feedback` + `docs/night-build-todo.md` 登记完成项