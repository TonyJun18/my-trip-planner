"""业务「今天」的单一实现点契约（tz-drift 回归，2026-11-28 / t_97fc7dd2）。

背景：夜间/凌晨跑测试会随机出现 4 个假失败（`test_frame_projection` ×2、
`test_frame_e2e`、`test_free_cancel_deadline`）——测试用裸 ``date.today()``（本机本地日）
建「今天」的行程与截止日，而业务侧一律用 **UTC 日期** 判定；CST 00:00–08:00 两者差一天，
于是 `trip_not_live` / `stop_not_found` / `cancel_deadline_days 4 != 3`。

本文件把口径锁成契约（全部用**固定日期/固定时刻**，绝不读系统时钟，因此在任何 TZ
环境下结论相同）：

1. ``business_today()`` 的定义 = UTC 日期，与进程本地时区无关；
2. 行程「未开始/行中/已结束」的判定在跨 **UTC 午夜**时精确翻转（frame 投影的「今天」）；
3. 免费取消倒计时（3 天）与提醒窗口 ``(today, today+3]`` 的边界；
4. 源码守卫：``backend/app`` 内禁止再出现裸 ``date.today()`` / ``datetime.utcnow()``
   / ``.now(<tz>).date()``（「今天」只能来自 ``app.core.timeutil``）。
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.core.timeutil import business_today
from app.models import Trip, TripBooking, TripDay
from app.services.booking_service import (
    booking_cancel_deadline_days,
    scan_cancel_deadline_reminders,
)
from app.services.live_service import today_day, trip_phase

APP_DIR = Path(__file__).resolve().parents[1] / "app"
_CST = timezone(timedelta(hours=8))


def _trip(start: date, days: int = 2) -> Trip:
    """内存态行程（不落库）：phase/今日判定只读 start_date / end_date / days。"""
    trip = Trip(
        id="t1",
        title="tz-drift",
        destination="杭州",
        start_date=start,
        end_date=start + timedelta(days=days - 1),
        travelers=1,
    )
    trip.days = [
        TripDay(id=f"d{n}", trip_id="t1", day_number=n, date=start + timedelta(days=n - 1))
        for n in range(1, days + 1)
    ]
    return trip


def _booking(deadline: date | None, status: str = "pending") -> TripBooking:
    return TripBooking(
        id="b1",
        trip_id="t1",
        kind="hotel",
        provider="ctrip",
        title="A酒店",
        status=status,
        reference="plan.generated",
        free_cancel_deadline=deadline,
    )


# ── 1. business_today 的定义口径 ──────────────────────────────


@pytest.mark.parametrize(
    "now,expected",
    [
        # UTC 23:30 = CST 次日 07:30：业务今天取 UTC 那条，绝不取本地那条
        (datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc), date(2026, 11, 28)),
        # UTC 16:00 = CST 次日 00:00：仍是 UTC 当天
        (datetime(2026, 11, 28, 16, 0, tzinfo=timezone.utc), date(2026, 11, 28)),
        # 显式 +08:00 的时刻：换算到 UTC 再取日期
        (datetime(2026, 11, 29, 7, 30, tzinfo=_CST), date(2026, 11, 28)),
        # UTC 午夜整点即新的一天（边界翻转，不容许 ±1 天漂移）
        (datetime(2026, 11, 29, 0, 0, tzinfo=timezone.utc), date(2026, 11, 29)),
        (datetime(2026, 11, 28, 23, 59, 59, tzinfo=timezone.utc), date(2026, 11, 28)),
        # 裸 datetime 视为 UTC：不允许进程本地时区偷偷参与
        (datetime(2026, 11, 28, 23, 30), date(2026, 11, 28)),
    ],
)
def test_business_today_is_utc_date_ignoring_local_tz(now, expected):
    assert business_today(now=now) == expected


def test_business_today_default_matches_utc_clock():
    """默认参数走 UTC 时钟（与业务侧原写法同源，故本次统一零行为变化）。"""
    assert business_today() == datetime.now(timezone.utc).date()


def test_business_today_is_monotonic_tz_invariant():
    """同一 UTC 时刻，无论以哪个时区表达，结果都相同（契约核心）。"""
    instants = [
        datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc),
        datetime(2026, 11, 29, 7, 30, tzinfo=_CST),
        datetime(2026, 11, 28, 18, 30, tzinfo=timezone(timedelta(hours=-5))),
    ]
    assert {business_today(now=ts) for ts in instants} == {date(2026, 11, 28)}


# ── 2. frame 投影的「今天」：跨 UTC 午夜精确翻转 ──────────────


@pytest.mark.parametrize(
    "start,utc_now,expected_phase",
    [
        # 出发前一天 23:59 UTC：还没开始
        (date(2026, 11, 28), datetime(2026, 11, 27, 23, 59, tzinfo=timezone.utc), "upcoming"),
        # 跨过 UTC 午夜 → 行中（此刻 CST 已是 11-28 08:00）
        (date(2026, 11, 28), datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc), "live"),
        # UTC 23:30（CST 已是次日 07:30）：业务判行中，不是「还没开始」
        (date(2026, 11, 28), datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc), "live"),
        # 结束日最后一刻仍行中，跨过结束日 +1 天即结束
        (date(2026, 11, 20), datetime(2026, 11, 21, 23, 59, tzinfo=timezone.utc), "live"),
        (date(2026, 11, 20), datetime(2026, 11, 22, 0, 0, tzinfo=timezone.utc), "finished"),
    ],
)
def test_trip_phase_flips_exactly_at_utc_midnight(start, utc_now, expected_phase):
    trip = _trip(start)
    assert trip_phase(trip, today=business_today(now=utc_now)) == expected_phase


def test_today_day_follows_business_today():
    """「今天」定位的日程必须与 business_today 同源（frame 投影取哪一天靠它）。"""
    start = date(2026, 11, 28)
    trip = _trip(start)

    at_utc_2330 = business_today(now=datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc))
    assert at_utc_2330 == start  # 本地 CST 已是 29 日，业务仍是 28 日
    assert today_day(trip, today=at_utc_2330).day_number == 1

    next_day = business_today(now=datetime(2026, 11, 29, 0, 0, tzinfo=timezone.utc))
    assert today_day(trip, today=next_day).day_number == 2


def test_today_day_falls_back_to_day_number_for_undated_days():
    """无 day.date 时按 start_date + day_number - 1 推算，同样锚在 business_today。"""
    start = date(2026, 11, 28)
    trip = _trip(start)
    for day in trip.days:
        day.date = None
    today = business_today(now=datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc))
    assert today_day(trip, today=today).day_number == 1


# ── 3. 免费取消：倒计时与 3 天提醒窗口边界 ────────────────────


@pytest.mark.parametrize(
    "delta,expected",
    [
        (3, 3),
        (1, 1),
        (0, 0),
        (-1, -1),
    ],
)
def test_cancel_deadline_days_counts_from_business_today(delta, expected):
    now = datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc)  # CST 次日 07:30
    today = business_today(now=now)
    assert booking_cancel_deadline_days(
        _booking(today + timedelta(days=delta)), today=today
    ) == expected


def test_cancel_deadline_days_none_when_no_deadline():
    assert booking_cancel_deadline_days(_booking(None), today=date(2026, 11, 28)) is None


@pytest.mark.parametrize(
    "days_left,in_window",
    [
        (1, True),
        (3, True),   # 窗口上界：(today, today+3]，3 天仍在窗口内
        (4, False),  # 超出窗口绝不提醒
        (0, False),  # 当天 = 最后一天，不产出（过期不补记）
        (-1, False),
    ],
)
def test_cancel_reminder_window_boundary(days_left, in_window):
    today = date(2026, 11, 20)
    out = scan_cancel_deadline_reminders(
        [_booking(today + timedelta(days=days_left))], today=today
    )
    assert bool(out) is in_window
    if in_window:
        assert out[0]["days_left"] == days_left


# ── 4. 源码守卫：「今天」只许有一个来源 ───────────────────────

_FORBIDDEN = (
    (re.compile(r"\bdate\.today\s*\("), "裸 date.today()：改用 app.core.timeutil.business_today()"),
    (re.compile(r"\bdatetime\.utcnow\s*\("), "datetime.utcnow()：改用 app.core.timeutil.business_today()"),
    (
        re.compile(r"\.now\s*\(\s*(?:timezone\.utc|UTC)\s*\)\s*\.date\s*\("),
        "datetime.now(UTC).date()：改用 app.core.timeutil.business_today()",
    ),
    (
        re.compile(r"\.today\s*\(\s*\)"),
        "clock.today()：改用 app.core.timeutil.business_today()",
    ),
)


def test_app_source_has_no_scattered_clock_reads():
    """backend/app 内「业务今天」只能由 app/core/timeutil.py 定义。"""
    allowed = {APP_DIR / "core" / "timeutil.py"}
    offenders: list[str] = []
    for path in sorted(APP_DIR.rglob("*.py")):
        if path in allowed or "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for pattern, hint in _FORBIDDEN:
                if pattern.search(line):
                    rel = path.relative_to(APP_DIR.parent)
                    offenders.append(f"{rel}:{lineno}: {line.strip()} ← {hint}")
    assert offenders == [], "发现散落的时钟读取：\n" + "\n".join(offenders)
