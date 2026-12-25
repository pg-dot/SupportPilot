"""App settings, read from environment variables (never hardcoded)."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Example: postgresql+psycopg://user:password@db:5432/supportpilot
    # SecretStr hides the value when printed or logged: it shows '**********'.
    database_url: SecretStr
    # Self-registered customers join this tenant (we have one shop for now).
    default_tenant_id: str = "shopkart"
    # Signs access tokens. The app refuses to start if it is shorter than 32 characters.
    jwt_secret: SecretStr = Field(min_length=32)


@lru_cache
def get_settings() -> Settings:
    # Read the environment once and reuse the same Settings object.
    return Settings()
