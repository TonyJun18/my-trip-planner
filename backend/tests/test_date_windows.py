"""tests/test_date_windows.py —— 弹性日期窗口（flexible-date）后端测试。

对应 OpenSpec change：openspec/changes/2026-11-27-flexible-date/
规格：specs/flexible-date/spec.md；执行清单：tasks.md §1（纯函数）+ §2（端点）。

口径（规格为准，实现不得越界）：
- 纯规则、零 LLM、零凭证、不写库；`basis` 恒为 ``rule_based``；
- 窗口 = 周六出发、`end = start + duration_days - 1`、`start >= today + 7`；
- 命中知识库 `best_season` → 窗口落在该季节内，`confidence="high"`；
  未命中 → 通用季节窗口 + `confidence="low"` + 理由明说「建议自行核实」；
- 同一组入参（含显式 today）输出完全一致（确定性，不依赖系统时钟）。

§1 纯函数段先写、先跑红（模块不存在），实现后转绿；§2 端点段同理。
"""
from __future__ import annotations

from datetime import date, timedelta

from app.services.date_window_service import suggest_date_windows

WINTER_MONTHS = {12, 1, 2}
SATURDAY = 5


def _starts(items: list[dict]) -> list[date]:
    return [w["start"] for w in items]


class TestKnownDestination:
    """知识库命中：窗口按 best_season 收敛到季节内。"""

    def test_winter_destination_windows_fall_in_winter(self):
        """① 三亚（best_season=winter）+ today=2026-12-01 → 全落 12–2 月、high、跨度 2 天。"""
        items = suggest_date_windows("三亚", 3, today=date(2026, 12, 1))

        assert len(items) == 3, "默认 limit=3 且冬季月份足够铺开"
        for w in items:
            assert w["start"].month in WINTER_MONTHS, f"窗口起点不在冬季：{w['start']}"
            assert w["end"] - w["start"] == timedelta(days=2), "duration_days=3 → 跨度 2 天"
            assert w["season"] == "winter"
            assert w["confidence"] == "high"
            assert w["basis"] == "rule_based"
            assert "冬季" in w["reason"], "reason 必须说明季节"

    def test_all_season_destination_covers_current_and_next_season(self):
        """② 杭州（best_season=all）→ 窗口覆盖「当前季节（冬）+ 下一季节（春）」。"""
        items = suggest_date_windows("杭州", 3, today=date(2026, 12, 1))

        seasons = {w["season"] for w in items}
        assert {"winter", "spring"} <= seasons, f"实际季节覆盖：{seasons}"
        for w in items:
            assert w["basis"] == "rule_based"

    def test_cross_year_window_end_lands_in_next_year(self):
        """③ 哈尔滨（winter）+ today=2026-11-20 → 存在 end.year == 2027 的窗口，日期加法合法。"""
        items = suggest_date_windows("哈尔滨", 3, today=date(2026, 11, 20))

        assert items, "跨年场景必须有窗口"
        assert any(w["end"].year == 2027 for w in items), "冬季跨年应出现次年的窗口"
        for w in items:
            # 「非 12 月 33 日」这类非法值的等价断言：end 与 start 严格差 duration-1 天
            assert w["end"] == w["start"] + timedelta(days=2)
            assert w["start"].month in WINTER_MONTHS

    def test_duration_defaults_to_suggested_days(self):
        """duration_days 缺省 → 取知识库 suggested_days（三亚=4 → 跨度 3 天）。"""
        items = suggest_date_windows("三亚", None, today=date(2026, 12, 1))

        assert items
        for w in items:
            assert w["end"] == w["start"] + timedelta(days=3)


class TestDeterministicRules:
    """与目的地无关的硬规则：周六、提前量、条数、排序、确定性。"""

    def test_every_window_starts_on_saturday(self):
        """④ 每个窗口 start 都是周六（周末出行默认）。"""
        items = suggest_date_windows("三亚", 3, today=date(2026, 12, 1))

        assert items
        for w in items:
            assert w["start"].weekday() == SATURDAY, f"{w['start']} 不是周六"

    def test_windows_are_at_least_one_week_out(self):
        """⑤ start > today 且 start >= today + 7（不给「明天就走」的不可执行建议）。"""
        today = date(2026, 12, 1)
        items = suggest_date_windows("三亚", 3, today=today)

        assert items
        for w in items:
            assert w["start"] > today
            assert w["start"] >= today + timedelta(days=7)

    def test_limit_two_returns_exactly_two(self):
        """⑦a limit=2 → 恰好 2 条。"""
        items = suggest_date_windows("三亚", 3, today=date(2026, 12, 1), limit=2)

        assert len(items) == 2

    def test_default_limit_is_at_most_three_and_sorted_ascending(self):
        """⑦b 默认 limit=3 → 1–3 条，且按 start 升序。"""
        items = suggest_date_windows("三亚", 3, today=date(2026, 12, 1))

        assert 1 <= len(items) <= 3
        starts = _starts(items)
        assert starts == sorted(starts), f"未按 start 升序：{starts}"

    def test_month_hint_pins_all_windows_into_that_month(self):
        """⑧ month_hint="2027-02" → 窗口全部落在 2027-02。"""
        items = suggest_date_windows("三亚", 3, month_hint="2027-02", today=date(2026, 12, 1))

        assert items
        for w in items:
            assert (w["start"].year, w["start"].month) == (2027, 2), f"越界：{w['start']}"
            assert w["end"] == w["start"] + timedelta(days=2)

    def test_duration_fourteen_days_spans_thirteen(self):
        """⑨ duration_days=14 → end-start = 13 天。"""
        items = suggest_date_windows("三亚", 14, today=date(2026, 12, 1))

        assert items
        for w in items:
            assert w["end"] - w["start"] == timedelta(days=13)

    def test_same_inputs_are_deterministic(self):
        """⑩ 同一入参连续两次调用输出完全相等（不读系统时钟以外的状态）。"""
        first = suggest_date_windows("三亚", 3, today=date(2026, 12, 1))
        second = suggest_date_windows("三亚", 3, today=date(2026, 12, 1))

        assert first == second


class TestUnknownDestination:
    """知识库未命中：退化为通用季节窗口并降 confidence，绝不假装。"""

    def test_unknown_destination_degrades_with_low_confidence(self):
        """⑥ 陌生城市 → 仍给 ≤3 条窗口，confidence=low 且理由含「建议自行核实」。"""
        items = suggest_date_windows("乌斯怀亚", 3, today=date(2026, 12, 1))

        assert 1 <= len(items) <= 3
        for w in items:
            assert w["confidence"] == "low"
            assert "建议自行核实" in w["reason"], f"降级理由不诚实：{w['reason']}"
            assert w["basis"] == "rule_based"
            assert w["start"].weekday() == SATURDAY


# ── §2 端点段 ─────────────────────────────────────────────


async def _register(client) -> dict:
    import uuid

    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"datewin-{uuid.uuid4().hex[:8]}@test.com",
            "password": "test1234",
            "display_name": "窗口用户",
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _count_rows(db_session, model) -> int:
    from sqlalchemy import func, select

    return (await db_session.execute(select(func.count()).select_from(model))).scalar_one()


class TestDateWindowsEndpoint:
    """GET /planner/date-windows —— 登录必需、纯读取、参数越界 422。"""

    async def test_returns_items_with_rule_based_basis(self, client):
        """① 合法请求 → 200，形状 {items,total}，每项 basis=rule_based。"""
        headers = await _register(client)
        resp = await client.get(
            "/api/v1/planner/date-windows",
            params={"destination": "三亚", "duration_days": 3},
            headers=headers,
        )

        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert isinstance(body["items"], list) and 1 <= len(body["items"]) <= 3
        assert body["total"] == len(body["items"])
        for item in body["items"]:
            assert item["basis"] == "rule_based"
            for field in ("start", "end", "label", "reason", "season", "confidence"):
                assert item[field], f"字段 {field} 缺失或为空"
            # ISO 日期字符串可直接回解
            assert date.fromisoformat(item["start"]) < date.fromisoformat(item["end"])

    async def test_requires_login(self, client):
        """② 未登录 → 401。"""
        resp = await client.get(
            "/api/v1/planner/date-windows",
            params={"destination": "三亚", "duration_days": 3},
        )

        assert resp.status_code == 401

    async def test_duration_days_out_of_range_is_422(self, client):
        """③ duration_days=30 → 422。"""
        headers = await _register(client)
        resp = await client.get(
            "/api/v1/planner/date-windows",
            params={"destination": "三亚", "duration_days": 30},
            headers=headers,
        )

        assert resp.status_code == 422

    async def test_invalid_month_is_422(self, client):
        """④ month=2026-13 → 422。"""
        headers = await _register(client)
        resp = await client.get(
            "/api/v1/planner/date-windows",
            params={"destination": "三亚", "duration_days": 3, "month": "2026-13"},
            headers=headers,
        )

        assert resp.status_code == 422

    async def test_limit_out_of_range_is_422(self, client):
        """⑤ limit=5 → 422。"""
        headers = await _register(client)
        resp = await client.get(
            "/api/v1/planner/date-windows",
            params={"destination": "三亚", "duration_days": 3, "limit": 5},
            headers=headers,
        )

        assert resp.status_code == 422

    async def test_endpoint_is_read_only(self, client, db_session):
        """⑥ 纯读取：调用前后 trip / plan_task 行数不变。"""
        from app.models import PlanTask, Trip

        headers = await _register(client)
        trips_before = await _count_rows(db_session, Trip)
        tasks_before = await _count_rows(db_session, PlanTask)

        resp = await client.get(
            "/api/v1/planner/date-windows",
            params={"destination": "三亚", "duration_days": 3, "month": "2027-02"},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text

        db_session.expire_all()
        assert await _count_rows(db_session, Trip) == trips_before
        assert await _count_rows(db_session, PlanTask) == tasks_before
