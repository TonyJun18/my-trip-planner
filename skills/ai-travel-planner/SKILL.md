---
name: ai-travel-planner
display_name: AI 旅行规划
display_name_en: AI Travel Planner
description: "全栈 AI 旅行规划器：多 Agent 编排、结构化行程生成、质检重生成、用户修订执行。Use when users need a travel planner app, itinerary generator, or multi-agent structured-output pipeline."
description_zh: "全栈 AI 旅行规划器：多 Agent 并行采集（景点/天气/酒店/餐饮/交通/折扣）→ Planner 整合 → 质检专家评审重生成 → 对话式原子修订。确定性规则优先（每日≤5站、游玩≤8h、自驾距离闸门），所有 LLM 输出过强 Schema 校验，真实数据不造假。把想法变成可执行、可修订、可分享的行程。"
description_en: "Full-stack AI travel planner: multi-agent parallel collection (attractions/weather/hotels/food/transport/discounts) → Planner integration → quality-gate critic with regenerative feedback → conversational atomic revisions. Deterministic rules first (≤5 stops/day, ≤8h playtime, driving-distance gates), all LLM output validated against strong schemas, real data only. Turns ideas into executable, revisable, shareable itineraries."
version: 1.0.1
author: TonyJun18
license: MIT
platforms: [any]
metadata:
  source: my-trip-planner (https://github.com/TonyJun18/my-trip-planner)
  domain: travel
  agents: [FastAPI+LangGraph re-implementation]
---

# AI Travel Planner — 可移植技能

把「多 Agent 协作 → 结构化行程 → 人工修订」做成一个跨项目可复用的方法论与实现骨架。
不是某个仓库的文档：这里是**可行走的抽象**，可用于评审既有实现、或从零搭一个旅行规划器。

## 什么时候用

- 用户要「AI 旅行规划 / 行程生成 / 多 Agent 结构化输出」应用或 API。
- 评审/对比一个已有旅行规划器的架构（多 Agent 编排、质检闭环、修订链路）。
- 把某个语言/框架的实现翻译到另一个栈（FastAPI↔Node↔Go 等）时保持口径一致。

## 核心原则（先行，任何实现都要遵守）

1. **确定性规则优先于 LLM**：校验/推理（营业时间、节奏、自驾距离、预算）用规则引擎，零 LLM 成本、可单测。
2. **LLM 排程约束与确定性阈值同口径**：节奏/排程约束对齐硬阈值（如每日 ≤5 站、每日景点 ≤8h），避免「LLM 排 6 站 → 规则报警 → 备选挪松」的拉锯。
3. **诚实口径标注**：每个产物带 `source`（`rule_based` / `llm` / `template` / 系统观察 / 系统推断），前端可透出。LLM 与规则产物分节注入。
4. **降级不阻断**：质检/推送/偏好推断失败 → try/except + 降级放行 + `logger.debug`，绝不阻断主流程（质检走「degraded 放行」契约）。
5. **LLM 输出必须过 Pydantic/Schema 强校验**：字段/类型/日期/预算范围，校验失败把错误摘要喂回 LLM 自纠正（最多 3 次）。
6. **AI 只出指令，代码执行**：修订（diff）由 LLM 生成结构化指令，编排层原子应用（存在性/类型/位置校验，任一失败整体回滚）。
7. **真实数据，不造假**：POI/天气/价格来自真实 API（无 key 时显式降级，绝不硬编码假数据）。

## 工作流

### 阶段 0：需求澄清（可选主动提问）
- 离散选项/枚举用**选项式提问**（chips，不用开放式问答）——回答成本低、结构化。
- 问题按价值排序，只问影响行程形态的（目的地/日期/人数/预算/偏好/节奏）。
- 未回答的问题**忽略**，不阻塞；已回答的 Q&A 作为上下文注入规划。

### 阶段 1：多 Agent 采集（并行）
- **单一职责**：每个采集 Agent 只做一件事——理解偏好/需求 → 选关键词 → 调工具回来。
- 典型 Agent 集：景点搜索 / 天气查询 / 酒店推荐 / 餐饮 / 大交通 / 折扣规则 / 机票特价。
- 并行编排（`asyncio.gather`）；编排层代码补位（餐饮搜索、预算校准）。
- **采集失败的源**：明确告知 Planner，让它仍能编排（部分失败 → 优雅降级）。

### 阶段 2：Planner 整合（无工具）
- PlannerAgent **不调工具**，只整合团队产出；所有上下文注入都走「分节注入」：
  ①用户需求摘要 ②出行性质约束（trip_type→节奏/住宿/取舍） ③节奏档确定性约束
  ④多城市顺序约束 ⑤主动提问 Q&A ⑥历史画像（有才注入）⑦失败源清单。
- 输出经强 Schema 校验（见下「产物契约」），校验失败自纠正（最多 3 次）。

### 阶段 3：Evaluator-Optimizer 质检（Critic，无工具）
- 独立质检 Agent 从日程/预算/地理/后勤/完整性五维审查，输出 `CritiqueSchema`（score 0-100，passed 阈值固定）。
- 不过审 → 带反馈重生成（最多 2 轮后强制定稿）；质检调用失败 → **降级放行**（不阻塞用户）。
- 进阶：Critic 直接产出**可执行的修订 diff**（`CriticFixSchema`，与 ReviseDiff 同契约）→ 编排层应用成功则不必整段重生成（省一次大生成、保留其余站点细节）。

### 阶段 4：用户修订（对话式）
- 用户自然语言改行程 → ReviseAgent 生成结构化 diff（`ReviseDiff`：replace/add/remove/reorder）。
- 编排层代码原子应用：存在性/类型/位置校验，任一失败整体回滚、报错让用户重说。
- 修订后跑一轮 mini-Critic 复核（`ReviseCriticAgent`）——未通过且可精确修复时附带 `fix`（与 diff 同契约）。
- 修订**可回退**（历史版本），每次 diff 前端可预览。

### 阶段 5：定稿附属产物（servicing，确定性优先）
- 市内通勤视图（复用驾驶 legs，代码生成）、酒店入住指引（模板 + LLM 润色）、站点折扣（Tavily，无来源硬闸门丢弃）。

## 硬规则（不可违背）

| 规则 | 值 |
|---|---|
| 每日最大站点数 | 5（`MAX_STOPS_PER_DAY`） |
| 每日景点游玩总时长上限 | 8 小时（`MAX_PLAY_MINUTES_PER_DAY`） |
| 自驾距离 | 单段 ≤ 120km / 150min；单日 ≤ 300km（DrivingGate） |
| 质检通过线 | score ≥ 80（与 Critic prompt 同口径） |
| 重生成轮数上限 | 2 轮后强制定稿（`AGENT_MAX_REVIEW_ROUNDS=2`） |
| 输出自纠正上限 | 3 次 |
| 修订 diff 原子性 | 任一动作失败 → 整体回滚 |
| 计划周期 | 1–31 天（PlanSchema.days） |

## 产物契约（语言无关的 JSON 骨架）

```jsonc
{
  "destination": "杭州",
  "days": [
    {
      "day_number": 1, "date": "2026-11-20", "theme": "西湖经典线",
      "stops": [
        { "name": "断桥", "type": "attraction", "lat": 30.26, "lng": 120.15,
          "estimated_cost": 0, "duration_minutes": 90, "description": "..." }
      ]
    }
  ],
  "budget": { "total_estimated": 3560, "by_type": {"transport": 800, "hotel": 1200},
               "currency": "CNY" },
  "_orchestration_filled": ["hotels", "warnings", "transport", "discount_rules",
                            "flight_deals", "transit", "checkin", "discounts",
                            "bookings", "language"],
  "warnings": ["酒店搜索失败，已用通用描述替代"]
}
```

- 站点 `type` ∈ `attraction|food|hotel`；坐标可空（无则前端不画点）。
- 编排层专填字段（hotels/transport/discounts…）**LLM 不生成**，由代码回填，防幻觉价格/折扣。
- 每个附属产物诚实标注 `source` 与 `price_kind`（如 `from`=最低起价非实价），无来源即丢弃。

## 测试策略（可移植）

- **FakeLLM 测试替身**：覆写 `PROVIDER_REGISTRY["deepseek"]` 为 DummyProvider + monkeypatch agent 函数 → 全链路测试不耗 token、不依赖网络。
- **确定性规则单测**：TimeGate / DrivingGate / plan_b / 质检阈值——零 LLM，直接断言。
- **API 级集成测试**：真实 HTTP 客户端 + 测试库（TRUNCATE 清单含所有快照表，防脏数据）。
- **真实数据夹具**：把真实页面/响应存 fixture（如机票天巡页 md），解析器直接测，不 mock 网络。

## 已知边界（诚实声明）

- 预算为**估算**（城市类目参考价），非实时报价；实时比价需 OTA 联盟/分销 API（另一条工程线）。
- 机票/酒店价格默认 `price_kind="from"`（最低起价，非所选日期实价），口径透明。
- 天气概率字段（chanceofrain）非所有源都有 → 降水概率 >60% 阈值**不裁决**（仅透出）。
- LLM 排 6 站 + 规则报警 → 备选挪松的拉锯：**同步口径**（见原则 2），不要互打补丁。

## 参考实现

- 完整参考：`https://github.com/TonyJun18/my-trip-planner`（FastAPI + LangGraph + Vue3，MIT）。
- 本技能附带的 `references/itinerary-json-schema.json` 是语言无关的产物契约；`scripts/validate_itinerary.py` 是强校验的一行示例。

## 精简自述（给各 agent 的一句话）

把「多 Agent 协作 → 结构化行程 → 人工修订」做成可移植方法论：确定性规则优先、LLM 只做生成与质检、所有输出过 Schema 强校验、修订走「AI 出指令代码执行」的原子 diff。