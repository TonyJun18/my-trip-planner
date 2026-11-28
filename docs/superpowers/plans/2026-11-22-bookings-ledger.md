# 台账与预订链路实施计划（cancel-reminder-24h / price-watch-mini / hotel-shortlist-compare）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把预订台账从「记录」升级为「主动提醒 + 价格感知 + 可决策短名单」——免费取消截止双时点提醒、价格变动事件、每站酒店三选对比卡。

**Architecture:** 三个增量都消费既有 `TripBooking` 台账（`amount` 11-14 已持久化、`free_cancel_deadline` 11-20 已落地）：①`scan_cancel_deadline_reminders` 纯函数扩展双时点（幂等集合升级为指纹）；②新的 `price_watch_service` 纯函数（`basis=user_entered`）+ `price.changed` 事件 + 双路径只读端点；③新的 `hotel_shortlist_service` 聚合（复用 `search_hotels` + `estimate_hotel_cost` + `_haversine_km`）+ owner/share 双路径端点 + `HotelRecommend.vue` 对比卡升级。

**Tech Stack:** Python 3.13 / FastAPI / SQLAlchemy async；Vue3 + Element Plus；datetime 标准库。

**Spec:** 三个 change 的 spec.md + tasks.md 为 binding authority：
- `openspec/changes/2026-11-22-cancel-reminder-24h/{spec,tasks}.md`
- `openspec/changes/2026-11-22-price-watch-mini/{spec,tasks}.md`
- `openspec/changes/2026-11-22-hotel-shortlist-compare/{spec,tasks}.md`

## Global Constraints

- 零凭证、零外部实时价 API（10-10 price-alert-eval 关单结论保持，不推翻）；`basis=user_entered` / `basis=estimate` 诚实标注。
- 不编造：无 deadline → 无提醒；金额 Null → 不进基线；候选池空 → `available=false` 明说查不到。
- 幂等：提醒双时点各只一次、互不抑制；`price.changed` 同 booking_id 同 old→new 只一条；短名单同名优先。
- 后端测试必须 `cd backend` 后 `.venv/bin/python -m pytest` 运行；前端 i18n 双侧齐 + `check:i18n` 零失败。
- 事件钩子失败静默（与 `_record_event` 同款 try/except），绝不阻断台账写入。
- 事件类型新增：`price.changed`（EVENT_TYPES 注册，活动 `booking.cancel_deadline` 已存在）。
- share 双路径端点必须先于 trips_crud 注册防吞（与 quality-report 同款）。

## Review Focus

1. **提醒过期不补记**：deadline ≤ today → 两时点均不产出（Task 1 测试锁住）。
2. **价格基线不编造**：金额 Null 条目不进基线；空台账 → total=0 而非报错（Task 2 测试锁住）。
3. **短名单无候选不猜**：search_hotels 失败/空 → `available=false` + 明说查不到；无坐标省略距离列（Task 3 测试锁住）。
4. **share 脱敏**：share 路径价格快照复用 export 脱敏契约（无凭证）；越权 404（Task 2/3 测试锁住）。
5. **幂等不误伤正常多晚**：多日每天一酒店 → 短名单每站 ≤3 家，不因换宿规则误报（Task 3 测试锁住）。

---

### Task 1: cancel_reminder_24h 双时点纯函数

**Files:**
- Modify: `backend/app/services/booking_service.py:358-400`（`scan_cancel_deadline_reminders`）
- Test: `backend/tests/test_free_cancel_deadline.py`（append）

**Interfaces:**
- Consumes: 既有 `scan_cancel_deadline_reminders(bookings, *, today, already_reminded)` 契约（`already_reminded: set[str]`）。
- Produces:
  - `reminder_kind: Literal["three_day", "twenty_four_hour"]` 输出字段；
  - `already_reminded` 接受 `set[tuple[str, str]]`（(booking_id, reminder_kind) 指纹），旧 `set[str]` 自动包裹兼容（`{(b, "three_day") for b in set_str}`）。

- [ ] **Step 1: 写失败测试**（append `test_free_cancel_deadline.py`）①deadline==tomorrow → 产出 `reminder_kind="twenty_four_hour"`、`days_left=1`；②deadline 在 (today, today+3] 非明天 → `three_day`；③`already_reminded` 含 (id, twenty_four_hour) → 24h 不重复；(id, three_day) → 3 天不重复；**两者互不抑制**（3 天已提醒不影响 24h）；④旧 `set[str]` 调用 → 兼容不破坏；⑤deadline ≤ today → 两时点均不产出；无 deadline → 不产出。

- [ ] **Step 2: 运行确认 Red**（`pytest tests/test_free_cancel_deadline.py -x`，新用例 FAIL）

- [ ] **Step 3: 实现**（第二时点分支 + `reminder_kind` + 指纹幂等，兼容 set[str]）

- [ ] **Step 4: 运行确认 Green**（`pytest tests/test_free_cancel_deadline.py -q` + `test_booking_service.py -q`）

- [ ] **Step 5: Commit**（`feat(reminder): free-cancel 提醒双时点（3 天 + 24h）+ 指纹幂等`）

### Task 2: price_watch_service + 事件 + 双路径端点

**Files:**
- Create: `backend/app/services/price_watch_service.py`
- Create: `backend/app/api/v1/price_watch.py`
- Modify: `backend/app/services/event_service.py:27-30`（EVENT_TYPES 注册 `price.changed`）
- Modify: `backend/app/services/booking_service.py`（upsert/update 落 amount 后挂检测，try/except）
- Modify: `backend/app/main.py` 或 trips 路由（注册 price_watch 路由；share 端点先于 trips_crud）
- Test: `backend/tests/test_price_watch.py` + `backend/tests/test_price_watch_api.py`

**Interfaces:**
- Consumes: `TripBooking.{id, title, kind, amount}`；`update_booking_status` / `upsert_booking` 落库点。
- Produces:
  - `baseline_amounts(bookings) -> list[dict]` — `{booking_id, title, kind, amount, basis:"user_entered"}`（amount 为 None 跳过）。
  - `detect_changes(baseline: list[dict], current: list[dict]) -> list[dict]` — `{booking_id, old, new, delta, basis:"user_entered"}`（同 id 金额 diff，无变化零事件）。
  - `price_watch_snapshot(trip_id, bookings) -> dict` — `{total, by_kind, items: [{booking_id, title, kind, amount, changed_vs_baseline}], last_updated}`。
  - API：`GET /trips/{id}/price-watch`（owner）+ `GET /trips/share/{token}/price-watch`（免登录只读脱敏）。

- [ ] **Step 1: 写失败测试**（`test_price_watch.py`）①baseline 提取 + Null 跳过；②detect_changes diff + 幂等（同 old→new 一条）；③空台账 → total=0/items=[]；④price_watch_snapshot 聚合 + by_kind + changed 标记。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现**（纯函数三件 + EVENT_TYPES 注册 + booking_service 触点 try/except）

- [ ] **Step 4: 写 API 测试**（`test_price_watch_api.py`）owner 200 / share 200 脱敏 / 越权 404 / 无效 token 404 / 未登录 401

- [ ] **Step 5: 实现 API 路由**（share 先注册防吞）+ 全量 `pytest -q` 零失败

- [ ] **Step 6: Commit**（`feat(price): 价格台账 + price.changed 事件 + 双路径端点`）

### Task 3: hotel_shortlist_service + 双路径端点 + 对比卡前端

**Files:**
- Create: `backend/app/services/hotel_shortlist_service.py`
- Create: `backend/app/api/v1/hotel_shortlist.py`
- Modify: `backend/app/main.py` 或 trips 路由（share 端点先于 trips_crud）
- Modify: `frontend/src/components/HotelRecommend.vue`（升级并排对比卡）+ `frontend/src/api/modules/trips.js`（`getHotelShortlist`）
- Modify: `frontend/src/locales/zh-CN.js` / `en-US.js`
- Test: `backend/tests/test_hotel_shortlist.py` + `backend/tests/test_hotel_shortlist_api.py`

**Interfaces:**
- Consumes: `plan.days[].stops[].{name, stop_type, lat, lng}`（hotel 占位站 + 当日站点坐标）；`search_hotels(city, query, limit)`（注入便于测试）；`estimate_hotel_cost`；`day_optimizer._haversine_km`。
- Produces:
  - `build_hotel_shortlist(plan: dict, search_hotels_fn) -> dict` — `{stops: [{day_number, stop_id, city, candidates: [≤3 家 {name, rating?, estimated_cost, distance_km?, basis:"estimate"}]}], available: bool}`。
  - API：`GET /trips/{id}/hotel-shortlist` + `GET /trips/share/{token}/hotel-shortlist`。

- [ ] **Step 1: 写失败测试**（`test_hotel_shortlist.py`）①含酒店占位站城市 X → ≤3 候选；②search_hotels mock 注入；同名优先；③距离列：到当日非酒店站点质心 haversine；当日无站点省略距离列；④rating 仅 0<r≤5 展示；⑤estimated_cost basis=estimate；⑥候选池空/失败 → `available=false`。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现 `hotel_shortlist_service.py`**（search_hotels 注入参数化便于测试）

- [ ] **Step 4: API 测试 + 实现**（owner/share 双路径 + 越权 404）+ 全量 `pytest -q` 零失败

- [ ] **Step 5: 前端**：`getHotelShortlist` 封装 + HotelRecommend 并排对比卡（星级/评分 chips + 估算价位 + 距离列 + 「以实际为准」脚注 + 无候选空态）+ i18n 双侧 + `npm run build` + `check:i18n`

- [ ] **Step 6: Commit**（前后端分开：`feat(hotel): 每站酒店短名单对比卡`）

### Task 4: 端到端验证 + 归档（三 change）

- [ ] **Step 1: 真机**：①回填 deadline=明天 → 事件流 `reminder_kind=twenty_four_hour` + 文案「明天是最后一天」；deadline=昨天 → 无提醒；②录入两条金额 → 台账合计；改一条金额 → `price.changed` + 高亮；分享页免登录只读脱敏；③含酒店占位站行程 → 对比卡 3 家 + 脚注；无候选 → 空态
- [ ] **Step 2: 后端全量**：`cd backend && .venv/bin/python -m pytest -q`（TZ=UTC）全绿
- [ ] **Step 3: 前端全量**：`cd frontend && npm run build` + `check:i18n` 通过
- [ ] **Step 4: 归档**：`openspec archive cancel-reminder-24h` / `openspec archive price-watch-mini` / `openspec archive hotel-shortlist-compare` + todo 三项登记完成