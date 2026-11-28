# 规划动作与偏好实施计划（budget-reshuffle / multicity-optimizer / preference-feedback）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给「规划后链路」补三个动作：预算上限内重排（约束求解）、多城段城市级重排 + 段间衔接质检、行中/行后信号写回偏好画像（行程后沉淀闭环）。

**Architecture:** ①`budget_reshuffle` = solver 排序内核（`rank_candidates._candidate_score`）+ 成本权重档 + `plan_b._budget_variant` 替代降级 + 复用 `reorder_service.commit_reorder` 原子落库；②`multicity_optimizer` = `city_optimizer` 衔接成本贪心（与 `day_optimizer` 同构保守主义）+ `check_city_links` 段间衔接质检（复用 `_transfer_minutes` / time_validation）+ 复用 `commit_reorder`；③`preference_feedback` = `digest_signals` 纯函数（复用 `_append_signal` / `inferred_preferences_json`）+ rating/live 钩子（try/except 静默）+ PreferencesView 反馈区块。

**Tech Stack:** Python 3.13 / FastAPI / SQLAlchemy async；Vue3 + Element Plus；math.haversine 自实现同源。

**Spec:** 三个 change 的 spec.md + tasks.md 为 binding authority：
- `openspec/changes/2026-11-22-budget-reshuffle/{spec,tasks}.md`
- `openspec/changes/2026-11-22-multicity-optimizer/{spec,tasks}.md`
- `openspec/changes/2026-11-22-preference-feedback/{spec,tasks}.md`

## Global Constraints

- 零 LLM、零外部 API：所有新规则均为确定性纯函数；数据不足 → 沉默（不编造、不动作）。
- `basis=estimate` / `basis=rule_based` 诚实标注；`budget_after` 是估算不伪装实价。
- 保守动作：budget-reshuffle 只有降预算 ≥5%（或超限）才落库；multicity 只有省时 ≥15% 才变更——否则 `unchanged=true`（与 day_optimizer「已是最优」同构）。
- 复用 reorder 原子管线（`commit_reorder`：DrivingGate 前置 + 预算重算 + 版本保留），**不放宽任何 Gate**；违反 → 400 不破坏现排程。
- 前端 i18n 双侧齐 + `check:i18n` 零失败；后端测试 `cd backend` 后 `pytest`。
- preference-feedback 防污染：单次权重上限 `SIGNAL_WEIGHT_CAP=0.1`、同信号指纹幂等、可清除（DELETE 重置）、声明字段（手动 PUT）永不覆盖（工程约定 6）。
- 钩子失败静默（与 `_record_event` 同款），绝不阻断行中操作/评分。

## Review Focus

1. **预算内不动作**：总估算 ≤ 上限或重排收益 <5% → `unchanged=true` 不落库（Task 1 测试锁住）。
2. **替换不足不删站**：无低价替代且压缩不足 → warning + 建议，不自动删站（Task 1 测试锁住）。
3. **单城不误动**：multicity 单城/无多城段 → 不动作（Task 3 测试锁住）。
4. **偏好声明/观察分离**：手动 PUT 后反馈增量并入推断段、声明段不动（Task 5 测试锁住）。
5. **反馈权重有界可清除**：累计不越界、DELETE 恢复（Task 5 测试锁住）。

---

### Task 1: budget_reshuffle 纯函数 + 端点（S）

**Files:**
- Create: `backend/app/services/budget_reshuffle.py`
- Modify: `backend/app/api/v1/reorder_commit.py`（增 `POST /trips/{id}/budget-reshuffle`）
- Modify: `backend/app/schemas/reorder.py`（`BudgetReshuffleIn{budget_cap}` / `BudgetReshuffleOut`）
- Test: `backend/tests/test_budget_reshuffle.py` + `backend/tests/test_budget_reshuffle_api.py`

**Interfaces:**
- Consumes: `solver_service.rank_candidates` 的 `_candidate_score` 排序内核；`plan_b._budget_variant`（酒店经济档 ×0.7）；`budget_service` 估算口径；`reorder_service.commit_reorder`。
- Produces:
  - `apply_budget_cap(plan: dict, budget_cap: float, *, locale: str = "zh-CN") -> dict` — `{days, budget_after, dropped_or_replaced: list[dict], warnings: list[dict], unchanged: bool}`（`dropped_or_replaced` 含 `{stop_id, name, action: replaced|trimmed, saved}`，`budget_after.basis="estimate"`）。
  - API：`POST /trips/{id}/budget-reshuffle`（body `{budget_cap}`）→ `BudgetReshuffleOut`；DrivingGate 违反 → 400。

- [ ] **Step 1: 写失败测试**（`test_budget_reshuffle.py`）①超预算 20% → `budget_after ≤ cap` + `dropped_or_replaced` 非空 + warnings；②预算内/收益 <5% → `unchanged=true`；③某站超预算 → 同类低价替代（换站不删站）；④高价高时长站 → 压缩时长档（与 TimeGate 对齐）；⑤替换+压缩都不足 → warning + 建议不删站；⑥无成本数据站 → 保守不重排。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现 `budget_reshuffle.py`**（复用 `_candidate_score` 成本权重 + plan_b 兜底；阈值 `MIN_SAVING_RATIO=0.05`）

- [ ] **Step 4: API 测试 + 实现**（`test_budget_reshuffle_api.py`：budget_cap 缺省 422 / 超预算 200 / unchanged / 自驾 400 / 越权 404 / 落库可读）+ 全量 `pytest -q` 零失败

- [ ] **Step 5: Commit**（`feat(budget): 预算内重排动作 + reorder 原子落库`）

### Task 2: budget_reshuffle 前端入口（S）

**Files:**
- Modify: `frontend/src/api/modules/trips.js`（`budgetReshuffle(tripId, budgetCap)`）
- Modify: `frontend/src/components/trip-detail/TripDetailDayCard.vue` 或工具箱（「按预算重排」按钮 + 弹输入框）
- Modify: `frontend/src/locales/zh-CN.js` / `en-US.js`

**Interfaces:**
- Consumes: Task 1 的 `BudgetReshuffleOut` 契约。
- Produces: 前端按钮 → `budgetReshuffle` → 成功刷新 + 「重排后预算：¥X（估算）」/ `unchanged` 提示 / 400 内联提示。

- [ ] **Step 1: i18n**（双侧键 + `check:i18n` 通过）
- [ ] **Step 2: 前端接线**（按钮 + 弹框 + 成功/unchanged/400 三态）+ `npm run build` 通过
- [ ] **Step 3: Commit**（`feat(budget): 前端按预算重排入口`）

### Task 3: city_optimizer 纯函数 + 段间质检（S）

**Files:**
- Create: `backend/app/services/city_optimizer.py`
- Modify: `backend/app/agent/pipeline.py:463-650`（`check_city_links` 注入，与 geo_sanity 同位置）
- Modify: `backend/app/services/revise_service.py:563-630`（`build_recompute_gates` 加 city_links）
- Test: `backend/tests/test_city_optimizer.py`

**Interfaces:**
- Consumes: `multi_city.apply_multi_city` 段结构 `plan.multi_city.segments`；`_transfer_minutes`；`time_validation` 开放时间；`_haversine_km`。
- Produces:
  - `optimize_city_order(days: list[dict], *, locale: str = "zh-CN") -> dict` — `{days, unchanged: bool, saved_minutes: int}`（衔接成本贪心，省时 ≥15% 才变更）。
  - `check_city_links(plan: dict, *, locale: str = "zh-CN") -> list[dict]` — CritiqueIssue 列表（到港 vs 首站开放过紧 / 段间无交通占位）；**返回列表**供 warnings/trace（与 geo_sanity 同形状）。

- [ ] **Step 1: 写失败测试**（`test_city_optimizer.py`）①3 段当前序成本高 → 更优序（省时 ≥15%）；②单城 → 不动作；③当前序已最优 → unchanged；④`check_city_links` 到港过紧 → warning；衔接充足 → 无；⑤段间无交通占位 → 算衔接过紧。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现 `city_optimizer.py`**（贪心 + 保守阈值 `MIN_SAVING_RATIO=0.15` + 复用 `_transfer_minutes`/`time_validation`）

- [ ] **Step 4: 链路接入**（pipeline + revise：`check_city_links` 进 plan.warnings + trace）+ 全量 `pytest -q` 零失败

- [ ] **Step 5: Commit**（`feat(city): 多城段衔接成本重排 + 段间衔接质检`）

### Task 4: multicity 端点 + 前端（S，拆 1 夜）

**Files:**
- Modify: `backend/app/api/v1/reorder_commit.py`（`POST /trips/{id}/optimize-multicity`）
- Modify: `backend/app/schemas/reorder.py`（`OptimizeMulticityOut`）
- Modify: `frontend/src/components/trip-detail/`（行前 Tab「优化城市顺序」按钮，仅 segments ≥2 显示）
- Modify: `frontend/src/api/modules/trips.js` + locales
- Test: `backend/tests/test_city_optimizer_api.py`

**Interfaces:**
- Consumes: Task 3 的 `optimize_city_order`；`reorder_service.commit_reorder`。
- Produces: API 200 + 新段序 + 衔接摘要 + `unchanged` 标志；单城 400/unchanged；DrivingGate 违反 400。

- [ ] **Step 1: API 测试 + 实现**（owner 隔离 404 / 自驾 400 / 落库可读 / 版本保留）+ 全量 `pytest -q`
- [ ] **Step 2: 前端**（按钮 + loading 防重 + 400 内联提示 + i18n 双侧）+ `npm run build` + `check:i18n`
- [ ] **Step 3: Commit**（`feat(city): 优化城市顺序端点 + 行前入口`）

### Task 5: preference_feedback 纯函数 + 钩子（S）

**Files:**
- Create: `backend/app/services/preference_feedback_service.py`
- Modify: `backend/app/services/rating_service.py:40`（upsert_rating 后挂 `record_feedback_signal`）
- Modify: `backend/app/services/live_service.py:222-370`（`_check_stop_core` / `_skip_stop_core` / `_delay_today_core` 后挂钩子）
- Modify: `backend/app/api/v1/profile.py`（`GET /profile/preferences/feedback` + `DELETE` 清除）
- Test: `backend/tests/test_preference_feedback.py`

**Interfaces:**
- Consumes: `profile_service._append_signal`；`inferred_preferences_json`；`rating_service.upsert_rating`；`live_service` 三核心；`Stop.stop_type`。
- Produces:
  - `digest_signals(profile, signals: list[dict]) -> dict` — 偏好增量（`{type_weights: {...}, destination_weights: {...}, pacing_shift: float}`，单次 ≤0.1、指纹幂等）。
  - `record_feedback_signal(db, *, trip_id, stop_id, kind: "check"|"skip"|"delay"|"rating", user_id)` — try/except 静默，落 `_append_signal`。
  - `clear_feedback(db, *, user_id)` — 重置推断段为无反馈增量。
  - API：`GET /profile/preferences/feedback`（增量列表 + basis）+ `DELETE /profile/preferences/feedback`（清除 204）。

- [ ] **Step 1: 写失败测试**（`test_preference_feedback.py`）①check 2 个美食站 → 该类 weight +0.2（单次 0.1）；②skip → −0.1；③rating≥4+visited → type + 目的地主题 +；④同指纹重复 → 只计一次；⑤累计不越界；⑥clear → 归位；⑦声明字段不受影响。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现 `preference_feedback_service.py`**（digest_signals + record_feedback_signal + clear_feedback + `SIGNAL_WEIGHT_CAP=0.1` + 指纹 = trip_id+stop_id+kind+date）

- [ ] **Step 4: 钩子接线**（rating + live 三处，try/except 静默）+ API 两路由（profile router）+ 全量 `pytest -q` 零失败

- [ ] **Step 5: Commit**（`feat(pref): 行后信号写回偏好画像 + 清除端点`）

### Task 6: preference 前端透出 + 端到端验证 + 归档（三 change）

**Files:**
- Modify: `frontend/src/views/PreferencesView.vue`（「反馈偏好」区块）
- Modify: `frontend/src/api/modules/profile.js`（`getFeedbackPreferences` / `clearFeedbackPreferences`）
- Modify: `frontend/src/locales/zh-CN.js` / `en-US.js`

- [ ] **Step 1: 前端**（反馈增量列表 + basis=rule_based 标注 + 一键清除 + 空态）+ i18n 双侧 + `npm run build` + `check:i18n`
- [ ] **Step 2: 真机**：①超预算行程点「按预算重排」→ 预算摘要 + 审计列表；预算内 → 已是最优；②多城段行程「优化城市顺序」→ 段序更新；单城无按钮；自驾 400；③行中 check 2 个美食站 → 新规划偏好注入含美食权重；PreferencesView 清除后增量消失
- [ ] **Step 3: 后端全量**：`cd backend && .venv/bin/python -m pytest -q`（TZ=UTC）全绿
- [ ] **Step 4: 前端全量**：`cd frontend && npm run build` + `check:i18n` 通过
- [ ] **Step 5: 归档**：`openspec archive budget-reshuffle` / `openspec archive multicity-optimizer` / `openspec archive preference-feedback` + todo 三项登记完成