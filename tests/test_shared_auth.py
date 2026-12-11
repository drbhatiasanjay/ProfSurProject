import os
import sqlite3
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

import auth
from scripts.import_shared_auth_accounts import import_accounts
from scripts.unified_release_checks import file_sha256


def test_shared_configuration_fails_closed_without_connection_details(monkeypatch):
    monkeypatch.setenv("PROFSUR_REQUIRE_SHARED_AUTH", "1")
    monkeypatch.delenv("PROFSUR_AUTH_DSN", raising=False)
    with pytest.raises(RuntimeError, match="Shared authentication is required"):
        auth.get_auth_connection()


@pytest.fixture
def postgres_auth(monkeypatch):
    dsn = os.environ.get("TEST_PROFSUR_AUTH_DSN")
    if not dsn:
        pytest.skip("Requires an isolated PostgreSQL test database")
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    schema = f"auth_test_{uuid.uuid4().hex}"
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        monkeypatch.setenv("PROFSUR_AUTH_DSN", make_conninfo(dsn, options=f"-c search_path={schema}"))
        monkeypatch.setenv("PROFSUR_REQUIRE_SHARED_AUTH", "1")
        try:
            auth.ensure_auth_tables()
            auth.ensure_auth_tables()
            yield
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_shared_roles_revocation_and_lockout(postgres_auth, monkeypatch):
    password = "Test fixture password 123"
    monkeypatch.setenv("APP_ENV", "test")
    credentials = []
    for username, role in (("admin-fixture", "admin"), ("researcher-a", "researcher"),
                           ("researcher-b", "researcher"), ("viewer-fixture", "viewer")):
        user = auth.enroll_user(username, f"{username}@example.test", "+10000000000")
        conn = auth.get_auth_connection()
        try:
            conn.execute("UPDATE auth_users SET role=?, status='password_setup' WHERE id=?", (role, user["id"]))
            conn.commit()
        finally:
            conn.close()
        auth.set_password(user["id"], password)
        credentials.append((username, role, user["id"]))

    # Each operation opens its own connection, matching independent gateway workers.
    for username, role, user_id in credentials:
        assert auth.authenticate(username, password)["role"] == role
        token = auth.create_session(user_id)
        with ThreadPoolExecutor(max_workers=2) as replicas:
            assert replicas.submit(auth.get_session_user, token).result()["username"] == username
            replicas.submit(auth.revoke_session, token).result()
            assert replicas.submit(auth.get_session_user, token).result() is None

    token = auth.create_session(credentials[0][2])
    result = subprocess.run(
        [sys.executable, "-c",
         "import sys, auth; token = sys.stdin.read(); assert auth.get_session_user(token)['role'] == 'admin'; auth.revoke_session(token)"],
        input=token, text=True, check=True, capture_output=True, timeout=20,
    )
    assert result.returncode == 0
    assert auth.get_session_user(token) is None

    username = credentials[-1][0]
    with ThreadPoolExecutor(max_workers=5) as replicas:
        assert list(replicas.map(lambda _: auth.authenticate(username, "invalid"), range(5))) == [None] * 5
    assert auth.authenticate(username, password) is None


def test_account_snapshot_replays_and_detects_credential_conflicts(postgres_auth, tmp_path):
    file = tmp_path / "approved-auth.db"
    with sqlite3.connect(file) as connection:
        auth.ensure_auth_tables_on_conn(connection)
        connection.execute(
            "INSERT INTO auth_users (id,username,email,phone,role,status,created_at,updated_at) "
            "VALUES ('fixture-id','audit-fixture','audit@example.test','+10000000000','researcher','disabled',1,1)"
        )
    with pytest.raises(ValueError, match="approved checksum"):
        import_accounts(file, "0" * 64)
    assert import_accounts(file, file_sha256(file)) == (1, 0)
    assert import_accounts(file, file_sha256(file)) == (0, 1)
    assert auth.get_user_by_username("audit-fixture")["role"] == "researcher"
    with sqlite3.connect(file) as connection:
        connection.execute("UPDATE auth_users SET role='admin' WHERE id='fixture-id'")
    with pytest.raises(ValueError, match="conflicting account"):
        import_accounts(file, file_sha256(file))
    assert auth.get_user_by_username("audit-fixture")["role"] == "researcher"
