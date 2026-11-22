# Tasks — hotel-shortlist-compare

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。

## 1. 聚合纯函数（hotel_shortlist_service）

- [ ] 1.1 **失败测试** `backend/tests/test_hotel_shortlist.py`：
  ①行程含酒店占位站（城市 X）→ 输出每站 ≤3 家候选（name/rating/estimated_cost/distance_km）；
  ②候选池为 `search_hotels` 城市级兜底（mock 注入），占位站已有明确酒店名 → 同名优先排序；
  ③距离列：到当日非酒店站点质心的 haversine（复用 `_haversine_km`），当日无站点 → 省略距离列；
  ④`rating` 仅 0<r≤5 展示（越界/None 不展示）；
  ⑤`estimated_cost` 恒带 `basis=estimate`；
  ⑥候选池空 / search_hotels 失败 → `available=false` 不编造。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_hotel_shortlist.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`services/hotel_shortlist_service.py`——`build_hotel_shortlist(plan, search_hotels_fn)` 纯函数（search_hotels 注入便于测试）。运行 1.1 确认 Green
- [ ] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_hotel_shortlist.py -q` 全绿

## 2. API 端点（owner + share 双路径）

- [ ] 2.1 **失败测试**（API 层）：`GET /trips/{id}/hotel-shortlist`（owner JWT）→ 200 候选结构；`GET /trips/share/{token}/hotel-shortlist`（免登录）→ 200；越权（他人 id）→ 404；无效 token → 404；无酒店占位站 → `available=false`。运行确认 Red
- [ ] 2.2 最小实现：路由注册（share 端点先于 trips_crud 注册防吞，与 quality-report 同款）。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 前端并排对比卡

- [ ] 3.1 i18n：`zh-CN.js`/`en-US.js` 补键（shortlistTitle、ratingLabel、distanceLabel、estimateBasisNote、unavailableHint 等约 8–10 键），`npm run check:i18n` 通过
- [ ] 3.2 `HotelRecommend.vue` 升级为并排对比卡（或新 `HotelShortlistCompare.vue` 挂详情页「住宿推荐」面板）：每站一张卡（星级/评分 chips + 估算价位 + 距离列 + 「以实际为准」脚注）；`api/modules/trips.js` 封装 `getHotelShortlist`。验证：`cd frontend && npm run build` 通过
- [ ] 3.3 手动：含酒店占位站的行程打开「住宿推荐」→ 对比卡渲染、脚注可见；无候选 → 「查不到」空态

## 4. 端到端验证

- [ ] 4.1 真机：含酒店占位站行程（杭州）→ 对比卡 3 家候选（评分/价位/距离）正确；分享页免登录可读；无酒店行程 → available=false
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive hotel-shortlist-compare` + `docs/night-build-todo.md` 登记完成项