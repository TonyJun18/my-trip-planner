"""分享视角与所有者视角的模块开关一致性（share-settings-parity）测试。

三段（对应 `openspec/changes/2026-11-28-share-settings-parity/tasks.md` §1）：

1. **只读派生字段**：`GET /trips/{id}` 的 `TripOut` 携带 `settings` 四键；
   `settings IS NULL` 的老行程缺省全开（`normalize_settings` 同义）；
2. **跨视角一致**：owner 关闭 `expenses` 后，`GET /trips/{id}`、`GET /trips/share/{token}`、
   `GET /trips/edit/{token}` 三条路径读到**同一份**四键（不允许一边有默认值一边没有）；
3. **权限**：非成员走 owner 路径仍是 404 `trip_not_found`（不泄露行程存在、不返回开关值）；
   未登录 401；无效/空 share token 404。

口径（`design.md` D2/D3）：
- `settings` 是展示开关，不含金额/凭证，因此对**持有效分享令牌的访客**下发不扩大敏感面；
- 开关变化**不吊销**既有令牌（既有产品决定），本轮不引入吊销语义。
"""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

SETTING_KEYS = {"expenses", "bookings", "collab", "story"}
ALL_TRUE = {"expenses": True, "bookings": True, "collab": True, "story": True}


# ── 夹具辅助 ─────────────────────────────────────────────────────


async def _make_trip(client: AsyncClient, headers: dict, *, title: str = "分享开关行程") -> str:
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
            "email": f"parity-{uuid.uuid4().hex[:8]}@test.com",
            "password": "test1234",
            "display_name": "旁人",
        },
    )
    assert resp.status_code in (200, 201), resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _share_token(client: AsyncClient, headers: dict, trip_id: str) -> str:
    resp = await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["share_token"]


async def _edit_token(client: AsyncClient, headers: dict, trip_id: str) -> str:
    resp = await client.post(f"/api/v1/trips/{trip_id}/share/edit", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["edit_token"]


# ── 1. owner 详情携带归一化 settings ─────────────────────────────


async def test_owner_trip_detail_carries_all_true_for_legacy_trip(client: AsyncClient, auth_user):
    """老行程（`trips.settings IS NULL`）→ 详情响应 `settings` 四键全 true（缺省全开）。"""
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers)

    resp = await client.get(f"/api/v1/trips/{trip_id}", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "settings" in body, "TripOut 必须下发 settings（否则同伴页读不到开关）"
    assert body["settings"] == ALL_TRUE


async def test_settings_key_set_is_exactly_whitelist(client: AsyncClient, auth_user):
    """响应键集合**恰好**是白名单四键：不多（不泄露内部键）不少（前端不用补默认）。"""
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers)

    body = (await client.get(f"/api/v1/trips/{trip_id}", headers=headers)).json()
    assert set(body["settings"]) == SETTING_KEYS
    assert all(isinstance(v, bool) for v in body["settings"].values())


# ── 2. 三条路径口径一致 ──────────────────────────────────────────


async def test_share_and_edit_paths_mirror_owner_settings(client: AsyncClient, auth_user):
    """owner 关 expenses → owner 详情 / share 详情 / edit 详情三处同值为 false。"""
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers)
    share_token = await _share_token(client, headers, trip_id)
    edit_token = await _edit_token(client, headers, trip_id)

    resp = await client.put(
        f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"expenses": False}
    )
    assert resp.status_code == 200, resp.text

    expected = {"expenses": False, "bookings": True, "collab": True, "story": True}

    owner = (await client.get(f"/api/v1/trips/{trip_id}", headers=headers)).json()
    assert owner["settings"] == expected

    shared = await client.get(f"/api/v1/trips/share/{share_token}")
    assert shared.status_code == 200, shared.text
    assert shared.json()["settings"] == expected

    edited = await client.get(f"/api/v1/trips/edit/{edit_token}")
    assert edited.status_code == 200, edited.text
    assert edited.json()["settings"] == expected


async def test_existing_share_link_survives_collab_toggle(client: AsyncClient, auth_user):
    """开关变化不吊销既有链接：collab→false 后旧 token 仍 200，且读到 collab=false。"""
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers)
    share_token = await _share_token(client, headers, trip_id)

    await client.put(
        f"/api/v1/trips/{trip_id}/settings", headers=headers, json={"collab": False}
    )

    resp = await client.get(f"/api/v1/trips/share/{share_token}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["settings"]["collab"] is False
    # 新签发被拦（既有语义回归，不是本轮新增）
    blocked = await client.post(f"/api/v1/trips/{trip_id}/share", headers=headers)
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["error"]["code"] == "collab_disabled"


# ── 3. 权限 ──────────────────────────────────────────────────────


async def test_non_member_cannot_read_settings(client: AsyncClient, auth_user):
    """非成员：owner 路径 404 `trip_not_found`（既有语义），拿不到任何开关值。"""
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers)
    other = await _other_headers(client)

    resp = await client.get(f"/api/v1/trips/{trip_id}/settings", headers=other)
    assert resp.status_code == 404, resp.text
    assert resp.json()["error"]["code"] == "trip_not_found"

    detail = await client.get(f"/api/v1/trips/{trip_id}", headers=other)
    assert detail.status_code == 404, detail.text
    assert "settings" not in detail.json()


async def test_anonymous_owner_path_is_401(client: AsyncClient, auth_user):
    _user, headers = auth_user
    trip_id = await _make_trip(client, headers)
    assert (await client.get(f"/api/v1/trips/{trip_id}")).status_code == 401


@pytest.mark.parametrize("token", ["not-a-real-token", "x" * 32])
async def test_invalid_share_token_is_404(client: AsyncClient, token: str):
    """无效 share token 不返回 settings（也就无从推断开关）。

    ⚠️ 空 token（`/trips/share/`）在 HTTP 层是 307 尾斜杠重定向，不走本端点，
    因此这里只断言「看似合法但不存在」的令牌。
    """
    resp = await client.get(f"/api/v1/trips/share/{token}")
    assert resp.status_code == 404, resp.text
    assert "settings" not in resp.json()
