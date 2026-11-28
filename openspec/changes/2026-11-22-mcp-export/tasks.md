# Tasks — mcp-export

> TDD 执行顺序：先失败测试（Red），再最小实现（Green）。验证命令见各任务。
> 依赖注意：FastMCP 是**可选依赖**（`uv pip install --python .venv/bin/python mcp`，随 `[dependency-groups]` 加 `mcp` 组——仓库用 uv 的 dependency-groups 而非 optional-dependencies，与 `publish` 组同款），测试前先确认安装；未装时薄壳启动明确报错不影响主服务。

## 1. 薄壳骨架与工具列表（MCP 协议层）

- [ ] 1.1 **失败测试** `backend/tests/test_mcp_server.py`：
  ①FastMCP 实例工具列表 = `{get_my_trips, get_trip_overview, property_qa, export_trip_json, export_trip_ics}`（快照断言）；
  ②未装 `mcp` 依赖启动 → 明确报错（`ModuleNotFoundError` 提示安装可选组）；
  ③无写工具（add/update/revoke/invite 不在列表）。
  运行 `cd backend && .venv/bin/python -m pytest tests/test_mcp_server.py -x` 确认 Red（模块不存在）
- [ ] 1.2 最小实现：`backend/mcp/server.py`（FastMCP 实例 + 5 个只读工具声明 + Bearer 鉴权骨架）。运行 1.1 确认 Green
- [ ] 1.3 `pyproject.toml` 加 `[dependency-groups] mcp`（含 `mcp` 包）；专项回归：`.venv/bin/python -m pytest tests/test_mcp_server.py -q` 全绿

## 2. 工具薄壳转发（复用既有内核）

- [ ] 2.1 **失败测试**：①`get_my_trips`（Bearer 有效）→ 行程列表；②`get_trip_overview`（他人 trip_id）→ owner 隔离 404 语义；③`export_trip_json` / `export_trip_ics` → 复用 export_service（无令牌/凭证字段）；④`property_qa` → 复用 property_qa_service（规则问答）；⑤无效/缺失 Bearer → 401。
  运行确认 Red
- [ ] 2.2 最小实现：5 个工具内部转发 `trip_tools._get_my_trips` / `_get_trip_overview` / `property_qa_service` / `export_service.build_trip_export`/`build_trip_ics` + owner 归属校验复用。运行 2.1 确认 Green
- [ ] 2.3 后端全套回归：`cd backend && .venv/bin/python -m pytest -q` 既有测试零失败

## 3. 文档（README MCP 自托管）

- [ ] 3.1 README「MCP 自托管」小节：启动命令（`python -m app.mcp_server`）、支持矩阵（Claude/Cursor/ChatGPT/VS Code/Gemini CLI，参照 Everway 矩阵但标注自家）、只读边界声明（与 Everway 免费档只读对齐）、客户端配置示例段、协作写请用分享链接
- [ ] 3.2 验证：README 命令可执行（`.venv` 下 `python -m app.mcp_server --help` 或启动冒烟）

## 4. 端到端验证

- [ ] 4.1 真机：装 `[mcp]` 依赖 → 启动薄壳 → 用 MCP 客户端（或 curl/stdio 冒烟）调 `get_my_trips` / `get_trip_overview` / `export_trip_json`，owner 隔离与脱敏验证
- [ ] 4.2 归档：全部 tracked 完成后 `openspec archive mcp-export` + `docs/night-build-todo.md` 登记完成项