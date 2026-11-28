# Design

## Context

既有资产（逐条核验在案）：

- `backend/app/models/trip.py:34` `Trip`——已有 `share_token` / `edit_token`（特权分离）、
  `is_featured` / `gallery_blurb`、派生属性 `escalated`；**无 settings 列**（11-26 §五 核验）。
- `backend/app/services/feature_flags.py` + `api/v1/flags.py`——**全站** 4 键 kill switch
  （`tripDetail.ia.v2` + `.tabs/.hoist/.collapseDays`，env `FEATURE_FLAGS_JSON` 驱动，
  服务端回滚口，`frontend/src/utils/flags.js` 用 `useFlag()` 响应式读取）。
- `backend/app/api/v1/trips_share.py` + `services/share_lifecycle.py`——分享/受邀编辑令牌签发
  与生命周期（TTL / 吊销 / 密码保护 / 审计）。
- 前端模块入口：`components/ExpensePanel.vue`、`components/BookingPanel.vue`、
  `components/StoryCardGenerator.vue`、`components/PassportPanel.vue`、
  `views/TripDetailView.vue`（工作台 tab 编排）、`views/ShareView.vue`（免登录消费端）。
- 既有 JSON 列范式：`models/profile.py` 的 `behavior_memory_json` / `inferred_preferences_json`
  （可空 JSON，迁移用防御式幂等模板 `c7a9d1e2b3f4` / `f9e8d7c6b5a4`）。

缺口：无 per-trip 模块开关；功能全量暴露。

硬边界：开关只影响展示与新签令牌，**不删数据**、不吊销既有令牌、不改排程/质检、不做 RBAC。

## Goals / Non-Goals

- **Goals**：①按行程关闭 4 类模块（费用 / 预订 / 协作 / 行后故事）；②老行程零变化（缺省全开）；
  ③owner 与同伴视角一致；④`collab=false` 时后端拒绝**签发**新令牌（409 明确文案）。
- **Non-Goals**：删除数据；自动吊销；组织/团队策略；权限模型；按开关改 plan 生成；
  细到按钮级的开关矩阵。

## Decisions

### D1. `Trip.settings` 可空 JSON，白名单 4 键

`{"expenses": true, "bookings": true, "collab": true, "story": true}`，NULL 或缺失键 = 默认 `true`。
可空 JSON 的好处：零迁移回填、老行程语义天然「全开」、加键不迁移（新键缺省 true）。
白名单在 schema 层强制（`Literal` 键 + 未知键 422），避免拼写错误静默失效——
这比「随便存 dict」更符合本仓库的防御式习惯。

### D2. `collab` 开关必须有后端语义，否则是装饰

若只隐藏前端入口，`POST /trips/{id}/share` 仍可被直接调用，开关形同虚设。因此：
- `collab=false` 时，分享/受邀编辑的**签发**端点返回 409 + `collab_disabled` 错误码与文案；
- **已签发**令牌保持有效（否则会静默断掉同伴手里的链接，是比「关不掉」更糟的体验），
  但 UI 明说「已发出的链接仍可访问，如需收回请到分享设置撤销」——诚实且可操作。
- 只读消费（`ShareView` 读分享）**不受开关影响**：开关是 owner 的展示/签发偏好，
  不是对外契约的单方面撕毁。

### D3. 前端按开关隐藏模块 + 保持占位说明

关闭的模块在详情页**整块隐藏**（不渲染空壳），并在行程设置面板里说明「数据仍保留，重新打开即可见」。
同伴（`ShareView`）看到与 owner 一致的形态——避免「owner 看不到费用、同伴却看到」的信任问题。

### D4. 迁移防御式幂等

参照 `c7a9d1e2b3f4`（behavior_memory）/ `f9e8d7c6b5a4`（inferred_preferences）模板：
`has_table('trips')` → `get_columns('trips')` 查 `settings` → 才 `add_column(JSON, nullable=True)`。
本仓库踩过 `create_all` 先建表导致 `DuplicateTable`（`c2d4e6f8a0b2` 事故），迁移必须可重跑。

### D5. 命名与既有 `feature_flags` 明确区分

`settings`（行级、用户偏好）vs `feature_flags`（全局、env 驱动 kill switch）。
文档与代码注释都写清楚，避免后来者把两者混用（例如把 `collab` 开关写进 env flag 表）。

## 备选方案与被否理由

### 被否 A：bitmask 整数列（`settings_flags INT`）

否决理由：可读性差（排查线上要手算位）、加键需改位约定、JSON 化迁移与回滚成本更高；
本仓库已有可空 JSON 列的成熟范式（`behavior_memory_json` / `inferred_preferences_json`），
没有理由为 4 个布尔引入位运算。

### 被否 B：复用 `feature_flags`（或新建 per-trip flag 表）

否决理由：`feature_flags` 的语义是**服务端灰度/回滚 kill switch**（env `FEATURE_FLAGS_JSON`，
全站生效、`max-age=60`、由运维改）。把用户偏好塞进去会让「全站回滚」被个别行程的偏好污染，
也会让 `GET /api/v1/flags` 变成按行程返回（无鉴权端点，无法区分行程）。两者语义、生命周期、
权限主体都不同。

### 被否 C：只存前端 localStorage

否决理由：①跨设备/跨浏览器不一致（用户换机后模块又冒出来）；②`ShareView` 是免登录消费端，
读不到 owner 的 localStorage，同伴视角必然不一致；③自托管用户的核心诉求是「这个行程的数据形态」，
应是服务端事实而不是某台设备的显示偏好。

### 被否 D：开关关闭 = 删除/归档该模块数据

否决理由：破坏性且不可逆（用户手滑关掉费用，记账数据消失）；与「数据自由」定位冲突
（导出/中立立场强调用户数据属于用户）。开关只做展示与入口，数据始终保留。
