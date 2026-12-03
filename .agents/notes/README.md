# Agent Notes

Agent Note 记录影响本项目的提案或决定，保存代码与当前状态文档无法承载的东西：**当时的真实替代方案、放弃它们的理由、代价、以及什么条件下应当重新考虑**。

日常的事实（怎么启动、接口长什么样、某个模块现在做什么）不写在这里，写进 `README.md` 或 `openspec/specs/`。

## 与 OpenSpec 的分工

| 问题 | 谁回答 | 什么时候写 |
|---|---|---|
| 要做什么、验收标准是什么 | `openspec/changes/<date>-<slug>/` | 动手前 |
| 这个能力当前的行为契约是什么 | `openspec/specs/<capability>/spec.md` | 能力交付后由 change 归档产生 |
| **为什么是这个方案、放弃了什么、代价是什么** | **本目录** | 交付后，用现在时 |

普通功能改动由 `openspec/changes/*/design.md` 的 `## Decisions` 承担在途记录，**不额外写 Note**。

但下列任一类被改动时，**必须**写 Note（无论有没有 OpenSpec 变更）：

- 架构或模块边界
- 公共 HTTP / WebSocket 契约
- 持久化格式或线格式
- 安全规则
- 配置格式
- 测试策略与测试设施
- 流程与工具链（含 CI/CD、部署、治理本身）

是否属于上述类别是**语义判断**。`check_governance.py` 只校验 Note 自身的格式是否合法；**该不该写由 `code-review` 技能判断**，不要指望机器拦住漏写的 Note。

## 目录

```text
.agents/notes/{lifecycle}/{class}/yyyy-mm-dd-topic.md
```

`lifecycle` 是闭合集合：

- `proposed/` —— 实现前接受评审的提案，未完成或只完成一部分；
- `implemented/` —— 已交付的决定，用现在时描述当前事实；
- `rejected/` —— 认真考虑后拒绝的提案，只在理由仍能防止一个现实且诱人的错误时保留。

`archived/{class}/` 是活动生命周期之外的冻结历史树，只接收未来决策价值很低的 implemented Note。归档文件继续写 `Status: implemented`，但不作为当前权威。

`class` 也是闭合集合：`feature` `bug-fix` `simplification` `architecture` `process` `testing`。

日期是主题第一次提出的日期。文件名必须是 `yyyy-mm-dd-<非空主题>.md`。Note 之间用相对 Markdown 链接互引，不写裸文件名。

目录树就是工作清单，**不建条目索引**（`INDEX.md` 会被门禁判红）。

## 什么时候写

每个非平凡改动必须在同一变更中新增或更新至少一份 Note。优先更新已经拥有该决定的 Note，不要为同一决定开第二篇。

只有纯机械或严格局部的编辑可以豁免——不改变行为、结构、流程、约定或理由。

## 反转与取代

一份 Note 不能被改写成另一个决定。决定反转时新建 Note，并在两份里明确互链。

部分取代必须保留原 Note 并交叉链接；只有新 Note 完整保存了旧 Note 的全部独特理由、替代方案、后果与重新引入条件之后，旧 Note 才可以删除。

## 归档

当 implemented Note 描述的工作已完成，且其理由、替代方案、负面保证、安全规则或重新引入条件不太可能再指导未来决策时，可以归档。**年龄和字数只能用来发现候选，不能作为归档标准。**

归档时：移动到 `archived/{class}/`，保留 `Status: implemented`，紧接着加一行 `Archived: YYYY-MM-DD`。不要同时改正文事实。活动文档里的入链要改指当前权威、明确标为历史引用，或删除。

归档文件永久只读。

## 文件格式

所有活动 Note 统一格式，没有历史豁免。标题、状态和二级章节名是门禁使用的固定英文 token；正文用中文。

```markdown
# Agent Note: <标题>

Status: <status>
```

状态必须与所在生命周期目录一致：

- `Status: proposed`
- `Status: implemented`
- `Status: rejected — <一行拒绝理由>`

第一个二级章节必须是 `## Problem`。各生命周期的必需章节如下，可以在其间插入确有必要的专题章节，但必需章节不能缺失、不能重复。

### proposed

```markdown
## Problem
## Proposal
## Alternatives considered
## Acceptance criteria
## Risks
```

### implemented

```markdown
## Problem
## Decision
## Alternatives considered
## Consequences
```

验证现状可以额外用 `## Verification`。`Proposal`、`Plan`、`Migration plan`、`Acceptance criteria` 是提案期章节，**不能**留在 implemented Note 里。

### rejected

```markdown
## Problem
## Proposal
## Alternatives considered
```

拒绝理由直接写在状态行。

### Alternatives considered

每份活动 Note 都必须有这一节。只记录**真实考虑过**的替代方案以及落选原因；确实没有替代方案时直接说明原因。不要为满足格式虚构选项——内容是否诚实由作者和评审判断，门禁只管章节在不在。

## 目录 README

`README.md`（本文件）与各生命周期根目录的 `README.md` **不是** Agent Note，不参与 Note 格式校验，但仍参与 Markdown 链接检查。
