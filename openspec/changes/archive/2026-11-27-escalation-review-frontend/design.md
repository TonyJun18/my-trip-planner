# Design

## Context

既有资产（逐条核验在案）：

- `backend/app/services/escalation_service.py`——`escalate_from_quality(plan)` 派生三信号
  （`finalized` 达最大评审轮强制定稿 / `passed=false` Critic 或修订复核未通过 /
  `degraded` Critic 调用失败降级放行），`escalation_summary(plan)` 摘要截断 5 条；
  `list_escalations(db, owner, offset, limit)` owner 隔离 + 分页。
- `backend/app/api/v1/trips_escalations.py`——`GET /escalations`（登录必需，注册在
  `trips_crud` 之前防 `/{trip_id}` 吞）。
- `backend/app/models/trip.py:81`——`Trip.escalated` 派生属性；`schemas/trip.py:134`
  `escalated: bool = False` 随 `TripOut` 下发（零端点改动）。
- `backend/app/schemas/escalation.py`——`EscalationOut`（行程元信息在顶层；
  `reason/summary/issues/score` 嵌在 **`quality`** 子对象 `EscalationQualityOut` 下）。
- `backend/tests/test_escalation.py`——15 例：三信号派生 / 摘要截断 / owner 隔离 / 队列端点。
- 前端可复用范式：`frontend/src/utils/mapLinks.js` + `mapLinks.test.js`（纯函数 + vitest，
  前端唯一既有单测范式）；`components/QualityReportPanel.vue`（质检展示与 basis 标注）。

缺口：`grep -ri escalat frontend/src` = **0 命中**（11-20 §五 + 本 change 复跑一致）——
能力存在但用户不可见。

硬边界：零凭证；不改后端逻辑；不做「假装有人」的承诺文案；提示条不进导出产物。

## Goals / Non-Goals

- **Goals**：①行程列表看出哪些要复核；②详情页看清为什么（reason/summary/issues/score）；
  ③有分页评审队列入口；④纯函数可单测；⑤载荷契约有回归锁。
- **Non-Goals**：通知/消息通道；处理状态与指派；自动修订低置信行程；后端新端点；
  多语言扩张（zh/en 双侧即可）。

## Decisions

### D1. 只读三入口（列表徽标 / 详情提示条 / 队列页），不做写操作

三入口各有不可替代的用途：列表回答「哪条要复核」（发现），详情回答「为什么」（诊断），
队列回答「一共多少、按原因排序看」（工作流）。处理状态（谁看过/谁接手）需要新状态表
与权限语义，且在没有真人值守时**会制造「有人在处理」的假象**，与本仓库诚实口径冲突，
因此本期只读；队列页文案显式写明「自托管功能：系统不会自动找人」。

### D2. 纯前端消费既有契约，零后端改动

`TripOut.escalated` 已随列表下发、`GET /trips/escalations` 已分页——再包一层后端只增加
面。唯一后端动作是**契约回归测试** `test_escalation_contract.py`：断言前端依赖的字段
（`items[].{trip_id,title,destination}` 与 `items[].quality.{reason,summary,issues,score}`）
与 `total` 存在且 `issues` 长度 ≤5，并锁 `reason` 的真实取值域
`{finalized, low_confidence, degraded}`。它不新增行为，只为「后端重构静默打穿前端」上锁
（若字段缺失即 Red，属回归而非新实现）。

> 2026-11-28 按后端实测校正：原文把载荷写成扁平
> （`trip_id/title/reason/summary/issues/score` 同层），实际摘要在 `quality` 下；
> 且原文未限定 `reason` 取值域，规格别处又错写 `critic_failed`（后端零命中）。
> 契约测试已按真实形状与取值域落地（6 例全绿）。

### D3. 纯函数放 `utils/escalationView.js`，组件只做渲染

前端无 vue-test-utils，组件不可单测；把可测逻辑（原因标签、issues 截断、原因筛选）
沉到纯函数里用 vitest 跑，组件退化为渲染壳——与 `mapLinks.js` 既有范式一致。

### D4. 提示条位置：质检卡之后、`exportEl` 之外

与 `TripDetailQaCard`（11-10 补线）、`TripDetailRatingCard`（11-08）同一约定：交互/提示类
内容不进 PDF/截图；并自带 `@media print { display: none }` 双保险。

### D5. 诚实口径

- `reason` 未知值 → 原样显示（不猜测语义），并标 `basis=rule_based`；
- `issues` 为空 → 不渲染列表区（不编造原因）；
- 队列空 → 空态文案「当前没有需要人工复核的行程」（而不是「已全部通过」——数据只说明
  没有触发信号，不等于质检全过）。

## 备选方案与被否理由

### 被否 A：把「评审队列」做成后端新端点（筛选/排序/统计在 SQL 里做）

否决理由：`GET /trips/escalations` 已具备分页与 owner 隔离，`items[].reason` 已足够
前端筛选（单用户量级 ≤ 数百条）；新端点会引入第二个真相源，且统计口径（按 reason 计数）
用前端 `filterEscalations` 即可，无需 SQL。

### 被否 B：只做详情页提示条（不做列表徽标与队列页）

否决理由：详情页要求用户先点进某条行程才可能发现「它需要人工复核」，等于把发现成本
转嫁用户；11-20 §五 的差距链条正是「用户不知道哪些行程低置信」。列表徽标是零请求成本
（字段已下发）的最小解法。

### 被否 C：加「标记已处理 / 指派给某人」写操作与状态字段

否决理由：需要新表（处理人、时间、结论）、并发与权限语义，且没有真人值守时状态会陈旧
失真；本期只读可以立刻落地并保持诚实。重开条件：出现真实值守流程（自托管者接人工 SLA）。

### 被否 D：把 escalated 信号做成 PWA 通知 / 邮件

否决理由：违反「不假装有人」与零凭证边界（邮件需 SMTP 凭证）；事件通知链路已有
（`event_service` + `TripEventFeed`），但那是行程事件，不是「需要人工介入」。
