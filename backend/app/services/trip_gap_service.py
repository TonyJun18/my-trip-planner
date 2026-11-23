"""行程结构缺口审计（质检第 7 类 gate，trip-gap-audit / openspec 2026-11-22-trip-gap-audit）。

以确定性规则审计行程结构的四类缺口——空白天 / 未覆盖的夜 / 缺返程 /
段间无衔接。零 LLM、零外部 API、数据不足时诚实沉默（不产出）。

设计（与 GeoGate / RepeatGate 同哲学：确定性规则、basis=rule_based、
只警告不阻断、数据不足沉默）：
- ``audit_trip_gaps(plan)``——纯函数内核，返回 CritiqueIssue 列表
  （{issue, suggestion, basis, day_number?}，与质检卡 schema 兼容）；
- ``check_plan_trip_gap(plan)``——组合入口，返回 {passed, issues,
  warning_count, summary, basis}，与 check_plan_geo_gate 同形状；
- 交通占位判定（与多城段命名约定同源）：``is_transfer`` 为真，或名称含
  「交通占位」/「(transfer)」/「（transfer）」/「前往」之一；
- 酒店占位判定：``stop_type == "hotel"``，或名称含「酒店」/「民宿」/
  「客栈」/「宾馆」之一；
- 空白天豁免交通占位站；最后一天不查过夜（行程结束无需住宿）。

判定规则：
1. empty_day：某天没有任何「非交通占位」站点 → 1 条缺口；
2. uncovered_night：多日行程（len(days) >= 2）中，非最后一天的某天
   最后一个站点不是酒店占位 → 1 条缺口；
3. no_return：行程「去了又需要回」却不以交通占位收尾——单城段看最后
   一天最后一个站点；多城段看末段最后站点。以交通占位收尾 = 有回程；
4. missing_transfer：多城段（segments >= 2）时，段与段之间缺少交通占位
   衔接（上一段末天的最后一个站点与下一段首天之间）。
"""
from __future__ import annotations

from typing import Any

from app.i18n import normalize_locale

ISSUE_EMPTY_DAY = "empty_day"
ISSUE_UNCOVERED_NIGHT = "uncovered_night"
ISSUE_NO_RETURN = "no_return"
ISSUE_MISSING_TRANSFER = "missing_transfer"

# 交通占位识别词（与 multi_city 命名约定同源）
_TRANSFER_NAME_MARKS = ("交通占位", "(transfer)", "（transfer）", "前往")
# 酒店占位识别词
_HOTEL_NAME_MARKS = ("酒店", "民宿", "客栈", "宾馆")


def _is_transfer(stop: dict[str, Any]) -> bool:
    """交通占位判定：is_transfer 标记 或 名称含交通占位识别词之一。"""
    if stop.get("is_transfer"):
        return True
    name = str(stop.get("name") or "")
    return any(mark in name for mark in _TRANSFER_NAME_MARKS)


def _is_hotel(stop: dict[str, Any]) -> bool:
    """酒店占位判定：stop_type == hotel 或 名称含酒店识别词之一。"""
    if stop.get("stop_type") == "hotel":
        return True
    name = str(stop.get("name") or "")
    return any(mark in name for mark in _HOTEL_NAME_MARKS)


def _by_number(days: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {int(d.get("day_number", 0)): d for d in days}


def _last_stop(day: dict[str, Any]) -> dict[str, Any] | None:
    stops = day.get("stops") or []
    return stops[-1] if stops else None


def audit_trip_gaps(plan: dict) -> list[dict]:
    """审计计划的结构缺口，返回四类缺口 CritiqueIssue 列表。

    每项: {"issue": str, "suggestion": str, "basis": "rule_based", "day_number": int?}
    """
    days = plan.get("days") or []
    if not days:
        return []

    issues: list[dict] = []
    by_number = _by_number(days)
    sorted_numbers = sorted(by_number)
    last_day_number = sorted_numbers[-1]
    segments = (plan.get("multi_city") or {}).get("segments") or []

    # 1) 空白天：某天没有任何站点；交通占位视为有效内容（仅有交通占位的
    #    天不算空白天——跨城日以交通收尾是正常结构）
    for day in days:
        day_number = int(day.get("day_number", 0))
        stops = day.get("stops") or []
        if not stops:
            issues.append({
                "issue": ISSUE_EMPTY_DAY,
                "suggestion": "为该天补充游玩/餐饮等实际站点，或明确安排为自由活动日",
                "basis": "rule_based",
                "day_number": day_number,
            })

    # 2) 未覆盖的夜：多日行程中，非最后一天的某天最后一个站点不是酒店占位
    if len(days) >= 2:
        for day_number in sorted_numbers[:-1]:
            last_stop = _last_stop(by_number[day_number])
            if last_stop is None or not _is_hotel(last_stop):
                issues.append({
                    "issue": ISSUE_UNCOVERED_NIGHT,
                    "suggestion": f"第 {day_number} 天结束时没有住宿安排，请补充酒店/民宿等过夜占位",
                    "basis": "rule_based",
                    "day_number": day_number,
                })

    # 3) 缺返程：行程「去了又需要回」却不以交通占位收尾
    if len(segments) >= 2:
        last_segment = segments[-1]
        seg_numbers = [int(n) for n in (last_segment.get("day_numbers") or [])]
        seg_last_day = max(seg_numbers) if seg_numbers else last_day_number
    else:
        seg_last_day = last_day_number
    last_stop = _last_stop(by_number.get(seg_last_day, {}))
    if last_stop is None or not _is_transfer(last_stop):
        issues.append({
            "issue": ISSUE_NO_RETURN,
            "suggestion": "行程以游玩站点收尾但未说明返程交通，请在最后一天补充返回出发地的交通占位",
            "basis": "rule_based",
            "day_number": seg_last_day,
        })

    # 4) 段间无衔接：多城段（segments >= 2）时，段间缺少交通占位
    if len(segments) >= 2:
        for i, seg in enumerate(segments[:-1]):
            seg_numbers = [int(n) for n in (seg.get("day_numbers") or [])]
            next_seg_numbers = [int(n) for n in (segments[i + 1].get("day_numbers") or [])]
            if not seg_numbers or not next_seg_numbers:
                continue
            seg_last_day = max(seg_numbers)
            last_stop = _last_stop(by_number.get(seg_last_day, {}))
            next_first_day = min(next_seg_numbers)
            next_first_stops = (by_number.get(next_first_day, {}).get("stops") or [])
            next_first_stop = next_first_stops[0] if next_first_stops else None
            # 段末以交通占位收尾，或下一段首天以交通占位开头 = 已衔接
            if (last_stop is not None and _is_transfer(last_stop)) or (
                next_first_stop is not None and _is_transfer(next_first_stop)
            ):
                continue
            issues.append({
                "issue": ISSUE_MISSING_TRANSFER,
                "suggestion": f"第 {seg_last_day} 天结束后缺少前往下一座城市的交通占位，请补充跨城交通",
                "basis": "rule_based",
                "day_number": seg_last_day,
            })

    return issues


def check_plan_trip_gap(plan: dict, *, locale: str = "zh-CN") -> dict:
    """质检 gate 组合入口（与 check_plan_geo_gate 同形状）。

    返回 {"passed": bool, "issues": list, "warning_count": int,
    "summary": str, "basis": "rule_based"}。
    """
    normalize_locale(locale)
    issues = audit_trip_gaps(plan)
    if issues:
        summary = f"行程存在 {len(issues)} 处结构缺口"
    else:
        summary = "无结构缺口"
    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "warning_count": len(issues),
        "summary": summary,
        "basis": "rule_based",
    }