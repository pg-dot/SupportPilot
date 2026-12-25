"""Alembic runs this file for every migration command."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Alembic compares this (our Python models) with the real database
# when we run "alembic revision --autogenerate".
target_metadata = Base.metadata


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url.get_secret_value())
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,  # also notice changed column types
        )
        # Each migration runs inside one transaction: all of it, or nothing.
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
