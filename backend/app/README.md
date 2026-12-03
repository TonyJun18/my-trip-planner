# backend/app — 后端模块索引

FastAPI 应用根包。子模块按职责切分，每个子目录拥有自己的当前行为；本文件只拥有**模块地图与边界**，不重述子模块细节。

## 模块地图

| 模块 | 职责 |
|---|---|
| [agent/](agent/) | 全部 Agent 提示词、编排、上下文组装、LLM provider 注册与重试熔断 |
| [api/](api/) | HTTP 与 WebSocket 路由（`v1/` 下按资源分文件） |
| [services/](services/) | 业务逻辑：规划执行、修订、协作、画像、导出、门禁校验、发布通道 |
| [models/](models/) | SQLAlchemy ORM 模型与 relationship |
| [schemas/](schemas/) | Pydantic 请求/响应与 LLM 输出强校验模型 |
| [core/](core/) | 配置、数据库会话、安全（JWT）、依赖注入 |
| [common/](common/) | 跨模块小工具与共享常量 |
| [i18n/](i18n/) | 后端侧多语言文案 |

`alembic/` 在 `backend/` 下（不在本包内），迁移脚本按 revision 追加。

## 接口与依赖

- **入口**：`app.main:app`（`pyproject.toml` 的 `[tool.fastapi]`）。WebSocket 路由必须在根路径 `/ws/*` 注册，不能被 `api_router` 的 `/api/v1` 前缀吞掉。
- **依赖方向**：`api → services → models/schemas`；`agent` 可被 `services` 调用，不反向依赖 `api`。
- **外部依赖**：PostgreSQL（asyncpg）、LLM provider（DeepSeek / OpenAI / Ollama）、高德 POI、Tavily、wttr.in。外部调用失败一律降级放行，不阻断主流程。
- **配置**：`app/core/config.py` 的 `Settings`，从环境变量读取；`DATABASE_URL` / `JWT_SECRET` / `TAVILY_API_KEY` 为关键项。

## 验证

```sh
cd backend && .venv/bin/python -m pytest -q          # 全量
cd backend && .venv/bin/python -m alembic current    # 与 heads 对比
```

必须先在 `backend/` 下再跑测试，从仓库根跑会认错 rootdir（`ModuleNotFoundError: app`）。
