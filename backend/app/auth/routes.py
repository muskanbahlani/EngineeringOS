from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.auth.limits import group_address, login_limiter
from app.auth.security import create_access_token, password_is_correct
from app.config import settings
from app.db.models import ProjectMember, User
from app.db.session import DbSession

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


def visitor_address(
    request: Request, x_visitor_address: Annotated[str | None, Header()] = None
) -> str:
    """The internet address of the person who logs in.

    The backend only sees the frontend, so the frontend sends the address along. We
    can trust it because the internet cannot reach the backend directly.
    """
    seen = request.client.host if request.client else ""
    return group_address(x_visitor_address or seen)


@router.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    address: Annotated[str, Depends(visitor_address)],
    db: DbSession,
) -> TokenOut:
    # The login standard calls this field "username". We put the email in it.
    email = form.username.strip().lower()
    if wait := login_limiter.start(email, address):
        minutes = -(-wait // 60)  # rounds up
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Too many wrong logins. Please try again in {minutes} "
            f"minute{'' if minutes == 1 else 's'}.",
            headers={"Retry-After": str(wait)},
        )
    user = db.scalar(select(User).where(User.email == email))
    if not password_is_correct(form.password, user.password_hash if user else None):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Wrong email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_limiter.succeeded(email, address)
    return TokenOut(access_token=create_access_token(user.id))


@router.post("/demo")
def demo_login(db: DbSession) -> TokenOut:
    """Log a visitor in without a password, if DEMO_EMAIL is set."""
    email = settings.demo_email.strip().lower()
    user = db.scalar(select(User).where(User.email == email)) if email else None
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no demo here.")
    # Everyone on the internet can use this door, so it must open nothing more.
    roles = db.scalars(
        select(ProjectMember.role).where(ProjectMember.user_id == user.id)
    )
    if any(role != "viewer" for role in roles):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "The demo account may only be a viewer."
        )
    return TokenOut(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
