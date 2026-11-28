# Design

## Context

- 既有资产：
  - `agent/trip_tools.py` — `get_my_trips` / `get_trip_overview` 只读内核（owner 隔离、摘要契约防上下文爆炸、快照优先、绝不返回候选池冒充已安排）；
  - `property_qa_service.py`（11-10）— 结构化事实问答（纯规则零 LLM）；
  - `export_service.build_trip_export` / `build_trip_ics`（10-23/11-08）— JSON/ICS 双路径（owner + share 双信任语义、令牌/凭证绝不输出）；
  - 认证：JWT（登录）+ share/edit token（免登录双路径）。
- 证据升级（11-21 G3）：Everway 开源 MCP 参考实现（20 工具 + OAuth 2.1 + streamable HTTP + 5 客户端 + 免费档只读）收敛生态风险，MCP 已是旅行工具可选项；
- 约束（硬边界）：只读 / owner 隔离不放松 / 零新后端逻辑（薄壳转发）/ 令牌/凭证绝不输出 / 默认不启动不进主 API / 协作写走既有 share/edit token 通道。

## Goals / Non-Goals

- **Goals**：MCP 只读薄壳（5 工具）+ README 自托管说明 + 测试。
- **Non-Goals**：MCP 写工具（add/update/invite/revoke）；托管 SaaS MCP；读收件箱；与 Everway 对齐的完整权限模型（我们只读 + 既有 share 通道）。

## Decisions

### D1. 薄壳 = 独立入口 + 可选依赖
新 `backend/mcp/server.py`（FastMCP 实例，独立命令入口 `python -m app.mcp_server`），主 API 不 import 不挂载；`pyproject.toml` 加 `[project.optional-dependencies] mcp = ["mcp>=..."]`。未装依赖时启动即明确报错，不影响主服务。

### D2. 只读工具集（5 个，映射既有内核）
| MCP 工具 | 映射 | 说明 |
|---|---|---|
| `get_my_trips` | trip_tools | 行程列表 |
| `get_trip_overview` | trip_tools | 单行程摘要（快照优先） |
| `property_qa` | property_qa_service | 行程内问答 |
| `export_trip_json` | export_service | JSON 导出（脱敏） |
| `export_trip_ics` | export_service | ICS 导出（脱敏） |
不做写工具（协作写已被 share/edit token 双路径覆盖，MCP 写扩大攻击面无收益）。

### D3. 鉴权：Bearer 令牌，owner 隔离不放松
MCP 连接用 Bearer 令牌（复用登录 JWT 或文档说明长期个人令牌发放方式）；工具内部复用既有 `owner 归属校验`（他人行程 404 语义），令牌/凭证绝不输出（export 脱敏契约复用）。

### D4. 文档自托管
README「MCP 自托管」小节：启动命令、客户端配置示例（Claude/Cursor 各一段）、只读边界声明（与 Everway 免费档只读对齐的诚实口径）、协作写请用分享链接。

### D5. 不做托管 & 不与主服务耦合
不部署托管 MCP（自托管定位）；薄壳失败不影响主 API；测试用 FastMCP 内存模式（httpx ASGI 测试，零真实网络）。