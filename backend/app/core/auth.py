"""Who is acting. The one place real login will plug into.

There is one HR user, whose email and password come from settings. A successful login sets
a signed cookie that holds the email and an expiry time. Nothing is stored on the server,
so any number of backend copies can check it with the shared SESSION_SECRET.
"""

import base64
import hmac
import time
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorResponse

COOKIE_NAME = "hiring_desk_session"


class NotLoggedInError(AppError):
    status_code = 401
    code = "not_logged_in"


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class HrUser(BaseModel):
    email: str


def sign_session(email: str, settings: Settings, now: float | None = None) -> str:
    expires = int((now or time.time()) + settings.session_hours * 3600)
    payload = base64.urlsafe_b64encode(f"{email}|{expires}".encode()).decode()
    return f"{payload}.{_signature(payload, settings)}"


def read_session(cookie: str, settings: Settings, now: float | None = None) -> str | None:
    """The email in a valid, unexpired cookie, else None."""
    payload, _, signature = cookie.partition(".")
    if not hmac.compare_digest(signature, _signature(payload, settings)):
        return None
    try:
        email, _, expires = base64.urlsafe_b64decode(payload).decode().rpartition("|")
        if int(expires) < (now or time.time()):
            return None
    except ValueError:
        return None
    return email


def _signature(payload: str, settings: Settings) -> str:
    return hmac.new(settings.session_secret.encode(), payload.encode(), sha256).hexdigest()


def current_hr_actor(
    settings: Annotated[Settings, Depends(get_settings)],
    session_cookie: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> str:
    email = read_session(session_cookie, settings) if session_cookie else None
    if email is None:
        raise NotLoggedInError("Please log in.")
    return f"hr:{email}"


router = APIRouter(prefix="/auth", tags=["auth"])
_ERRORS: dict[int | str, dict[str, object]] = {401: {"model": ErrorResponse}}


@router.post("/login", responses=_ERRORS)
def login(
    body: LoginRequest, response: Response, settings: Annotated[Settings, Depends(get_settings)]
) -> HrUser:
    email_ok = hmac.compare_digest(body.email.strip().lower(), settings.hr_email.lower())
    password_ok = hmac.compare_digest(body.password, settings.hr_password)
    if not (email_ok and password_ok):
        raise NotLoggedInError("That email and password do not match.")
    response.set_cookie(
        COOKIE_NAME,
        sign_session(settings.hr_email, settings),
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
    )
    return HrUser(email=settings.hr_email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME)


@router.get("/me", responses=_ERRORS)
def me(actor: Annotated[str, Depends(current_hr_actor)]) -> HrUser:
    return HrUser(email=actor.removeprefix("hr:"))
