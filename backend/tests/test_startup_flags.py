"""启动期 schema 引导开关（``AUTO_CREATE_ALL``）回归测试。

背景：生产把 alembic 当作**唯一**的 schema 演进路径（迁移由 deploy/deploy.sh 在
切流量前跑），但后端启动曾按模型 ``create_all``。两者并存会让「迁移记录」和
「实际表结构」两个事实源互相打架。本文件锁住新开关的语义：

- ``AUTO_CREATE_ALL=false`` → 启动只做一次连接校验，**一行表都不建**；
- ``AUTO_CREATE_ALL=true``  → 保持原行为，按模型建表（本地/CI 便利）。

断言方式：每个用例都新建一个**真正的空库**（public schema 里 0 张表），
跑完再去 ``information_schema`` 数表，而不是靠日志/返回值猜。
"""
from __future__ import annotations

import re
import uuid
from collections.abc import AsyncGenerator

# 必须在建表前导入：保证 Base.metadata 里注册了全部模型（否则 create_all 建不全）
import app.models  # noqa: F401
import asyncpg
import pytest
import pytest_asyncio
from conftest import TEST_DSN, _admin_dsn, _asyncpg_dsn
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from app.common.config import Settings, settings
from app.core.database import bootstrap_schema

_TABLE_SQL = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"


def _swap_db_name(dsn: str, db_name: str) -> str:
    return re.sub(r"/[^/]+$", f"/{db_name}", dsn)


@pytest_asyncio.fixture
async def blank_db_dsn() -> AsyncGenerator[str]:
    """建一个空库（无任何表），用完删掉。"""
    db_name = f"test_bootstrap_{uuid.uuid4().hex[:8]}"
    admin = _asyncpg_dsn(_admin_dsn())

    conn = await asyncpg.connect(admin)
    try:
        await conn.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        await conn.close()

    try:
        yield _swap_db_name(TEST_DSN, db_name)
    finally:
        conn = await asyncpg.connect(admin)
        try:
            await conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        finally:
            await conn.close()


async def _public_tables(engine: AsyncEngine) -> set[str]:
    async with engine.connect() as conn:
        rows = await conn.execute(text(_TABLE_SQL))
        return {row[0] for row in rows}


def test_auto_create_all_defaults_to_true() -> None:
    """默认 true：不改本地开发/CI 的既有行为（空库自动建表）。"""
    field = Settings.model_fields["AUTO_CREATE_ALL"]
    assert field.default is True


async def test_auto_create_all_false_creates_no_table(
    blank_db_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """关掉开关后启动不建表：空库跑完仍是 0 张表，动作是 verified。"""
    monkeypatch.setattr(settings, "AUTO_CREATE_ALL", False)
    engine = create_async_engine(blank_db_dsn, poolclass=NullPool)
    try:
        action = await bootstrap_schema(engine)
        tables = await _public_tables(engine)
    finally:
        await engine.dispose()

    assert action == "verified"
    # 关键断言：不是「表建了但没提交」，而是 information_schema 里压根没有表
    assert tables == set()


async def test_auto_create_all_true_creates_tables(
    blank_db_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """开着开关时按原行为建表：核心业务表都要在。"""
    monkeypatch.setattr(settings, "AUTO_CREATE_ALL", True)
    engine = create_async_engine(blank_db_dsn, poolclass=NullPool)
    try:
        action = await bootstrap_schema(engine)
        tables = await _public_tables(engine)
    finally:
        await engine.dispose()

    assert action == "created"
    assert {"users", "trips", "trip_days", "stops"} <= tables
