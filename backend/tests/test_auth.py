from datetime import UTC, datetime, timedelta

import jwt
import pytest
from conftest import PASSWORD
from pydantic import ValidationError

from app.auth.security import ALGORITHM
from app.config import Settings, settings


def test_login_then_me(client, make_user, login):
    user = make_user("a@example.com")

    response = client.get("/auth/me", headers=login(user))

    assert response.status_code == 200
    assert response.json() == {"id": user.id, "email": "a@example.com"}


def test_login_ignores_capital_letters_in_email(client, make_user):
    make_user("a@example.com")

    response = client.post(
        "/auth/login", data={"username": " A@Example.com ", "password": PASSWORD}
    )

    assert response.status_code == 200


def test_wrong_password_and_unknown_email_get_the_same_answer(client, make_user):
    make_user("a@example.com")

    wrong_password = client.post(
        "/auth/login", data={"username": "a@example.com", "password": "wrong"}
    )
    unknown_email = client.post(
        "/auth/login", data={"username": "nobody@example.com", "password": PASSWORD}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_password_is_not_stored_as_plain_text(make_user):
    user = make_user("a@example.com")

    assert PASSWORD not in user.password_hash
    assert user.password_hash.startswith("$argon2")


def make_token(user_id, key=None, minutes=5):
    expires_at = datetime.now(UTC) + timedelta(minutes=minutes)
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at}, key or settings.secret_key, ALGORITHM
    )


@pytest.mark.parametrize(
    "changes",
    [{"minutes": -1}, {"key": "a-different-key-that-an-attacker-made-up"}],
    ids=["expired", "signed with another key"],
)
def test_bad_token_is_refused(client, make_user, changes):
    user = make_user("a@example.com")
    good = {"Authorization": f"Bearer {make_token(user.id)}"}
    bad = {"Authorization": f"Bearer {make_token(user.id, **changes)}"}

    assert client.get("/auth/me", headers=good).status_code == 200
    assert client.get("/auth/me", headers=bad).status_code == 401


def test_token_of_a_deleted_user_is_refused(client, db, make_user, login):
    user = make_user("a@example.com")
    headers = login(user)
    db.delete(user)
    db.commit()

    assert client.get("/auth/me", headers=headers).status_code == 401


def test_short_secret_key_is_refused():
    with pytest.raises(ValidationError):
        Settings(secret_key="short")


def test_missing_secret_key_becomes_random():
    first, second = Settings(secret_key=""), Settings(secret_key="")

    assert len(first.secret_key) >= 32
    assert first.secret_key != second.secret_key
