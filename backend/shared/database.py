"""Async SQLAlchemy 2.0 engine, declarative Base, and explicit transaction Unit-of-Work helper."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for 3NF PostgreSQL models."""


class DatabaseManager:
    """Manages async DB connections and atomic transaction scopes."""

    def __init__(self, database_url: str, *, echo: bool = False) -> None:
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            echo=echo,
            pool_pre_ping=True,
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield a read/query session (caller controls commits)."""
        async with self.session_factory() as sess:
            yield sess

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """Yield an atomic transactional session; auto-commits on success or rolls back on error."""
        async with self.session_factory() as sess, sess.begin():
            yield sess

    async def ping(self) -> bool:
        """Verify database connectivity for /ready probes."""
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    async def dispose(self) -> None:
        """Close connection pool cleanly on shutdown."""
        await self.engine.dispose()
