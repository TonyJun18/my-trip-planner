"""add content_clips (inspiration-capture)

Revision ID: c4a7e2f9b1d3
Revises: b2c3d4e5f6a8
Create Date: 2026-11-28 09:30:00.000000

内容级灵感收集箱：`content_clips` 表 + `uq_content_clips_user_dedup` 唯一约束
（幂等去重：同用户同内容只一行）+ `ix_content_clips_user_id` 索引（列表/删除按
owner 过滤）。

防御式幂等（仓库既有约定，见 `f9e8d7c6b5a4` / `c2d4e6f8a0b2` 事故）：
`Base.metadata.create_all` 可能先行建表（conftest / 新库初始化），此时本迁移
只补缺失索引，绝不重复建表；downgrade 同样先查表再删。
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'c4a7e2f9b1d3'
down_revision: str | None = 'b2c3d4e5f6a8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "content_clips"
INDEX_USER = "ix_content_clips_user_id"
UNIQUE_DEDUP = "uq_content_clips_user_dedup"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table(TABLE):
        op.create_table(
            TABLE,
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column(
                "user_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("kind", sa.String(length=10), nullable=False, server_default="text"),
            sa.Column("title", sa.String(length=200), nullable=True),
            sa.Column("body", sa.Text(), nullable=True),
            sa.Column("url", sa.String(length=1000), nullable=True),
            sa.Column("source_platform", sa.String(length=20), nullable=True),
            sa.Column("tags", sa.JSON(), nullable=False),
            sa.Column("dedup_key", sa.String(length=1100), nullable=False),
            sa.Column(
                "imported_count", sa.Integer(), nullable=False, server_default="0"
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.UniqueConstraint("user_id", "dedup_key", name=UNIQUE_DEDUP),
        )

    # 索引单独查后建：create_all 先建表时索引通常已存在（Column(index=True)）
    existing_indexes = {ix["name"] for ix in inspector.get_indexes(TABLE)}
    if INDEX_USER not in existing_indexes:
        op.create_index(INDEX_USER, TABLE, ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table(TABLE):
        return
    existing_indexes = {ix["name"] for ix in inspector.get_indexes(TABLE)}
    if INDEX_USER in existing_indexes:
        op.drop_index(INDEX_USER, table_name=TABLE)
    op.drop_table(TABLE)
