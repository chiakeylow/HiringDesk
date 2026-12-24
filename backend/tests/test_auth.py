from fastapi.testclient import TestClient

from app.core.auth import COOKIE_NAME, read_session, sign_session
from app.core.config import Settings

SETTINGS = Settings()


def test_signed_session_round_trip() -> None:
    cookie = sign_session("hr@example.com", SETTINGS, now=1000)

    assert read_session(cookie, SETTINGS, now=1001) == "hr@example.com"


def test_expired_session_is_refused() -> None:
    cookie = sign_session("hr@example.com", SETTINGS, now=1000)

    assert read_session(cookie, SETTINGS, now=1000 + SETTINGS.session_hours * 3600 + 1) is None


def test_tampered_session_is_refused() -> None:
    payload, _, signature = sign_session("hr@example.com", SETTINGS).partition(".")
    other_payload = sign_session("boss@example.com", SETTINGS).partition(".")[0]

    assert read_session(f"{other_payload}.{signature}", SETTINGS) is None
    assert read_session(f"{payload}.{'0' * len(signature)}", SETTINGS) is None
    assert read_session("not-a-cookie", SETTINGS) is None


def test_other_secret_is_refused() -> None:
    cookie = sign_session("hr@example.com", SETTINGS)
    other = SETTINGS.model_copy(update={"session_secret": "a-completely-different-secret"})

    assert read_session(cookie, other) is None


def test_hr_routes_need_login(anon_client: TestClient) -> None:
    for response in (
        anon_client.get("/jobs"),
        anon_client.post("/jobs"),
        anon_client.get("/auth/me"),
    ):
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "not_logged_in"


def test_wrong_password_is_refused(anon_client: TestClient) -> None:
    response = anon_client.post(
        "/auth/login", json={"email": SETTINGS.hr_email, "password": "wrong"}
    )

    assert response.status_code == 401
    assert COOKIE_NAME not in response.cookies


def test_login_me_logout(anon_client: TestClient) -> None:
    login = anon_client.post(
        "/auth/login",
        json={"email": SETTINGS.hr_email.upper(), "password": SETTINGS.hr_password},
    )
    assert login.status_code == 200
    assert anon_client.get("/auth/me").json() == {"email": SETTINGS.hr_email}

    assert anon_client.post("/auth/logout").status_code == 204
    assert anon_client.get("/auth/me").status_code == 401
