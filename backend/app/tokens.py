"""Access tokens (JWT, 15 minutes) and refresh tokens (random text, 7 days)."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
ISSUER = "supportpilot"
AUDIENCE = "supportpilot-api"
ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME = timedelta(days=7)


def create_access_token(user_id: uuid.UUID, secret: str) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),  # whose token it is
        "iss": ISSUER,  # who made it
        "aud": AUDIENCE,  # who it is meant for
        "iat": now,  # when it was made
        "exp": now + ACCESS_TOKEN_LIFETIME,  # when it stops working
    }
    # Anyone can read these claims, so never put a password or secret in them.
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_access_token(token: str, secret: str) -> uuid.UUID:
    """Return the user id, or raise jwt.InvalidTokenError if anything is wrong."""
    claims = jwt.decode(
        token,
        secret,
        # Pinned: we never trust the algorithm named inside the token itself.
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={"require": ["sub", "iss", "aud", "iat", "exp"]},
    )
    try:
        return uuid.UUID(claims["sub"])
    except ValueError:
        raise jwt.InvalidTokenError("sub is not a user id") from None


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    # A fast hash is fine here: the token is long and random, so it can't be guessed
    # the way a human password can.
    return hashlib.sha256(token.encode()).hexdigest()
