"""Database engine and session management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from ..core.settings import Settings
from .models import Base


@dataclass(slots=True)
class DatabaseSessionManager:
    """Owns the SQLAlchemy engine and provides transaction-safe sessions."""

    database_url: str
    echo: bool = False
    engine_kwargs: dict[str, Any] = field(default_factory=dict)
    engine: Engine = field(init=False, repr=False)
    session_factory: sessionmaker[Session] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.engine: Engine = create_engine(
            self.database_url,
            echo=self.echo,
            future=True,
            **self.engine_kwargs,
        )
        if self.engine.dialect.name == "sqlite":
            event.listen(self.engine, "connect", _enable_sqlite_foreign_keys)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a session and commit or roll back atomically."""

        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def create_schema(self) -> None:
        Base.metadata.create_all(self.engine)

    def drop_schema(self) -> None:
        Base.metadata.drop_all(self.engine)

    def dispose(self) -> None:
        self.engine.dispose()


def build_session_manager(
    settings: Settings | None = None,
    *,
    echo: bool = False,
    engine_kwargs: dict[str, Any] | None = None,
) -> DatabaseSessionManager:
    """Create a session manager from application settings."""

    resolved_settings = settings or Settings()
    return DatabaseSessionManager(
        database_url=resolved_settings.database_url,
        echo=echo,
        engine_kwargs=engine_kwargs or {},
    )


def _enable_sqlite_foreign_keys(dbapi_connection, _) -> None:
    """Enable foreign-key enforcement for SQLite connections."""

    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
