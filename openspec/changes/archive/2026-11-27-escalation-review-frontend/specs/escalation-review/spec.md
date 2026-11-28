# escalation-review Specification

## Purpose

把已存在于后端的「需人工复核」信号（`Trip.escalated` 派生属性 + `GET /trips/escalations`
评审队列）接进前端：行程列表徽标、详情页提示条、分页评审队列页三个只读入口；
可测逻辑沉到纯函数（`utils/escalationView.js`）用 vitest 覆盖；不做通知与处理状态，
不假装有人值守；提示条不进导出产物。

**载荷与原因取值（2026-11-28 按后端实测校正）**

- `GET /trips/escalations` 的真实形状是**嵌套**的：`items[].{trip_id,title,destination,
  start_date,end_date,budget,escalated_at}` + `items[].quality.{reason,summary,issues,score}`
  （`backend/app/schemas/escalation.py`），不是早期草稿描述的扁平 `items[].reason`；
  前端 `mapEscalationItem` 负责摊平后给展示层用。
- `reason` 的真实取值域只有 `finalized` / `low_confidence` / `degraded`
  （`escalation_service.escalation_summary`，`passed=false` → `low_confidence`）。
  早期草稿里的 `critic_failed` **在全仓后端零命中、永不发出**，仅作前端兼容键保留。
- 契约由 `backend/tests/test_escalation_contract.py` 回归锁定（6 例）。

## ADDED Requirements

### Requirement: 行程列表「需复核」徽标

行程列表 SHALL 在 `escalated=true` 的行程卡上渲染「需复核」徽标（数据源为既有
`TripOut.escalated`，**不新增请求**）；响应中缺该字段（老版本载荷）时 SHALL 不渲染徽标
且不报错。徽标文案 SHALL 走 i18n（zh/en 双侧）。

#### Scenario: 低置信行程在列表可见

- **WHEN** 用户打开行程列表，其中一条行程最新 plan 命中 finalized / passed=false / degraded 任一信号
- **THEN** 该行程卡渲染「需复核」徽标，其余行程不渲染

#### Scenario: 老载荷缺字段不炸

- **WHEN** 列表响应中某条行程没有 `escalated` 字段
- **THEN** 该卡不渲染徽标，页面其余功能正常

### Requirement: 详情页复核提示条

行程详情页 SHALL 在 `escalated=true` 时渲染提示条，展示原因标签（`finalized` /
`low_confidence` / `degraded`，未知原因原样显示）、摘要、问题列表（最多 5 条，为空则不渲染
列表区）、评分与 `basis` 标注；提示条 SHALL 位于质检卡之后、`exportEl` 之外，并在打印样式中
隐藏。提示条 SHALL NOT 阻塞任何既有操作（不弹窗、不拦截修订）。

#### Scenario: 原因与摘要可见

- **WHEN** 用户打开一条 `escalated=true` 的行程详情
- **THEN** 提示条显示原因标签、摘要、≤5 条问题与 basis 标注，且不阻塞「AI 调整行程」

#### Scenario: 未知原因不猜测

- **WHEN** 后端返回的 `reason` 不在已知映射表内
- **THEN** 提示条原样显示该字符串并标 `basis=rule_based`，不推测语义

#### Scenario: 不进导出产物

- **WHEN** 用户点击「导出 PDF / 导出图片」
- **THEN** 生成的产物不含提示条内容

### Requirement: 评审队列页（只读）

系统 SHALL 提供 `/escalations` 页面：分页展示当前 owner 的需复核行程（复用
`GET /trips/escalations`），支持按原因筛选（前端纯函数 `filterEscalations`），
未登录时跳转登录；空态文案 SHALL 为「当前没有需要人工复核的行程」，不得表述为
「全部通过」。页面 SHALL 显式声明该队列为只读、系统不会自动联系真人。

#### Scenario: 队列分页与空态

- **WHEN** 用户打开 `/escalations` 且无命中行程
- **THEN** 显示空态文案「当前没有需要人工复核的行程」与只读说明

#### Scenario: 未登录

- **WHEN** 未登录用户访问 `/escalations`
- **THEN** 路由守卫跳转登录页，登录后回跳 `/escalations`

### Requirement: 纯函数可单测

`utils/escalationView.js` SHALL 暴露三个纯函数：`escalationReasonLabel(reason, t)`、
`escalationIssueLines(item, max=5)`、`filterEscalations(items, { reason })`；
未知 reason SHALL 返回原文（标签函数）或空数组（筛选函数），不得回退为「全量」。

#### Scenario: 筛选未知原因返回空

- **WHEN** 调用 `filterEscalations(items, { reason: 'nope' })`
- **THEN** 返回空数组（而不是全部 items）
