"""escalation-review 前端依赖的后端契约回归测试（2026-11-28 补做 §3.1/§3.2）。

背景：前端接线卡（`t_cca7586a`）的硬约束禁止碰 `backend/**`，所以
`openspec/changes/2026-11-27-escalation-review-frontend/tasks.md` 的 3.1/3.2
（契约回归测试）当时未执行，只靠前端 vitest 的 `mapEscalationItem` 用例间接覆盖。
本文件把「前端真正依赖的载荷形状」在**后端侧**锁住，杜绝后端重构静默打穿前端。

锁定的真实契约（2026-11-28 复核，行号为当时快照）：

1. ``GET /api/v1/trips/escalations`` → ``EscalationListOut``
   （``backend/app/schemas/escalation.py:31-32``）：

   .. code-block:: text

       {
         "items": [
           {
             "trip_id": str, "title": str, "destination": str,
             "start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD",
             "budget": float|null, "escalated_at": str|null,
             "quality": {                  # ← EscalationQualityOut（schema:9-15）
               "reason": "finalized"|"low_confidence"|"degraded"|null,
               "summary": str|null,
               "issues": [...最多 5 条...],
               "score": int|null
             }
           }
         ],
         "total": int
       }

   ⚠️ **与旧规格文字的差异**：`proposal.md` / `spec.md` / `tasks.md` 原先描述的是
   **扁平**结构（`items[].{trip_id,title,reason,summary,issues,score}`）。实际实现
   （`escalation_service.list_escalations` → `EscalationOut.quality`，
   ``backend/app/services/escalation_service.py:114-129``）是**嵌套一层 `quality`**。
   前端 `frontend/src/utils/escalationView.js` 的 `mapEscalationItem` 因此要先摊平
   `quality` 再消费。本测试按**真实嵌套形状**断言（并在最后显式断言顶层没有
   `reason`/`summary`/`issues`/`score`，以锁住形状本身）。

2. `reason` 取值域 = ``{"finalized", "low_confidence", "degraded"}``，来源
   ``escalation_service.escalation_summary``（``:56-68``，按
   finalized > passed=false > degraded 的优先级取首个）。
   规格里写过的 ``critic_failed`` **全仓零命中**（后端从未产出），本测试显式断言
   它不会出现（防止有人照着旧规格把它"补"进后端）。

3. ``GET /api/v1/trips`` 的每项 ``TripOut.escalated: bool``
   （``backend/app/schemas/trip.py:134``，派生自 ``models/trip.py:91``），
   前端列表徽标零请求依赖它。

定性：这些是**回归锁定**（不是新实现），预期直接为绿；若某条红，说明前端接的
契约与后端不一致，应先报告而不是放宽断言。
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient

# 后端真正会产出的 reason 取值域（escalation_service.escalation_summary）
REAL_ESCALATION_REASONS = {"finalized", "low_confidence", "degraded"}
# 规格写错过的键：后端从不产出，必须永不出现
PHANTOM_ESCALATION_REASON = "critic_failed"


async def _make_trip(client: AsyncClient, headers: dict, title: str = "契约测试行程") -> str:
    resp = await client.post(
        "/api/v1/trips",
        headers=headers,
        json={
            "title": title,
            "destination": "杭州",
            "start_date": "2026-12-01",
            "end_date": "2026-12-03",
            "travelers": 2,
            "budget": 3000,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _add_plan(db_session, trip_id: str, quality: dict | None, *, status: str = "completed") -> None:
    """直接落一条 TripPlan（plan_data.quality 是 escalation 的唯一权威来源）。

    注意：必须 commit —— client 的请求 session 与 db_session 是两个 session，
    flush 不够（见 docs/nightly 教训「测试卡住/超时」）。
    """
    from app.models import TripPlan

    db_session.add(TripPlan(trip_id=trip_id, plan_data={"quality": quality, "days": []}, status=status))
    await db_session.commit()


# ── ①   200 时的载荷形状（嵌套 quality） ─────────────────────────
@pytest.mark.asyncio
async def test_escalations_payload_nests_quality(client: AsyncClient, auth_user, db_session):
    """items[] 含 trip_id/title/destination，reason/summary/issues/score 在 quality 下。

    与旧规格（扁平）的差异见模块 docstring：真实实现嵌一层 `quality`，前端
    `mapEscalationItem` 依赖此前置把它摊平。
    """
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers, "嵌套载荷行程")
    await _add_plan(
        db_session,
        trip_id,
        {
            "finalized": False,
            "passed": False,
            "score": 58,
            "summary": "行程太赶，两天塞了六站",
            "issues": [
                {"severity": "critical", "message": "第一天超出体力上限"},
                {"severity": "warning", "message": "第二天通勤过长"},
            ],
        },
    )

    resp = await client.get("/api/v1/trips/escalations", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["total"] == 1
    item = body["items"][0]

    # 行程元信息在顶层
    assert item["trip_id"] == trip_id
    assert item["title"] == "嵌套载荷行程"
    assert item["destination"] == "杭州"

    # 结构化失败摘要在 quality 下（真实形状）
    assert "quality" in item and isinstance(item["quality"], dict)
    quality = item["quality"]
    for key in ("reason", "summary", "issues", "score"):
        assert key in quality, f"quality 缺 {key}：{quality}"
    assert quality["reason"] == "low_confidence"  # passed=False → low_confidence
    assert quality["summary"] == "行程太赶，两天塞了六站"
    assert quality["score"] == 58
    assert isinstance(quality["issues"], list)
    assert len(quality["issues"]) == 2

    # 形状锁定：顶层没有扁平字段（后端若改扁平，本断言先红 → 同步改 spec 与本文件）
    for flat_key in ("reason", "summary", "issues", "score"):
        assert flat_key not in item, f"载荷变成扁平了（{flat_key} 出现在顶层）——请同步 spec/前端"


# ── ②   total 是 int；issues 长度 ≤ 5 ───────────────────────────
@pytest.mark.asyncio
async def test_escalations_total_int_and_issues_capped(client: AsyncClient, auth_user, db_session):
    """total 为 int；issues 由后端截断到 ≤5 条（escalation_summary 的 `[:5]`）。"""
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers, "九条问题行程")
    await _add_plan(
        db_session,
        trip_id,
        {
            "finalized": True,
            "passed": True,
            "score": 66,
            "summary": "达最大评审轮强制定稿",
            "issues": [{"severity": "warning", "message": f"问题{i}"} for i in range(9)],
        },
    )

    resp = await client.get("/api/v1/trips/escalations", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert isinstance(body["total"], int) and not isinstance(body["total"], bool)
    assert body["total"] == len(body["items"]) == 1
    assert isinstance(body["items"][0]["quality"]["issues"], list)
    assert len(body["items"][0]["quality"]["issues"]) <= 5


# ── ③   未登录 → 401 ───────────────────────────────────────────
@pytest.mark.asyncio
async def test_escalations_requires_login_401(client: AsyncClient):
    """未登录访问评审队列 → 401（前端 `http.get(..., {silent:true})` 依赖此语义）。"""
    resp = await client.get("/api/v1/trips/escalations")
    assert resp.status_code == 401, f"期望 401（未登录），实际 {resp.status_code}: {resp.text}"


# ── ④   GET /trips 每项都有 escalated 且为 bool ─────────────────
@pytest.mark.asyncio
async def test_trip_list_items_have_escalated_bool(client: AsyncClient, auth_user, db_session):
    """列表每一项都带 escalated 布尔（前端徽标零请求依赖；老载荷缺字段则前端不渲染）。"""
    _user, headers = auth_user
    esc_id = await _make_trip(client, headers, "需复核行程")
    await _add_plan(db_session, esc_id, {"finalized": True, "passed": False, "score": 51})
    ok_id = await _make_trip(client, headers, "正常行程")
    await _add_plan(db_session, ok_id, {"finalized": False, "passed": True, "score": 93})
    manual_id = await _make_trip(client, headers, "无 AI 计划行程")

    resp = await client.get("/api/v1/trips", headers=headers)
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert items, "列表为空，无法校验 escalated 字段"

    for row in items:
        assert "escalated" in row, f"TripOut 缺 escalated：{row.get('id')}"
        assert isinstance(row["escalated"], bool), f"escalated 非 bool：{row['escalated']!r}"

    by_id = {row["id"]: row for row in items}
    assert by_id[esc_id]["escalated"] is True
    assert by_id[ok_id]["escalated"] is False
    assert by_id[manual_id]["escalated"] is False  # 无 plan → 不升级


# ── ⑤   reason 落在真实枚举内，且永不出现 critic_failed ──────────
@pytest.mark.asyncio
async def test_escalation_reason_in_real_enum_never_critic_failed(
    client: AsyncClient, auth_user, db_session
):
    """三种真实信号各造一条，reason 必须落在 {finalized, low_confidence, degraded}。

    规格曾把 `critic_failed` 当作真实枚举值（`proposal.md` / `spec.md` / `tasks.md`），
    但全仓 `grep critic_failed` 在后端零命中——显式断言它不会出现。
    """
    _user, headers = auth_user
    finalized_id = await _make_trip(client, headers, "强制定稿")
    await _add_plan(db_session, finalized_id, {"finalized": True, "passed": True, "score": 70})
    low_conf_id = await _make_trip(client, headers, "低置信")
    await _add_plan(db_session, low_conf_id, {"finalized": False, "passed": False, "score": 55})
    degraded_id = await _make_trip(client, headers, "Critic 降级")
    await _add_plan(
        db_session, degraded_id, {"finalized": False, "passed": True, "degraded": True, "score": 80}
    )

    resp = await client.get("/api/v1/trips/escalations", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["total"] == 3
    reasons = {item["trip_id"]: item["quality"]["reason"] for item in body["items"]}
    assert reasons == {
        finalized_id: "finalized",
        low_conf_id: "low_confidence",
        degraded_id: "degraded",
    }

    for trip_id, reason in reasons.items():
        assert reason in REAL_ESCALATION_REASONS, f"{trip_id} 的 reason={reason!r} 不在真实枚举内"
        assert reason != PHANTOM_ESCALATION_REASON, f"{trip_id} 出现了后端从不产出的 reason"


# ── ⑥   空队列 → {items: [], total: 0} 不报错 ──────────────────
@pytest.mark.asyncio
async def test_escalations_empty_queue(client: AsyncClient, auth_user):
    """新用户无行程 → 空队列不报错（前端 `/escalations` 空态依赖）。"""
    _user, headers = auth_user

    resp = await client.get("/api/v1/trips/escalations", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"items": [], "total": 0}
