# mcp-export Specification

## Purpose

提供 MCP 只读薄壳：用户自己的 AI 客户端（Claude/ChatGPT/Cursor/VS Code/Gemini CLI）
经 MCP 协议读行程、结构化问答、导出 JSON/ICS。全部薄壳转发既有只读内核，
owner 隔离不放松、令牌/凭证绝不输出、默认不启动不进主 API、协作写走既有 share/edit token 通道。

## ADDED Requirements

### Requirement: 只读工具集

系统 SHALL 提供 MCP 薄壳，工具集 = `{get_my_trips, get_trip_overview, property_qa,
export_trip_json, export_trip_ics}`，工具 SHALL 转发既有只读内核（`trip_tools` /
`property_qa_service` / `export_service`）。SHALL **不含**写工具（add/update/revoke/
invite）——协作写已由 share/edit token 双路径覆盖，MCP 不扩大攻击面。

#### Scenario: 工具快照

- **WHEN** 查询 MCP 实例工具列表
- **THEN** 恰好为上述 5 个只读工具，无写工具

#### Scenario: 导出脱敏

- **WHEN** 客户端调 `export_trip_json` / `export_trip_ics`
- **THEN** 复用 export_service 脱敏契约（无令牌/凭证字段）

### Requirement: owner 隔离与鉴权

MCP 连接 SHALL 用 Bearer 令牌（复用登录 JWT 或文档说明的个人令牌）；每个工具 SHALL
复用既有 owner 归属校验（他人行程 404 语义）；无效/缺失令牌 SHALL 401。

#### Scenario: 越权隔离

- **WHEN** 客户端请求他人的 trip_id
- **THEN** 返回 404（与既有归属校验一致），不泄漏数据

### Requirement: 可选依赖与独立入口

`mcp` 库 SHALL 为可选依赖（`[project.optional-dependencies] mcp`）；薄壳为独立入口
（`python -m app.mcp_server`），主 API 不 import 不挂载；未装依赖启动 SHALL 明确报错，
不影响主服务。

#### Scenario: 未装依赖

- **WHEN** 主服务运行时未安装 `mcp` 依赖
- **THEN** 主服务正常运行；薄壳入口报明确错误（提示安装 `[mcp]` 可选组）

### Requirement: 自托管文档

README SHALL 提供「MCP 自托管」小节（启动命令 + 客户端配置示例 + 只读边界声明 +
协作写请用分享链接的提示）。

#### Scenario: 文档可执行

- **WHEN** 读者按 README 操作
- **THEN** 命令可执行（`.venv` 下 `python -m app.mcp_server` 可启动），配置示例与支持矩阵对齐