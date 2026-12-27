"""Alembic 1.14.0 şema sürümleme ortam yapılandırması."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool, text

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401 — tüm modellerin metadata'ya kaydı

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Öncelikle alembic -x url=... varsa onu, yoksa Settings (.env) URL'sini kullanır."""
    x_args = context.get_x_argument(as_dictionary=True)
    if "url" in x_args and x_args["url"]:
        return x_args["url"]
    return get_settings().sqlalchemy_database_url


def widen_version_table(connection: Connection) -> None:
    """Alembic sürüm sütunu varsayılan 32 karakterdir; bu projedeki uzun göç adları MySQL'e sığmaz."""
    if connection.dialect.name not in ("mysql", "mariadb"):
        return
    connection.execute(
        text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(128) NOT NULL PRIMARY KEY)")
    )
    connection.execute(text("ALTER TABLE alembic_version MODIFY version_num VARCHAR(128) NOT NULL"))
    connection.commit()


def run_migrations_offline() -> None:
    """Çevrimdışı SQL migration çıktısı üretir."""
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Canlı veritabanı bağlantısı üzerinden migration uygular."""
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_database_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        widen_version_table(connection)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
