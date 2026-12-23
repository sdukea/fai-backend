import os
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from supabase_auth.errors import AuthApiError, AuthRetryableError, AuthWeakPasswordError

os.environ["SUPABASE_URL"] = "http://supabase.test"
os.environ["SUPABASE_KEY"] = "test-key"

import main

USER = SimpleNamespace(id="user-1", email="test@example.com", created_at=datetime(2026, 12, 1, tzinfo=timezone.utc))
GOOD = "good-token"


class FakeAuth:
    def __init__(self):
        self.signed_out = []
        self.failure = None
        self.admin = SimpleNamespace(sign_out=lambda jwt, scope: self.signed_out.append((jwt, scope)))

    def check(self):
        if self.failure:
            raise self.failure

    def sign_up(self, credentials):
        self.check()
        return SimpleNamespace(user=USER, session=None)

    def sign_in_with_password(self, credentials):
        self.check()
        if credentials["password"] != "password123":
            raise AuthApiError("Invalid login credentials", 400, "invalid_credentials")
        session = SimpleNamespace(access_token=GOOD, refresh_token="refresh", token_type="bearer", expires_in=3600)
        return SimpleNamespace(session=session)

    def get_user(self, jwt):
        self.check()
        if jwt != GOOD:
            raise AuthApiError("invalid JWT", 403, "bad_jwt")
        return SimpleNamespace(user=USER)


client = TestClient(main.app)


@pytest.fixture(autouse=True)
def fake():
    auth = FakeAuth()
    main.app.dependency_overrides[main.get_supabase] = lambda: SimpleNamespace(auth=auth)
    yield auth
    main.app.dependency_overrides.clear()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_public_info_needs_no_token():
    assert client.get("/public/info").status_code == 200


def test_signup_returns_201_and_profile():
    r = client.post("/auth/signup", json={"email": "test@example.com", "password": "password123"})
    assert r.status_code == 201
    assert r.json()["id"] == "user-1"


def test_signup_without_password_is_400():
    r = client.post("/auth/signup", json={"email": "test@example.com"})
    assert r.status_code == 400
    assert "password" in r.json()["error"]


def test_signup_with_bad_email_is_400():
    assert client.post("/auth/signup", json={"email": "nope", "password": "x"}).status_code == 400


def test_login_returns_tokens():
    r = client.post("/auth/login", json={"email": "test@example.com", "password": "password123"})
    assert r.status_code == 200
    assert r.json()["access_token"] == GOOD


def test_wrong_password_is_401():
    r = client.post("/auth/login", json={"email": "test@example.com", "password": "wrong"})
    assert r.status_code == 401
    assert r.json() == {"error": "Invalid login credentials"}


def test_missing_or_malformed_header_is_401():
    for headers in [{}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"}]:
        r = client.get("/protected/profile", headers=headers)
        assert r.status_code == 401
        assert r.json() == {"error": "Access token required"}
        assert r.headers["www-authenticate"] == "Bearer"


def test_bad_token_is_401():
    r = client.get("/protected/profile", headers=auth("tampered"))
    assert r.status_code == 401
    assert r.json() == {"error": "Invalid or expired token"}


def test_good_token_reads_profile_and_dashboard():
    assert client.get("/protected/profile", headers=auth(GOOD)).json()["email"] == "test@example.com"
    assert client.get("/protected/dashboard", headers=auth(GOOD)).status_code == 200


def test_logout_needs_a_valid_token_and_returns_204(fake):
    assert client.post("/auth/logout", headers=auth("tampered")).status_code == 401
    assert client.post("/auth/logout", headers=auth(GOOD)).status_code == 204
    assert fake.signed_out == [(GOOD, "local")]


@pytest.mark.parametrize(
    "failure",
    [
        AuthApiError("User already registered", 422, "user_already_exists"),
        AuthWeakPasswordError("Password should be at least 6 characters.", 422, ["length"]),
    ],
)
def test_rejected_signup_is_400(fake, failure):
    fake.failure = failure
    r = client.post("/auth/signup", json={"email": "test@example.com", "password": "abc"})
    assert r.status_code == 400
    assert r.json() == {"error": failure.message}


@pytest.mark.parametrize(
    "failure, status",
    [
        (AuthApiError("Rate limit reached", 429, "over_request_rate_limit"), 429),
        (AuthApiError("Unexpected failure", 500, "unexpected_failure"), 503),
        (AuthRetryableError("Connection refused", 0), 503),
    ],
)
def test_supabase_trouble_is_not_blamed_on_the_user(fake, failure, status):
    fake.failure = failure
    credentials = {"email": "test@example.com", "password": "password123"}
    assert client.post("/auth/signup", json=credentials).status_code == status
    assert client.post("/auth/login", json=credentials).status_code == status
    assert client.get("/protected/profile", headers=auth(GOOD)).status_code == status


def test_only_guarded_routes_have_a_padlock():
    paths = client.get("/openapi.json").json()["paths"]
    locked = {path for path, methods in paths.items() for route in methods.values() if route.get("security")}
    assert locked == {"/protected/profile", "/protected/dashboard", "/auth/logout"}


@pytest.mark.parametrize("status", [200, 401])
def test_server_starts_only_if_supabase_accepts_the_key(monkeypatch, status):
    transport = httpx.MockTransport(lambda request: httpx.Response(status))
    real_client = httpx.AsyncClient
    monkeypatch.setattr(main.httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport))
    if status == 200:
        with TestClient(main.app) as started:
            assert started.get("/public/info").status_code == 200
    else:
        with pytest.raises(httpx.HTTPStatusError):
            with TestClient(main.app):
                pass


def test_client_does_not_keep_sessions():
    supabase = main.get_supabase()
    assert supabase.auth.get_session() is None
