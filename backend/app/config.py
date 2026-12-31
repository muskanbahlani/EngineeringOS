"""Settings. They come from environment variables, never from the code."""

import secrets
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    # Used to sign login tokens. Anyone who knows it can pretend to be any user.
    secret_key: str = Field(default="", validate_default=True)
    access_token_minutes: int = 60

    # Visitors can use this account without a password. Empty means no demo.
    demo_email: str = ""

    # Read-only keys. SecretStr hides the value if someone prints the settings.
    jira_site: str = ""
    jira_email: str = ""
    jira_api_token: SecretStr = SecretStr("")
    github_token: SecretStr = SecretStr("")
    slack_bot_token: SecretStr = SecretStr("")  # optional

    # The only key that can change something: it creates a Jira task after a lead has
    # approved it. Keep it apart from the read-only Jira key.
    jira_write_token: SecretStr = SecretStr("")

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # The most questions one user can ask in 24 hours. It stops surprise costs.
    daily_questions: int = Field(default=50, ge=0)
    # The most AI calls of all users together in 24 hours. One question needs about 3.
    # On our free Gemini key, the limit ran out after about 495 calls in a day.
    daily_ai_calls: int = Field(default=400, ge=0)

    # The container that turns text into numbers, for the document search.
    embeddings_url: str = "http://embeddings:8080"

    # Decides when a new day starts, for example to know if a task is overdue.
    time_zone: str = "UTC"

    @field_validator("secret_key")
    @classmethod
    def check_secret_key(cls, value: str) -> str:
        if not value:
            # Safe, but everyone is logged out when the backend restarts.
            return secrets.token_urlsafe(48)
        if len(value) < 32:
            raise ValueError("SECRET_KEY must have at least 32 characters")
        return value

    @field_validator("time_zone")
    @classmethod
    def check_time_zone(cls, value: str) -> str:
        ZoneInfo(value)  # stops the app at the start if the name is wrong
        return value


settings = Settings()
