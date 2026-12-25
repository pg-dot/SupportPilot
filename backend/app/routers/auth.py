"""Register, login, refresh, logout and "who am I"."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response, status
from psycopg.errors import UniqueViolation
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import DbSession
from app.models import RefreshToken, User
from app.passwords import DUMMY_HASH, hash_password, verify_password
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import CurrentUser
from app.tokens import (
    REFRESH_TOKEN_LIFETIME,
    create_access_token,
    hash_refresh_token,
    new_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_NAME = "refresh_token"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def register(body: RegisterIn, db: DbSession) -> User:
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        role="customer",  # nobody can make themselves an agent or admin
        tenant_id=get_settings().default_tenant_id,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # We let the database's unique rule decide, instead of checking first.
        # Two requests at the same moment can't both pass this check.
        if (
            isinstance(exc.orig, UniqueViolation)
            and exc.orig.diag.constraint_name == "uq_users_email"
        ):
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from None
        raise
    db.refresh(user)
    return user


def issue_tokens(user_id: uuid.UUID, db: Session, response: Response) -> TokenOut:
    """Save a new refresh token, put it in the cookie, and return an access token."""
    refresh_token = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=datetime.now(UTC) + REFRESH_TOKEN_LIFETIME,
        )
    )
    db.commit()
    response.set_cookie(
        COOKIE_NAME,
        refresh_token,
        max_age=int(REFRESH_TOKEN_LIFETIME.total_seconds()),
        path="/auth",  # the browser sends it only to /auth/... addresses
        httponly=True,  # JavaScript can't read it
        secure=True,  # only over HTTPS (browsers also allow localhost)
        samesite="strict",  # other websites can't make the browser send it
    )
    secret = get_settings().jwt_secret.get_secret_value()
    return TokenOut(access_token=create_access_token(user_id, secret))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: DbSession, response: Response) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email))
    # Always check a hash, even when the user does not exist.
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        # Same reply for a wrong email and a wrong password.
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return issue_tokens(user.id, db, response)


@router.post("/refresh", response_model=TokenOut)
def refresh(db: DbSession, response: Response, token: RefreshCookie = None) -> TokenOut:
    """Swap a refresh token for a new pair. Each refresh token works only once."""
    please_log_in = HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in again")
    if token is None:
        raise please_log_in
    now = datetime.now(UTC)
    # FOR UPDATE locks the row, so two requests with the same token can't both succeed.
    saved = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(token))
        .with_for_update()
    )
    if saved is None or saved.expires_at <= now:
        raise please_log_in
    if saved.revoked_at is not None:
        # An already used token came back: someone may have stolen a copy.
        # We can't tell who is the thief, so cancel all of this user's tokens.
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == saved.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise please_log_in
    saved.revoked_at = now
    # issue_tokens commits, so the old token ends and the new one starts together.
    return issue_tokens(saved.user_id, db, response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(db: DbSession, response: Response, token: RefreshCookie = None) -> None:
    if token is not None:
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.token_hash == hash_refresh_token(token),
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
        db.commit()
    response.delete_cookie(COOKIE_NAME, path="/auth", httponly=True, secure=True, samesite="strict")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
