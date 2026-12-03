---
name: pre-push-checks
description: 推送、建 PR 或声称检查通过前用；按真实 outgoing diff 选最小充分证据。
---

# 推送前取证

推送会改变外部状态。**只有用户明确要求或授权时才执行 push / 建 PR / 改写远端分支**；否则只做检查并报告「远端动作未执行」。

本技能不约束普通的 `git add` / `git commit` / 本地开发。

## 1. 确认真实范围

```sh
git status --short --branch
git rev-parse --show-toplevel
git branch --show-current
git log --oneline @{upstream}..HEAD        # 实际会推送的提交
git diff --name-status @{upstream}...HEAD  # 相对上游的评审范围
```

新分支没有 upstream 时，用用户给出的 base 或 `main`，并在报告里写明用的是哪个 base。**没有唯一确定的目标时停下来问**，不要默认 `origin`。

分开识别三样东西：

- **实际推送增量**：远端 ref 还没有、而本地 HEAD 会发布的提交；
- **完整评审范围**：相对已核实 base 的 merge-base diff；
- **工作树差异**：staged / unstaged / untracked。它们不会被普通 push 发布，但会污染本地检查结果——受污染的结果不能当已发布 HEAD 的证据。

## 2. 按改动面选最小充分证据

「最小」= 删掉任何一项都会留下真实回归面。

| 改动面 | 必须跑 |
|---|---|
| `backend/app/**` 行为代码 | owning tests：`cd backend && .venv/bin/python -m pytest tests/test_<对应>.py -q`；共享契约改动再跑全量 `-m pytest -q` |
| 数据库模型 / `alembic/` | `cd backend && .venv/bin/python -m alembic current` 对比 `heads`；迁移本身用 `upgrade head` 在测试库验证 |
| `frontend/src/**` | `cd frontend && npm test && npm run build` |
| 用户可见文案 / `locales/**` | 上面的基础上加 `npm run check:i18n` |
| `backend/app/schemas/**`、API 路由 | 后端全量（契约变化会波及未直接改动的用例） |
| `docker-compose*.yml`、`deploy/**`、`.github/workflows/**` | `docker compose config -q`；能构建时跑对应 build；不能构建则记为未验证 |
| `AGENTS.md`、`.agents/**`、`docs/**`、`openspec/**` | `python3 scripts/check_governance.py` + `python3 scripts/test_governance.py` |
| 纯 Markdown 且只改一处措辞 | `check_governance.py` 即可 |

**必须 `cd backend` 再跑 pytest**：从仓库根跑会认错 rootdir，48 个 collection error。

## 3. 提交信息复核

钩子只覆盖装过它的 clone，`--no-verify` 可绕过。推送分支前对自己分支的提交复核一次：

```sh
python3 scripts/check_governance.py --commit-range main..HEAD
```

语义是 **first-parent 链**（`git rev-list --first-parent --no-merges`）：被合并进来的侧分支提交不重复判，因为它们应在各自分支上已经校验过。**不要对 main 跑**——main 上有历史遗留风格提交且无法 amend，跑了只会制造不可修复的红。

## 4. 证据必须对应最终 diff

在**最终的** outgoing diff 上跑检查。提交、rebase、合并新 base、跑格式化之后，旧证据中受影响的部分立即失效，只重跑失效的那部分。

- 没有 owning test 或检查时，明确报告「证据缺口」，**不以「没跑出错」冒充通过**。
- 缺少 Postgres / 凭据 / 浏览器 / 目标平台时，把受影响范围记为 **blocked**，并停止 push、PR ready 与「检查通过」的声明。
- 不因为「CI 应该会跑」就跳过本地检查；也不因为「本地过了」就声称 CI 已过。

## 5. 改写远端分支

改写前记录目标 ref 的精确 OID，用绑定该观测值的 lease：

```sh
git push --force-with-lease=<remote-ref>:<observed-oid> <remote> HEAD:<remote-ref>
```

**禁止裸 `--force`**。lease 失败说明远端有新提交：重新获取、检查、重新选 base，不得扩大 lease。

## 6. 推送后核对

```sh
git rev-parse HEAD
git ls-remote <remote> <remote-ref>
```

再查实际 CI 状态。未出结果就报 pending，不要用空提交制造信号。

## 7. 报告格式

真实 base 与目标 ref、检查过的 diff 范围、实际跑过的命令、失败或未验证的范围、推送方式、远端 OID 核对结果、CI 状态。**没执行推送要明说。**
