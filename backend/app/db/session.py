"""Veritabanı motoru, bağlantı havuzu ve FastAPI session bağımlılığı."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def build_engine(database_url: str | None = None) -> Engine:
    """Verilen URL için bağlantı havuzlu SQLAlchemy 2.0 motoru oluşturur."""
    settings = get_settings()
    url = database_url or settings.sqlalchemy_database_url
    kwargs: dict[str, Any] = {
        "echo": settings.app_debug,
        "future": True,
    }
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = 1800
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
    return create_engine(url, **kwargs)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Önbellekli uygulama veritabanı motorunu döndürür."""
    return build_engine()


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Parametreli ORM oturumu üreten fabrikayı döndürür."""
    target_engine = engine or get_engine()
    return sessionmaker(
        bind=target_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """Her istek için izole SQLAlchemy oturumu sağlar ve güvenle kapatır."""
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    finally:
        db.close()
