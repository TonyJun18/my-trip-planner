"""按行程模块开关 Schemas（trip-feature-toggle）。

独立成模块（不并入 `schemas/__init__.py`）——沿用 `schemas/capture.py` /
`schemas/favorite_spots.py` 的先例：小域 schema 独立文件，避免动大文件。

校验边界（对应 spec「未知键被拒 → 422」）：
- `TripSettingsIn` 用 `extra="forbid"`：拼写错误（`expense`）不会被静默丢弃，
  而是由 pydantic 直接 422——静默丢弃会让用户以为关掉了费用模块；
- 四键均为可选布尔：未传 = 不改（部分更新），传 `false` = 关闭。
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class TripSettingsIn(BaseModel):
    """部分更新请求：只改给出的键，其余保持原值（`settings` 白名单四键）。"""

    # extra="forbid" 是本模块的核心防线：未知键 422，不静默丢弃
    model_config = ConfigDict(extra="forbid")

    expenses: bool | None = None
    """费用与分摊模块（ExpensePanel）。"""
    bookings: bool | None = None
    """预订台账模块（BookingPanel）。"""
    collab: bool | None = None
    """协作模块：分享 / 受邀编辑 / 评论投票；关闭后拒绝签发新令牌。"""
    story: bool | None = None
    """行后故事卡与旅行护照（StoryCardGenerator / PassportPanel）。"""

    def patch(self) -> dict[str, bool]:
        """转成服务层补丁（只含显式给出且非 null 的键）。"""
        data = self.model_dump(exclude_unset=True)
        return {key: bool(value) for key, value in data.items() if value is not None}


class TripSettingsOut(BaseModel):
    """生效设置：完整四键 + `defaults_applied`（老行程是否补过默认值）。"""

    expenses: bool
    bookings: bool
    collab: bool
    story: bool
    defaults_applied: bool = False
    """`true` = 库里 `settings IS NULL` 或缺键，本次按默认全开返回（老行程语义）。"""
