"""add trips.settings (trip-feature-toggle)

Revision ID: e5b8d1c4a2f7
Revises: c4a7e2f9b1d3
Create Date: 2026-11-28 11:10:00.000000

按行程的模块开关：`trips.settings` 可空 JSON（白名单四键
`expenses/bookings/collab/story`）。NULL 或缺键 = 全部默认开启，因此**不做事后
回填**——老行程天然「全开」，加新键也无需再迁移。

防御式幂等（仓库既有约定，见 `c7a9d1e2b3f4` / `f9e8d7c6b5a4` / `c4a7e2f9b1d3`）：
`Base.metadata.create_all` 可能已按新模型建表（conftest / 新库初始化），此时列已存在，
本迁移只跳过、绝不重复 add_column；downgrade 同样先查列再删，可重复执行。
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'e5b8d1c4a2f7'
down_revision: str | None = 'c4a7e2f9b1d3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "trips"
COLUMN = "settings"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    # 表都不存在 → create_all 会按新模型建（含本列），无需在此建表
    if not inspector.has_table(TABLE):
        return
    columns = {c["name"] for c in inspector.get_columns(TABLE)}
    if COLUMN not in columns:
        op.add_column(TABLE, sa.Column(COLUMN, sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table(TABLE):
        return
    columns = {c["name"] for c in inspector.get_columns(TABLE)}
    if COLUMN in columns:
        op.drop_column(TABLE, COLUMN)
