"""同日换酒店冲突检查（task-hotel-switch-conflict-eval / openspec 2026-11-22-hotel-switch-conflict）。

背景（竞品分析 2026-11-17 Rhyme 差评）：用户「12 日退房 + 12 日入住无法安排」——
行程里同一天出现两个 hotel 站点（上午退 A 酒店、下午入住 B 酒店），排程可能把
退房/入住排成冲突（顺序颠倒、两酒店距离过远、白天行程过满）。

设计（与 geo_sanity / repeat_detector 同哲学：确定性规则、零 LLM、
只警告不阻断、数据不足沉默）：
- ``detect_same_day_hotels(days)``——识别「换宿日」= 同一天 ≥2 个酒店站点；
- ``check_hotel_switch(plan)``——返回 CritiqueIssue 列表（**不是 gate dict**，
  供 time_gate issues 合并，不新增 gate）。issue 用 ``message`` 键
  （time_gate warnings 循环只读 ``iss.get("message")``）；
- 三档检查：①顺序（退房应在入住前）②距离（haversine > 40km）
  ③衔接（换宿日白天 ≥3 非酒店站且间距 >40km）；
- 两酒店无坐标 → 跳过距离/衔接（诚实沉默）；每晚一酒店 → 不识别（不误报）。

复用：``driving_service.haversine_km``（与 geo_sanity 同源）；
距离阈值 40 = ``solver_service.MAX_ADJACENT_KM`` 语义。
"""

from __future__ import annotations

from typing import Any

from app.services.driving_service import haversine_km

# 换宿日两酒店间距阈值（km）：>40 视为「换酒店需明显交通」，与 solver MAX_ADJACENT_KM 同档
HOTEL_SWITCH_DISTANCE_KM = 40.0
# 换宿日白天站点数阈值：≥3 且间距远 → 衔接过紧（行李/赶路）
HOTEL_SWITCH_DAY_STOPS = 3
# 交通占位名称标记（与 repeat_detector / geo_sanity 同源）
_TRANSFER_MARKERS = ("交通占位", "(transfer)", "（transfer）", "前往")
# 酒店名称标记（与 _guess_type 同源）
_HOTEL_NAME_MARKERS = ("酒店", "民宿", "客栈", "宾馆")


def _is_transfer(stop: dict[str, Any]) -> bool:
    """交通占位判定：is_transfer 标记 或 名称含交通占位/前往。"""
    if stop.get("is_transfer"):
        return True
    name = str(stop.get("name") or "")
    return any(m in name for m in _TRANSFER_MARKERS)


def _is_hotel(stop: dict[str, Any]) -> bool:
    """酒店占位判定：stop_type=="hotel" 或名称含 酒店/民宿/客栈/宾馆。"""
    if stop.get("stop_type") == "hotel":
        return True
    name = str(stop.get("name") or "")
    return any(m in name for m in _HOTEL_NAME_MARKERS)


def _stop_coords(stop: dict[str, Any]) -> tuple[float, float] | None:
    """提取站点坐标；lat/lng 缺失或非法 → None（无坐标 → 跳过距离/衔接检查）。"""
    lat_raw, lng_raw = stop.get("lat"), stop.get("lng")
    if lat_raw is None or lng_raw is None:
        return None
    try:
        lat, lng = float(lat_raw), float(lng_raw)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def detect_same_day_hotels(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """识别换宿日：同一天 ≥2 个酒店站点 → 换宿日列表 [{day_number, hotels}].

    普通多日行程每晚一酒店（每天 ≤1 个 hotel）→ 不识别（不误报）。
    """
    out: list[dict[str, Any]] = []
    for day in days:
        if not isinstance(day, dict):
            continue
        stops = [s for s in (day.get("stops") or []) if isinstance(s, dict)]
        hotels = [s for s in stops if _is_hotel(s)]
        if len(hotels) >= 2:
            out.append({"day_number": day.get("day_number"), "hotels": hotels})
    return out


def check_hotel_switch(plan: dict[str, Any], *, locale: str = "zh-CN") -> list[dict[str, Any]]:
    """同日换酒店三档冲突检查，返回 CritiqueIssue 列表（供 time_gate issues 合并）。

    每项: {message, suggestion, basis="rule_based", day_number?}（⚠️ 用 message 键）。
    三档：
    ① 顺序：第一个 hotel（退房）应在第二个 hotel（入住）之前；颠倒 → warning；
    ② 距离：两酒店都有坐标且 haversine_km > 40 → warning（预留交通/换就近）；
    ③ 衔接：换宿日白天非酒店站点（不含酒店/交通占位）≥3 且间距 >40km → warning。
    两酒店无坐标 → 跳过距离/衔接（诚实沉默）。无换宿日 → 零输出。
    """
    issues: list[dict[str, Any]] = []
    days = [d for d in (plan.get("days") or []) if isinstance(d, dict)]

    for switch_day in detect_same_day_hotels(days):
        day_number = switch_day["day_number"]
        hotels = switch_day["hotels"]
        first, second = hotels[0], hotels[1]
        first_name = str(first.get("name") or "")
        second_name = str(second.get("name") or "")

        # ① 顺序：第一个 hotel（退房）应在第二个 hotel（入住）之前。
        # 按 stops 出现顺序（detect_same_day_hotels 保持原始顺序），
        # 仅当 first 名含「入住」语义且 second 名含「退房」语义时视为颠倒
        # （纯规则可靠判定的唯一信号；无语义标记则顺序正确不误报）。
        if ("入住" in first_name and "退房" in second_name) or (
            "check-in" in first_name.lower() and "check-out" in second_name.lower()
        ):
            issues.append({
                "severity": "warning",
                "category": "schedule",
                "message": f"第 {day_number} 天换酒店顺序颠倒：先排了「{second_name}」（入住）再排「{first_name}」（退房）",
                "suggestion": "建议交换两间酒店的顺序（上午退房 → 下午入住）",
                "day_number": day_number,
                "basis": "rule_based",
            })

        # ② 距离：两酒店都有坐标才检查
        c1, c2 = _stop_coords(first), _stop_coords(second)
        if c1 is None or c2 is None:
            continue  # 无坐标 → 跳过距离/衔接（诚实沉默）
        km = haversine_km(c1[0], c1[1], c2[0], c2[1])
        if km <= HOTEL_SWITCH_DISTANCE_KM:
            continue  # 间距 ≤40km → 距离/衔接均无
        issues.append({
            "severity": "warning",
            "category": "schedule",
            "message": f"第 {day_number} 天换酒店距离约 {round(km)}km，两酒店相距较远",
            "suggestion": "建议预留充足交通时间，或改选更靠近的酒店",
            "day_number": day_number,
            "basis": "rule_based",
        })

        # ③ 衔接：换宿日白天非酒店站点 ≥3 且间距远 → 行李/衔接过紧
        day_stops = next(
            (d.get("stops") or [] for d in days if d.get("day_number") == day_number),
            [],
        )
        daytime = [
            s for s in day_stops
            if isinstance(s, dict) and not _is_hotel(s) and not _is_transfer(s)
        ]
        if len(daytime) >= HOTEL_SWITCH_DAY_STOPS:
            issues.append({
                "severity": "warning",
                "category": "schedule",
                "message": f"第 {day_number} 天换酒店且白天安排了 {len(daytime)} 个站点，行李/衔接可能过紧",
                "suggestion": "建议简化当天白天行程（≤2 站）或改选更近的酒店",
                "day_number": day_number,
                "basis": "rule_based",
            })

    return issues