# Vibe Coding 工程化治理（对标 Clawlet）设计

> 状态：待批准
> 日期：2026-12-03
> 参考基线：`~/Desktop/yuanbao_code/clawlet`（AGENTS.md / .agents / scripts/check_governance.mts / .githooks）
> 本次范围：只增加治理资产与门禁，不改业务代码

## 1. 意图与为什么

本仓已有 350 份 Markdown、1417 个后端测试、一套夜间无人值守流水线和一套 OpenSpec 变更流程，但**没有一个 AI 编码助手一进来就能读的权威指令文件**。后果是可观测的：

- 我的 Hermes 技能 `my-trip-planner-dev` 写到 20KB，纯粹在为「仓库无法自我说明」做代偿；
- 决策理由散落在 commit message、`docs/nightly/reports/*`、`docs/plans/*`、`openspec/changes/*/design.md`、`docs/adr/`（仅 1 篇）五处，无法回答「这个决定当时放弃了什么」；
- 文档漂移无人拦——技能里自记一例：`checkpoint` 标注「阶段二未做」，实际主体早在 `1326efe` 就落地了。

目标不是「写更多文档」，而是**让 agent 的每次改动都被一条可机械验证的轨道约束**：进来先读哪份、改完必须留什么、推送前必须证明什么。

## 2. 在 Clawlet 观察到的事实（基线）

Clawlet 的工程化是 7 件套，不是一份文档：

| # | 资产 | 关键机制 |
|---|---|---|
| 1 | 根 `AGENTS.md`（13.5KB）+ 瘦 `CLAUDE.md` | AGENTS 是唯一行为权威，CLAUDE 只声明「AGENTS.md 为准」并放产品/栈/命令摘要 |
| 2 | `.agents/notes/{proposed,implemented,rejected,archived}/<class>/yyyy-mm-dd-*.md` | 决策记录。固定头 `# Agent Note: <title>` + `Status:`；每生命周期固定必需章节；`## Alternatives considered` 强制 |
| 3 | `.agents/skills/` 8 个仓内技能 | `pre-push-checks` 要求证据绑定真实 outgoing diff；`code-review` 含「残留式改动」判据 |
| 4 | `scripts/check_governance.mts` + `governance:test` + `governance:typecheck` | 五类检查：Agent Notes / 归档 Notes / Markdown 链接 / 模块 README / release notes |
| 5 | `.githooks/commit-msg` + `core.hooksPath` + `--range` 复核 | `<type>(<scope>): <中文摘要>`，摘要 ≤50 字、必须含中文、不留句号；`Merge `/`Revert "`/`fixup!` 跳过 |
| 6 | 模块 README 契约 | 同目录 README 带 `## 接口与依赖` / `## 验证`；父级 README 只索引直接子模块 |
| 7 | 文档所有权 | 「每个事实只有一个权威位置」；归档只读；生成物从 owner 重新生成 |

其中第 2 条和第 4 条是真正的分水岭：**决策记录被格式校验，而不只是被建议**。

## 3. 目标 / 非目标 / 反目标

**目标**

1. 新会话的 agent 只读 2 份文件（`AGENTS.md` + `.agents/notes/README.md`）就能知道：命令在哪、改哪里、改完留什么、推送前证明什么。
2. 「为什么这么选、放弃了什么、什么条件下重新引入」有唯一存放处，且格式可被脚本验证。
3. 提交信息格式由本地钩子强制，agent 与 GUI 客户端绕不过。
4. 文档死链与 Notes 结构在 CI 上可拦。
5. 全部落地物零新增运行时依赖（Python stdlib + 已有 `.venv`），不改业务代码。

**非目标**

- 不回填 `backend/app/*`、`frontend/src/*` 的模块 README（收益低、与 `openspec/specs/` 重叠）。
- 不新建 `docs/ARCHITECTURE.md`（`docs/agent-runtime-design.md` 与 `docs/chat-trip-data-flow-design.md` 已存在，直接抬为权威）。
- 不迁移 `docs/adr/0001-content-discovery-layer.md`（冻结为历史）。
- 不追溯校验历史提交信息。
- 不改夜间流水线行为、不改 CI 现有三个 job、不动 OpenSpec CLI 与 apply/archive 流程。
   （**例外**：`openspec/config.yaml` 增加一条 `design.md` 内容规则，属 artifact 规则不是工作流改造——见 5.1。）

**反目标（技术上做成了也算失败）**

- 变成第六套并行文档体系，与 OpenSpec / nightly 报告 / README 重复维护同一事实。
- 门禁天天红，被迫加 `--no-verify` 或注释掉 job——那等于没有门禁，还多了一层噪音。
- AGENTS.md 写成 20KB 仓库导览（重复 README 的事实）。它只能是**指针 + 约束**。

## 4. 方案对比

| 方案 | 内容 | 结论 |
|---|---|---|
| **A 全量对标** | 7 件套全上，含模块 README 全量回填 | 否决：`backend/app` 9 个子域 + `frontend/src` 11 个目录，一次性产出几万字文档债；且与 `openspec/specs/` 的 behavior 契约重叠 |
| **B 核心治理环**（采纳） | AGENTS.md + 瘦 CLAUDE.md + Agent Notes + Python 治理门禁 + commit 钩子 + 4 个仓内技能 + 模块 README 渐进规则 | 一天量级，机器门禁真能拦漂移 |
| **C 只做指令层** | AGENTS.md + CLAUDE.md + 文档地图，零门禁 | 否决：本仓已经演示过一次文档漂移，无门禁必然重演 |
| **D 砍掉 Notes** | 决策只进 OpenSpec `design.md` | 否决：OpenSpec 只覆盖「有变更提案」的工作；CI/CD、部署、治理、测试策略、hotfix 永远不会有 `openspec/changes/`，这些恰恰是最需要记理由的地方 |

## 5. 设计

### 5.1 文档权威地图（先划地盘，再建东西）

这是本次最关键的一步。本仓已有五处自称「唯一事实源」的文档，必须先声明边界，否则新增的 Notes 只会是第六套。

| 事实类型 | 唯一权威 | 不拥有 |
|---|---|---|
| 常驻命令、约束、改哪里、行为准则 | `AGENTS.md` | 产品事实、架构细节、决策理由 |
| 产品功能、快速启动、环境变量、API 一览 | `README.md` | 架构决策、行为契约细节 |
| Agent 运行时与数据流设计 | `docs/agent-runtime-design.md`、`docs/chat-trip-data-flow-design.md` | 决策的"为什么放弃其他方案" |
| **行为契约（能力级 spec）** | `openspec/specs/<capability>/spec.md` | 实现细节、决策史 |
| **变更前规格（做什么 + 验收）** | `openspec/changes/<date>-<slug>/{proposal,design,specs,tasks}` | 交付后的实际结果与代价 |
| **交付后的决定理由** | `.agents/notes/implemented/<class>/` | 行为契约本身、当前 API 文档 |
| 夜间流水线行为契约 | `docs/night-build-manual.md` | 任务队列 |
| 任务队列 | `docs/night-build-todo.md` | 决策理由 |
| 竞品观察、夜间事实 | `docs/nightly/**` | 决策（观察 ≠ 决定） |
| 冻结历史 | `docs/adr/`、`docs/archived/` | 当前权威（只读） |
| 对外分发技能包 | `skills/ai-travel-planner/` | 仓内开发流程 |

**OpenSpec 与 Agent Notes 的分工（写死，最容易违反的一条）**

- OpenSpec 回答「要做什么、验收标准是什么」，在**动手前**写。
- Agent Notes 回答「为什么是这个方案、放弃了什么、什么代价、什么条件下重来」，在**交付后**用现在时写。
- **触发条件按类别判，不按「有没有 OpenSpec 变更」判。** 下列任一类被改动 → 必须写 Note：架构或模块边界、公共 HTTP/WS 契约、持久化或线格式、安全规则、配置格式、测试策略与设施、流程与工具链。
- 普通功能改动（新能力、UI 调整、文案）→ 由 OpenSpec `design.md` 的 `## Decisions` 承担在途记录，**不额外写 Note**；交付时若该决定改变上述任一类别，则补 Note 并链接对应 change 目录。
- 没有 OpenSpec 变更的改动（hotfix、CI/CD、部署、治理、依赖升级）→ 若落入上述类别，**必须**写 Note。

**前提修正（独立审阅实测）**：现有 21 个 `openspec/changes/` 中 16 个有 `design.md`，章节为 `Context / Goals / Decisions / D1…`，**0 份**含替代方案章节。因此本次顺带在 `openspec/config.yaml` 加一条 artifact rule：`design.md` 必须含 `## Alternatives considered`。这是内容规则不是工作流改造（不动 openspec CLI、不动 apply/archive 流程），加完之后「`design.md` 已含替代方案」才是真命题；存量 16 份不追改，它们的决定若属上述类别，交付时补 Note。

判定仍有一半是语义：门禁只校验 Note 自身格式，**是否该写由 `code-review` 技能判断**。这一点必须诚实写在文档里，不能假装机器能判。

### 5.2 `AGENTS.md`（根目录，唯一行为权威）

目标 4–6KB，只放 agent 每次工作都需要的东西：

1. **阅读顺序**：AGENTS.md → README（产品）→ `docs/night-build-manual.md`（若做夜间任务）→ 对应 `openspec/specs/` 能力。
2. **命令表**（每行带前置条件）：
   - 后端测试：`cd backend && .venv/bin/python -m pytest -q`（**必须 cd**，否则 collection error 48 个）
   - 前端：`cd frontend && npm test && npm run build && npm run check:i18n`
   - 治理：`python3 scripts/check_governance.py`
   - 迁移核对：`cd backend && .venv/bin/python -m alembic current` 对比 `heads`
3. **四条硬红线**（从现有踩坑提炼，逐条给出证据文件）：
   - WS 必须挂根路径 `/ws/*`
   - 新增 `Trip` 子表 relationship 必须 `cascade="all, delete-orphan"`
   - 返回 `DayOut` 的新路径必须 eager-load stops
   - 本地验收必须固定 `JWT_SECRET`
4. **四条行为准则**（照 Clawlet）：编码前先思考 / 简单优先 / 精准修改 / 目标驱动。
5. **注释规范**：解释为什么，不复述做了什么；TODO 必须有目标或时间边界。
6. **Agent Notes 义务**：一段 + 指向 `.agents/notes/README.md`。
7. **提交信息**：格式 + 13 个合法类型（封闭白名单）+ scope 规则（**只校验字符形状 `[a-z0-9][a-z0-9/-]*`，不是封闭清单**；`nightly` / `checkpoint` / `backend` / `frontend` / `deploy` / `governance` / `openspec` 只是示例，`feat(slot)` / `feat(p0)` 同样合法）。
8. **推送前**：指向 `$pre-push-checks`，并声明「未授权不 push」。
9. **文字语言**：持久文字中文；标识符/命令/协议字段保持精确形式。

`CLAUDE.md` 只 15 行：声明 AGENTS.md 权威 + 栈摘要 + 入口链接。

### 5.3 Agent Notes

目录与格式照 Clawlet，不做简化（简化会让格式校验失去意义）：

```
.agents/notes/
  README.md                      # 规范本身（生命周期/分类/章节/何时写）
  proposed/<class>/yyyy-mm-dd-topic.md      # 章节：Problem / Proposal / Alternatives considered / Acceptance criteria / Risks
  implemented/<class>/yyyy-mm-dd-topic.md   # 章节：Problem / Decision / Alternatives considered / Consequences [+ Verification]
  rejected/<class>/yyyy-mm-dd-topic.md      # 章节：Problem / Proposal / Alternatives considered；状态行带拒绝理由
  archived/<class>/                          # 只读历史
```

class 闭合集合：`feature` `bug-fix` `simplification` `architecture` `process` `testing`。

强制规则（脚本可验）：第 1 行 `# Agent Note: <title>`，第 2 行空行，第 3 行 `Status: <与目录一致>`；`## Alternatives considered` 必须存在且唯一；`implemented` 不得保留 `Proposal` / `Plan` / `Acceptance criteria` 章节；文件名 `yyyy-mm-dd-topic.md`；Note 之间用相对 Markdown 链接。

**目录 README 明确豁免**：`.agents/notes/README.md` 与 `.agents/notes/<lifecycle>/README.md` **不是** Agent Note——不参与 Note 格式校验（否则它自己会挂「文件名/标题/状态行」三条规则），但仍参与 Markdown 链接检查。这一条必须写进脚本和自测用例（照 Clawlet 的同名规则）。

**种子（本次交付时必须是真的，不是占位模板）**

1. `implemented/process/2026-12-03-vibe-coding-governance.md` —— 本设计交付后的决定：为什么选 B、为什么用 Python 不用 Node、为什么 CI 不查提交信息。
2. `implemented/architecture/2026-12-03-doc-authority-map.md` —— 5.1 的地图 + OpenSpec/Notes 分工，以及为什么否决「全量模块 README」。

### 5.4 治理脚本 `scripts/check_governance.py`

零第三方依赖（`argparse` `pathlib` `re` `sys` `unittest`），复用 `backend/.venv/bin/python` 或系统 `python3`。四类检查：

| 检查 | 范围 | 规则 |
|---|---|---|
| `notes` | `.agents/notes/**/*.md` | 生命周期/分类目录合法；文件名形状；标题/空行/状态行；必需章节存在且唯一；implemented 无提案期章节；禁止 `INDEX.md` 中央索引 |
| `links` | 根级 `README/AGENTS/CLAUDE/GLOSSARY.md` + `.agents/**` + `docs/**` + `openspec/**` + `skills/**` | 相对路径必须存在；`#anchor` 按 GitHub slug 规则校验（含中文标题、重复标题 `-1` 后缀）；外链 http(s)/mailto 跳过 |
| `readme` | 仅 `backend/app/README.md`、`frontend/src/README.md` 两个父级索引 | 索引里列出的子模块与磁盘目录**双向一致**（多列失败、漏列失败，忽略 `__pycache__` 与隐藏目录）；索引自身必须含 `## 接口与依赖` / `## 验证` 两节 |
| `commit` | `--file <path>` 或 `--range <base>..HEAD` | 格式校验（见 5.5） |

**实测：基线机制整块砍掉。** 两次独立扫描一致：全仓 350 份 Markdown 共 156 条站内链接，其中 128 条在 `backend/tests/fixtures/flight_tianxun_*.md`（天巡页面抓取件）、20 余条在 `docs/articles/*`（已发布内容资产）；排除这两类后，扫描范围内 262 份 Markdown **只剩 2 条站内链接，死链 0**。基线文件会是空的，等于交付一块零收益的解析逻辑 + 测试。

而且指纹若写成 `路径:行号:url`，任何人在这条链接上方加一行就会让已基线化的历史问题重新 FAIL——一个会自动腐烂的豁免表。

因此：排除 `fixtures` / `articles` / `archived` / `reports` 四类，**门禁首日即绿，不设基线文件**。将来真出现存量死链再引入，且指纹只用 `路径:url`，不带行号。这是「基于实测的推迟」，写进 Note 备查。

排除扫描路径：`node_modules`、`.venv`、`.worktrees`、`.git`、`__pycache__`、`docs/archived/`、`docs/nightly/reports/`（历史快照，改它就是篡改）、`docs/articles/`（内容资产，含大量外部结构链接）、`backend/tests/fixtures/`（网页抓取件）。

**模块 README 的口径要说清楚（独立审阅指出的空转风险）**：`backend/app` 8 个域与 `frontend/src` 11 个目录下现在 **0 个 README**，若门禁写成「有 README 才校验」，它在任何真实状态下都不会失败——那是自欺。所以门禁只做**能失败的那一半**：父级索引与磁盘目录双向一致。新增一个 `backend/app/xxx/` 而不更新索引 → FAIL，这是真实且高频的失败面。

「新模块必须有 README、且含 `## 接口与依赖` / `## 验证`」这条是**语义义务**，写在 `code-review` 技能的阻断清单里，不假装门禁覆盖它。已有 README 的格式校验也保留（有则必合规），但明确标注「当前 0 命中，是前瞻约束」。

**自测**：`scripts/test_governance.py` 用 `unittest` 覆盖 13 个用例——Notes 6 例（合法通过、`notes/README.md` 豁免、缺 `Alternatives`、implemented 残留 `Proposal`、状态与目录不符、文件名形状）、链接 3 例（死链失败、站内链接+中文锚点通过、行内代码不算链接）、模块索引 2 例（漏列失败、完整通过）、提交信息 2 例（5 条合法信息通过、8 条违规逐条命中）。跑法：`python3 scripts/test_governance.py`。

### 5.5 提交信息与钩子

格式：`<type>[(<scope>)]: <中文摘要>`，摘要 ≤50 字符、必须含中文、不以句号结尾，摘要与正文之间空一行。

**与 Clawlet 的刻意偏离：scope 可选。**

实测本仓最近 300 条提交的类型分布：`docs(nightly)` 49、`chore(nightly)` 23、`merge(nightly)` 10、`feat(booking)` 8……但同时也存在大量无 scope 或异形写法：

| 现状写法 | 条数 | 强制 scope 的后果 |
|---|---|---|
| `merge: feature/frame-marketplace —— …` | 十余条 | 每次合并被拒 |
| `chore: ignore .worktrees/` | 数条 | 每次小改被拒 |
| `checkpoint(2026-12-03): …` | 4 | scope 是日期，不合规 |
| `docs(publish-list/todo): …` | 1 | scope 含 `/` |
| `竞品分析 2026-12-03：…` | 2 | 类型非 ASCII |

结论：**类型 + 中文摘要 + 空行**才是机器真能利用的信息，scope 强制只会制造摩擦并诱导 `--no-verify`。因此规则为——类型必须在白名单；scope 若给出，必须 `[a-z0-9][a-z0-9/-]*`（允许 `nightly/2026-11-13` 这类分支名）；scope 缺失不报错。

**类型白名单（13）**：`feat fix docs chore refactor perf test build ci revert style merge specs`。
- 加 `merge`：本仓有 10+ 条手写 `merge(nightly):`，且合并提交需要可读摘要。
- 加 `specs`：历史有 `specs(openspec):` 先例，用于 OpenSpec 变更四件套本身。

**必须改写的既有习惯（写进 `night-build-manual.md`）**：
- `checkpoint(2026-12-03): …` → `chore(checkpoint): 2026-12-03 …`
- `竞品分析 2026-12-03：…` → `docs(nightly): 竞品分析 2026-12-03 —— …`
- `specs(openspec): …` 保留（已在白名单）
- `merge: <branch> —— <摘要>` 保留（scope 可选）

**自动生成跳过**：`Merge `/`Revert "`/`fixup! `/`squash! `/`amend! `。

**CI 不做提交信息全量检查**：本仓是单人直接 push main，合并 nightly 分支会带入旧风格提交（实证：`220a1f5 竞品分析 2026-12-03：…`、`abbdfa6 checkpoint(2026-12-03): …` 都在 main 上），全量 range 检查会天天红，而那些提交已经无法 amend。提交信息由本地钩子 + `pre-push-checks` 技能负责，CI 只跑 notes/links/readme。取舍写死：**钩子管新提交，CI 管文档结构**，两者不重叠。

**`--range` 的确切语义（必须写死，否则实现者只能猜）**：只查 **first-parent 链**，即

```sh
git rev-list --first-parent --no-merges <base>..HEAD
```

- `--first-parent` 跳过被合并进来的侧分支提交——这些提交在它们自己的分支上就该被校验过，合并后再判只会产生不可修复的红；
- `--no-merges` 让合并提交本身不进摘要校验（其标题由 git 的 `Merge pull request …` 模板或人工 `merge(...):` 决定，前者已由自动生成规则跳过）；
- 目标：`pre-push-checks` 在**推送分支之前**用它复核该分支自己的提交；合进 main 之后不再对 main 跑 range。

钩子安装：`scripts/install_git_hooks.py`（stdlib）把 `core.hooksPath` 指向 `.githooks`；`.githooks/commit-msg` 用 `#!/bin/sh` + `python3`（**不依赖 venv**，保证新 clone 可用）。已指向别处时只警告不覆盖。

**夜间 worker 的前置条件**：cron 运行的 worker 会照 `docs/night-build-manual.md` 写提交信息。钩子安装**之前**必须先改手册第 5 条（把「用中文、清晰描述」换成上面的精确格式），否则下一夜 worker 的 `git commit` 会被自己的钩子挡住——这是本设计里最容易漏的顺序依赖。

### 5.6 仓内技能 `.agents/skills/`（4 个）

1. **`pre-push-checks`** —— 确认真实 outgoing diff → 选最小充分证据。本仓证据表：后端改动跑 owning pytest（必须 `cd backend`）；前端改动跑 `npm test` + `build` + `check:i18n`；迁移改动先 `alembic current` vs `heads`；compose/部署改动跑 `docker compose config -q`；文档/Notes 改动跑 `check_governance.py`。提交信息复核只在**推送分支之前**跑 `--range <base>..HEAD`（first-parent 语义，见 5.5），**不对 main 跑**。缺 Postgres/凭据/浏览器 → 记 blocked，不得声称通过。
2. **`code-review`** —— 阻断清单：契约红线（诚实口径 `source` 标注、降级不阻断、cascade、eager-load）、残留式改动判据（`legacy`/`v2` 命名、注释掉的旧实现、两份事实源）、Agent Notes 义务、测试覆盖真实入口。
3. **`doc-standards`** —— 5.1 的权威地图 + 移动文档必须原子更新入链 + 生成物从 owner 重生成 + 冻结目录只读。
4. **`agent-note-archiving`** —— 归档条件（理由已无未来决策价值，年龄/字数只作候选指标）+ 移动时保留 `Status: implemented` 并加 `Archived: YYYY-MM-DD` + 活动文档入链改指当前权威。

每个技能 frontmatter 的 `description` 必须「Use when <触发>」自足，≤57 字符前置窗口可辨识。

### 5.7 CI 接入

在 `.github/workflows/ci.yml` 新增一个 job，**不碰现有三个 job**：

```yaml
governance:
  name: governance · notes + links + index
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4
    - uses: actions/setup-python@v5
      with: { python-version: "3.13" }
    - run: python3 -m unittest scripts/test_governance.py
    - run: python3 scripts/check_governance.py
```

`permissions: contents: read` 已在上游声明，沿用。此 job 无网络、无 DB、无密钥，约 5 秒。

## 6. 迁移与基线

1. **不设存量基线**：排除抓取件与内容资产后，扫描范围内 262 份 Markdown 只有 2 条站内链接、0 死链，门禁首日即绿（见 5.4）。
2. **历史提交不追溯**。钩子只拦新提交；`pre-push-checks` 里建议对新分支用 `--range` 复核。
3. **不搬迁 README 正文**。`README.md` 保持产品门面；在 `## 目录结构` 附近加一行指向 `AGENTS.md` 与 `.agents/notes/README.md`（唯一改动）。
4. **`docs/adr/0001` 加一行冻结声明**（可选）：`> 冻结：新决策写入 .agents/notes/`。若用户不愿动历史文件则跳过。
5. **`openspec/config.yaml` 加 design.md 的 artifact rule**（要求含 `## Alternatives considered`）：只加 `rules:` 一段，不动 CLI 与 apply/archive 流程；存量 16 份不追改。
6. **落地顺序**（有依赖，不可打乱）：
   1. `.agents/notes/README.md` + 目录骨架 → 2. 两篇种子 Note → 3. `AGENTS.md` + `CLAUDE.md` → 4. `scripts/check_governance.py` + 自测（此时必须 PASS）→ 5. 父级 `backend/app/README.md`、`frontend/src/README.md` → 6. `docs/night-build-manual.md` 提交格式改写 + `openspec/config.yaml` artifact rule（**都必须在装钩子之前**）→ 7. `.githooks/commit-msg` + 安装脚本 + 实跑验证 → 8. `.agents/skills/` 四篇 → 9. CI job → 10. 全量回归。
   理由：门禁在 Notes 和 AGENTS 存在之后才可能有绿；钩子规则必须先写进 AGENTS.md 与夜间手册，否则装完立刻被下一次提交（尤其是 cron worker）挡住。

## 7. 验证计划

| # | 验证 | 命令 | 期望 |
|---|---|---|---|
| 1 | 治理自测 | `python3 scripts/test_governance.py` | 13 passed |
| 2 | 门禁正向 | `python3 scripts/check_governance.py` | 首日 PASS（无基线） |
| 3 | 门禁负向 · 死链 | 临时在 `README.md` 插入 `[x](./nope.md)` → 跑 → 删除 | 插入后 FAIL 且指出文件:行号；删除后恢复 PASS |
| 4 | 门禁负向 · 索引 | 临时在 `backend/app/` 建空目录 → 跑 → 删除 | FAIL 并列出漏列的子模块 |
| 5 | 钩子真跑 | `git commit --allow-empty -m "bad"` 与 `-m "feat: 合法摘要"` | 前者被拒并给出格式提示与示例；后者通过 |
| 6 | `--range` 语义 | 在一个含合并侧分支的临时分支上跑 | 只校验 first-parent 链，侧分支旧风格提交不致红 |
| 7 | 前置窗口 | `head -8 .agents/skills/*/SKILL.md` | 4 个 description 可辨识 |
| 8 | 零副作用 | `cd backend && .venv/bin/python -m pytest -q` | 全绿（本轮不碰业务代码） |
| 9 | 前端未受影响 | `cd frontend && npm run build` | 成功 |

第 8 项是必须的：本次交付新增了大量文档与脚本，跑一次全量证明没有误伤。第 3–4 项是门禁的**可失败性证据**——只证明「能 PASS」等于没证明门禁在工作。

## 8. 风险

| 风险 | 缓解 |
|---|---|
| 门禁噪音导致被绕过 | 排除四类历史/抓取/内容目录（实测 0 死链起步）+ CI 只跑秒级检查 |
| Agent Notes 变成「为写而写」的空模板 | 种子的两篇必须是有真实取舍的内容；`code-review` 里明确「重复 Note 是阻断项」 |
| 与 OpenSpec 边界被未来 agent 混淆 | 权威地图写进 AGENTS.md 第 1 节 + 单独一篇 Note + `doc-standards` 技能 |
| 钩子挡住夜间 worker 的自动提交 | 顺序上先改 `night-build-manual.md` 第 5 条为精确格式，再装钩子；格式本身放宽到 scope 可选，worker 只需记住 `docs(nightly):` / `chore(checkpoint):` 两个前缀 |
| 单人 push main 时钩子未装 | `install_git_hooks.py` 幂等，写进 AGENTS.md 命令表 |
| OpenSpec 变更仍缺替代方案记录 | `openspec/config.yaml` 加 artifact rule 让新 change 必含该章节；旧 16 份按类别判断是否补 Note |
| 门禁「永远 PASS」的假保护 | 模块 README 只承诺「索引一致性」这一半，明确写出「新模块必须有 README」是 code-review 的语义义务；验证计划第 3–4 项强制证明可失败 |

## 9. 留给实施者的判断

- 治理脚本的错误信息必须给出「期望什么 + 实际是什么 + 怎么修」，不只是「格式错误」。
- 死链检测的中文锚点 slug 规则要实测（GitHub 对中文保留字符、空格转 `-`、重复加 `-1`），不能只按英文实现。
- 锚点校验对中文标题要实测两个方向：能命中、以及标题改名后必须报错（否则等于没校验）。
- 若 `check_governance.py` 在真实仓库上单次超过 3 秒，先看是不是误扫了 `.worktrees` / `node_modules`。

## 10. 独立审阅收敛记录（2026-12-03）

按 brainstorming 的 builder-check 流程，设计定稿后由一个不知情的 subagent 以「要照着这份文档排计划」的立场审了一遍，提出 6 条。全部采纳，改动位置如下——保留这段是为了让后来者看到**哪些坑是实测出来的**，而不是凭空设计。

| # | 审阅发现 | 定案 |
|---|---|---|
| 1 | 16 份 `design.md` 里 0 份有「替代方案」章节，原豁免分支前提为假 | 触发条件改为**按类别判**（架构/契约/持久化/安全/配置/测试/流程）；同时给 `openspec/config.yaml` 加 artifact rule 让前提成真，存量不追改 |
| 2 | `notes` 检查范围含 `.agents/notes/**`，会把自己的 `README.md` 判红 | 显式豁免 `notes/README.md` 与 `<lifecycle>/README.md`（不参与 Note 格式，仍参与链接检查），并加自测用例 |
| 3 | 链接基线无对象可基（范围内 2 条站内链接、0 死链），且 `路径:行号` 指纹会随编辑漂移 | 整块砍掉基线；将来若需要，指纹只 `路径:url` |
| 4 | `--range` 会在每次合入 nightly 时红，且红的提交无法 amend | 语义写死为 `git rev-list --first-parent --no-merges <base>..HEAD`；只对分支推之前复核，不对 main 跑 |
| 5 | 模块 README「有才校验」永远不失败，是空转 | 门禁只做**父级索引与磁盘目录双向一致**（能失败）；「新模块必须有 README」降为 `code-review` 语义义务并明说 |
| 6 | scope 在 5.2 像封闭清单，在 5.5 只是正则，两处矛盾 | 统一：类型封闭白名单，**scope 只校验字符形状**，示例不等于允许值 |

另外两条独立确认：`.agents/`、`.githooks/`、`scripts/` 均不存在且未被 gitignore（可干净新建）；CI 只在 `push:main` / `pull_request:main` 触发，与「CI 只跑 notes/links/index」自洽。
