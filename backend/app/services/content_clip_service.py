"""内容级灵感收集箱服务（inspiration-capture：Mindtrip 式「先囤后规划」）。

为什么要有这一层（2026-11-27 竞品分析 §三 G1）：输入侧已有六通道
（note / screenshot / email / link / social + share_target），但语义全部是
**trip-first**——解析 → 候选 → 必须选一条已存在的行程并入；行程未定时候选就丢了。
`FavoriteSpot`（`models/trip.py`）只解决**地点级**收集（无 url / 正文 / 标签），
装不下「一篇攻略 / 一段文字 / 一个视频链接」。本模块补**内容级**收集箱：

- `normalize_capture_url` / `capture_dedup_key`：幂等去重（URL 归一化优先，
  正文摘要兜底），同一内容重复提交不产生第二行；
- `classify_capture_tags`：规则词表分类（零 LLM、可审计；LLM 编造标签会污染筛选）；
- `parse_clips_to_candidates`：**只读**解析（复用 note_import / social_import 纯解析
  + `_INJECTION_RE` 敌意剥离），`kind=link` 且无正文时诚实返回 `needs_paste`。

硬边界（与 design.md 一致）：零凭证、零 LLM、解析不联网（不抓第三方页面，避免反爬
与 SSRF 面）、外部内容只作数据字段（schema 白名单）、绝不自动建行程。
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ContentClip, User
from app.schemas.capture import CaptureClipIn
from app.services.note_import import NoteImportResult, parse_note
from app.services.social_import import SocialImportResult, parse_social

# 服务层边界（API 层由 schemas/capture.py 的 Field 约束做 422 校验）
MAX_BODY_LENGTH = 4000
MAX_URL_LENGTH = 1000
# 正文幂等键取样长度（design D2：正文前 200 字归一化 + sha256 前 16 位）
BODY_KEY_SAMPLE = 200
# 标签上限（design D4：最多 3 个）
MAX_TAGS = 3
# 单次解析上限（与 schemas/capture.py 的 CaptureParseIn.max_length 对齐）
MAX_PARSE_CLIPS = 50
# link 条目的正文走哪条解析器：多行或超过该长度按「长文攻略」处理（parse_note），
# 否则按「短清单/分享正文」处理（parse_social）。规格未规定，取确定性阈值。
LINK_BODY_NOTE_THRESHOLD = 300

# 追踪参数：只剥离营销/点击统计，不动真正区分内容的参数（id / xsec_token 等）。
_TRACKING_PARAMS = frozenset(
    {"fbclid", "gclid", "msclkid", "yclid", "dclid", "igshid", "mc_cid", "mc_eid", "gbraid", "wbraid"}
)

# 规则标签词表（零 LLM）。顺序即标签输出顺序，命中即停在上限 MAX_TAGS。
_TAG_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("food", ("吃", "餐厅", "美食", "小吃", "咖啡", "奶茶", "火锅", "烧烤", "甜品", "面馆",
              "酒楼", "米其林", "探店", "苍蝇馆子")),
    ("attraction", ("景点", "景区", "公园", "博物院", "博物馆", "美术馆", "展览", "故宫",
                    "古镇", "古城", "寺", "庙", "塔", "名胜", "打卡", "必去", "地标")),
    ("hotel", ("酒店", "民宿", "客栈", "青旅", "住宿", "旅馆", "度假村")),
    ("transport", ("高铁", "动车", "航班", "机票", "机场", "火车", "租车", "自驾", "地铁",
                   "大巴", "轮渡", "长途车")),
    ("nightlife", ("夜生活", "酒吧", "夜市", "夜店", "清吧", "livehouse", "演出")),
    ("shopping", ("购物", "商场", "免税", "奥特莱斯", "市集", "买手店", "伴手礼", "特产")),
)

# 兜底标签：仅当没有任何规则命中时出现。
# 口径说明：design D4 写「最多 3 个 + uncategorized 兜底」，若把 uncategorized
# 永远拼进去，则按 uncategorized 筛选会返回全部条目（兜底失去筛选意义），故取
# 「无命中才兜底」——与 spec 场景「无关键词条目 → ["uncategorized"]」一致。
UNCATEGORIZED = "uncategorized"


def _is_tracking_param(name: str) -> bool:
    """是否为营销/点击统计参数（utm_* 家族 + 显式名单）。"""
    lowered = (name or "").lower()
    return lowered.startswith("utm_") or lowered in _TRACKING_PARAMS


def normalize_capture_url(url: str) -> str:
    """归一化 URL 用于幂等比较：去追踪参数、去尾斜杠、host 小写。

    - 只做「同一条链接的不同分享形态」归一，不做站点特化改写；
    - 无 host 的输入（用户只贴了 `xiaohongshu.com/x`）原样去尾斜杠返回，
      不擅自补 scheme——宁可少归一，也不猜错。
    """
    raw = (url or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if not parts.netloc:
        return raw.rstrip("/")
    query_pairs = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not _is_tracking_param(key)
    ]
    return urlunsplit(
        (
            (parts.scheme or "https").lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/"),
            urlencode(query_pairs),
            parts.fragment,
        )
    )


def capture_dedup_key(kind: str, url: str | None, body: str | None) -> str:
    """幂等键（design D2）：URL 归一化优先，正文前 200 字归一化 + sha256 前 16 位兜底。

    - `kind=link` 且有 url：只看归一化 URL，**与正文无关**（同链接换条文案仍是同一条）；
    - 其余（text / note / 无 url 的 link）：正文去全部空白 + 小写后取前 200 字摘要。
    """
    if (kind or "").lower() == "link":
        normalized = normalize_capture_url(url or "")
        if normalized:
            return f"url:{normalized}"
    compact = re.sub(r"\s+", "", body or "").lower()
    if not compact:
        return ""
    digest = hashlib.sha256(compact[:BODY_KEY_SAMPLE].encode("utf-8")).hexdigest()[:16]
    return f"body:{digest}"


def classify_capture_tags(text: str) -> list[str]:
    """规则标签（零 LLM）：按词表顺序命中，最多 MAX_TAGS 个；无命中兜底 uncategorized。"""
    content = (text or "").lower()
    tags: list[str] = []
    if content:
        for tag, keywords in _TAG_RULES:
            if any(keyword.lower() in content for keyword in keywords):
                tags.append(tag)
                if len(tags) >= MAX_TAGS:
                    break
    return tags or [UNCATEGORIZED]


@dataclass
class CaptureParseResult:
    """收集箱解析结果（只读，绝不落库）。

    - `candidates`：站点候选（形状与 note/social 导入候选同构 + `source_clip_id` 溯源）；
    - `needs_paste`：只有链接、没有正文的条目（诚实提示「需要贴正文」，不猜地点）；
    - `skipped`：不属于当前用户的条目（只回 id + 原因码，不泄露内容）。
    """

    candidates: list[dict] = field(default_factory=list)
    needs_paste: list[dict] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)


def _parse_clip_body(kind: str, body: str) -> NoteImportResult | SocialImportResult:
    """按条目类型选解析器（都是纯函数、不联网）。

    - `note`：长文攻略，按行解析（parse_note 的行结构更适合攻略清单）；
    - `text`：短清单/分享文本，按顿号/子句解析（parse_social 才切得开「A、B」）；
    - `link`（有正文）：按体量确定性切分，多行或长文走 parse_note，否则 parse_social。
    """
    text = (body or "").strip()
    lowered = (kind or "").lower()
    if lowered == "note":
        return parse_note(text)
    if lowered == "link":
        multi_line = len([line for line in text.splitlines() if line.strip()]) > 1
        if multi_line or len(text) > LINK_BODY_NOTE_THRESHOLD:
            return parse_note(text)
    return parse_social(text)


def parse_clips_to_candidates(clips: list[dict], owner_id: str) -> CaptureParseResult:
    """把收集箱条目解析为站点候选（纯函数：入参为 dict，只读，零网络）。

    入参每条 clip 的键与 ORM 行一致：`id / user_id / kind / title / body / url`。
    他人的条目进 `skipped`（不解析、不回内容）；同键候选跨条目只保留首次出现，
    避免勾选区里出现重复行。
    """
    result = CaptureParseResult()
    seen: set[str] = set()

    for clip in clips:
        clip_id = clip.get("id")
        if clip.get("user_id") != owner_id:
            result.skipped.append({"clip_id": clip_id, "reason": "not_owner"})
            continue

        kind = (clip.get("kind") or "text").lower()
        body = clip.get("body") or ""
        if kind == "link" and not body.strip():
            # 无正文的纯链接：不联网抓取、不猜地点，诚实要求用户贴正文。
            result.needs_paste.append({"clip_id": clip_id, "url": clip.get("url") or ""})
            continue

        parsed = _parse_clip_body(kind, body)
        for cand in parsed.candidates:
            key = cand.dedup_key or cand.name
            if key in seen:
                continue
            seen.add(key)
            result.candidates.append(
                {
                    "name": cand.name,
                    "stop_type": cand.stop_type,
                    "description": cand.description,
                    "estimated_cost": cand.estimated_cost,
                    "estimated_duration_minutes": cand.estimated_duration_minutes,
                    "source_clip_id": clip_id,
                    "dedup_key": key,
                }
            )

    return result


# ── 服务层（DB）────────────────────────────────────────────────


def _tag_source(data: CaptureClipIn) -> str:
    """标签取样文本：标题 + 正文（链接本身不参与分类，避免 host 里的英文词误判）。"""
    return " ".join(part for part in (data.title or "", data.body or "") if part)


async def create_clip(db: AsyncSession, user: User, data: CaptureClipIn) -> tuple[ContentClip, bool]:
    """收集一条内容（幂等）：返回 (条目, created)。

    - 幂等键见 `capture_dedup_key`；`(user_id, dedup_key)` 唯一约束是最终保证，
      这里先查后插减少冲突，再用保存点兜住并发下的 IntegrityError
      （撞键说明同一内容已被另一请求写入 → 返回既有行，`created=False`，不报错）。
    """
    dedup_key = capture_dedup_key(data.kind, data.url, data.body)
    normalized_url = normalize_capture_url(data.url or "") or None

    existing = await _find_by_key(db, user.id, dedup_key)
    if existing is not None:
        return existing, False

    clip = ContentClip(
        user_id=user.id,
        kind=data.kind,
        title=(data.title or "").strip() or None,
        body=(data.body or "").strip() or None,
        url=normalized_url,
        source_platform=data.source_platform or None,
        tags=classify_capture_tags(_tag_source(data)),
        dedup_key=dedup_key,
        imported_count=0,
    )
    try:
        async with db.begin_nested():  # 保存点：撞唯一约束不污染外层事务
            db.add(clip)
            await db.flush()
    except IntegrityError:
        existing = await _find_by_key(db, user.id, dedup_key)
        if existing is None:  # 理论上不可达（撞键必有一行）
            raise
        return existing, False
    return clip, True


async def _find_by_key(db: AsyncSession, user_id: str, dedup_key: str) -> ContentClip | None:
    stmt = select(ContentClip).where(
        ContentClip.user_id == user_id,
        ContentClip.dedup_key == dedup_key,
    )
    return (await db.execute(stmt)).scalars().first()


async def list_clips(
    db: AsyncSession,
    user: User,
    *,
    tag: str | None = None,
    offset: int = 0,
    limit: int = 50,
) -> dict:
    """本人收集箱（按 created_at 倒序），支持 tag 筛选与分页。

    tag 筛选用 Python 侧过滤：`tags` 是通用 JSON 列（非 JSONB），跨方言不做
    containment 查询；收集箱是**按用户隔离**的小数据集，先取本人行再筛足够。
    """
    stmt = (
        select(ContentClip)
        .where(ContentClip.user_id == user.id)
        .order_by(ContentClip.created_at.desc())
    )
    rows = list((await db.execute(stmt)).scalars().all())
    if tag:
        rows = [row for row in rows if tag in (row.tags or [])]
    total = len(rows)
    window = rows[offset : offset + limit]
    return {"items": window, "total": total}


async def delete_clip(db: AsyncSession, user: User, clip_id: str) -> bool:
    """删除本人条目：删除成功 True；他人 / 不存在 False（不报错，调用方转 404）。"""
    stmt = select(ContentClip).where(
        ContentClip.id == clip_id,
        ContentClip.user_id == user.id,
    )
    clip = (await db.execute(stmt)).scalars().first()
    if clip is None:
        return False
    await db.delete(clip)
    await db.flush()
    return True


async def parse_clips(db: AsyncSession, user: User, clip_ids: list[str]) -> CaptureParseResult:
    """把收集箱条目解析为候选（**只读**：不写库、不建行程、不联网、不改 imported_count）。

    - 不存在 / 他人的 id → `skipped`（`not_found` / `not_owner`），不泄露内容；
    - 解析逻辑见纯函数 `parse_clips_to_candidates`。
    """
    ordered_ids = list(dict.fromkeys(clip_ids))[:MAX_PARSE_CLIPS]
    if not ordered_ids:
        return CaptureParseResult()

    stmt = select(ContentClip).where(ContentClip.id.in_(ordered_ids))
    rows = {row.id: row for row in (await db.execute(stmt)).scalars().all()}

    clips = [
        {
            "id": row.id,
            "user_id": row.user_id,
            "kind": row.kind,
            "title": row.title,
            "body": row.body or "",
            "url": row.url,
        }
        for cid in ordered_ids
        if (row := rows.get(cid)) is not None
    ]
    result = parse_clips_to_candidates(clips, owner_id=user.id)

    # 库里根本没有的 id：按 not_found 报（放在 owner 判定之后，避免泄露「存在与否」以外的信息）
    for cid in ordered_ids:
        if cid not in rows:
            result.skipped.append({"clip_id": cid, "reason": "not_found"})
    return result

