# Proposal

## Why

KAYAK Ask AI 官方 2026-11-17 给出量化实证：**30% 的采样对话含弹性 / 开放式日期请求**，并把
「Buy vs. Wait → 最便宜出行日期」做成对话入口标配（2026-11-23 竞品分析 §一.1）；
Expedia 三品牌同期铺开 Natural Language Search / Activity Planner（10-28）；
Highlights 用「一句话输入、40 秒出全日程」把起点摩擦压到最低（11-23 §一.3）。

我们的起点是结构化表单，且 **`PlanRequest.start_date` / `end_date` 是必填**（`schemas/agent.py:48`
起，`start_date: date` 无默认值），表单层也强制双日期——「**知道去哪、但还没定哪天走**」这个
最高频的真实起点在我们这里没有出口，用户只能随便填个日期或者先去别处定日期。

缺口一句话：缺的是「**没定日期时的建议窗口 + 一键套用**」，不是「无日期的行程生成」
（后者牵动排程/天气/营业时间/ICS 全链路，见 design 被否 A）。

## What Changes

- **纯函数**：新增 `services/date_window_service.py`——
  `suggest_date_windows(destination, duration_days, month_hint=None, today=None, limit=3)`
  → ≤3 个建议窗口 `[{start, end, label, reason, season, basis:"rule_based", confidence}]`：
  - 目的地命中 `inspiration_service.DESTINATIONS` 的 `best_season` → 窗口落在该季节（季节→月份区间：
    spring 3–5 / summer 6–8 / autumn 9–11 / winter 12–2，跨年正确处理）；
  - 未命中的目的地 → 退化为「未来 12 个月内的通用季节窗口」并 `confidence="low"`（诚实标注，
    不假装知道当地最佳季节）；
  - 起始日优先对齐**周六**（周末出行默认），完全确定性（同一 `today` 输入同样输出）；
  - `month_hint`（如 `2027-02`）给定时优先该月内的窗口；
  - **不猜节日、不猜价格**（无节日表 / 无实时价，明确超出零凭证边界）。
- **API**：`GET /planner/date-windows?destination=&duration_days=&month=&limit=3`（登录必需，
  纯读取、零落库；`limit` ≤3、`duration_days` 1–14、`month` 非法格式 422）。
- **前端**：`api/modules/dateWindows.js` 封装；`views/PlanWizard.vue` 日期区增「还没定日期？
  看建议窗口」次级按钮 → 弹层 3 个窗口卡（季节标签 + 理由 + `basis=rule_based` 标注 + 起止日）
  → 点击「用这个」预填 `start_date` / `end_date`（**仍保留必填校验**，不自动提交表单）；
  i18n `dateWindow.*` 约 10–12 键 ×2。
- **不做**：`PlanRequest.start_date` 改可空（见 design 被否 A）；无日期生成草案行程；
  LLM 推荐日期；价格/节日猜测；日历订阅式「帮我盯日期」。

## Capabilities

### New Capabilities

- `flexible-date`: 未定日期时的确定性建议出行窗口——复用目的地季节知识 + 周末对齐规则，
  返回 ≤3 个带理由与 `basis=rule_based` 的窗口，前端一键预填双日期；不改变排程必填约束。

### Modified Capabilities

- 无。`inspiration-service`（目的地推荐）只被读取（`DESTINATIONS[].best_season`），不改其输出。

## Impact

- **后端**：新 `services/date_window_service.py`、`api/v1/planner.py` 增 1 个 GET 端点
  （注册在 `/{trip_id}` 类路由之前，防路径吞噬）；复用 `inspiration_service` 知识库，零新数据源。
- **测试**：`backend/tests/test_date_windows.py`（纯函数约 12 例 + API 4 例）。
- **前端**：`api/modules/dateWindows.js`、`PlanWizard.vue`（日期区 + 弹层）、i18n 约 11 键 ×2。
- **零破坏**：端点只读、字段新增；`PlanRequest` 契约不变（日期仍必填）；零新依赖。
