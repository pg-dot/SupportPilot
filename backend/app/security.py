"""Who is making this request, and are they allowed to?"""

from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.db import DbSession
from app.models import User
from app.tokens import read_access_token

# Reads the "Authorization: Bearer <token>" header.
bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: DbSession,
) -> User:
    not_logged_in = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Not logged in",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise not_logged_in
    try:
        user_id = read_access_token(
            credentials.credentials, get_settings().jwt_secret.get_secret_value()
        )
    except jwt.InvalidTokenError:
        raise not_logged_in from None
    # Read the user every time, so a changed role takes effect immediately.
    user = db.get(User, user_id)
    if user is None:
        raise not_logged_in
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: str) -> Callable[[User], User]:
    """Make a check that lets only these roles through; everyone else gets 403."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
        return user

    return check
