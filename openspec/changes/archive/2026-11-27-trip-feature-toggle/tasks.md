# Tasks — trip-feature-toggle

> TDD 执行顺序：先失败测试（Red），再最小实现（Green），最后回归。
> 后端命令：`cd backend && .venv/bin/python -m pytest tests/test_trip_settings.py -x`。

## 1. 纯函数（白名单归一化 / 合并 / 判定）

- [x] 1.1 **失败测试** `backend/tests/test_trip_settings.py`（纯函数段）：
  ①`normalize_settings(None)` → 四键全 `true`；②`normalize_settings({})` → 四键全 `true`；
  ③`normalize_settings({"expenses": False})` → `expenses=False` 其余 true；
  ④`merge_settings({"expenses": False}, {"story": False})` → 两键 false，其余 true；
  ⑤`is_enabled(None, "collab") is True`；`is_enabled({"collab": False}, "collab") is False`。
  运行确认 Red（模块不存在）
- [x] 1.2 最小实现 `backend/app/services/trip_settings_service.py`（`SETTING_KEYS` /
  `normalize_settings` / `merge_settings` / `is_enabled`）。运行 1.1 确认 Green
- [x] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_trip_settings.py -q` 全绿

## 2. 模型 / 迁移 / 服务层

- [x] 2.1 **失败测试**（服务层段）：①`update_settings(trip, {"expenses": False})` 后重读为合并值；
  ②非 owner 调用 → `NotFound`；③写入未知键 → 抛校验错（schema 层拦截前的服务层断言）。
  运行确认 Red
- [x] 2.2 最小实现：`backend/app/models/trip.py` 增 `settings: Mapped[dict | None]`（JSON 可空）+
  alembic 迁移 `add_trip_settings`（**防御式幂等**：`has_table` → `get_columns` 查 `settings` →
  才 `add_column`，down_revision 实测接 `c4a7e2f9b1d3`——tasks 原文 `b2c3d4e5f6a8` 已被
  content_clips 迁移推后）+ `schemas/trip_settings.py`
  （`TripSettingsIn` 白名单键、`TripSettingsOut` 四键 + `defaults_applied`）+ 服务层实现。
  运行 2.1 确认 Green
- [x] 2.3 迁移验证：`cd backend && .venv/bin/python -m alembic upgrade head` 成功；
  `.venv/bin/python -m alembic current` 与 `heads` 一致；重复 `upgrade head` 不报错（幂等）

## 3. API 端点 + 签发前置

- [x] 3.1 **失败测试**（API 段）：①`GET /trips/{id}/settings` 老行程 → 四键 true +
  `defaults_applied=true`；②`PUT {"expenses": false}` → 只有该键变，其余保持；
  ③`PUT {"expense": false}` → 422；④他人行程 → 404；⑤未登录 401；
  ⑥`collab=false` 时 `POST /trips/{id}/share` → 409 且 `share_token` 不变；
  ⑦`collab=false` 时既有 `share_token` 仍可只读访问（`GET /trips/share/{token}` 200）；
  ⑧`collab=true` 时签发路径与既有测试一致（零回归）。运行确认 Red
- [x] 3.2 最小实现：`api/v1/trips_settings.py`（GET/PUT）并在 `api/v1/__init__.py` 注册
  （注意 `/{trip_id}/settings` 与既有 `/{trip_id}` 路由的声明顺序）+ `api/v1/trips_share.py`
  签发前置判断（`is_enabled`）。运行 3.1 确认 Green
- [x] 3.3 后端全套回归：`.venv/bin/python -m pytest -q` 零失败（重点确认 `test_collab.py` /
  `test_share_gate.py` / `test_share_lifecycle.py` 不受影响）

## 4. 前端 + i18n

- [x] 4.1 **失败测试** `frontend/src/utils/tripSettings.test.js`（vitest）：
  ①`effectiveSettings(raw)` 缺键补 true；②`hiddenModules(settings)` 返回被隐藏模块 key 数组；
  ③`settingsChangedMessage(before, after, t)` 生成「已关闭：费用 / 预订」文案；
  ④`canIssueShare(settings)` 在 `collab=false` 时返回 false。运行
  `cd frontend && npx vitest run src/utils/tripSettings.test.js` 确认 Red
  （实测：`Cannot find module './tripSettings.js'`，no tests；改用 `./node_modules/.bin/vitest` 运行）
- [x] 4.2 最小实现：`frontend/src/utils/tripSettings.js`、`api/modules/tripSettings.js`、
  `components/trip-detail/TripSettingsPanel.vue`（4 开关 + 数据保留说明 + 已发链接提示）、
  `TripDetailView.vue` 与 `ShareView.vue` 按 `hiddenModules` 隐藏模块、分享按钮在
  `canIssueShare=false` 时禁用并提示。运行 4.1 确认 Green
  （实测 24 passed；⚠️ 真实契约是 **PUT** 不是 PATCH；分享按钮落在不允许改动的
  `TripDetailHeader.vue`，故以「点击拦截 + 明确提示」实现禁用语义）
- [x] 4.3 构建与 i18n：`npm run build` + `npm run check:i18n` 通过（`tripSettings.*` zh/en 双侧齐）
  （实测：1403 keys × 2，build 17.16s）
- [x] 4.4 手动：关闭费用 → 详情页费用块消失且同伴页一致 → 重新打开数据仍在；
  关闭协作 → 「分享」按钮禁用、直接调 API 得 409、已发链接仍可打开
  （真机实测见卡 t_776e9f68 完成汇报；⚠️ 同伴页一致性受限于 `SharedTripOut` 不含 settings，
  已记为遗留风险）

## 5. 端到端与归档

- [ ] 5.1 真机：老行程（迁移前创建）打开无变化（全开）；新行程关闭 story 后导出 JSON 内容不减
- [ ] 5.2 全量回归：`cd backend && .venv/bin/python -m pytest -q` + `cd frontend && npm test && npm run build`
- [ ] 5.3 归档：`openspec archive trip-feature-toggle` + `docs/night-build-todo.md` 登记完成
