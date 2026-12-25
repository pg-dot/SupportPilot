"""Shared test setup: a real, throwaway Postgres in Docker (never the dev database)."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer

PASSWORD = "test-pass-123"


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    with PostgresContainer("pgvector/pgvector:pg18", driver="psycopg") as postgres:
        # Set these before importing the app, because it reads them on import.
        os.environ["DATABASE_URL"] = postgres.get_connection_url()
        os.environ["JWT_SECRET"] = "only-for-tests-" * 3
        command.upgrade(Config(Path(__file__).parent.parent / "alembic.ini"), "head")
        yield
        from app.db import engine

        engine.dispose()


@pytest.fixture(autouse=True)
def empty_tables(database: None) -> None:
    from sqlalchemy import text

    from app.db import engine

    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users, refresh_tokens, tickets"))


@pytest.fixture
def new_client() -> Callable[[], TestClient]:
    """Each client is a separate browser with its own cookies."""
    from app.main import app

    # https, because the refresh cookie is Secure.
    return lambda: TestClient(app, base_url="https://testserver")


@pytest.fixture
def client(new_client: Callable[[], TestClient]) -> TestClient:
    return new_client()


@pytest.fixture
def login_as(new_client: Callable[[], TestClient]) -> Callable[..., TestClient]:
    """Register a user, set the role, log in, and return their client."""

    def _login(email: str, role: str = "customer", tenant_id: str = "shopkart") -> TestClient:
        from sqlalchemy import update

        from app.db import SessionLocal
        from app.models import User

        client = new_client()
        credentials = {"email": email, "password": PASSWORD}
        assert client.post("/auth/register", json=credentials).status_code == 201
        with SessionLocal() as db:
            db.execute(
                update(User).where(User.email == email).values(role=role, tenant_id=tenant_id)
            )
            db.commit()
        token = client.post("/auth/login", json=credentials).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        return client

    return _login
