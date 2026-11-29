import re

import pytest

from conftest import PASSWORD, all_users, log_in, register
from nlp_hub import create_app
from nlp_hub.auth.routes import is_safe_next
from nlp_hub.config import load_config


def is_logged_in(client):
    return client.get("/history/").status_code == 200


# ---------- Register ----------
def test_register_creates_user_and_logs_in(app, client):
    response = register(client, "  Asha ")
    assert response.status_code == 302 and response.location == "/"
    assert is_logged_in(client)
    (user,) = all_users(app)
    assert user.username == "asha"


def test_password_is_hashed_and_salted(app):
    register(app.test_client(), "asha")
    register(app.test_client(), "ravi")  # same password
    first, second = all_users(app)
    assert PASSWORD not in first.password_hash
    assert first.password_hash != second.password_hash
    assert first.check_password(PASSWORD) and not first.check_password("wrong-password")


def test_duplicate_username_is_rejected_ignoring_case(app):
    register(app.test_client(), "asha")
    response = register(app.test_client(), "ASHA")
    assert b"That username is taken." in response.data
    assert len(all_users(app)) == 1


@pytest.mark.parametrize("fields,message", [
    ({"username": ""}, b"Choose a username."),
    ({"username": "ab"}, b"Use 3 to 30 characters."),
    ({"username": "a" * 31}, b"Use 3 to 30 characters."),
    ({"username": "bad name!"}, b"Use only letters"),
    ({"password": ""}, b"Choose a password."),
    ({"password": "short"}, b"Use 8 to 128 characters."),
    ({"password": "x" * 129}, b"Use 8 to 128 characters."),
    ({"confirm": "something-else"}, b"The passwords do not match."),
])
def test_register_validation_happens_on_the_server(app, client, fields, message):
    response = register(client, **fields)
    assert response.status_code == 200
    assert message in response.data
    assert all_users(app) == []


# ---------- Log in and log out ----------
def test_login_and_logout(app, client):
    register(app.test_client())
    assert log_in(client, "Asha").status_code == 302
    assert is_logged_in(client)

    response = client.post("/auth/logout")
    assert response.status_code == 302 and response.location == "/"
    assert not is_logged_in(client)


@pytest.mark.parametrize("username,password", [
    ("asha", "wrong-password"), ("nobody", PASSWORD)])
def test_login_failure_does_not_say_which_part_was_wrong(app, client, username, password):
    register(app.test_client())
    response = log_in(client, username, password)
    assert response.status_code == 200
    assert b"Wrong username or password." in response.data
    assert not is_logged_in(client)


def test_logout_requires_post(client):
    register(client)
    assert client.get("/auth/logout").status_code == 405
    assert is_logged_in(client)


def test_logged_in_user_is_sent_home_from_account_pages(client):
    register(client)
    assert client.get("/auth/login").location == "/"
    assert client.get("/auth/register").location == "/"


# ---------- Protected routes ----------
def test_public_pages(client):
    for path in ["/", "/auth/login", "/auth/register", "/api/modules"]:
        assert client.get(path).status_code == 200, path


@pytest.mark.parametrize("path", [
    "/features/sentiment", "/features/summarize", "/features/keywords",
    "/features/classify", "/history/"])
def test_pages_require_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.location.startswith("/auth/login?next=")


@pytest.mark.parametrize("name", ["sentiment", "summarize", "keywords", "classify"])
def test_api_requires_login(client, name):
    response = client.post(f"/api/{name}", json={"text": "I love this."})
    assert response.status_code == 401
    assert response.get_json() == {"error": "Log in to use this feature."}


def test_delete_requires_login(client):
    response = client.post("/history/1/delete")
    # No "next": a POST-only address cannot be opened after logging in.
    assert response.status_code == 302 and response.location == "/auth/login"


def test_feature_pages_open_after_login(client, modules):
    register(client)
    for name, module in modules.items():
        page = client.get(f"/features/{name}")
        assert page.status_code == 200
        assert module.title.encode() in page.data
    assert client.get("/features/nothing").status_code == 404


def test_private_pages_are_not_cached(client):
    assert client.get("/").headers.get("Cache-Control") != "no-store"
    register(client)
    assert client.get("/history/").headers["Cache-Control"] == "no-store"


# ---------- Redirect after login ----------
def test_login_returns_to_the_requested_page(app, client):
    register(app.test_client())
    response = log_in(client, query="?next=/features/keywords")
    assert response.location == "/features/keywords"


@pytest.mark.parametrize("target", [
    "https://evil.example", "//evil.example", "/\\evil.example",
    "/\t/evil.example", "evil.example", "javascript:alert(1)", "", None])
def test_unsafe_redirect_targets_are_refused(target):
    assert not is_safe_next(target)


def test_login_ignores_an_external_next(app, client):
    register(app.test_client())
    assert log_in(client, query="?next=https://evil.example").location == "/"


# ---------- CSRF ----------
@pytest.fixture
def csrf_client(base_config, modules):
    return create_app(modules, {**base_config, "WTF_CSRF_ENABLED": True}).test_client()


def csrf_token(client, path):
    page = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)


def test_forms_reject_a_missing_csrf_token(csrf_client):
    for path in ["/auth/register", "/auth/login"]:
        response = csrf_client.post(path, data={"username": "asha", "password": PASSWORD})
        assert response.status_code == 400
        assert b"This page expired" in response.data


def test_full_flow_with_csrf_tokens(csrf_client):
    response = csrf_client.post("/auth/register", data={
        "username": "asha", "password": PASSWORD, "confirm": PASSWORD,
        "csrf_token": csrf_token(csrf_client, "/auth/register")})
    assert response.status_code == 302
    token = csrf_token(csrf_client, "/features/sentiment")

    refused = csrf_client.post("/api/sentiment", json={"text": "I love this."})
    assert refused.status_code == 400 and "error" in refused.get_json()

    allowed = csrf_client.post("/api/sentiment", json={"text": "I love this."},
                               headers={"X-CSRFToken": token})
    assert allowed.status_code == 200

    assert csrf_client.post("/history/1/delete").status_code == 400
    assert csrf_client.post("/auth/logout").status_code == 400
    assert csrf_client.post("/auth/logout", data={"csrf_token": token}).status_code == 302
    assert csrf_client.get("/history/").status_code == 302


# ---------- Configuration ----------
def test_settings_come_from_the_environment():
    config = load_config({"SECRET_KEY": "abc", "DATABASE_URL": "sqlite:///other.db",
                          "SESSION_COOKIE_SECURE": "true"})
    assert config["SECRET_KEY"] == "abc"
    assert config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///other.db"
    assert config["SESSION_COOKIE_SECURE"] is True


def test_empty_settings_use_safe_defaults(base_config, modules):
    assert load_config({"SECRET_KEY": ""})["SECRET_KEY"] is None
    app = create_app(modules, {**base_config, "SECRET_KEY": None})
    assert len(app.config["SECRET_KEY"]) == 64  # random temporary key


def test_session_cookie_flags(client):
    cookie = register(client).headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
