"""内容级灵感收集箱 API（inspiration-capture）。

与既有导入通道的关系（别混）：
- note / screenshot / email / link / social 导入全部是 **trip-first**
  （解析 → 候选 → 必须选一条已存在的行程并入）；
- `/favorite-spots` 是 **地点级** collect-first（无 url / 正文 / 标签）；
- 本模块补 **内容级** collect-first：链接 / 文本片段先囤着（幂等去重 + 规则标签），
  规划时一次性解析为候选交前端勾选。

端点：
- POST   /capture/clips            —— 收集一条内容（幂等：重复返回 created=false）
- GET    /capture/clips            —— 我的收集箱（tag 筛选 + 分页 + 倒序）
- DELETE /capture/clips/{clip_id}  —— 删除一条（他人 / 不存在 → 404）
- POST   /capture/clips/parse      —— 只读解析为候选（不写库、不建行程、不联网）

硬边界：零凭证、零 LLM、不抓第三方页面；外部内容只作数据字段（schema 白名单），
绝不进提示词/指令通道。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_session
from app.core.exceptions import NotFoundError
from app.models import User
from app.schemas.capture import (
    CaptureClipCreateOut,
    CaptureClipIn,
    CaptureClipOut,
    CaptureListOut,
    CaptureParseIn,
    CaptureParseOut,
)
from app.services import content_clip_service as svc

router = APIRouter()


@router.post(
    "/clips",
    response_model=CaptureClipCreateOut,
    status_code=status.HTTP_201_CREATED,
    summary="收集一条内容（链接 / 文本片段；幂等）",
)
async def collect_clip(
    data: CaptureClipIn,
    response: Response,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CaptureClipCreateOut:
    """收集一条内容到本人的灵感收集箱。

    - 幂等按 `(user_id, dedup_key)`：同内容重复提交 → **200 + created=false** 并返回既有
      条目（第一次成功是 **201 + created=true**），不报错、不产生第二行。
    - 标签由规则词表生成（零 LLM）；正文/链接只作为数据字段存储。
    """
    clip, created = await svc.create_clip(db, user, data)
    if not created:
        response.status_code = status.HTTP_200_OK
    return CaptureClipCreateOut(
        **CaptureClipOut.model_validate(clip).model_dump(), created=created
    )


@router.get(
    "/clips",
    response_model=CaptureListOut,
    summary="我的灵感收集箱（倒序 / 标签筛选 / 分页）",
)
async def list_my_clips(
    tag: str | None = Query(default=None, max_length=30, description="按规则标签筛选（如 food）"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CaptureListOut:
    """当前用户的收集条目，按收集时间倒序；`total` 是筛选后的总数（不是本页条数）。"""
    result = await svc.list_clips(db, user, tag=tag, offset=offset, limit=limit)
    return CaptureListOut(
        items=[CaptureClipOut.model_validate(item) for item in result["items"]],
        total=result["total"],
    )


@router.delete(
    "/clips/{clip_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除一条收集内容",
)
async def remove_clip(
    clip_id: str,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    """删除本人条目；他人或不存在 → 404（不泄露「他人条目是否存在」的区别）。"""
    removed = await svc.delete_clip(db, user, clip_id)
    if not removed:
        raise NotFoundError("收集内容不存在", code="content_clip_not_found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/clips/parse",
    response_model=CaptureParseOut,
    summary="从收集箱解析出站点候选（只读：不写库 / 不建行程 / 不联网）",
)
async def parse_my_clips(
    data: CaptureParseIn,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CaptureParseOut:
    """把勾选的收集条目解析成站点候选，交前端勾选后走既有 `/trips/**` 通道落库。

    - `kind=note|text`（或 link 且有正文）：复用 note/social 纯解析，指令型内容按数据剥离；
    - `kind=link` 且无正文：进 `needs_paste`（诚实提示「需要贴正文」），**不猜地点、不抓页面**；
    - 他人的 id 进 `skipped`（只回 id + 原因码，不回内容）；
    - 本端点不写库、不改 `imported_count`、不创建行程、不发起任何网络请求。
    """
    result = await svc.parse_clips(db, user, data.clip_ids)
    return CaptureParseOut(
        candidates=result.candidates,
        needs_paste=result.needs_paste,
        skipped=result.skipped,
    )
