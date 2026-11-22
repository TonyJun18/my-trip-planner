# Design

## Context

- 既有资产：
  - `note_import.parse_note`（`services/note_import.py`）— 结构化提取 + `_INJECTION_RE` 敌意剥离 + `NoteStopCandidate` 候选结构；
  - 英文召回（11-14 task-import-recall-en，`note_import.py` 英文地名收尾词表 + 逗号专名行启发）；
  - `email_import` 批量分段（11-20）— 分段解析范式；
  - ImportDialog 四通道 Tab + screenshot 批量合并（11-09/11-10）。
- 证据：Butter「paste a plan → 保留天/时间/地点 → review 后添加」（11-15 §3.4）。
- 约束（硬边界）：零凭证 / 零 LLM（纯规则）/ 敌意输入剥离（复用 _INJECTION_RE）/ 候选绝不自落库 / 天/时间/地点行识别做到「够用」，不追求完美。

## Goals / Non-Goals

- **Goals**：多日行程骨架识别（天/时间/地点行 → 按天分组候选）+ 粘贴 Tab + 勾选并入预填。
- **Non-Goals**：自动落库；LLM 解析；.xlsx/.ics 跨平台格式；与既有四通道合并（并列 Tab）。

## Decisions

### D1. 解析管线 = 敌意剥离 → 天标记 → 行分类 → 候选
`parse_pasted_plan(text)`：
1. `_INJECTION_RE` 剥离（复用）；
2. 天标记识别（正则：`Day\s*\d+ / 第\s*[一二三四五六七八九十\d]+\s*天 / D\d+ / 第一天/次日` + 可选日期行）；
3. 行分类：时间前缀（`\d{1,2}(:\d{2})?\s*(am|pm|时|点)?` / 上午/下午/中午/晚上）→ 时间+地点；纯地点行（英文地名收尾词 + 逗号专名）→ 候选；
4. 输出 `{days:[{day_number, stops:[{name, time, inferred_type}]}], unknown_lines}`；
5. 无天标记 → 单日归并；unknown_lines 单列（防信息丢失）。
`inferred_type` 用 note_import 既有类型推断（attraction/food/hotel）。

### D2. 端点不落库
`POST /trips/paste-plan/parse`（登录必需；超长 422 同 note_import）→ 返回候选骨架（`days + unknown_lines`），**不落库**；勾选后由前端走既有创建/导入管线（PlanWizard 预填或行程创建）。

### D3. 前端
ImportDialog 增「粘贴已有行程」Tab：textarea + 「解析」→ 按天分组候选 checkbox（默认全选）→ 勾选「并入预填」跳 PlanWizard（预填 stops 骨架）或「创建草稿行程」。i18n 键。

### D4. 与四通道并列
不合并现有通道（note 是「零散笔记」，paste-plan 是「整段计划」，语义不同、Tab 并列）。