"""Import reviewed account and lockout data into the shared auth database."""

import argparse
import os
import sqlite3
from pathlib import Path

import auth
from scripts.unified_release_checks import file_sha256

USER_COLUMNS = (
    "id", "username", "email", "phone", "password_hash", "role", "status",
    "email_verified_at", "failed_login_count", "failed_attempts", "locked_until",
    "created_at", "updated_at",
)


def import_accounts(snapshot: Path, expected_hash: str) -> tuple[int, int]:
    snapshot = snapshot.resolve(strict=True)
    if any(snapshot.with_name(snapshot.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("Use a closed SQLite backup snapshot")
    if file_sha256(snapshot) != expected_hash:
        raise ValueError("The authentication snapshot differs from the approved checksum")
    if not os.environ.get("PROFSUR_AUTH_DSN", "").strip():
        raise RuntimeError("The import requires the shared PostgreSQL authentication DSN")

    columns = ", ".join(USER_COLUMNS)
    with sqlite3.connect(snapshot.as_uri() + "?mode=ro&immutable=1", uri=True) as source:
        rows = source.execute(f"SELECT {columns} FROM auth_users ORDER BY id").fetchall()
    if not rows:
        raise ValueError("The approved snapshot has no accounts")

    auth.ensure_auth_tables()
    connection = auth.get_auth_connection()
    imported = 0
    try:
        connection.execute("SELECT pg_advisory_xact_lock(14210102)")
        for row in rows:
            existing = connection.execute(f"SELECT {columns} FROM auth_users WHERE id=?", (row[0],)).fetchone()
            if existing:
                # Replays can follow successful login attempts and security-state updates.
                if tuple(existing[column] for column in USER_COLUMNS[:7]) != row[:7]:
                    raise ValueError("The destination has conflicting account identity or credentials")
                continue
            connection.execute(
                f"INSERT INTO auth_users ({columns}) VALUES ({', '.join('?' for _ in USER_COLUMNS)})", row
            )
            imported += 1
        connection.commit()
    finally:
        connection.close()
    return imported, len(rows) - imported


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    imported, existing = import_accounts(args.snapshot, args.sha256.lower())
    print(f"Accounts imported: {imported}. Existing verified identities: {existing}.")


if __name__ == "__main__":
    main()
