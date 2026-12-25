import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from tests.conftest import PASSWORD

LoginAs = Callable[..., TestClient]
ASHA = {"email": "asha@example.com", "password": PASSWORD}


def test_register_makes_a_customer_and_hides_the_password(client: TestClient) -> None:
    reply = client.post("/auth/register", json={**ASHA, "email": " Asha@Example.com "})
    assert reply.status_code == 201
    assert reply.json().keys() == {"id", "email", "role"}
    assert reply.json()["email"] == "asha@example.com"
    assert reply.json()["role"] == "customer"


def test_register_refuses_duplicates_and_chosen_roles(client: TestClient) -> None:
    client.post("/auth/register", json=ASHA)
    assert client.post("/auth/register", json=ASHA).status_code == 409
    admin = {"email": "x@example.com", "password": PASSWORD, "role": "admin"}
    assert client.post("/auth/register", json=admin).status_code == 422


def test_validation_error_does_not_repeat_the_password(client: TestClient) -> None:
    reply = client.post("/auth/register", json={"email": "a@example.com", "password": "s3cret"})
    assert reply.status_code == 422
    assert "s3cret" not in reply.text


def test_wrong_email_and_wrong_password_look_the_same(client: TestClient) -> None:
    client.post("/auth/register", json=ASHA)
    wrong_password = client.post("/auth/login", json={**ASHA, "password": "wrong-pass"})
    wrong_email = client.post("/auth/login", json={**ASHA, "email": "no@example.com"})
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json() == wrong_email.json()


def test_me(client: TestClient, login_as: LoginAs) -> None:
    assert client.get("/auth/me").status_code == 401
    assert login_as("asha@example.com").get("/auth/me").json()["email"] == "asha@example.com"


@pytest.mark.parametrize(
    ("changes", "secret", "algorithm"),
    [
        ({"exp": datetime.now(UTC) - timedelta(minutes=1)}, None, "HS256"),
        ({"iss": "someone-else"}, None, "HS256"),
        ({"aud": "another-api"}, None, "HS256"),
        ({"sub": str(uuid.uuid4())}, None, "HS256"),  # user does not exist
        ({"sub": "not-a-uuid"}, None, "HS256"),
        ({"exp": None}, None, "HS256"),  # None = leave this claim out
        ({}, "a-wrong-secret-that-is-long-enough", "HS256"),
        ({}, None, "HS512"),
        ({}, "", "none"),
    ],
    ids=[
        "expired", "issuer", "audience", "unknown-user", "bad-sub",
        "no-expiry", "secret", "other-algorithm", "unsigned",
    ],
)  # fmt: skip
def test_bad_tokens_are_refused(
    login_as: LoginAs, changes: dict[str, Any], secret: str | None, algorithm: str
) -> None:
    from app.config import get_settings

    asha = login_as("asha@example.com")
    real = str(asha.headers["Authorization"]).removeprefix("Bearer ")
    claims = {**jwt.decode(real, options={"verify_signature": False}), **changes}
    claims = {name: value for name, value in claims.items() if value is not None}
    key = get_settings().jwt_secret.get_secret_value() if secret is None else secret
    bad = jwt.encode(claims, key, algorithm=algorithm)
    reply = asha.get("/auth/me", headers={"Authorization": f"Bearer {bad}"})
    assert reply.status_code == 401


def test_refresh_cookie_flags_and_hashed_storage(client: TestClient) -> None:
    from app.db import SessionLocal
    from app.models import RefreshToken

    client.post("/auth/register", json=ASHA)
    cookie = client.post("/auth/login", json=ASHA).headers["set-cookie"].lower()
    for flag in ("httponly", "secure", "samesite=strict", "path=/auth"):
        assert flag in cookie
    with SessionLocal() as db:
        saved = db.scalars(select(RefreshToken)).one()
    assert saved.token_hash != client.cookies["refresh_token"]


def test_reused_refresh_token_cancels_all_tokens(
    login_as: LoginAs, new_client: Callable[[], TestClient]
) -> None:
    asha = login_as("asha@example.com")
    old = asha.cookies["refresh_token"]
    assert asha.post("/auth/refresh").status_code == 200
    assert asha.cookies["refresh_token"] != old

    thief = new_client()
    reply = thief.post("/auth/refresh", headers={"Cookie": f"refresh_token={old}"})
    assert reply.status_code == 401
    # Asha's newer token is cancelled too, so she must log in again.
    assert asha.post("/auth/refresh").status_code == 401


def test_same_refresh_token_at_the_same_moment_works_once(
    login_as: LoginAs, new_client: Callable[[], TestClient]
) -> None:
    token = login_as("asha@example.com").cookies["refresh_token"]

    def use(_: int) -> int:
        headers = {"Cookie": f"refresh_token={token}"}
        reply = new_client().post("/auth/refresh", headers=headers)
        return int(reply.status_code)

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(use, range(4))) == [200, 401, 401, 401]


def test_logout_and_expiry_stop_refresh(
    login_as: LoginAs, new_client: Callable[[], TestClient]
) -> None:
    from app.db import SessionLocal
    from app.models import RefreshToken

    asha = login_as("asha@example.com")
    token = asha.cookies["refresh_token"]
    assert asha.post("/auth/logout").status_code == 204
    assert "refresh_token" not in asha.cookies
    reply = new_client().post("/auth/refresh", headers={"Cookie": f"refresh_token={token}"})
    assert reply.status_code == 401

    ravi = login_as("ravi@example.com")
    with SessionLocal() as db:
        db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC)))
        db.commit()
    assert ravi.post("/auth/refresh").status_code == 401
