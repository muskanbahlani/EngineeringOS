"""Password hashing and login tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.config import settings

ALGORITHM = "HS256"
password_hasher = PasswordHash.recommended()
# Checked when the email is unknown, so that a wrong email takes as long as a
# wrong password. Otherwise the timing would show which emails have an account.
UNKNOWN_USER_HASH = password_hasher.hash("no user has this password")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def password_is_correct(password: str, password_hash: str | None) -> bool:
    matches = password_hasher.verify(password, password_hash or UNKNOWN_USER_HASH)
    return matches and password_hash is not None


def create_access_token(user_id: int) -> str:
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at}, settings.secret_key, ALGORITHM
    )


def read_access_token(token: str) -> int | None:
    """Return the user ID, or None if the token is fake, changed or too old."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
