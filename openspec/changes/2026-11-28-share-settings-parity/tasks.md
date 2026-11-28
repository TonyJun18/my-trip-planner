# Tasks — share-settings-parity

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。
> 仓库 cwd 纪律：`cd backend` 后再跑 pytest（`.venv/bin/python -m pytest`），不要从仓库根跑。

## 1. 后端：详情响应携带 settings（Red → Green）

- [x] 1.1 **失败测试** `backend/tests/test_share_settings_parity.py`：
  ①`GET /api/v1/trips/{id}`（owner）响应含 `settings` 且 == 四键全 true（老行程 NULL → 缺省全开）；
  ②`PUT /trips/{id}/settings {"expenses": false}` 之后 owner 详情 / `GET /trips/share/{token}` /
   `GET /trips/edit/{token}` 三条路径的 `settings.expenses == false` 且其余三键 true（口径一致）；
  ③`settings` 键集合**恰好**等于 `{"expenses","bookings","collab","story"}`（不多不少）；
  ④权限：用户 B 请求 A 的 `GET /trips/{id}/settings` → 404 `trip_not_found`；
  未登录 `GET /trips/{id}/settings` → 401；无效 share token → 404。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_share_settings_parity.py -x` 确认 **Red**
  （实测 Red：首例 `assert "settings" in body` 失败，`AssertionError: TripOut 必须下发 settings`）
- [x] 1.2 最小实现：`backend/app/schemas/trip.py` 的 `TripOut` 加只读派生字段
  `settings: dict[str, bool]`，用 `field_validator(mode="before")` 调
  `services.trip_settings_service.normalize_settings`；`SharedTripOut` 继承即得（`share.py` 只更新
  docstring 说明）。运行 1.1 确认 **Green**（8 passed）
- [x] 1.3 专项回归：`.venv/bin/python -m pytest tests/test_share_settings_parity.py -q` 全绿
- [x] 1.4 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 零失败（1417 passed）

## 2. 前端：同伴视角按开关渲染（Red → Green）

- [x] 2.1 **失败测试**：扩 `frontend/src/utils/tripSettings.test.js`
  ①`shareModuleVisible(null, 'expenses') === true`（settings 缺失 → 全开，老链接不炸）；
  ②`shareModuleVisible({expenses:false,...}, 'expenses') === false`，其余模块 true；
  ③`shareHiddenPanels(settings)` 返回分享页要隐藏的区块 key（`expenses` 关闭 → `['budget','cost']`；
  脏值/非对象 → 空数组）。
  运行 `cd frontend && npm test -- src/utils/tripSettings.test.js` 确认 **Red**（8 例失败：函数未导出）
- [x] 2.2 最小实现：`frontend/src/utils/tripSettings.js` 新增 `SHARE_PANEL_KEYS` /
  `shareModuleVisible` / `shareHiddenPanels` / `sharePanelVisible`（纯函数，零 IO）。
  运行 2.1 确认 **Green**（32 passed）
- [x] 2.3 `frontend/src/views/ShareView.vue` 接线：`collabVisible` 改为依赖真实字段并保留缺省全开；
  新增 `expenseVisible/budgetVisible/costVisible`，据此隐藏预算卡（含单列栅格）、头图预算 pill、
  站点费用 chip。验证：`npm run build` + `npm run check:i18n`（无新增 i18n 键）
- [x] 2.4 前端全套回归：`cd frontend && npm test` 全绿（10 files / 170 tests）

## 3. 端到端 + 收尾

- [x] 3.1 接口级验证（**未起真机服务**，由 pytest 覆盖）：分享/受邀编辑详情回 `expenses:false`、
  老行程 `all true`、collab 关闭后新签发 409 + 既有 token 仍 200
  （`tests/test_share_settings_parity.py::test_share_and_edit_paths_mirror_owner_settings`
  与 `::test_existing_share_link_survives_collab_toggle`）
- [ ] 3.2 归档：全部 tracked 完成后 `openspec archive share-settings-parity`（由编排侧执行，本轮只 keep 未归档）
