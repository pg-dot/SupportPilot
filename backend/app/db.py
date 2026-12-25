"""Database connection setup."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

engine = create_engine(
    get_settings().database_url.get_secret_value(),
    # Before using a pooled connection, check it is still alive.
    pool_pre_ping=True,
    # Give up after 3 seconds if Postgres does not answer.
    connect_args={"connect_timeout": 3},
)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    # One session per request; it is closed automatically when the request ends.
    with SessionLocal() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]
