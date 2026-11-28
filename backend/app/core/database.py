"""SQLAlchemy 异步引擎与会话管理（PostgreSQL/asyncpg）。"""
from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.common.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL or "",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=settings.DEBUG,
    # asyncpg 默认不缓存 prepared statements，避免语句不一致异常
    connect_args={"statement_cache_size": 0},
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncGenerator[AsyncSession]:
    """FastAPI 依赖：请求级会话。"""
    async with SessionLocal() as session:
        # 行程修改工具（trip_edit_tool）预览轮要求 db 有 session_factory
        # 开独立事务（预览应用在副本上，绝不污染请求级事务）。
        session.session_factory = SessionLocal  # type: ignore[attr-defined]
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """开发环境快速建表（生产使用 Alembic 迁移）。"""
    from app.models.base import Base

    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("数据库表结构已就绪 (create_all)")


async def verify_db_connection(target_engine: AsyncEngine | None = None) -> None:
    """只校验连接可用，不碰 schema（``AUTO_CREATE_ALL=false`` 时的启动动作）。"""
    eng = target_engine or engine
    async with eng.connect() as conn:
        await conn.execute(text("SELECT 1"))
    logger.info("数据库连接可用（未执行 create_all，schema 交由 alembic 演进）")


async def bootstrap_schema(target_engine: AsyncEngine | None = None) -> str:
    """启动期 schema 引导：按 ``AUTO_CREATE_ALL`` 决定建表还是仅校验连接。

    返回实际执行的动作（``"created"`` / ``"verified"``），供启动日志与测试断言。
    生产必须 ``AUTO_CREATE_ALL=false``：alembic 是唯一的 schema 演进路径，
    create_all 与它并存会让「迁移记录」和「实际表结构」两个事实源互相打架。
    连不上数据库时这里直接抛错 → 启动失败，避免带着坏库对外提供服务。
    """
    if settings.AUTO_CREATE_ALL:
        if not settings.is_dev:
            logger.warning(
                "AUTO_CREATE_ALL=true 但 ENV=%s（非 dev）：正在按模型 create_all；"
                "生产环境应设 AUTO_CREATE_ALL=false 并只用 alembic 演进 schema",
                settings.ENV,
            )
        await init_db(target_engine)
        return "created"

    await verify_db_connection(target_engine)
    return "verified"
