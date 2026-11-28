"""弹性日期窗口（flexible-date）：未定日期 → 确定性建议出行窗口。

背景（竞争分析 2026-11-23 §一.1/§一.3）：KAYAK 采样里 30% 的对话是弹性/开放式日期请求；
我们的表单双日期必填（``schemas/agent.py`` 的 ``PlanRequest.start_date``），「知道去哪、
还没定哪天走」这个最高频起点没有出口。本服务只解决「不知道选哪天」：给窗口 + 理由，
用户点一下即得到真实日期，后续排程 / TimeGate / 天气 / ICS 链路零改动。

设计决策（与 plan_b / time_validation / inspiration_service 同风格）：
- 纯规则、零 LLM、零凭证、不写库；``basis`` 恒为 ``rule_based``；
- 复用 ``inspiration_service.DESTINATIONS`` 的 ``best_season`` / ``suggested_days``
  （不复制知识库）；季节→月份区间 spring 3–5 / summer 6–8 / autumn 9–11 / winter 12–2，
  冬季跨年用 ``date`` 对象自然加法，不出现「12 月 33 日」这类补丁；
- 周六对齐 + ``start >= today + 7``（不给「明天就走」的不可执行建议）；
- 窗口按**目的地季节内的月份逐月铺开**（12 月 / 1 月 / 2 月各一个），而不是连续三个周末：
  否则跨年场景永远落不到次年，与规格的跨年要求冲突；
- ``best_season="all"`` / 未命中知识库 → 覆盖「当前季节 + 下一季节」；
- 未命中目的地一律 ``confidence="low"`` 且理由明说「建议自行核实」，绝不编造最佳季节；
- **不猜节日、不猜价格**（无节日表 / 无实时价，明确超出零凭证边界）；
- 函数接受显式 ``today``，测试传固定日期即可断言（不依赖系统时钟）。

边界口径（诚实标注）：``label`` / ``reason`` 是给人看的说明，不是价格或天气承诺；
窗口只表示「什么时候去合理」，不含任何票价、人流或节日断言。
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Iterator

from app.core.timeutil import business_today
from app.services.inspiration_service import DESTINATIONS

# 与规格/tasks 对齐的硬常量
MAX_WINDOWS = 3            # limit 上限
MIN_LEAD_DAYS = 7          # 至少提前一周（周六对齐后再取）
MAX_DURATION_DAYS = 14     # 单次行程最长 14 天
DEFAULT_DURATION_DAYS = 3  # 未知目的地且未给天数时的兜底
_SATURDAY = 5
_MONTH_HORIZON = 24        # 向前找窗口的月数上限（足够覆盖四季 + 跨年）

# 季节 → 月份区间；winter 跨年（12 → 次年 2）
_SEASON_MONTHS: dict[str, tuple[int, int]] = {
    "spring": (3, 5),
    "summer": (6, 8),
    "autumn": (9, 11),
    "winter": (12, 2),
}
_SEASON_ORDER: tuple[str, ...] = ("spring", "summer", "autumn", "winter")
SEASON_LABEL: dict[str, str] = {
    "spring": "春季",
    "summer": "夏季",
    "autumn": "秋季",
    "winter": "冬季",
}


def _season_calendar_months(season: str) -> tuple[int, ...]:
    """季节内的月份，按**日历先后**展开（winter → 12, 1, 2）。"""
    start_m, end_m = _SEASON_MONTHS[season]
    if start_m <= end_m:
        return tuple(range(start_m, end_m + 1))
    return tuple(list(range(start_m, 13)) + list(range(1, end_m + 1)))


_SEASON_BY_MONTH: dict[int, str] = {
    month: season
    for season in _SEASON_ORDER
    for month in _season_calendar_months(season)
}


def _season_month_label(season: str) -> str:
    start_m, end_m = _SEASON_MONTHS[season]
    return f"{start_m}–{end_m}"


def _next_season(season: str) -> str:
    idx = _SEASON_ORDER.index(season)
    return _SEASON_ORDER[(idx + 1) % len(_SEASON_ORDER)]


def _find_destination(name: str | None) -> dict[str, Any] | None:
    key = (name or "").strip()
    if not key:
        return None
    for dest in DESTINATIONS:
        if dest.get("name") == key:
            return dest
    return None


def _resolve_duration(duration_days: int | None, dest: dict[str, Any] | None) -> int:
    raw = duration_days
    if raw is None:
        raw = (dest or {}).get("suggested_days") or DEFAULT_DURATION_DAYS
    return min(max(int(raw), 1), MAX_DURATION_DAYS)


def _iter_months(start: date, horizon: int = _MONTH_HORIZON) -> Iterator[tuple[int, int]]:
    year, month = start.year, start.month
    for _ in range(horizon):
        yield year, month
        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1


def _first_saturday_in(year: int, month: int, earliest: date) -> date | None:
    """该月内第一个 >= earliest 的周六；整月都在 earliest 之前 → None。"""
    first = date(year, month, 1)
    sat = first + timedelta(days=(_SATURDAY - first.weekday()) % 7)
    while sat < earliest:
        sat += timedelta(days=7)
    return sat if sat.month == month else None


def _target_seasons(season_hint: str | None, today: date) -> list[str]:
    """命中具体季节 → 只该季节；``all`` / 未知 → 当前季节 + 下一季节。"""
    if season_hint in _SEASON_ORDER:
        return [season_hint]
    current = _SEASON_BY_MONTH[today.month]
    return [current, _next_season(current)]


def _season_starts(seasons: list[str], earliest: date, limit: int) -> list[date]:
    """按季节内月份逐月铺开候选周六，保证每个目标季节至少一个窗口。"""
    allowed = {month for season in seasons for month in _season_calendar_months(season)}
    candidates: list[tuple[date, str]] = []
    for year, month in _iter_months(earliest):
        if month not in allowed:
            continue
        sat = _first_saturday_in(year, month, earliest)
        if sat is not None:
            candidates.append((sat, _SEASON_BY_MONTH[month]))

    if len(seasons) == 1:
        return [sat for sat, _ in candidates[:limit]]

    picked: list[date] = []
    used_months: set[tuple[int, int]] = set()
    for season in seasons:  # 每个目标季节先各占一个窗口
        for sat, cand_season in candidates:
            if cand_season != season:
                continue
            key = (sat.year, sat.month)
            if key in used_months:
                continue
            picked.append(sat)
            used_months.add(key)
            break
    for sat, _ in candidates:  # 剩余额度按日历顺序补
        if len(picked) >= limit:
            break
        key = (sat.year, sat.month)
        if key in used_months:
            continue
        picked.append(sat)
        used_months.add(key)
    picked.sort()
    return picked[:limit]


def _month_hint_starts(month_hint: str, earliest: date, limit: int) -> list[date]:
    """``YYYY-MM`` 指定月份的周六；格式非法或月份已过 → 空列表（诚实沉默）。"""
    try:
        year_str, month_str = str(month_hint).split("-")
        year, month = int(year_str), int(month_str)
    except (ValueError, AttributeError):
        return []
    if not 1 <= month <= 12:
        return []
    starts: list[date] = []
    sat = _first_saturday_in(year, month, earliest)
    while sat is not None and len(starts) < limit:
        starts.append(sat)
        nxt = sat + timedelta(days=7)
        sat = nxt if nxt.month == month else None
    return starts


def _window_label(start: date, end: date) -> str:
    if start.year != end.year:
        return f"{start.year}年{start.month}月{start.day}日 – {end.year}年{end.month}月{end.day}日"
    return f"{start.month}月{start.day}日 – {end.month}月{end.day}日"


def _window_reason(
    destination: str,
    season: str,
    season_hint: str | None,
    known: bool,
    month_hint: str | None,
) -> str:
    if not known:
        return (
            f"{destination}不在本地季节知识库，以下按通用季节给出，"
            f"建议自行核实当地最佳出行时间（当前为{SEASON_LABEL[season]}）"
        )
    if season_hint == "all":
        return f"{destination}四季皆宜，该窗口按周末对齐给出（{SEASON_LABEL[season]}出发）"
    if season_hint not in _SEASON_MONTHS:
        return f"{destination}按{SEASON_LABEL[season]}通用窗口给出，建议自行核实"
    best_label = SEASON_LABEL[season_hint]
    best_months = _season_month_label(season_hint)
    if month_hint and season != season_hint:
        return (
            f"{destination}最佳季节为{best_label}（{best_months} 月），"
            "指定月份不在最佳季节内，建议自行权衡"
        )
    return (
        f"{destination}最佳季节为{best_label}（{best_months} 月），"
        "该窗口落在最佳季节内，天气与体验更稳"
    )


def _build_window(
    destination: str,
    start: date,
    duration_days: int,
    dest: dict[str, Any] | None,
    season_hint: str | None,
    month_hint: str | None,
) -> dict[str, Any]:
    end = start + timedelta(days=duration_days - 1)
    season = _SEASON_BY_MONTH[start.month]
    return {
        "start": start,
        "end": end,
        "label": _window_label(start, end),
        "reason": _window_reason(destination, season, season_hint, dest is not None, month_hint),
        "season": season,
        "basis": "rule_based",
        "confidence": "high" if dest is not None else "low",
    }


def suggest_date_windows(
    destination: str,
    duration_days: int | None = None,
    month_hint: str | None = None,
    today: date | None = None,
    limit: int = MAX_WINDOWS,
) -> list[dict[str, Any]]:
    """给出 ≤``limit``（≤3）个确定性建议出行窗口。

    Args:
        destination: 目的地名（与 ``DESTINATIONS`` 的 ``name`` 精确匹配；未命中降级）。
        duration_days: 行程天数 1–14；``None`` 时取知识库 ``suggested_days``（未知目的地 3 天）。
        month_hint: ``"YYYY-MM"``，给定时窗口全部落在该月。
        today: 参考「今天」；``None`` 取 ``app.core.timeutil.business_today()``
            （UTC 口径，与全仓业务判定同源；测试可显式传入固定日期）。
        limit: 返回条数上限 1–3（超出按 3 收敛）。

    Returns:
        窗口字典列表，按 ``start`` 升序；每项含
        ``{start, end, label, reason, season, basis, confidence}``。
    """
    ref_today = today or business_today()
    capped = min(max(int(limit), 0), MAX_WINDOWS)
    if capped == 0:
        return []

    dest = _find_destination(destination)
    season_hint = (dest or {}).get("best_season") or None
    duration = _resolve_duration(duration_days, dest)
    earliest = ref_today + timedelta(days=MIN_LEAD_DAYS)

    if month_hint:
        starts = _month_hint_starts(month_hint, earliest, capped)
    else:
        starts = _season_starts(_target_seasons(season_hint, ref_today), earliest, capped)

    return [
        _build_window(destination, start, duration, dest, season_hint, month_hint)
        for start in starts
    ]
