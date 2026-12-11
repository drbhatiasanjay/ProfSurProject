"""Persistent user security state using the configured authentication store."""

from __future__ import annotations

import hmac
import sqlite3
import time
from typing import Any, Dict, Optional

import auth
import db


class UserStore:
    """User and authentication state store."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path
        self.ensure_tables()

    def _get_connection(self) -> sqlite3.Connection | auth._PostgresAuthConnection:
        if self.db_path is not None:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            return conn
        return auth.get_auth_connection()

    def ensure_tables(self) -> None:
        conn = self._get_connection()
        try:
            auth.ensure_auth_tables_on_conn(conn)
        finally:
            conn.close()

    def get_user(self, identifier: str) -> Optional[Dict[str, Any]]:
        cleaned = (identifier or "").strip().casefold()
        if not cleaned:
            return None
        conn = self._get_connection()
        try:
            row = conn.execute(
                "SELECT * FROM auth_users WHERE username=? OR email=? OR id=?",
                (cleaned, cleaned, identifier),
            ).fetchone()
            return dict(row) if row is not None else None
        finally:
            conn.close()

    def get_failed_attempts(self, identifier: str) -> int:
        user = self.get_user(identifier)
        if user is None:
            return 0
        val = user.get("failed_attempts")
        if val is None:
            val = user.get("failed_login_count")
        return int(val) if val is not None else 0

    def get_locked_until(self, identifier: str) -> Optional[int]:
        user = self.get_user(identifier)
        if user is None:
            return None
        return user.get("locked_until")

    def is_locked(self, identifier: str) -> bool:
        locked_until = self.get_locked_until(identifier)
        if locked_until is None:
            return False
        return locked_until > int(time.time())

    def record_failed_attempt(
        self,
        identifier: str,
        max_failures: int = auth.MAX_LOGIN_FAILURES,
        lockout_seconds: int = auth.LOCKOUT_SECONDS,
    ) -> int:
        user = self.get_user(identifier)
        if user is None:
            return 0
        now = int(time.time())
        conn = self._get_connection()
        try:
            row = conn.execute(
                """
                UPDATE auth_users
                SET failed_attempts=COALESCE(failed_attempts, failed_login_count, 0)+1,
                    failed_login_count=COALESCE(failed_attempts, failed_login_count, 0)+1,
                    locked_until=CASE WHEN COALESCE(failed_attempts, failed_login_count, 0)+1 >= ?
                                      THEN ? ELSE NULL END,
                    updated_at=?
                WHERE id=?
                RETURNING failed_attempts
                """,
                (max_failures, now + lockout_seconds, now, user["id"]),
            ).fetchone()
            conn.commit()
            return row["failed_attempts"] if row else 0
        finally:
            conn.close()

    def reset_failed_attempts(self, identifier: str) -> None:
        user = self.get_user(identifier)
        if user is None:
            return
        now = int(time.time())
        conn = self._get_connection()
        try:
            conn.execute(
                """
                UPDATE auth_users
                SET failed_attempts=0, failed_login_count=0, locked_until=NULL, updated_at=?
                WHERE id=?
                """,
                (now, user["id"]),
            )
            conn.commit()
        finally:
            conn.close()

    def set_verification_code(
        self,
        identifier: str,
        code: str,
        ttl_seconds: int = auth.CODE_TTL_SECONDS,
    ) -> None:
        user = self.get_user(identifier)
        if user is None:
            raise auth.AuthValidationError("User not found.")
        now = int(time.time())
        expires_at = now + ttl_seconds
        code_hash = auth._hash(code)
        conn = self._get_connection()
        try:
            conn.execute(
                """
                UPDATE auth_users
                SET verification_code=?, code_expires_at=?, updated_at=?
                WHERE id=?
                """,
                (code_hash, expires_at, now, user["id"]),
            )
            conn.execute(
                "UPDATE auth_challenges SET consumed_at=? WHERE user_id=? AND purpose=? AND consumed_at IS NULL",
                (now, user["id"], "email_verification"),
            )
            conn.execute(
                """
                INSERT INTO auth_challenges (id, user_id, purpose, code_hash, expires_at, created_at)
                VALUES (?, ?, 'email_verification', ?, ?, ?)
                """,
                (f"ch_{now}_{user['id'][:8]}", user["id"], code_hash, expires_at, now),
            )
            conn.commit()
        finally:
            conn.close()

    def get_verification_code(self, identifier: str) -> Optional[Dict[str, Any]]:
        user = self.get_user(identifier)
        if user is None:
            return None
        code_hash = user.get("verification_code")
        expires_at = user.get("code_expires_at")
        if code_hash is None or expires_at is None:
            return None
        return {"verification_code": code_hash, "code_expires_at": expires_at}

    def verify_code(self, identifier: str, code: str) -> bool:
        user = self.get_user(identifier)
        if user is None or not code:
            return False
        stored_hash = user.get("verification_code")
        expires_at = user.get("code_expires_at")
        now = int(time.time())
        if stored_hash is None or expires_at is None or expires_at < now:
            return False
        if not hmac.compare_digest(stored_hash, auth._hash(code)):
            return False
        conn = self._get_connection()
        try:
            updated = conn.execute(
                """
                UPDATE auth_users
                SET verification_code=NULL, code_expires_at=NULL, email_verified_at=?, status='password_setup', updated_at=?
                WHERE id=? AND verification_code=? AND code_expires_at>=?
                """,
                (now, now, user["id"], stored_hash, now),
            )
            if updated.rowcount != 1:
                return False
            conn.execute(
                "UPDATE auth_challenges SET consumed_at=? WHERE user_id=? AND purpose=? AND consumed_at IS NULL",
                (now, user["id"], "email_verification"),
            )
            conn.commit()
            return True
        finally:
            conn.close()

    def authenticate(self, identifier: str, password: str) -> Optional[Dict[str, Any]]:
        # If this store instance points to a specific database path, point db.DB_PATH for duration of call
        if self.db_path is not None:
            orig_db_path = getattr(db, "DB_PATH", None)
            try:
                db.DB_PATH = self.db_path
                return auth.authenticate(identifier, password)
            finally:
                if orig_db_path is not None:
                    db.DB_PATH = orig_db_path
        return auth.authenticate(identifier, password)
