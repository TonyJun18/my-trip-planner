# Proposal

## Why

Rhyme 差评「12 日退房 + 12 日入住无法安排」（11-17 竞品分析 §3.3）暴露「同日换酒店」的表达与检查真实痛点：用户行程里同一天出现两个 hotel 类 stop（上午退 A 酒店、下午入住 B 酒店），但现有 `booking_rhythm` hotel 规则只有「入住前 7 天取消检查」（`_HOTEL_CANCEL_CHECK_DAYS=7`），**无同日双酒店 overlap 表达 / 检查**——排程可能把退房和入住排成冲突（如两酒店距离远导致赶不上、或同一天被当成两晚住宿）。

本 change 是 11-17 竞品分析 §3.3（`task-hotel-switch-conflict-eval`）的立项落地：评估通过，最小版 = 行程内同一天出现两个 hotel 类 stop（换宿）时按顺序表达（上午退房 → 下午入住）+ 质检 warning（换宿日白天行程的行李/衔接建议，纯规则）。

## What Changes

- 纯函数：`services/hotel_switch_service.py`（与 time_validation 同构）——
  - `detect_same_day_hotels(days)`：扫描同一天内 ≥2 个 `stop_type=hotel` 的站点（或名称含「酒店/民宿」），识别「换宿日」；
  - `check_hotel_switch(plan)`：对换宿日产出确定性建议（`basis=rule_based`）：
    - 两酒店站点顺序正确（退房在前、入住在后）→ 无 warning；
    - 顺序颠倒（入住排在前）→ warning（suggestion 建议交换顺序）；
    - 两酒店坐标距离过远（复用 `_haversine_km`，> 阈值如 40km）且白天有行程 → warning（suggestion 建议预留交通时间 / 换就近酒店）；
  - 换宿日白天站点数 ≥ 3 且酒店间距远 → warning（行李/衔接过紧）。
- 质检接入：`check_hotel_switch` 进 `plan.warnings` + 质检 trace（与 geo_sanity 同位置）；`revise_service` 修订重算。
- 前端：质检卡/质检报告 hotel-switch 片段（warning 列表 + basis 标注 + 建议）；i18n zh/en。
- **不做**：自动改排程；接真实距离 API（复用既有坐标 + haversine）；LLM 判断；预订动作。

## Capabilities

### New Capabilities

- `hotel-switch-conflict`: 同日换酒店表达与冲突检查——同日双酒店顺序/距离/衔接质检 warning（basis=rule_based）。

### Modified Capabilities

<!-- 无：booking_rhythm 台账规则保持，本能力是排程层质检补充 -->

## Impact

- **后端**：新 `services/hotel_switch_service.py`；`pipeline.py` / `revise_service.py` 质检注入；`quality_report_service` 聚合（可并入 time_gate 或独立 gate）；测试 `tests/test_hotel_switch.py`。
- **前端**：质检卡片段 + i18n（约 6–8 键 ×2）。
- **零破坏**：全部 warning 增量；既有排程/质检测试零回归。
- **依赖**：零新依赖。