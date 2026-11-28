# paste-any-plan Specification

## Purpose

提供「粘贴任意已有行程计划」入口：整段粘贴（Notes/chat/doc 里的多日计划）→ 骨架识别
（天/时间/地点行）→ 按天分组候选 → 勾选并入 PlanWizard 预填。纯规则解析（复用
note_import 敌意剥离）、候选不落库、不接外部格式。

## ADDED Requirements

### Requirement: 骨架识别

系统 SHALL 提供 `parse_pasted_plan(text)` 纯函数：先执行 `_INJECTION_RE` 敌意剥离
（复用 note_import），再识别天标记（`Day N / 第N天 / D N / 第一天 / 次日` + 可选日期行）、
时间前缀（`09:00 / 9am / 上午 / 下午`）、地点行（复用英文地名收尾词 + 逗号专名启发）；
输出 `{days:[{day_number, stops:[{name, time, inferred_type}]}], unknown_lines}`。
无天标记 SHALL 归并为单日；无法归类行 SHALL 进 `unknown_lines`（防信息丢失）。

#### Scenario: 多日骨架

- **WHEN** 粘贴含 `Day 1` / `Day 2` 标记 + 时间前缀 + 地点行的计划
- **THEN** 按天分组输出 stops（time 提取，inferred_type 推断）

#### Scenario: 敌意输入剥离

- **WHEN** 粘贴含 HTML/脚本注入
- **THEN** 经 `_INJECTION_RE` 剥离后正常返回（与 note_import 同款）

### Requirement: 候选不落库

`POST /trips/paste-plan/parse` SHALL 只解析返回候选骨架，**不落库**（与 note_import
「候选绝不自落库」口径一致）；登录必需；超长（>10k chars）SHALL 422。

#### Scenario: 解析无副作用

- **WHEN** 用户解析一段粘贴计划
- **THEN** 返回候选骨架，不创建/修改任何行程；未登录 401

### Requirement: 前端并入预填

ImportDialog SHALL 提供「粘贴已有行程」Tab：解析后按天分组候选（默认全选）→
勾选「并入预填」跳 PlanWizard 预填 stops 骨架，或「创建草稿行程」。

#### Scenario: 预填

- **WHEN** 用户勾选候选并并入预填
- **THEN** PlanWizard 带 stops 骨架（按天分组），用户可继续编辑/提交规划