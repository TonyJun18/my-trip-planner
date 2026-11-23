"""open-slot 测试（task-open-slot-eval / openspec 2026-11-22-open-slot）。

覆盖（对齐 openspec/changes/2026-11-22-open-slot/spec.md）：
1. ~ 开放时段占位输入：PlanRequest 带 open_slots 校验通过；缺省空列表零变化
   排程结构：open_slot 时段不参与站点调度（PlanWizard 提交后 request_data 含 open_slots）
2. 占用检测：站点 visit_start 与 fixed 留白重叠 → warning（basis=rule_based + suggestion 移出）
   不重叠 → 无
3. flexible ±30min 边缘不误报；fixed 重叠即 warning
4. day_offset 越界 → 忽略不报错（诚实沉默）
5. 无 visit_start 站点 → 跳过（诚实沉默）
"""

from __future__ import annotations

from app.services.open_slot_validation import check_open_slot_issues


def _day(day_number: int, stops: list[dict]) -> dict:
    return {"day_number": day_number, "stops": stops}


def _stop(name: str, visit_start: str | None = None, duration: int | None = None) -> dict:
    d: dict = {"name": name, "stop_type": "attraction"}
    if visit_start is not None:
        d["visit_start"] = visit_start
    if duration is not None:
        d["estimated_duration_minutes"] = duration
    return d


def _slot(start: str, end: str, *, day_offset: int = 0, flexibility: str = "fixed") -> dict:
    return {"start": start, "end": end, "day_offset": day_offset, "flexibility": flexibility}


def test_no_slots_no_issues():
    """无 open_slots → 零输出（缺省零变化）。"""
    days = [_day(1, [_stop("西湖", "09:00")])]
    assert check_open_slot_issues({"days": days}) == []
    assert check_open_slot_issues({"days": days, "open_slots": []}) == []


def test_fixed_overlap_warning():
    """fixed 留白 14:00-16:00，站点 15:00 开始 → 占用 warning。"""
    days = [_day(1, [_stop("灵隐寺", "15:00", 60)])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=0, flexibility="fixed")]}
    issues = check_open_slot_issues(plan)
    assert len(issues) == 1
    assert "占用了留白时段 14:00-16:00" in issues[0]["message"]
    assert issues[0]["basis"] == "rule_based"
    assert issues[0]["day_number"] == 1
    assert issues[0]["suggestion"]


def test_fixed_no_overlap_no_warning():
    """站点 10:00 开始，留白 14:00-16:00 → 不重叠无 warning。"""
    days = [_day(1, [_stop("断桥", "10:00", 90)])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=0, flexibility="fixed")]}
    assert check_open_slot_issues(plan) == []


def test_fixed_edge_touching_is_overlap():
    """fixed：站点恰好始于留白结束时刻（16:00）→ 不重叠（[) 半开区间）。"""
    days = [_day(1, [_stop("苏堤", "16:00", 60)])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=0, flexibility="fixed")]}
    assert check_open_slot_issues(plan) == []


def test_flexible_edge_grace_no_warning():
    """flexible：站点 13:45 开始（距留白开始 14:00 仅 15min）→ 边缘豁免不误报。"""
    days = [_day(1, [_stop("雷峰塔", "13:45", 60)])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=0, flexibility="flexible")]}
    assert check_open_slot_issues(plan) == []


def test_flexible_deep_overlap_warning():
    """flexible：站点 14:30 开始（深入留白）→ 占用 warning。"""
    days = [_day(1, [_stop("太子湾", "14:30", 90)])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=0, flexibility="flexible")]}
    issues = check_open_slot_issues(plan)
    assert len(issues) == 1


def test_day_offset_out_of_range_ignored():
    """day_offset 越界（超出 plan days）→ 忽略不报错（诚实沉默）。"""
    days = [_day(1, [_stop("西湖", "15:00", 60)])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=5, flexibility="fixed")]}
    assert check_open_slot_issues(plan) == []


def test_no_visit_start_skipped():
    """站点无 visit_start → 跳过占用检测（诚实沉默）。"""
    days = [_day(1, [_stop("净寺")])]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=0, flexibility="fixed")]}
    assert check_open_slot_issues(plan) == []


def test_invalid_slot_ignored():
    """非法时段（start >= end / 非 HH:MM）→ 忽略不报错。"""
    days = [_day(1, [_stop("西湖", "15:00", 60)])]
    plan = {"days": days, "open_slots": [_slot("16:00", "14:00", day_offset=0, flexibility="fixed")]}
    assert check_open_slot_issues(plan) == []
    plan2 = {"days": days, "open_slots": [_slot("abc", "14:00", day_offset=0, flexibility="fixed")]}
    assert check_open_slot_issues(plan2) == []


def test_empty_days_no_crash():
    """空 days → 零输出不崩溃。"""
    assert check_open_slot_issues({"days": []}) == []
    assert check_open_slot_issues({}) == []


def test_multiple_days_offset():
    """3 日行程 day_offset=1 → 对应第 2 天（首日 day_number=1 + 1 = 2）。"""
    days = [
        _day(1, [_stop("西湖", "10:00", 120)]),
        _day(2, [_stop("灵隐寺", "15:00", 60)]),
        _day(3, [_stop("西溪湿地", "10:00", 120)]),
    ]
    plan = {"days": days, "open_slots": [_slot("14:00", "16:00", day_offset=1, flexibility="fixed")]}
    issues = check_open_slot_issues(plan)
    assert len(issues) == 1
    assert issues[0]["day_number"] == 2
    assert "灵隐寺" in issues[0]["message"]