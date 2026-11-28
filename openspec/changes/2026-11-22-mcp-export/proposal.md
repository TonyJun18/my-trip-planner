# Proposal

## Why

Everway 把整套 MCP 服务开源：`everway-ai/everway-mcp-server`，**20 个工具 + OAuth 2.1 + streamable HTTP + 5 大客户端支持矩阵（Cursor/Claude/ChatGPT/VS Code/Gemini CLI）**，免费档可连只读、Pro 解锁写（2026-11-21 竞品分析 §一.2）。11-20 G4 记录的风险「MCP 生态仍在演变」已被开源参考实现收敛——**MCP 已是旅行工具的可选标准出口**。「输出自由」链条（JSON/ICS/打印导出已有）的下一个台阶，是让用户自己的 AI（Claude/ChatGPT/Cursor）能直接读行程。

我们 `chat_trip_tools` 只读内核已在 main（`agent/trip_tools.py`：`get_my_trips` / `get_trip_overview`，owner 隔离、摘要契约、快照优先），叠加既有 `property_qa`（11-10）与 export JSON/ICS（10-23/11-08）——**天然可薄壳映射**（get_trips/list / get_trip_overview / property_qa / export），零新后端逻辑，只需 MCP 壳 + README 自托管说明。

本 change 是 11-21 竞品分析 G3（`task-mcp-export-eval` 证据升级版）的立项落地：评估不变（薄壳 + README 自托管说明），证据更新为开源细节，优先级上调。

## What Changes

- 后端 MCP 薄壳（新独立服务，默认不启动、不进主 API）：
  - 只读工具集：`get_my_trips` / `get_trip_overview` / `property_qa` / `export_trip_json` / `export_trip_ics`（复用既有 `trip_tools` + `property_qa_service` + `export_service` 纯函数内核）；
  - 鉴权：OAuth 2.1 / 令牌换取（JWT 或长期个人令牌 README 说明），owner 隔离不放松（复用既有 owner 归属校验）；
  - 零新后端逻辑：全部薄壳转发。
- 依赖：`mcp` / `fastmcp` 库（新增可选依赖组）。
- 文档：README「MCP 自托管」小节（启动命令 + 支持矩阵 + 只读边界 + 客户端配置示例）。
- **不做**（显式边界，与 Everway 差异化）：写操作工具（add/update/invite/revoke）——我们的协作用 share/edit token 免登录双路径已覆盖，MCP 只读避免扩大攻击面；读收件箱/外部服务；托管 MCP 服务（自托管）。

## Capabilities

### New Capabilities

- `mcp-export`: MCP 只读薄壳——用户自己的 Claude/ChatGPT/Cursor 经 MCP 协议读行程、问答、导出，owner 隔离不放松。

### Modified Capabilities

<!-- 无：chat_trip_tools / property_qa / export 只读内核保持，MCP 是外层薄壳 -->

## Impact

- **后端**：新 `app/mcp_server.py`（或 `backend/mcp/` 目录）+ `pyproject.toml` 可选依赖组；测试 `tests/test_mcp_server.py`（工具列表 / owner 隔离 / 薄壳转发 / 只读）。
- **文档**：README「MCP 自托管」小节。
- **零破坏**：薄壳独立进程/独立入口，不影响既有 API；既有测试零回归。
- **依赖**：`mcp`（可选组，主服务不装）。