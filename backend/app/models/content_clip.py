"""内容级灵感收集箱模型（inspiration-capture：Mindtrip 式「先囤后规划」）。

与 `FavoriteSpot`（地点级收集箱）**并存但语义不同**：
- `favorite_spots` 的一行是「一个可排程的站点」（有 stop_type / 坐标 / 时长），会进
  「一键成路线」；
- `content_clips` 的一行是「一段还没解析的素材」（链接 / 正文 / 标签），**不可排程**，
  只能一次性解析成候选后由用户勾选。
混表会让 `favorite_spots` 的 `(user_id, name_key)` 唯一约束失去意义（同名内容互相挤掉），
也会污染排程输入，故独立建表。

幂等：`UniqueConstraint(user_id, dedup_key)`——同一用户重复收集同一内容不产生第二行
（服务层返回 `created=False`）。
"""
from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _uuid() -> str:
    return str(uuid4())


class ContentClip(Base):
    """一条内容级收集（链接 / 文本片段 / 笔记）。

    - `tags` 是**规则词表**产出的标签（零 LLM），最多 3 个，无命中时 `["uncategorized"]`；
      LLM 分类会编造标签污染筛选，明确不做。
    - `imported_count` 只在用户把解析候选真正并入行程后由前端回写，`parse` 不改它。
    - 外部内容一律按数据字段处理（schema 白名单），绝不进提示词/指令通道。
    """

    __tablename__ = "content_clips"
    __table_args__ = (
        UniqueConstraint("user_id", "dedup_key", name="uq_content_clips_user_dedup"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # link / text / note
    kind: Mapped[str] = mapped_column(String(10), default="text", nullable=False)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)  # ≤4000（schema 校验）
    # 归一化后的链接（去 utm_*/fbclid/gclid、去尾斜杠、host 小写）；≤1000
    url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_platform: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    # 幂等键：`url:<归一化URL>` 或 `body:<sha256前16位>`。
    # 长度 1100 = url 上限 1000 + `url:` 前缀，避免截断导致「不同链接撞同一键」。
    dedup_key: Mapped[str] = mapped_column(String(1100), nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # Python 侧 default（每次插入取当前时刻，微秒区分，供倒序分页）+ SQL 兜底
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(), server_default=func.now()
    )
