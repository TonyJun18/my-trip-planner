# Proposal

## Why

Butter Agent 主打「paste a plan from Notes/chat/doc → 保留天/时间/地点 → 钉到真实地点 → review 后才添加」（11-15 §3.4）——用户已经在别处（笔记/聊天/文档）排好了一份计划，要的是「整段已有行程计划 → 一站一站点位保留」的粘贴解析，而不是从零表单。我们四通道导入（note/email/social/screenshot/link）是「单通道结构化提取」，缺「多日行程骨架识别」的粘贴版。

本 change 是 11-15 竞品分析 §3.4（`task-paste-any-plan-eval`）的立项落地：评估通过，最小版 = 复用 `note_import` 敌意剥离 + 行程骨架识别（天/时间/地点行 → 候选站点 → 勾选并入），以「粘贴已有行程」Tab 预填 PlanWizard。

## What Changes

- 后端纯函数：新 `services/paste_plan_service.py`——
  - `parse_pasted_plan(text)`：先复用 `note_import._INJECTION_RE` 敌意剥离，再识别行程骨架：
    - 天标记（`Day 1 / 第1天 / D1 / 第一天` + 日期行）；
    - 时间前缀（`09:00 / 9am / 上午 / 下午`）；
    - 地点行（复用 note_import 地名收尾词 + 逗号专名启发，英文同 11-14 task-import-recall-en）；
    - 输出 `{days: [{day_number, stops: [{name, time, inferred_type}]}], unknown_lines}`（unknown_lines 单列候选）；
  - 兼容单日/多日；无天标记 → 单日归并。
- API：`POST /trips/paste-plan/parse`（登录必需；返回解析候选，**不落库**——与 note_import 同「候选绝不自落库」口径）。
- 前端：ImportDialog 增「粘贴已有行程」Tab（textarea + 解析 → 按天分组候选 checkbox → 勾选并入 PlanWizard 预填或行程创建）；i18n zh/en。
- **不做**：自动落库（候选勾选后仍走既有创建/导入管线）；LLM 解析（纯规则）；跨平台行程格式导入（.xlsx/.ics 另议）。

## Capabilities

### New Capabilities

- `paste-any-plan`: 粘贴任意已有行程计划 → 骨架识别 → 候选勾选并入（复用 note_import 敌意剥离 + 天/时间/地点识别）。

### Modified Capabilities

<!-- 无：note_import 保持，paste_plan 是其上层骨架识别 -->

## Impact

- **后端**：新 `services/paste_plan_service.py` + `api/v1/paste_plan.py` 路由；测试 `tests/test_paste_plan.py`。
- **前端**：ImportDialog「粘贴已有行程」Tab + `api/modules/discovery.js` 封装 + i18n（约 8–10 键 ×2）。
- **零破坏**：全部增量；多日行程解析与单日导入并存；既有导入测试零回归。
- **依赖**：零新依赖。