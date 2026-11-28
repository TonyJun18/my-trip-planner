"""按行程的模块开关（trip-feature-toggle）——纯函数 + 服务层。

⚠️ 与 `services/feature_flags.py` **不是一回事**（design D5，别合并概念）：

- `feature_flags`：**全站** kill switch，来源只有 env `FEATURE_FLAGS_JSON`，由运维改，
  只放行 `tripDetail.*` 前缀，用于出事故时全站回到旧版面；
- 本模块的 `Trip.settings`：**行级**用户偏好，落库在 `trips.settings`（可空 JSON），
  owner 按行程逐个开关 expenses / bookings / collab / story。

两者语义、生命周期、权限主体都不同：把用户偏好塞进 env flag 会让「全站回滚」被个别
行程污染，也不能让无鉴权的 `GET /api/v1/flags` 区分行程。

口径（design D1/D2、spec「数据与边界」）：
- 白名单四键 `expenses|bookings|collab|story`，缺省全开（`settings IS NULL` / 缺键 /
  非布尔值一律视为 `true`，老行程零迁移回填）；
- 开关**只影响展示与新签令牌**：不删数据、不吊销既有令牌、不改排程/质检/导出；
- `collab=false` 时后端**拒绝签发**新的分享/受邀编辑令牌（409 `collab_disabled`），
  否则仅靠前端隐藏入口时开关形同虚设（design D2）。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.models import Trip
from app.services import trip_service

logger = logging.getLogger(__name__)

# 白名单键（顺序即前端开关展示顺序）；新增开关时只需在此加键 + 迁移无需回填
SETTING_KEYS: tuple[str, ...] = ("expenses", "bookings", "collab", "story")

# 关闭协作时签发端点的拒绝文案（前端直接展示；诚实说明既有链接仍在）
COLLAB_DISABLED_MESSAGE = (
    "该行程已关闭「协作」模块，无法签发新的分享或受邀编辑链接；"
    "如需恢复请在行程设置中重新开启。已发出的链接仍可访问，如需收回请到分享设置撤销。"
)


# ── 1. 纯函数 ────────────────────────────────────────────────────


def split_settings(raw: Any) -> tuple[dict[str, bool], list[str]]:
    """把任意原始值切成 `(已知合法键, 被忽略的键)`。

    「被忽略」= 白名单外键（拼写错误）或白名单键但值非布尔。归一化本身**宽容**
    （缺键补 true），忽略列表用于审计/排查；真正拒绝拼写错误由 schema 层 422 +
    `update_settings` 的服务层断言共同保证。
    """
    values: dict[str, bool] = {}
    ignored: list[str] = []
    if not isinstance(raw, dict):
        return values, ignored
    for key, value in raw.items():
        if key in SETTING_KEYS and isinstance(value, bool):
            values[key] = value
        elif key in SETTING_KEYS:
            ignored.append(str(key))
        else:
            ignored.append(str(key))
    return values, ignored


def normalize_settings(raw: Any) -> dict[str, bool]:
    """归一化成完整四键布尔映射：缺键 / 非布尔 / 非 dict → `true`（缺省全开）。"""
    values, ignored = split_settings(raw)
    if ignored:
        logger.debug("行程设置含被忽略的键（拼写或类型问题）: %s", ignored)
    return {key: values.get(key, True) for key in SETTING_KEYS}


def merge_settings(current: Any, patch: Any) -> dict[str, bool]:
    """浅合并：只覆盖补丁里给出的合法键，返回值始终是完整四键。

    `current` 先归一化（旧行程 NULL → 全开），因此「先关费用、再关故事」两轮补丁
    是累积的，不会把上一次的 false 冲掉。
    """
    merged = normalize_settings(current)
    values, _ignored = split_settings(patch)
    merged.update(values)
    return merged


def is_enabled(settings: Any, key: str) -> bool:
    """单个开关是否开启（缺省 true）。

    未知键抛 `ValueError`：拼写错误必须暴露，不能静默返回 true 让模块「以为开着」。
    """
    if key not in SETTING_KEYS:
        raise ValueError(f"unknown_setting_key: {key}")
    if not isinstance(settings, dict):
        return True
    value = settings.get(key, True)
    return value if isinstance(value, bool) else True


def defaults_applied(raw: Any) -> bool:
    """响应标记：本次是否补过默认值（`settings IS NULL` 或缺任一白名单键）。"""
    if not isinstance(raw, dict):
        return True
    return any(key not in raw for key in SETTING_KEYS)


def validate_patch(patch: Any) -> dict[str, bool]:
    """服务层补丁断言（schema 422 之前的第二道防线）。

    未知键 / 非布尔值 → `ValueError`（API 层由 `TripSettingsIn(extra="forbid")`
    先行 422，这里防止内部调用方绕过 schema 写入脏数据）。
    """
    if not isinstance(patch, dict):
        raise ValueError("settings_patch_must_be_mapping")
    unknown = [str(k) for k in patch if k not in SETTING_KEYS]
    if unknown:
        raise ValueError(f"unknown_setting_keys: {sorted(unknown)}")
    for key, value in patch.items():
        if not isinstance(value, bool):
            raise ValueError(f"setting_value_must_be_bool: {key}")
    return dict(patch)


# ── 2. 服务层 ────────────────────────────────────────────────────


@dataclass(frozen=True)
class TripSettingsView:
    """生效设置视图：完整四键 + `defaults_applied`（老行程是否补过默认值）。"""

    values: dict[str, bool]
    defaults_applied: bool


def _view(raw: Any) -> TripSettingsView:
    return TripSettingsView(values=normalize_settings(raw), defaults_applied=defaults_applied(raw))


async def get_settings(
    db: AsyncSession, trip_id: str, *, owner: str | None = None
) -> TripSettingsView:
    """读一条行程的生效设置（owner 隔离：非 owner → 404 `trip_not_found`）。"""
    trip = await trip_service.get_trip(db, trip_id, owner=owner)
    return _view(trip.settings)


async def update_settings(
    db: AsyncSession, trip_id: str, patch: Any, *, owner: str | None = None
) -> TripSettingsView:
    """部分更新（owner）：合并后整份写回 `trips.settings`。

    写回的是**完整四键**（`merge_settings` 的结果），因此 GET 的 `defaults_applied`
    从此为 false；只改补丁里给出的键，其余保持原值（含历史上已关闭的键）。
    """
    values = validate_patch(patch)
    trip = await trip_service.get_trip(db, trip_id, owner=owner)
    trip.settings = merge_settings(trip.settings, values)
    await db.flush()
    return _view(trip.settings)


async def ensure_collab_enabled(
    db: AsyncSession, trip_id: str, *, owner: str | None = None
) -> Trip:
    """签发前置门禁：协作模块被关闭时拒绝签发新令牌（409 `collab_disabled`）。

    只拦**签发**，不碰仅存令牌与只读消费：已发出的链接继续可访问，
    owner 要收回请走 `POST /trips/{id}/share/revoke`（design D2）。
    """
    trip = await trip_service.get_trip(db, trip_id, owner=owner)
    if not is_enabled(getattr(trip, "settings", None), "collab"):
        raise ConflictError(COLLAB_DISABLED_MESSAGE, code="collab_disabled")
    return trip
