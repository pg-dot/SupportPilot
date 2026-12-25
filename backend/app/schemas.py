"""Shapes of the JSON that comes in and goes out of the API (Pydantic)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterIn(BaseModel):
    # forbid: extra fields such as "role": "admin" are rejected, not silently ignored.
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=320)
    # Max length stops someone sending a 10 MB "password" to make hashing slow.
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        value = value.strip().lower()
        local, sep, domain = value.partition("@")
        if not sep or not local or "." not in domain or " " in value:
            raise ValueError("not a valid email address")
        return value


class UserOut(BaseModel):
    # Lets Pydantic read the fields straight from a SQLAlchemy User object.
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=320)
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        # Emails are stored in lowercase, so search in lowercase too.
        return value.strip().lower()


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 (not a password)


class TicketIn(BaseModel):
    # Spaces at the ends are removed first, so a subject of only spaces is refused.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("subject", "body")
    @classmethod
    def no_null_characters(cls, value: str) -> str:
        # Postgres text columns cannot store this character.
        if "\x00" in value:
            raise ValueError("contains an invalid character")
        return value


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject: str
    body: str
    category: str | None
    priority: str | None
    status: str
    created_at: datetime
