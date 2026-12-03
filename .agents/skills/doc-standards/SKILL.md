---
name: doc-standards
description: 新建、移动、拆分或审计文档时用；先定权威位置，再动文字。
---

# 文档结构标准

写文档前先回答一个问题：**这个事实归谁？** 位置错了，写得再好也是下一个漂移源。

本仓的权威地图见 [.agents/notes/implemented/architecture/2026-12-03-doc-authority-map.md](../../notes/implemented/architecture/2026-12-03-doc-authority-map.md)——那张表是唯一权威，本文不复制它。

## 1. 判定文档类型

- **操作型**：按前置条件与顺序带读者完成一个可观察结果（README 的快速启动、`docs/night-build-manual.md`）。
- **查询型**：在明确范围内支持独立查找，不要求顺序读（`AGENTS.md`、模块 README、API 一览）。
- **决策型**：`.agents/notes/`，有自己的体裁，不按上面两类规范。
- **观察型**：`docs/nightly/**`，记录当时看到什么，不承载「所以我们怎么做」。

两类内容都占大篇幅的混合文档应该拆开（`README.md` 已经偏这个方向，但本次不搬迁——见 2）。

## 2. 已有的不搬迁

- `README.md` 保持产品门面。**不要**为了「结构更干净」把它的架构段搬去新文件——那会制造一次与目标无关的大 diff，并让两份事实并存一段时间。
- `docs/agent-runtime-design.md`、`docs/chat-trip-data-flow-design.md` 已经是运行时与数据流的权威，不要另建 `ARCHITECTURE.md`。
- `docs/adr/` 冻结。新决定进 `.agents/notes/`，不要再加 ADR。
- `docs/nightly/reports/`、`docs/archived/`、`docs/articles/`、`backend/tests/fixtures/` 是历史或抓取件，**只读**，不改写、不现代化、不参与链接检查。

## 3. 移动与重命名

必须原子完成，一次改全：

1. 文件路径；
2. 所有活动文档里的入链（先 `grep` 精确文件名、相对路径、锚点，不要只指望门禁发现）；
3. 代码注释与 docstring 里的引用；
4. 父级索引（模块 README、AGENTS.md 的阅读顺序表）。

改完跑 `python3 scripts/check_governance.py`。门禁只查站内链接，**查不出语义过期**——「链接还在但描述已错」要靠人读。

## 4. 生成物

从 owner 重新生成，不手改：

- `openspec/specs/*/spec.md` 由 change 归档产生；
- `.agents/notes/archived/` 由归档流程产生（见 `agent-note-archiving`）。

## 5. 模块 README

- 模块由现有目录结构发现（`backend/app/*`、`frontend/src/*`），不建中央 registry。
- 父级索引 `backend/app/README.md`、`frontend/src/README.md` 必须与磁盘子目录**双向一致**（门禁会查）。
- 新增模块：在同一变更里新建该目录的 `README.md`（职责 + 主要调用方 + `## 接口与依赖` + `## 验证`），并更新父级索引。
- 模块职责、接口、依赖、失败方式或验证入口变化时，同步其 README。

## 6. 语言与详略

- 持久文字用中文；标识符、命令、路径、协议字段、固定标题与状态 token 保持精确形式。
- 一个事实一个 owner，其他位置用可机械检查的相对链接引用。
- 父级文档只说目的、职责与高层行为；实现细节和局部约束放最低的 owner。
- 字数和长度只用来发现候选，不构成「该拆」的证明。
