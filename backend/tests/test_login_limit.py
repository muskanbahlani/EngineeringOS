import pytest
from conftest import PASSWORD
from sqlalchemy import select

from app.auth.limits import (
    MAX_PER_ACCOUNT,
    MAX_PER_ADDRESS,
    WINDOW_SECONDS,
    LoginLimiter,
    group_address,
)
from app.config import settings
from app.db.models import ProjectMember, User
from app.manage import create_demo


@pytest.fixture
def try_login(client):
    def _try_login(email, password, address="203.0.113.1"):
        return client.post(
            "/auth/login",
            data={"username": email, "password": password},
            headers={"X-Visitor-Address": address},
        )

    return _try_login


def test_guessing_is_stopped_even_with_the_right_password(make_user, try_login):
    make_user("a@example.com")
    for _ in range(MAX_PER_ACCOUNT):
        assert try_login("a@example.com", "wrong").status_code == 401

    response = try_login("a@example.com", PASSWORD)

    assert response.status_code == 429
    assert "15 minutes" in response.json()["detail"]
    assert 0 < int(response.headers["Retry-After"]) <= WINDOW_SECONDS


def test_a_stranger_cannot_lock_the_owner_out(make_user, try_login):
    make_user("a@example.com")
    for _ in range(MAX_PER_ACCOUNT + 1):
        try_login("a@example.com", "wrong", address="198.51.100.7")

    assert try_login("a@example.com", PASSWORD).status_code == 200


def test_an_unknown_email_is_limited_in_the_same_way(try_login):
    answers = [
        try_login("nobody@example.com", "wrong").status_code
        for _ in range(MAX_PER_ACCOUNT + 1)
    ]

    assert answers == [401] * MAX_PER_ACCOUNT + [429]


def test_a_good_login_forgets_the_mistakes(make_user, try_login):
    make_user("a@example.com")
    for _ in range(3):
        for _ in range(MAX_PER_ACCOUNT - 1):
            try_login("a@example.com", "wrong")
        assert try_login("a@example.com", PASSWORD).status_code == 200


def test_one_address_cannot_try_many_accounts():
    limiter = LoginLimiter()
    for number in range(MAX_PER_ADDRESS):
        assert limiter.start(f"{number}@example.com", "203.0.113.1") == 0
        # Logging in to their own account does not give them more tries.
        if limiter.start("own@example.com", "203.0.113.1") == 0:
            limiter.succeeded("own@example.com", "203.0.113.1")

    assert limiter.start("new@example.com", "203.0.113.1") > 0
    assert limiter.start("new@example.com", "203.0.113.2") == 0


def test_the_wait_ends_and_nothing_is_kept():
    now = 1000.0
    limiter = LoginLimiter(clock=lambda: now)
    for _ in range(MAX_PER_ACCOUNT):
        limiter.start("a@example.com", "203.0.113.1")
    now += 60
    assert limiter.start("a@example.com", "203.0.113.1") == WINDOW_SECONDS - 60

    now += WINDOW_SECONDS
    assert limiter.start("b@example.com", "203.0.113.2") == 0
    assert ("203.0.113.1",) not in limiter.tries
    assert limiter.start("a@example.com", "203.0.113.1") == 0


def test_group_address():
    assert group_address("203.0.113.1") == "203.0.113.1"
    assert group_address("2001:db8:1:2:aaaa::1") == group_address("2001:db8:1:2::9")
    assert group_address("2001:db8:1:2::1") != group_address("2001:db8:1:3::1")
    assert group_address("not an address") == "unknown"


def test_there_is_no_demo_login_by_default(client, db):
    create_demo(db)

    assert client.post("/auth/demo").status_code == 404


def test_a_demo_visitor_can_look_but_not_change(client, db, monkeypatch):
    monkeypatch.setattr(settings, "demo_email", "Demo@example.com")
    create_demo(db)
    create_demo(db)  # a second time must not fail

    token = client.post("/auth/demo").json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}
    projects = client.get("/projects", headers=headers).json()
    assert [(p["name"], p["role"]) for p in projects] == [
        ("Payment Platform V2", "viewer")
    ]
    path = f"/projects/{projects[0]['id']}"
    upload = client.post(
        f"{path}/documents", files={"file": ("a.txt", b"Some text")}, headers=headers
    )
    decision = client.post(
        f"{path}/decisions", json={"text": "abc", "source": "abc"}, headers=headers
    )
    assert upload.status_code == decision.status_code == 403


def test_a_demo_account_with_more_rights_is_refused(client, db, monkeypatch):
    monkeypatch.setattr(settings, "demo_email", "demo@example.com")
    create_demo(db)
    user = db.scalar(select(User).where(User.email == "demo@example.com"))
    db.scalar(
        select(ProjectMember).where(ProjectMember.user_id == user.id)
    ).role = "member"
    db.commit()

    assert client.post("/auth/demo").status_code == 403


def test_a_demo_lead_cannot_become_the_visitor(db, monkeypatch):
    monkeypatch.setattr(settings, "demo_email", "lead@example.com")

    with pytest.raises(SystemExit):
        create_demo(db)
