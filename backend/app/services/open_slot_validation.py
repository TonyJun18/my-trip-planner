"""开放时段占位校验（task-open-slot-eval / openspec 2026-11-22-open-slot）。

背景（竞品分析 2026-11-15 Butter Agent）：用户显式声明某天某时段为留白
（如「14:00-16:00 发呆/咖啡馆」）→ 排程不硬塞站点（结构化留白）；
质检对占用留白时段的站点产出 warning（basis=rule_based）。

设计（与 time_validation / hotel_switch_service 同风格：确定性规则、零 LLM、
只警告不阻断、数据不足沉默）：
- ``check_open_slot_issues(plan)``——返回 CritiqueIssue 列表（**不是 gate dict**，
  供 time_gate issues 合并，不新增 gate）。issue 用 ``message`` 键；
- 站点时间来源：``stop.visit_start``（HH:MM，可无）——无时间站点跳过占用检测
  （诚实沉默）；
- ``flexibility=fixed``：站点时段与留白重叠即 warning；
- ``flexibility=flexible``：站点靠近留白边缘 ±30min 不误报（只在「重叠超过
  边缘缓冲」时才 warning）；
- ``day_offset`` 越界（超出 plan days 天数）→ 忽略不报错（诚实沉默）。

输入结构（plan dict）：
- ``plan["days"]``：list，每项 ``{"day_number": int, "stops": [...]}``；
- ``plan.get("open_slots")``：可选 list，每项 OpenSlot 形状
  ``{start, end, day_offset, flexibility, preferred_tags?}``（start/end 为 HH:MM）。
"""

from __future__ import annotations

from typing import Any

# flexible 边缘豁免缓冲（分钟）：站点开始/结束距留白边缘 ≤30min 不误报
FLEXIBLE_EDGE_BUFFER_MINUTES = 30


def _parse_hhmm(value: str | None) -> int | None:
    """HH:MM → 当日分钟数；非法/缺失 → None。"""
    if not value:
        return None
    try:
        h, m = value.split(":")
        mins = int(h) * 60 + int(m)
        if not (0 <= mins < 24 * 60):
            return None
        return mins
    except (TypeError, ValueError):
        return None


def _stop_visit_range(stop: dict[str, Any]) -> tuple[int, int] | None:
    """站点游玩时段 [start, end] 分钟；无 visit_start → None（诚实沉默）。

    结束 = visit_start + estimated_duration_minutes（分钟数，可无；无则仅按开始时刻判断）。
    """
    start = _parse_hhmm(stop.get("visit_start"))
    if start is None:
        return None
    try:
        dur = int(stop.get("estimated_duration_minutes") or 0)
    except (TypeError, ValueError):
        dur = 0
    end = start + max(dur, 0)
    return start, end


def _overlaps(slot_start: int, slot_end: int, stop_start: int, stop_end: int,
              flexibility: str) -> bool:
    """站点时段与留白是否重叠。

    fixed：站点 [start,end) 与留白 [slot_start,slot_end) 有交集即重叠。
    flexible：站点「擦边」不误报——满足以下任一视为擦边豁免：
      - 站点完全在留白内部（深入占用，仍报）；
      - 站点开始提前于留白开始 ≤ 缓冲（提前擦边）；
      - 站点结束延后于留白结束 ≤ 缓冲（延后擦边）。
    """
    overlap_start = max(slot_start, stop_start)
    overlap_end = min(slot_end, stop_end)
    if overlap_start >= overlap_end:
        return False  # 无交集
    if flexibility == "flexible":
        grace = FLEXIBLE_EDGE_BUFFER_MINUTES
        inside = slot_start <= stop_start and stop_end <= slot_end
        if not inside:
            lead_grace = stop_start < slot_start and (slot_start - stop_start) <= grace
            tail_grace = stop_end > slot_end and (stop_end - slot_end) <= grace
            if lead_grace or tail_grace:
                return False  # 擦边豁免
    return True


def check_open_slot_issues(plan: dict[str, Any], *, locale: str = "zh-CN") -> list[dict[str, Any]]:
    """占用留白时段的站点 → CritiqueIssue 列表（供 time_gate 合并）。

    每项: {message, suggestion, basis="rule_based", day_number?}（⚠️ 用 message 键）。
    day_offset 越界 → 忽略（诚实沉默）；站点无 visit_start → 跳过（诚实沉默）。
    """
    issues: list[dict[str, Any]] = []
    days = [d for d in (plan.get("days") or []) if isinstance(d, dict)]
    slots = plan.get("open_slots") or []
    if not slots or not days:
        return issues

    for slot in slots:
        if not isinstance(slot, dict):
            continue
        slot_start = _parse_hhmm(slot.get("start"))
        slot_end = _parse_hhmm(slot.get("end"))
        if slot_start is None or slot_end is None or slot_start >= slot_end:
            continue  # 非法时段 → 忽略（不编造）
        flexibility = slot.get("flexibility") or "fixed"
        day_offset = slot.get("day_offset") or 0
        # day_offset 相对首日（0 起）→ 对应 day_number = 首日 day_number + offset
        target_day = None
        first_number = days[0].get("day_number", 1) if days else 1
        for d in days:
            if d.get("day_number") == (first_number + day_offset):
                target_day = d
                break
        if target_day is None:
            continue  # 越界 → 忽略（诚实沉默）

        day_number = target_day.get("day_number")
        for stop in (target_day.get("stops") or []):
            if not isinstance(stop, dict):
                continue
            stop_range = _stop_visit_range(stop)
            if stop_range is None:
                continue  # 无时间 → 跳过（诚实沉默）
            stop_start, stop_end = stop_range
            if _overlaps(slot_start, slot_end, stop_start, stop_end, flexibility):
                name = str(stop.get("name") or "该站点")
                issues.append({
                    "severity": "warning",
                    "category": "schedule",
                    "message": f"第 {day_number} 天的「{name}」占用了留白时段 {slot.get('start')}-{slot.get('end')}",
                    "suggestion": "建议将该站点移出留白时段，或调整留白设置",
                    "day_number": day_number,
                    "basis": "rule_based",
                })

    return issues