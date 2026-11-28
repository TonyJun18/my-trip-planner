"""按行程模块开关（trip-feature-toggle）测试。

三段（对应 openspec/changes/2026-11-27-trip-feature-toggle tasks.md §1/§2/§3）：

1. 纯函数 —— 白名单四键 `expenses|bookings|collab|story` 的归一化 / 浅合并 / 判定；
2. 服务层 —— `get_settings` / `update_settings`（owner 隔离 404、未知键/非布尔值断言、
   合并后持久化、`defaults_applied` 标记）；
3. API —— `GET|PUT /trips/{id}/settings` 的状态码与形状 + `collab=false` 时
   **签发**分享/编辑令牌返回 409（`collab_disabled`）且不生成新令牌 +
   既有令牌仍可只读访问（开关不是对外契约的单方面撕毁）。

口径（与 design.md 一致）：
- `settings` 是**行级用户偏好**，与 `services/feature_flags.py` 的**全站 env kill switch**
  完全无关，两者不互相覆盖；
- 缺省全开：`settings IS NULL` / 缺键 / 非布尔值 → 一律视为 `true`；
- 开关只影响展示与签发，不删数据、不吊销既有令牌。
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
from httpx import AsyncClient

from app.core.exceptions import NotFoundError
from app.models import Trip
from app.services.trip_settings_service import (
    SETTING_KEYS,
    defaults_applied,
    get_settings,
    is_enabled,
    merge_settings,
    normalize_settings,
    split_settings,
    update_settings,
)

ALL_TRUE = {"expenses": True, "bookings": True, "collab": True, "story": True}


# ── 1. 纯函数 ────────────────────────────────────────────────────


def test_setting_keys_whitelist_is_exactly_four():
    """白名单固定四键（顺序即前端展示顺序）。"""
    assert SETTING_KEYS == ("expenses", "bookings", "collab", "story")


def test_normalize_none_is_all_true():
    """`settings=NULL` 的旧行程 → 四键全 true（零迁移回填）。"""
    assert normalize_settings(None) == ALL_TRUE


def test_normalize_empty_dict_is_all_true():
    assert normalize_settings({}) == ALL_TRUE


def test_normalize_partial_keeps_given_and_fills_rest():
    """只给了 expenses=false → 其余三键补 true。"""
    assert normalize_settings({"expenses": False}) == {**ALL_TRUE, "expenses": False}


def test_normalize_ignores_non_bool_and_unknown_keys():
    """非布尔值回落默认 true；未知键丢弃（服务层断言在 split_settings/update_settings）。"""
    got = normalize_settings({"expenses": "no", "story": 0, "expense": False})
    assert got == ALL_TRUE


def test_split_settings_reports_ignored_keys():
    """未知键 / 非布尔值进 ignored 列表（可审计），已知合法键进 values。"""
    values, ignored = split_settings({"expenses": False, "expense": True, "story": "x"})
    assert values == {"expenses": False}
    assert set(ignored) == {"expense", "story"}


def test_merge_settings_is_shallow_and_complete():
    """浅合并：补丁只动它给的键，返回值始终是完整四键。"""
    merged = merge_settings({"expenses": False}, {"story": False})
    assert merged == {"expenses": False, "bookings": True, "collab": True, "story": False}


def test_merge_settings_from_none():
    assert merge_settings(None, {"collab": False}) == {**ALL_TRUE, "collab": False}


def test_is_enabled_defaults_true():
    assert is_enabled(None, "collab") is True
    assert is_enabled({}, "collab") is True


def test_is_enabled_reads_false():
    assert is_enabled({"collab": False}, "collab") is False


def test_is_enabled_rejects_unknown_key():
    """拼写错误的键不能静默返回 true（编程错误必须暴露）。"""
    with pytest.raises(ValueError):
        is_enabled({"expenses": False}, "expense")


def test_defaults_applied_only_for_legacy_rows():
    assert defaults_applied(None) is True
    assert defaults_applied({"expenses": False}) is True  # 缺键 = 补过默认值
    assert defaults_applied(dict(ALL_TRUE)) is False


# ── 2. 服务层 ────────────────────────────────────────────────────


async def _make_trip(db_session, *, owner: str = "u-settings") -> Trip:
    trip = Trip(
        owner=owner,
        title="开关测试",
        destination="杭州",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 2),
        travelers=1,
    )
    db_session.add(trip)
    await db_session.flush()
    return trip


class TestServiceLayer:
    async def test_update_settings_merges_and_persists(self, db_session):
        """部分更新 → 重读为合并值；写后不是「缺省」了（defaults_applied=false）。"""
        trip = await _make_trip(db_session)
        view = await update_settings(db_session, trip.id, {"expenses": False}, owner="u-settings")
        assert view.values == {**ALL_TRUE, "expenses": False}
        assert view.defaults_applied is False

        again = await get_settings(db_session, trip.id, owner="u-settings")
        assert again.values == {**ALL_TRUE, "expenses": False}
        assert again.defaults_applied is False

    async def test_update_settings_second_patch_keeps_first(self, db_session):
        """两次补丁累积：expenses=false 之后再 story=false，两键都为 false。"""
        trip = await _make_trip(db_session)
        await update_settings(db_session, trip.id, {"expenses": False}, owner="u-settings")
        await update_settings(db_session, trip.id, {"story": False}, owner="u-settings")
        again = await get_settings(db_session, trip.id, owner="u-settings")
        assert again.values == {"expenses": False, "bookings": True, "collab": True, "story": False}

    async def test_get_settings_legacy_trip_defaults(self, db_session):
        trip = await _make_trip(db_session)
        view = await get_settings(db_session, trip.id, owner="u-settings")
        assert view.values == ALL_TRUE
        assert view.defaults_applied is True

    async def test_non_owner_gets_not_found(self, db_session):
        """非 owner → NotFoundError（沿用 owner 隔离口径，不泄露行程存在性）。"""
        trip = await _make_trip(db_session)
        with pytest.raises(NotFoundError):
            await get_settings(db_session, trip.id, owner="someone-else")
        with pytest.raises(NotFoundError):
            await update_settings(db_session, trip.id, {"expenses": False}, owner="someone-else")

    async def test_unknown_key_rejected_before_persist(self, db_session):
        """未知键 → 服务层 ValueError，且不落库（422 由 schema 层先行拦截）。"""
        trip = await _make_trip(db_session)
        with pytest.raises(ValueError):
            await update_settings(db_session, trip.id, {"expense": False}, owner="u-settings")
        assert trip.settings is None

    async def test_non_bool_value_rejected(self, db_session):
        trip = await _make_trip(db_session)
        with pytest.raises(ValueError):
            await update_settings(db_session, trip.id, {"expenses": "no"}, owner="u-settings")
        assert trip.settings is None


# ── 3. API ───────────────────────────────────────────────────────


async def _make_api_trip(client: AsyncClient, headers: dict, *, title: str = "开关行程") -> str:
    resp = await client.post(
        "/api/v1/trips",
        headers=headers,
        json={
            "title": title,
            "destination": "杭州",
            "departure": "上海",
            "start_date": "2026-12-01",
            "end_date": "2026-12-02",
            "travelers": 1,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _other_headers(client: AsyncClient) -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"other-{uuid.uuid4().hex[:8]}@test.com",
            "password": "test1234",
            "display_name": "他人",
        },
    )
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


class TestSettingsApi:
    async def test_get_legacy_trip_returns_all_true(self, client: AsyncClient, auth_user):
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        resp = await client.get(f"/api/v1/trips/{trip_id}/settings", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["expenses"] is True
        assert body["bookings"] is True
        assert body["collab"] is True
        assert body["story"] is True
        assert body["defaults_applied"] is True

    async def test_put_partial_update(self, client: AsyncClient, auth_user):
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        resp = await client.put(
            f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"expenses": False}
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body == {
            "expenses": False,
            "bookings": True,
            "collab": True,
            "story": True,
            "defaults_applied": False,
        }
        # 再 GET 一次确认落库（不是仅响应回显）
        resp = await client.get(f"/api/v1/trips/{trip_id}/settings", headers=headers)
        assert resp.json()["expenses"] is False

    async def test_put_unknown_key_is_422_and_db_unchanged(self, client: AsyncClient, auth_user):
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        resp = await client.put(
            f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"expense": False}
        )
        assert resp.status_code == 422, resp.text
        resp = await client.get(f"/api/v1/trips/{trip_id}/settings", headers=headers)
        assert resp.json()["expenses"] is True
        assert resp.json()["defaults_applied"] is True

    async def test_other_user_gets_404(self, client: AsyncClient, auth_user):
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        other = await _other_headers(client)
        assert (await client.get(f"/api/v1/trips/{trip_id}/settings", headers=other)).status_code == 404
        resp = await client.put(
            f"/api/v1/trips/{trip_id}/settings", headers=other, json={"expenses": False}
        )
        assert resp.status_code == 404, resp.text

    async def test_unauthenticated_is_401(self, client: AsyncClient, auth_user):
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        assert (await client.get(f"/api/v1/trips/{trip_id}/settings")).status_code == 401


class TestCollabIssueGuard:
    async def test_share_issuance_keeps_existing_token_untouched(self, client: AsyncClient, auth_user):
        """已有分享令牌 → 关闭协作后再次签发 409，令牌保持不变。"""
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        first = await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)
        assert first.status_code == 200, first.text
        token = first.json()["share_token"]
        assert token

        resp = await client.put(
            f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"collab": False}
        )
        assert resp.status_code == 200, resp.text

        blocked = await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)
        assert blocked.status_code == 409, blocked.text
        assert blocked.json()["error"]["code"] == "collab_disabled"

        detail = await client.get(f"/api/v1/trips/{trip_id}", headers=headers)
        assert detail.json()["share_token"] == token

    async def test_share_issuance_generates_no_token_when_disabled(self, client: AsyncClient, auth_user):
        """原本没有令牌 → 关闭协作后签发 409，且不生成令牌（不静默失败）。"""
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        await client.put(f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"collab": False})

        blocked = await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)
        assert blocked.status_code == 409, blocked.text
        detail = await client.get(f"/api/v1/trips/{trip_id}", headers=headers)
        assert detail.json()["share_token"] is None

    async def test_edit_issuance_blocked_when_collab_disabled(self, client: AsyncClient, auth_user):
        """受邀编辑令牌同属协作签发：collab=false 时也 409。"""
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        await client.put(f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"collab": False})
        resp = await client.post(f"/api/v1/trips/{trip_id}/share/edit", headers=headers)
        assert resp.status_code == 409, resp.text
        assert resp.json()["error"]["code"] == "collab_disabled"

    async def test_existing_share_link_still_readable(self, client: AsyncClient, auth_user):
        """既有链接不失效：开关是 owner 的签发偏好，不是单方面撕毁对外契约。"""
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        token = (await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)).json()["share_token"]
        await client.put(f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"collab": False})

        resp = await client.get(f"/api/v1/trips/share/{token}")
        assert resp.status_code == 200, resp.text
        assert resp.json()["id"] == trip_id

    async def test_share_issuance_unaffected_when_enabled(self, client: AsyncClient, auth_user):
        """零回归：开关全开（默认）时签发路径与既有行为一致。"""
        _user, headers = auth_user
        trip_id = await _make_api_trip(client, headers)
        await client.put(
            f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"expenses": False}
        )
        resp = await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)
        assert resp.status_code == 200, resp.text
        assert resp.json()["share_token"]
