# Agent Note: 文档权威地图与 OpenSpec / Agent Notes 分工

Status: implemented

## Problem

本仓在治理落地前有**五处自称「唯一事实源」**的文档，彼此边界靠口头默契：

1. `docs/night-build-manual.md` 自称「夜间无人值守开发流水线的唯一行为契约」；
2. `docs/night-build-todo.md` 自称「任务唯一事实源」；
3. `openspec/specs/*/spec.md` 是能力行为契约；
4. `README.md`（46KB）同时承载产品功能、技术栈、目录结构、启动、环境变量、API 一览、多 Agent 架构、Agent 运行时、质量兜底、夜间流水线、测试、迁移、已知局限；
5. Hermes 侧的项目技能事实上是 agent 的入职材料。

在这种状态下新增任何文档体系，结果都是第六套并行事实——同一个事实要在多处同步，每处都会漂移。因此治理的第一件事不是写文档，是**划地盘**。

## Decision

**AGENTS.md 只是索引与约束，不拥有任何事实。** 它回答「进来先读什么、命令在哪、改哪里、改完留什么、推送前证明什么」，具体事实一律链接出去。这条直接照搬 Clawlet 的「通过链接引用其他文档的事实，不得重复维护」。

权威地图（每个事实一个 owner）：

| 事实类型 | 唯一权威 |
|---|---|
| 常驻命令、约束、行为准则、红线的存在性 | `AGENTS.md` |
| 产品功能、快速启动、环境变量、API 一览 | `README.md` |
| Agent 运行时设计 | `docs/agent-runtime-design.md` |
| 对话 × 行程数据流设计 | `docs/chat-trip-data-flow-design.md` |
| 能力级行为契约 | `openspec/specs/<capability>/spec.md` |
| 变更前规格与验收 | `openspec/changes/<date>-<slug>/` |
| 交付后的决定理由 | `.agents/notes/implemented/<class>/` |
| 夜间流水线行为契约 | `docs/night-build-manual.md` |
| 任务队列 | `docs/night-build-todo.md` |
| 竞品观察与夜间事实 | `docs/nightly/**` |
| 冻结历史 | `docs/adr/`、`docs/archived/`（只读） |
| 对外分发技能包 | `skills/ai-travel-planner/` |

两条配套规则：

- **`docs/nightly/**` 是观察，不是决定。** 竞品分析写出「巨头都在做 agent 预订」属于事实；「所以我们也做」属于决定，必须进 Note 或 OpenSpec change。
- **`docs/adr/` 冻结。** 现有 `0001-content-discovery-layer.md` 保留为历史，新决定一律进 `.agents/notes/`，不再新增 ADR。两个决策目录并存是漂移的温床。

## Alternatives considered

- **新建 `docs/ARCHITECTURE.md` 承载架构事实，把 README 的架构段搬过去。** 否决：`docs/agent-runtime-design.md` 与 `docs/chat-trip-data-flow-design.md` 已经存在且质量足够，再建一份 ARCHITECTURE 只会多一个需要同步的副本。搬迁 46KB README 的正文也会制造一次与治理目标无关的大 diff。
- **把 Agent Notes 合并进 `openspec/changes/*/design.md`。** 否决：OpenSpec 只覆盖有变更提案的工作，CI/CD、部署、治理、hotfix 永远没有 change 目录。且实测 16 份 `design.md` 里 0 份有替代方案章节，说明它当前不承担「记录为什么」的职责。
- **继续用 `docs/adr/` 做决策记录，不引入 Notes。** 否决：ADR 只有「编号 + Context / Decision / Considered Options / Consequences」，没有生命周期（proposed / rejected）、没有按 class 检索、没有格式校验。本仓的 ADR 惯例连编号都停在 0001，说明它没有形成节奏。
- **让 AGENTS.md 也承载架构概览。** 否决：一旦它开始拥有事实，就会和 README、design 文档形成三方同步，且它每次被读的成本会从 5KB 涨到 20KB——正是当前项目技能已经踩过的坑。

## Consequences

- **`README.md` 只改一行**：在 `## 目录结构` 附近加指针指向 `AGENTS.md` 与 `.agents/notes/README.md`，正文不动。
- **`AGENTS.md` 的维护成本被结构性地压住**：任何「多写点背景」的诱惑都会被「它不拥有事实」这条规则挡回去。
- **`docs/adr/` 成为只读历史**，`0001` 保留原样。
- **竞品分析的行动项有了明确去向**：观察留在 nightly 报告，行动进 `docs/night-build-todo.md`，落地后的决定进 Note。
- **风险**：地图本身会过期。缓解是把它同时写进 `AGENTS.md` 第 1 节、本 Note 和 `doc-standards` 技能——三处都是「改文档时的必经之路」，不是三份独立副本（后两处引用本 Note，不重述表格）。
