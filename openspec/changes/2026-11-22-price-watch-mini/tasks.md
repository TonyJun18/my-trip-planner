# Tasks — price-watch-mini

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 纯函数（price_watch_service）

- [ ] 1.1 **失败测试** `backend/tests/test_price_watch.py`：
  ①`baseline_amounts`：从台账提取 `{booking_id, title, kind, amount, basis=user_entered}`；Null/未录金额条目不进基线（不编造）；
  ②`detect_changes`：同 booking_id 金额 old→new → 产出 `price.changed` 事件（old/new/delta + basis=user_entered）；无变化 → 零事件；
  ③幂等：同 booking_id 同 old→new 变化只一条（payload 指纹）；
  ④`price_watch_snapshot`：合计 + 按 kind 汇总 + `changed_vs_baseline` 标记 + last_updated；
  ⑤空台账 → 快照 total=0、items=[]（不编造）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_price_watch.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/price_watch_service.py`。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_price_watch.py -q` 全绿

## 2. 事件 + 触点

- [ ] 2.1 **失败测试**：`EVENT_TYPES` 含 `price.changed`；`update_booking_status`/`upsert_booking` 落 amount 后（旧值→新值）→ 产出 `price.changed` 事件；同 old→new 幂等；钩子异常 → 落库仍成功（失败静默）。运行确认 Red
- [ ] 2.2 最小实现：`event_service.EVENT_TYPES` 注册 + booking_service 金额落库处挂检测（try/except 与 `_record_event` 同款）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. API 双路径 + 前端

- [ ] 3.1 **失败测试**（API 层）：`GET /trips/{id}/price-watch`（owner）→ 200 快照；`/share/{token}/price-watch`（免登录只读）→ 200 脱敏；越权 404；无效 token 404。运行确认 Red
- [ ] 3.2 最小实现：路由注册（share 端点先于 trips_crud 防吞，与 quality-report 同款）。运行 3.1 确认 Green
- [ ] 3.3 前端：BookingPanel 「价格台账」行（合计 + 按 kind 汇总 + 最近 price.changed 高亮 + 「以实际为准」口径）+ i18n（约 6–8 键 ×2）。验证：`cd frontend && npm run build` + `npm run check:i18n`
- [ ] 3.4 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 零失败

## 4. 端到端验证

- [ ] 4.1 真机：录入两条预订金额 → 价格台账合计正确；修改其中一条金额 → 出现 `price.changed` 事件 + 台账高亮；分享页免登录只读
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive price-watch-mini` + `docs/night-build-todo.md` 登记完成项