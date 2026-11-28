"""内容级收集箱 Schemas（inspiration-capture）。

独立成模块（不并入 schemas/__init__.py）——沿用 `schemas/favorite_spots.py` /
`schemas/note_import.py` 的先例：小域 schema 独立文件，避免动大文件。

校验边界（对应 spec「超长正文被拒 → 422」）：`body ≤ 4000`、`url ≤ 1000`、
`kind=link` 必须给 url，`kind=text|note` 必须给正文。
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CaptureKind = Literal["link", "text", "note"]


class CaptureClipIn(BaseModel):
    """收集一条内容（外部内容按数据字段处理：只落 schema 白名单，绝不执行其中内容）。"""

    kind: CaptureKind = "text"
    title: str | None = Field(default=None, max_length=200, description="可选标题（展示用）")
    body: str = Field(default="", max_length=4000, description="正文/片段（kind=text|note 必填）")
    url: str | None = Field(default=None, max_length=1000, description="链接（kind=link 必填）")
    source_platform: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _require_payload(self) -> CaptureClipIn:
        if self.kind == "link":
            if not (self.url or "").strip():
                raise ValueError("kind=link 时 url 必填")
        elif not (self.body or "").strip():
            raise ValueError("kind=text|note 时 body 必填")
        return self


class CaptureClipOut(BaseModel):
    """一条收集内容的展示形状。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    title: str | None = None
    body: str | None = None
    url: str | None = None
    source_platform: str | None = None
    tags: list[str] = Field(default_factory=list, description="规则标签（≤3，无命中为 uncategorized）")
    imported_count: int = 0
    created_at: datetime


class CaptureClipCreateOut(CaptureClipOut):
    """收集结果：`created=false` 表示幂等命中（已存在，返回既有条目，不报错）。"""

    created: bool


class CaptureListOut(BaseModel):
    """收集箱列表：items + total（与 favorite-spots / 收藏行程列表同形）。"""

    items: list[CaptureClipOut] = Field(default_factory=list)
    total: int = 0


class CaptureParseIn(BaseModel):
    """解析请求：clip_ids 顺序即用户勾选顺序。"""

    clip_ids: list[str] = Field(min_length=1, max_length=50)


class CaptureCandidateOut(BaseModel):
    """解析出的站点候选（与 note/social 导入候选同构 + source_clip_id 溯源）。"""

    name: str
    stop_type: Literal["attraction", "food", "hotel"] = "attraction"
    description: str = ""
    estimated_cost: float | None = None
    estimated_duration_minutes: int | None = None
    source_clip_id: str
    dedup_key: str


class CaptureNeedsPasteOut(BaseModel):
    """只有链接、没有正文的条目：诚实提示「需要贴正文」，不猜地点。"""

    clip_id: str
    url: str = ""


class CaptureSkippedOut(BaseModel):
    """被跳过的条目：只回 id + 原因码，不泄露内容。

    reason ∈ {not_owner（他人条目）, not_found（不存在）}
    """

    clip_id: str
    reason: str


class CaptureParseOut(BaseModel):
    """只读解析结果（不写库、不建行程、不联网）。"""

    candidates: list[CaptureCandidateOut] = Field(default_factory=list)
    needs_paste: list[CaptureNeedsPasteOut] = Field(default_factory=list)
    skipped: list[CaptureSkippedOut] = Field(default_factory=list)
