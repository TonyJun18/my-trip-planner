# flexible-date Specification

## Purpose

给「知道去哪、还没定哪天走」的用户一条确定性出口：按目的地季节知识 + 周末对齐规则给出
≤3 个建议出行窗口（含理由与 `basis=rule_based` 标注），前端一键预填双日期。
不改变 `PlanRequest` 的日期必填契约，不生成无日期草案，不猜节日与价格。

## ADDED Requirements

### Requirement: 建议出行窗口（纯函数）

系统 SHALL 提供 `suggest_date_windows(destination, duration_days, month_hint=None,
today=None, limit=3)`，返回 ≤`limit`（≤3）个窗口，每项含
`{start, end, label, reason, season, basis, confidence}`，其中 `basis` 恒为 `"rule_based"`。
窗口 SHALL 满足：`end = start + duration_days - 1`；`start` 严格晚于 `today`；同一组入参
（含显式 `today`）SHALL 输出完全一致（确定性，不读系统时钟以外的状态）。

#### Scenario: 命中目的地最佳季节

- **WHEN** 查询 `destination="三亚"`、`duration_days=3`、`today=2026-12-01`（知识库 best_season=winter）
- **THEN** 返回的窗口全部落在冬季月份，`confidence="high"`，`reason` 含季节说明

#### Scenario: 未命中目的地退化

- **WHEN** 查询一个不在 23 个目的地知识库中的城市
- **THEN** 仍返回 ≤3 个通用季节窗口，`confidence="low"`，`reason` 明说「不在本地季节知识库，建议自行核实」

#### Scenario: 跨年冬季窗口

- **WHEN** `today=2026-11-20` 且目的地 best_season=winter
- **THEN** 存在窗口跨年（`start` 在 12 月、`end` 在次年），日期对象加法正确（非 12 月 33 日这类非法值）

### Requirement: 窗口端点

系统 SHALL 提供 `GET /planner/date-windows`（登录必需）：参数 `destination`（必填）、
`duration_days`（1–14，缺省取目的地 `suggested_days`）、`month`（`YYYY-MM`，可选）、
`limit`（1–3，缺省 3）。端点 SHALL 为纯读取：不写库、不改任何表、不发起外部请求。
`duration_days` 越界、`month` 格式非法、`limit` 越界 SHALL 返回 422。

#### Scenario: 参数非法

- **WHEN** 请求 `duration_days=30` 或 `month="2026-13"`
- **THEN** 返回 422，不返回窗口列表

#### Scenario: 未登录

- **WHEN** 未登录访问 `/planner/date-windows`
- **THEN** 返回 401

### Requirement: 前端一键预填

`PlanWizard` 日期区 SHALL 提供「还没定日期」入口，展示窗口卡（季节 + 理由 + basis 标注 +
起止日期），点击「用这个」SHALL 仅预填 `start_date` / `end_date` 两个字段：
不得自动提交表单、不得跳过既有日期必填校验、不得改变既有埋点触发时机。

#### Scenario: 预填后仍可改

- **WHEN** 用户选择一个建议窗口后手动改 `end_date`
- **THEN** 表单按新值提交，窗口选择不覆盖用户修改

#### Scenario: 无结果不阻塞

- **WHEN** 端点返回空列表或请求失败
- **THEN** 弹层显示「暂时给不出建议，请直接选日期」，日期输入仍可正常手填（静默降级、不弹全局错误）
