# 输入与外部接口实施计划（paste-any-plan / mcp-export）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 打开两端输入/输出自由：粘贴整段已有行程计划 → 骨架识别 → 勾选并入（第六输入通道）；MCP 只读薄壳 → 用户自己的 AI 客户端读行程/问答/导出（输出自由下一站）。

**Architecture:** ①`paste_plan_service` = 复用 `note_import` 敌意剥离 `_INJECTION_RE` + 天标记/时间前缀/地点行识别（英文收尾词复用 11-14 任务）+ 候选不落库（与 note_import「候选绝不自落库」口径一致）+ ImportDialog 新 Tab 预填 PlanWizard；②`mcp_server` = FastMCP 薄壳（5 个只读工具全薄壳转发 `trip_tools` / `property_qa_service` / `export_service`），`[dependency-groups] mcp` 可选组（uv 语法，与 publish 组同款），独立入口 `python -m app.mcp_server` 不挂主 API。

**Tech Stack:** Python 3.13 / FastAPI / SQLAlchemy async；`mcp`（可选依赖组）；Vue3 + Element Plus。

**Spec:** 两个 change 的 spec.md + tasks.md 为 binding authority：
- `openspec/changes/2026-11-22-paste-any-plan/{spec,tasks}.md`
- `openspec/changes/2026-11-22-mcp-export/{spec,tasks}.md`

## Global Constraints

- 零 LLM、零外部 API：paste_plan 纯规则解析（敌意输入 `_INJECTION_RE` 剥离复用）；MCP 全薄壳转发既有只读内核。
- 候选绝不自落库（paste_plan）；MCP **只读**（无 add/update/revoke/invite 写工具——协作写走既有 share/edit token 通道）。
- 令牌/凭证绝不输出（export 脱敏契约复用）。
- 后端测试 `cd backend` 后 `pytest`；前端 i18n 双侧齐 + `check:i18n` 零失败。
- `[dependency-groups] mcp` 用 uv 语法（与 publish 组同款，非 optional-dependencies）；未装依赖薄壳启动明确报错不影响主服务。
- MCP 端点与 owner 隔离复用既有归属校验；无效/缺失 Bearer 401、他人行程 404。
- share 端点先于 trips_crud 注册防吞（quality-report 同款）。

## Review Focus

1. **敌意输入剥离**：注入 HTML/脚本 → `_INJECTION_RE` 剥离后正常返回，不落库（Task 1 测试锁住）。
2. **粘贴不落库**：parse 端点无副作用（不创建/修改行程）；超长 422（Task 1 测试锁住）。
3. **MCP 无写工具**：工具列表快照恰好 5 个只读，add/update/revoke/invite 不在（Task 2 测试锁住）。
4. **MCP 越权隔离**：他人 trip_id → 404；无效/缺失 Bearer → 401（Task 2 测试锁住）。
5. **主服务不受薄壳影响**：未装 mcp 依赖，主 API 正常、薄壳入口明确报错（Task 2 测试锁住）。

---

### Task 1: paste_plan_service 纯函数 + 端点 + 前端 Tab（M，拆 2 夜）

**Files:**
- Create: `backend/app/services/paste_plan_service.py`
- Create: `backend/app/api/v1/paste_plan.py`
- Modify: `backend/app/main.py`（注册路由，先于 trips_crud）
- Modify: `frontend/src/components/ImportDialog.vue`（「粘贴已有行程」Tab）+ `frontend/src/api/modules/discovery.js` + `frontend/src/views/PlanWizard.vue`（预填 stops 骨架）
- Modify: `frontend/src/locales/zh-CN.js` / `en-US.js`
- Test: `backend/tests/test_paste_plan.py` + `backend/tests/test_paste_plan_api.py`

**Interfaces:**
- Consumes: `note_import._INJECTION_RE`；`note_import` 英文收尾词/类型推断；`NoteStopCandidate` 结构。
- Produces:
  - `parse_pasted_plan(text: str) -> dict` — `{days: [{day_number, stops: [{name, time, inferred_type}]}], unknown_lines: list[str]}`。
  - API：`POST /trips/paste-plan/parse`（登录必需，超长 >10k 422；**不落库**）。

- [ ] **Step 1: 写失败测试**（`test_paste_plan.py`）①多日骨架：`Day 1`/`Day 2` 分段 + 时间前缀 + 地点行 → 按天分组；②中文天标记：第1天/第一天/D1/次日；③时间前缀：09:00/9am/上午/下午 → time；纯地点行 time=None；④英文地点行：动词前缀剥离 + 英文收尾词 → name；⑤敌意输入 `_INJECTION_RE` 剥离；⑥无天标记 → 单日归并；unknown_lines 单列；⑦（API 层）超长 422。

- [ ] **Step 2: 运行确认 Red**

- [ ] **Step 3: 实现 `paste_plan_service.py`**（敌意剥离 + 天标记正则 + 行分类 + 类型推断复用）

- [ ] **Step 4: API 测试 + 实现**（登录必需 / 401 / 超长 422 / 注入剥离）+ 全量 `pytest -q` 零失败

- [ ] **Step 5: Commit**（`feat(paste): 粘贴整段行程解析 + parse 端点（不落库）`）

- [ ] **Step 6: 前端 Tab（夜 2）**：`parsePastedPlan` 封装 + ImportDialog「粘贴已有行程」Tab（textarea + 解析 → 按天分组候选 checkbox 默认全选 → 「并入预填」跳 PlanWizard 预填 stops 骨架 / 「创建草稿行程」）+ i18n 双侧 + `npm run build` + `check:i18n`

- [ ] **Step 7: Commit**（`feat(paste): 前端粘贴已有行程 Tab + 预填`）

### Task 2: mcp_server 薄壳 + 依赖组 + README（M，拆 2 夜）

**Files:**
- Create: `backend/mcp/__init__.py`
- Create: `backend/mcp/server.py`（FastMCP 实例 + 5 只读工具 + Bearer 鉴权）
- Modify: `backend/pyproject.toml`（`[dependency-groups] mcp = ["mcp>=..."]`）
- Modify: `README.md`（「MCP 自托管」小节：启动命令 + 客户端配置示例 + 只读边界）
- Test: `backend/tests/test_mcp_server.py`

**Interfaces:**
- Consumes: `app.agent.trip_tools`（`_get_my_trips` / `_get_trip_overview`）；`property_qa_service`；`export_service.build_trip_export` / `build_trip_ics`；owner 归属校验。
- Produces:
  - `backend/mcp/server.py` — FastMCP 实例，工具：`get_my_trips` / `get_trip_overview` / `property_qa` / `export_trip_json` / `export_trip_ics`；Bearer 鉴权；启动入口 `python -m app.mcp_server`（注意 `app` 包路径——若 mcp 在 `backend/mcp/` 则用 `python -m mcp.server` 或放 `app/mcp_server.py`，README 写明）。

- [ ] **Step 1: 写失败测试**（`test_mcp_server.py`）①工具列表快照 = 5 只读工具；②无写工具（add/update/revoke/invite 不在）；③未装 mcp 依赖启动 → 明确报错（提示 `[mcp]` 可选组）。

- [ ] **Step 2: 运行确认 Red**（模块不存在）

- [ ] **Step 3: 实现薄壳**（FastMCP 实例 + 5 工具声明 + Bearer 鉴权骨架）+ `pyproject.toml` 依赖组

- [ ] **Step 4: 写漏斗测试**（owner 隔离 404 / 无效 Bearer 401 / export 脱敏无凭证字段 / property_qa 规则问答）

- [ ] **Step 5: 实现工具转发**（复用 `trip_tools` / `property_qa_service` / `export_service` + owner 校验）+ 全量 `pytest -q` 零失败

- [ ] **Step 6: README「MCP 自托管」小节**（启动命令 + 支持矩阵 Claude/Cursor/ChatGPT/VS Code/Gemini CLI + 只读边界 + 协作写请用分享链接）

- [ ] **Step 7: Commit**（`feat(mcp): MCP 只读薄壳 + 可选依赖组 + README`）

### Task 3: 端到端验证 + 归档（两 change）

- [ ] **Step 1: 真机**：①粘贴真实多日攻略（含时间前缀）→ 解析正确、勾选并入预填；注入文本被剥离；parse 无行程副作用；②装 `[mcp]` 依赖 → 启动薄壳 → 客户端调 `get_my_trips` / `get_trip_overview` / `export_trip_json`，owner 隔离与脱敏验证
- [ ] **Step 2: 后端全量**：`cd backend && .venv/bin/python -m pytest -q`（TZ=UTC）全绿
- [ ] **Step 3: 前端全量**：`cd frontend && npm run build` + `check:i18n` 通过
- [ ] **Step 4: 归档**：`openspec archive paste-any-plan` / `openspec archive mcp-export` + todo 两项登记完成