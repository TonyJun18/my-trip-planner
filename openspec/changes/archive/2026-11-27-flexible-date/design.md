# Design

## Context

既有资产（逐条核验在案）：

- `backend/app/schemas/agent.py:48` `PlanRequest`——`start_date: date` / `end_date: date`
  **无默认值**（必填）；同处已有 `pace` / `cities` / `open_slots` / `dietary` 等可选结构化字段，
  说明「可选字段不影响既有行为」是本仓库的既有演进范式。
- `backend/app/services/inspiration_service.py:34` `SEASONS` / `_SEASON_LABEL` /
  `DESTINATIONS[]`（每项含 `best_season`：spring/summer/autumn/winter/all、`budget_tier`、
  `est_daily_budget`、`suggested_days`）——**23 个目的地知识库已在，纯规则零凭证**。
- `backend/app/api/v1/inspiration.py`——独立 router + 登录必需 + `basis="rule_based"` 口径标注，
  是本 change 端点的直系范式（同样是「读侧派生、不改表」）。
- `backend/app/services/time_validation.py` / `weather_validation.py`——排程链路**强依赖**
  实际日期（营业时间按星期判定、天气按日期取预报）；`export_service.build_trip_ics`
  用 start_date 生成 VEVENT。这是「不能改成无日期」的核心原因。

缺口：没有「未定日期 → 建议窗口」的读侧能力；用户被迫先自己定日期才能进规划。

硬边界：零凭证 / 零 LLM / 不猜节日与价格 / 不改 `PlanRequest` 契约 / 不自动提交表单。

## Goals / Non-Goals

- **Goals**：①确定性建议 ≤3 个出行窗口（含理由与 confidence）；②季节知识与目的地匹配；
  ③周末对齐；④前端一键预填但仍走必填校验。
- **Non-Goals**：无日期生成行程；改必填约束；LLM 推荐；价格/节假日/天气最优日期；
  自动下单或盯价（盯价见 `2026-11-22-price-watch-mini`，且不接实时价）。

## Decisions

### D1. 「建议窗口 + 一键预填」，不做「无日期生成」

排程链路的事实：`time_validation` 按星期判定营业/闭馆、`weather_validation` 按日期取预报、
`dynamic_facts` 按具体日期算周一闭馆与特别日、`export_service` 用 `start_date` 生成 ICS。
让 `start_date` 可空会把「假日期」一路带进 plan 产物、质检与导出，与诚实口径直接冲突，
且改造面覆盖 pipeline / revise / property_qa / quality_report（L 规模）。

因此本期只解决「**用户不知道选哪天**」：给出建议窗口，用户点一下即得到真实日期，后续链路零改动。

### D2. 季节→月份映射表 + 跨年处理

`_SEASON_MONTHS = {spring: (3,5), summer: (6,8), autumn: (9,11), winter: (12,2)}`；
`best_season="all"` 时优先「出发日所在季节 + 下一个季节」的两个窗口（覆盖近期可出行）；
`winter` 跨年（12 月 → 次年 2 月）时窗口的 `end` 落在次年，`start/end` 用 `date` 对象自然跨年。

### D3. 周六对齐 + 完全确定性

候选起点 = 「≥ today+7 天的第一个周六」按季节过滤后取前若干，再按 `duration_days`（缺省用
`suggested_days`）推 `end = start + duration_days - 1`。函数签名接受显式 `today`，测试传固定日期
→ 输出可断言（不依赖系统时钟，避免「周一跑绿周五跑红」的假失败）。

### D4. 未知目的地：退化 + 降 confidence，不假装

目的地不在 23 个知识库里时，返回通用季节窗口（按当前季节与下一季节），`confidence="low"`，
`reason` 明说「该目的地不在本地季节知识库，以下按通用季节给出，建议自行核实」。绝不编造
「最佳季节」，也不联网查。

### D5. 前端保持必填约束

「用这个」只写 `start_date` / `end_date` 两个表单字段，不提交、不影响既有校验与打点
（`plan_submitted` 仍由用户点击提交触发）。

## 备选方案与被否理由

### 被否 A：`PlanRequest.start_date` 可空 + 全链路「无日期草案」

否决理由：①`time_validation` / `weather_validation` / `dynamic_facts` / `export_service`
全部按具体日期计算，无日期就要么跳过这些 gate（质检覆盖率下降）、要么填占位日期
（假数据进产物、与 basis 诚实口径冲突）；②改造面覆盖 `pipeline` / `revise_service` /
`property_qa` / `quality_report` / `export` 五个模块，属 L 规模且回归风险高；③用户真正的
痛点只是「不知道选哪天」。若将来要做，必须先设计「草案模式」显式标注无日期且禁用时间类 gate
——作为独立 change 重开。

### 被否 B：LLM 推荐出行日期（「结合天气/人流/价格给最优日期」）

否决理由：天气/人流/价格都要真实数据源（凭证或实时价，见 10-10 price-alert-eval 与
11-09 weather-probability-eval 的关单结论），LLM 只能编造；且不可单测、不可复现，
违反「确定性规则优先于 LLM」。

### 被否 C：纯前端硬编码「下个周末 / 下个月 1 号」

否决理由：忽略目的地季节性（`best_season` 知识库就在后端，如三亚 winter、部分地区 spring），
且前端硬编码无法单测、无法被 `/planner` 之外的调用方复用；把规则放服务层纯函数后，
测试可固定 `today` 断言，成本更低。

### 被否 D：把建议窗口做成「日历订阅 / 盯日期降价」

否决理由：盯价需要实时价格源（10-10 已关单，11-15 降级为「用户录入台账」）；日历订阅是
导出侧能力（`export_service.build_trip_ics` 已有），与「选日期」是两件事。
