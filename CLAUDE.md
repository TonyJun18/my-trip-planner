# CLAUDE.md

本仓库的行为与交付要求由 [AGENTS.md](AGENTS.md) 定稿，**它才是权威**。本文件只给 Claude Code 一个入口。

## 产品

「随行」——AI 旅行规划 Web 应用。用户填目的地/日期/预算 → 多 Agent 编排产出逐日行程 → 行前/行中/行后的工具区（记账、预订、分享协作、行程问答、导出）。

## 技术栈

- 后端：FastAPI + LangGraph + SQLAlchemy(async) + PostgreSQL 17 + Alembic，Python 3.13，依赖用 `uv`
- 前端：Vue 3 + Vite + Element Plus + Pinia + vue-i18n + Leaflet
- 部署：Docker Compose + nginx，GitHub Actions（`ci.yml` 门禁 / `deploy.yml` 发布）

## 命令

```sh
cd backend && .venv/bin/python -m pytest -q      # 后端全量（必须 cd）
cd frontend && npm test && npm run build && npm run check:i18n
python3 scripts/check_governance.py              # 文档与提交规范门禁
```

## 目录

- `backend/app/{agent,api,models,schemas,services,core,common,i18n}` — 见 `backend/app/README.md`
- `frontend/src/{views,components,api,utils,stores,composables,locales}` — 见 `frontend/src/README.md`
- `openspec/` — 能力行为契约与变更规格
- `.agents/` — 决策记录（notes）与仓内技能（skills）
- `docs/` — 架构、设计、夜间流水线、竞品观察

## 必须知道

非平凡改动要在 `.agents/notes/` 留决策记录；提交信息格式见 AGENTS.md §7；推送前按 `.agents/skills/pre-push-checks/SKILL.md` 取证。
