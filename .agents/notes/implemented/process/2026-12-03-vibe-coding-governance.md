# Agent Note: 以 Clawlet 为基线落地 vibe coding 治理环

Status: implemented

## Problem

本仓在此次改动前有 350 份 Markdown、1417 个后端测试、一套夜间无人值守流水线和一套 OpenSpec 变更流程，但**没有任何一份 AI 编码助手进入仓库时会读的权威指令文件**。

三个后果是可观测的，不是推测的：

1. **每次会话都在重新勘探。** Hermes 侧的项目技能被写到 20KB，内容全是「哪个文件在第几行、哪个坑踩过」——它本身就是「仓库无法自我说明」的代偿品。
2. **决策理由持续丢失。** 同一个决定的碎片散在 commit message、`docs/nightly/reports/*`、`docs/plans/*`、`openspec/changes/*/design.md`（16 份里 0 份有替代方案章节）和 `docs/adr/`（仅 1 篇）。事后无法回答「当时为什么没选另一条路」。
3. **文档漂移无人拦。** 已发生过一次：检查点标注「阶段二未做」，而主体早在 `1326efe` 就落地了，靠人事后发现订正。

## Decision

采用 Clawlet 的**核心治理环**，六件资产，全部零新增运行时依赖：

1. 根 `AGENTS.md` 作为唯一行为权威（常驻命令、行为准则、红线、指针），`CLAUDE.md` 只写 15 行声明其权威并给栈摘要。
2. `.agents/notes/` 决策记录体系（`proposed` / `implemented` / `rejected` / `archived` × 六个 class），格式由脚本校验。
3. `scripts/check_governance.py`：Python stdlib，四类检查（Notes 格式、Markdown 站内链接、父级模块索引一致性、提交信息）。
4. `.githooks/commit-msg` + `scripts/install_git_hooks.py`：提交信息格式本地强制。
5. `.agents/skills/` 四个仓内技能：`pre-push-checks`、`code-review`、`doc-standards`、`agent-note-archiving`。
6. CI 增加一个约 5 秒的 `governance` job，不碰现有 backend / frontend / docker 三个 job。

四处**刻意偏离 Clawlet**，每一处都有实测依据：

- **scope 可选。** 实测最近 300 条提交里有十余条 `merge: <branch> —— <摘要>`、数条 `chore: …`。强制 scope 会把这些日常操作每次判红，最终诱导 `--no-verify`——门禁一旦被绕过就等于不存在。类型仍是封闭白名单（13 个），scope 只校验字符形状。
- **不设死链基线。** 实测扫描范围内 262 份 Markdown 只有 2 条站内链接、0 死链；全仓 156 条站内链接里 128 条在 `backend/tests/fixtures/`（天巡页面抓取件）。基线文件会是空的，还要搭一套会因行号漂移而腐烂的豁免逻辑。
- **CI 不查提交信息。** 单人直接 push main，合 nightly 分支必然带入旧风格提交，且这些提交已无法 amend。改为钩子管新提交、CI 管文档结构，职责不重叠。`--range` 复核只用于推送分支前，语义为 `git rev-list --first-parent --no-merges <base>..HEAD`。
- **模块 README 只做索引一致性。** `backend/app` 8 个域与 `frontend/src` 11 个目录下现存 0 个 README。若写成「有 README 才校验」，这条门禁在任何真实状态下都不会失败——那是自欺。门禁只验「父级索引列出的子模块与磁盘目录双向一致」（漏列新目录即 FAIL），「新模块必须有 README」降为 `code-review` 的语义义务并明说。

## Alternatives considered

- **全量对标 Clawlet（含模块 README 全量回填）。** 否决：8 + 11 个目录一次性产出几万字文档债，且与 `openspec/specs/` 的 behavior 契约大面积重叠；收益远低于维护成本。
- **只做指令层（AGENTS.md + 文档地图，零门禁）。** 否决：本仓已经演示过一次文档漂移。没有机器门禁，三个月后必然重演，且届时分不清是「没人知道规则」还是「知道但没执行」。
- **砍掉 Agent Notes，决策只写进 OpenSpec `design.md`。** 否决：OpenSpec 只覆盖「有变更提案」的工作。CI/CD、部署、治理、测试策略、hotfix 永远不会有 `openspec/changes/`，而这些恰好是最需要记理由的地方。实测 16 份 `design.md` 全无替代方案章节，也说明不能指望它承担这个职责。
- **门禁用 Node/TypeScript（照抄 Clawlet）。** 否决：本仓主体是 Python，`backend/.venv` 已在 CI 里装好；Node 脚本会再引入一条工具链和一个 CI setup 步骤，而检查内容与语言无关。
- **提交信息强制 scope。** 否决，理由见 Decision。

## Consequences

- **新增了三个「必须先做」的顺序约束**：钩子必须在 `docs/night-build-manual.md` 与 `AGENTS.md` 写清格式之后才能装；否则下一次提交（尤其 cron worker）会被自己的钩子挡住。已写进设计文档 §6.6 的落地顺序。
- **夜间 worker 的提交格式变了**：`checkpoint(2026-12-03):` → `chore(checkpoint): 2026-12-03 …`；`竞品分析 2026-12-03：` → `docs(nightly): 竞品分析 2026-12-03 —— …`。手册第 5 条已同步。
- **OpenSpec 变更多一条内容规则**：`design.md` 必须含 `## Alternatives considered`。这是 artifact 规则，不动 CLI 与 apply/archive 流程；存量 16 份不追改，其决定若属架构/契约/持久化/安全/配置/测试/流程类别，交付时补 Note。
- **门禁能力有明确上界**：「该不该写 Note」「新模块该不该有 README」是语义判断，脚本管不了。这一点写进了 `AGENTS.md` 与 `code-review`，不假装机器能拦。
- **成本**：每个非平凡改动多一次「写 Note」的动作，约 5–15 分钟；换来的是半年后能回答「为什么」。
