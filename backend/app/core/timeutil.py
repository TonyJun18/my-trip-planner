"""业务「今天」的单一实现点（tz-drift 收口，2026-11-28）。

## 口径：UTC 日期

行程日期是**无时区的 ``date``**（用户填 2026-12-01 就是 2026-12-01），服务端所有
「今天是几号」的判定早已统一在 UTC 日期上：

- 行中判定：``live_service.trip_phase`` / ``today_day`` / ``live_snapshot``
- 预订台账：``booking_service`` 的 ``_days_until`` / ``_cancel_deadline_days`` /
  ``scan_cancel_deadline_reminders``
- 旅程追踪：``journey_service`` 的分享/owner 投影
- 护照与规划：``passport_service`` / ``planning_service``
- 接口层：``api/v1/trips_bookings.py`` 的节奏投影

本函数把这套口径收敛成**一处定义**。测试与业务必须同源：禁止再写裸
``date.today()``（进程本地日）/ ``datetime.utcnow()`` / ``datetime.now(UTC).date()``，
否则 CST 00:00–08:00（UTC 仍是前一天）两侧差一天，会产出「假失败」——
实测症状：``trip_not_live`` / ``stop_not_found`` / ``cancel_deadline_days 4 != 3``。
源码守卫见 ``tests/test_business_today.py``。

## 为什么不是 Asia/Shanghai

改成上海日期会把 00:00–08:00 CST 的「行中」窗口与免费取消倒计时整体前移一天，
属**用户可见行为变化**，需要独立产品决策（登记在 kanban t_97fc7dd2 的遗留风险）。
本次只做「单一来源」，不翻转语义。

## 测试注入时钟

需要固定「今天」的测试改这条缝，而不是各服务模块：
``monkeypatch.setattr("app.core.timeutil.datetime", _FakeDatetime)``；
纯函数优先用 ``business_today(now=固定时刻)``。
"""
from __future__ import annotations

from datetime import UTC, date, datetime

__all__ = ["business_today"]


def business_today(now: datetime | None = None) -> date:
    """业务「今天」——UTC 日期。

    Args:
        now: 参考时刻，**仅供测试注入**；``None`` 取当前 UTC 时刻。
            裸 ``datetime``（无 tzinfo）按 UTC 解释，绝不引入进程本地时区。

    Returns:
        ``now`` 换算到 UTC 后的 ``date``。
    """
    ref = now if now is not None else datetime.now(UTC)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=UTC)
    return ref.astimezone(UTC).date()
