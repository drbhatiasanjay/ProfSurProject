import pytest


@pytest.fixture()
def auth_db(tmp_path, monkeypatch):
    import auth

    monkeypatch.delenv("PROFSUR_AUTH_DSN", raising=False)
    monkeypatch.setenv("PROFSUR_REQUIRE_SHARED_AUTH", "0")
    monkeypatch.setenv("PROFSUR_DB_PATH", str(tmp_path / "auth.sqlite3"))
    auth.ensure_auth_tables()
    return auth


def test_gateway_session_restores_and_revokes_cookie_only_login(auth_db):
    import bcrypt
    from fastapi.testclient import TestClient

    from api.server import app

    password = "fixture-session-password"
    auth_db.bootstrap_legacy_users({
        "fixture-admin": {
            "email": "fixture-admin@local.invalid",
            "role": "admin",
            "password": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        },
    })
    client = TestClient(app, base_url="https://gateway.test")
    assert client.get("/api/auth/session").json() == {"authenticated": False, "user": None}
    login = client.post("/api/auth/login", json={"username": "fixture-admin", "password": password})
    assert login.status_code == 200
    legacy_token = login.json()["token"]

    response = client.get("/api/auth/session", headers={"Sec-Fetch-Site": "same-origin"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"authenticated": True, "user": login.json()["user"]}
    for site in ("same-site", "cross-site"):
        assert client.get("/api/auth/session", headers={"Sec-Fetch-Site": site}).status_code == 403
        assert client.post("/api/auth/logout", headers={"Sec-Fetch-Site": site}, json={}).status_code == 403

    assert client.post("/api/auth/logout", json={}).status_code == 200
    assert client.cookies.get("profsur_gateway_session") is None
    assert client.get("/api/auth/session", params={"token": legacy_token}).json() == {
        "authenticated": False,
        "user": None,
    }
