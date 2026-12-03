# AGENTS.md — my-trip-planner 开发指令

本文件是 AI 编码助手与开发者在本仓库工作的**唯一行为权威**。它只回答「读什么、怎么做、改完留什么、推送前证明什么」，**不拥有任何产品与架构事实**——具体事实全部链接出去，避免同一事实两处维护。

`CLAUDE.md` 只是本文件的指针；两者冲突时以本文件为准。

## 1. 进来先读

| 顺序 | 文件 | 什么时候需要 |
|---|---|---|
| 1 | 本文件 | 每次 |
| 2 | `README.md` | 需要产品功能、环境变量、API 一览时 |
| 3 | `.agents/notes/README.md` | 要写决策记录时（**非平凡改动必写**，见 §6） |
| 4 | `docs/night-build-manual.md` | 做夜间流水线任务时（它那份契约优先于本文件） |
| 5 | `openspec/specs/<capability>/spec.md` | 改动某个已交付能力的行为时 |

文档所有权划分见 [.agents/notes/implemented/architecture/2026-12-03-doc-authority-map.md](.agents/notes/implemented/architecture/2026-12-03-doc-authority-map.md)。**新增事实前先确认它归谁**，不要制造第二个副本。

## 2. 命令

后端测试（**必须先 `cd backend`**，从仓库根跑会认错 rootdir，48 个 collection error）：

```sh
cd backend && .venv/bin/python -m pytest -q          # 全量
cd backend && .venv/bin/python -m pytest tests/test_x.py -q
```

前端：

```sh
cd frontend && npm test            # vitest
cd frontend && npm run build       # vite
cd frontend && npm run check:i18n  # 重复 key / zh-en 对齐 / 代码引用缺失 key
```

治理门禁（Notes 格式、站内链接、模块索引、提交信息）：

```sh
python3 scripts/check_governance.py
python3 scripts/check_governance.py --commit-file .git/COMMIT_EDITMSG
python3 -m unittest scripts/test_governance.py
```

数据库迁移（**改完 schema 必跑**，落后会让新功能「假装 500」）：

```sh
cd backend && .venv/bin/python -m alembic current   # 与 heads 对比
cd backend && .venv/bin/python -m alembic upgrade head
```

启用提交信息校验（新 clone 或重装）：

```sh
python3 scripts/install_git_hooks.py
```

依赖管理用 `uv`（`backend/pyproject.toml` + `uv.lock`）；`backend/requirements.txt` 是空文件，不要往里加东西。

## 3. 红线

这四条都真实踩过，改代码时不要踩回去：

1. **WebSocket 必须挂在根路径 `/ws/*`**。前端 `WS_BASE`、vite proxy、nginx `location /ws/` 都按这个约定。被 `api_router` 吞成 `/api/v1/ws/*` 会让所有握手 403，实时推送**静默退化**为轮询，不报错。
2. **任何新增「子表 FK 引用 trips」的 relationship 必须带 `cascade="all, delete-orphan"`**。DB 层 `ondelete=CASCADE` 不够：`_TRIP_LOADS` eager-load 后，删除行程会对已加载但无 cascade 的子对象执行默认 nullify → `NOT NULL` 违反 → 500。
3. **返回 `DayOut` 的新路径必须 eager-load stops**（`selectinload`）。`DayOut.stops` 是懒加载关系，在 async 上下文外 `model_validate(day)` 会 `MissingGreenlet` → 500。
4. **本地真机验收必须固定 `JWT_SECRET`**。`.env` 里留空时是进程级随机密钥，每次重启后端都会让已签发 token 全部 401，表现为「登录过的账号突然未登录」。

## 4. 行为准则

### 编码前先思考

不要臆测，不要掩饰困惑，明确说明取舍。实施前：明确陈述假设；存在多种解释时逐项说明，不要默默选一种；有更简单的方案时直说；不清楚就停下来问。

### 简单优先

只写解决问题所需的最少代码，不做推测性扩展。不实现请求范围之外的功能，不为单次使用创建抽象，不加未被要求的「可配置性」，不为不可能发生的场景写错误处理。自问：「资深工程师会认为这个方案过度复杂吗？」

### 精准修改

只改必须改的。不顺手「改进」相邻代码、注释或格式，不重构没问题的代码，遵循现有风格。发现无关死代码在交付说明里指出，不擅自删除。因本次修改而变得未使用的 import / 变量 / 函数要删掉。

判据：**每一行变更都应能直接追溯到用户请求。**

### 目标驱动执行

把任务变成可验证目标：「加校验」→ 先写覆盖无效输入的测试再让它通过；「修缺陷」→ 先写能复现的测试；「重构」→ 重构前后测试都过。多步任务先给三行计划，每步带验证方式。

## 5. 注释

注释解释代码表达不了的东西：设计意图、业务规则、边界条件、兼容历史、不明显的取舍。**优先解释为什么，不要复述代码做了什么。**

密度与层级匹配：架构与业务边界可以多写，低层实现少写。普通业务代码里，如果一个代码块需要大量注释才看得懂，先考虑能不能简化结构。

TODO 必须带明确目标或时间边界，例如 `# TODO(2026-Q1): 用 X 取代`，不接受裸 TODO。

## 6. Agent Notes（决策记录）

**非平凡改动必须在同一变更中新增或更新至少一份 Note。** 触发类别：架构或模块边界、公共 HTTP/WS 契约、持久化或线格式、安全规则、配置格式、测试策略与设施、流程与工具链。

普通功能改动由 `openspec/changes/*/design.md` 的 `## Decisions` 承担在途记录，不额外写 Note。

格式、生命周期、归档规则见 [.agents/notes/README.md](.agents/notes/README.md)。门禁只校验格式，「该不该写」由评审判断。

## 7. 提交信息

格式：`<类型>[(<范围>)]: <中文摘要>`，摘要 ≤50 字符、必须含中文、不以句号结尾，摘要与正文之间空一行。

- **类型是封闭白名单（13 个）**：`feat` `fix` `docs` `chore` `refactor` `perf` `test` `build` `ci` `revert` `style` `merge` `specs`。
- **范围可选**，给了就必须匹配 `[a-z0-9][a-z0-9/-]*`。`nightly` / `checkpoint` / `backend` / `frontend` / `deploy` / `governance` / `openspec` 只是示例，**不是白名单**——`feat(slot)`、`feat(p0)` 同样合法。
- 正文说明为什么改、影响什么。
- 由 git 自动生成的 `Merge …` / `Revert "…"` / `fixup!` / `squash!` / `amend!` 不校验。

约定写法示例：

```text
feat(booking): 记账支持显式清空服务日期
docs(nightly): 竞品分析 2026-12-03 —— 代理预订终局
chore(checkpoint): 2026-12-03 终态补正
merge(nightly): 2026-12-03 竞品分析合入
```

钩子由 `scripts/install_git_hooks.py` 安装。它只覆盖装过它的 clone，`--no-verify` 可绕过——不要用它绕过规范。

## 8. 推送前

先读 [`.agents/skills/pre-push-checks/SKILL.md`](.agents/skills/pre-push-checks/SKILL.md)。

核心要求：证据必须覆盖**实际将要发布的 diff**，不是机械跑一遍全仓命令。

- 后端改动跑 owning tests（必须 `cd backend`）；前端改动跑 `npm test` + `build` + `check:i18n`；
- 迁移改动先 `alembic current` 对比 `heads`；compose / 部署改动跑 `docker compose config -q`；
- 文档 / Notes 改动跑 `check_governance.py`；
- 提交信息复核只在**推送分支之前**跑 `--range <base>..HEAD`，**不对 main 跑**（语义见 `.agents/skills/pre-push-checks`）；
- 缺 Postgres / 凭据 / 浏览器 / 目标平台时，把受影响范围记为**未验证或 blocked**，不得声称通过。

**未经用户明确要求或授权，不得 push、不得改写远端历史、不得创建 PR。**

## 9. 文字语言

- 项目自有的持久文字用中文：文档、Agent Notes、skills、prompts、公共 API 文档、JSDoc/docstring、代码与测试注释。
- 代码标识符、命令、路径、协议字段、Note 的固定标题与状态 token 保持精确形式，不翻译。
- 用户可见文案跟随 i18n 约定：`frontend/src/locales/zh-CN.js` 与 `en-US.js` 必须同步（`npm run check:i18n` 会查）。
- 修改已有文字只处理当前任务涉及的部分，不顺手翻译无关文件。
