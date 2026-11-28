"""按行程模块开关 API（trip-feature-toggle）。

端点（owner 视角，owner 隔离口径同 `/trips/{id}`：非 owner → 404 `trip_not_found`）：

- ``GET /trips/{trip_id}/settings`` —— 生效设置（缺省全开 + `defaults_applied` 标记）
- ``PUT /trips/{trip_id}/settings`` —— 部分更新（未知键 422；写回后为完整四键）

⚠️ 与 ``GET /api/v1/flags``（``services/feature_flags.py`` 的全站 env kill switch）
**不是一回事**：那个是运维回滚口（全站生效、无鉴权、只放行 ``tripDetail.*`` 前缀）；
本模块是 owner 的**行级偏好**，落库在 ``trips.settings``。两者不互相覆盖。

§3 数据边界的落点：开关只影响展示与「是否允许签发新分享/编辑令牌」，
不删数据、不吊销既有令牌、不改排程/质检/导出。签发门禁在
``services/trip_settings_service.ensure_collab_enabled``（由 `trips_share.py` 调用）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_session
from app.models import User
from app.schemas.trip_settings import TripSettingsIn, TripSettingsOut
from app.services import trip_settings_service as svc

router = APIRouter()


@router.get(
    "/{trip_id}/settings",
    response_model=TripSettingsOut,
    summary="读取按行程的模块开关（owner）",
)
async def get_trip_settings(
    trip_id: str,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> TripSettingsOut:
    """返回四键生效值（`expenses/bookings/collab/story`）。

    `settings IS NULL` 的老行程返回四键全 `true` + `defaults_applied=true`——
    「没设置过」与「全开」是同一语义，不对老数据做任何回填。
    """
    view = await svc.get_settings(db, trip_id, owner=user.id)
    return TripSettingsOut(**view.values, defaults_applied=view.defaults_applied)


@router.put(
    "/{trip_id}/settings",
    response_model=TripSettingsOut,
    summary="部分更新按行程的模块开关（owner）",
)
async def update_trip_settings(
    trip_id: str,
    data: TripSettingsIn,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> TripSettingsOut:
    """只改给出的键（`{"expenses": false}`），其余保持原值；响应为合并后的完整四键。

    白名单外的键（如拼写错误的 `expense`）→ 422，不静默丢弃；数据库不变。
    关闭 `collab` **不会**吊销已发出的令牌（只拦新签发），要收回请走
    `POST /trips/{id}/share/revoke`。
    """
    view = await svc.update_settings(db, trip_id, data.patch(), owner=user.id)
    return TripSettingsOut(**view.values, defaults_applied=view.defaults_applied)
