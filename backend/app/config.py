"""Settings. They come from environment variables, never from the code."""

import secrets

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    # Used to sign login tokens. Anyone who knows it can pretend to be any user.
    secret_key: str = Field(default="", validate_default=True)
    access_token_minutes: int = 60

    @field_validator("secret_key")
    @classmethod
    def check_secret_key(cls, value: str) -> str:
        if not value:
            # Safe, but everyone is logged out when the backend restarts.
            return secrets.token_urlsafe(48)
        if len(value) < 32:
            raise ValueError("SECRET_KEY must have at least 32 characters")
        return value


settings = Settings()
