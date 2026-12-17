"""
Database connection and session management
"""

import json
from typing import AsyncGenerator
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import NullPool
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Create async engine
engine_kwargs = {
    "echo": settings.DEBUG,
    # Never write bound values (password hashes, submitted code) to logs/errors
    "hide_parameters": True,
    "poolclass": NullPool if settings.DEBUG else None,
}
if not settings.DATABASE_URL.startswith("sqlite"):
    engine_kwargs.update({
        "pool_size": settings.DATABASE_POOL_SIZE,
        "max_overflow": settings.DATABASE_MAX_OVERFLOW,
    })

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Base class for models
Base = declarative_base()


async def init_db() -> None:
    """Initialize database connection and create tables"""
    try:
        # Import models so their tables are registered on Base.metadata
        import app.models  # noqa: F401

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            # create_all never alters existing tables: add new columns, then indexes
            await conn.run_sync(_add_missing_columns)
            await conn.run_sync(_create_missing_indexes)
            await conn.run_sync(_backfill_overall_score)
        logger.info("Database connection established successfully")
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}")
        raise


def _add_missing_columns(sync_conn) -> None:
    """Lightweight additive migration: ALTER TABLE ... ADD COLUMN for nullable new columns."""
    inspector = inspect(sync_conn)
    existing_tables = set(inspector.get_table_names())
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        present = {c["name"] for c in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in present or not column.nullable:
                continue
            col_type = column.type.compile(dialect=sync_conn.dialect)
            sync_conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {col_type}'))
            logger.info(f"Added column {table.name}.{column.name}")


def _backfill_overall_score(sync_conn) -> None:
    """Copy the score out of ai_feedback for reviews saved before the column existed."""
    rows = sync_conn.execute(text(
        "SELECT id, ai_feedback FROM code_reviews WHERE overall_score IS NULL AND ai_feedback IS NOT NULL"
    )).fetchall()
    for review_id, feedback in rows:
        try:
            data = json.loads(feedback) if isinstance(feedback, str) else feedback
            score = int(data["feedback"]["overall_score"])
        except (KeyError, TypeError, ValueError):
            continue
        sync_conn.execute(
            text("UPDATE code_reviews SET overall_score = :s WHERE id = :i"),
            {"s": max(0, min(100, score)), "i": review_id},
        )
    if rows:
        logger.info(f"Backfilled overall_score for {len(rows)} reviews")


def _create_missing_indexes(sync_conn) -> None:
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            index.create(sync_conn, checkfirst=True)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to get database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except SQLAlchemyError as e:
            await session.rollback()
            # Type only: DB error text can contain SQL and parameter values
            logger.error("Database session error: %s", type(e).__name__)
            raise
        except BaseException:
            # Request errors (validation, HTTP 4xx) propagate through here too: roll back,
            # but don't log them as database errors (their text can hold user input)
            await session.rollback()
            raise
        finally:
            await session.close()


async def close_db() -> None:
    """Close database connections"""
    await engine.dispose()
    logger.info("Database connections closed")


# Database health check
async def check_db_health() -> bool:
    """Check if database is healthy"""
    try:
        async with engine.begin() as conn:
            await conn.run_sync(lambda _: None)
        return True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False
