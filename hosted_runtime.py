"""Bounded, owner-scoped hosted audits using one SQLite quota and run store.

Use one application worker. A persistent volume preserves quotas across restarts;
an ephemeral host does not. ``initialize=True`` is an explicit startup bootstrap,
never a per-request recovery mechanism. Accepted attempts consume their daily
allowance even when a provider fails. This module makes no network calls.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from typing import Callable


EXPIRED_RUN_ERROR = (
    "The hosted audit stopped or exceeded its time limit before completion. "
    "Partial observations are retained."
)
_RUN_ID = re.compile(r"[a-f0-9]{32}\Z")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
_TERMINAL = {"completed", "partial", "failed"}
_SCHEMA_VERSION = "1"


class HostedError(RuntimeError):
    """A safe client-facing error; never includes storage paths or credentials."""

    status_code = 503

    def __init__(self, code: str, message: str, retry_after: int = 1):
        super().__init__(message)
        self.code = code
        self.retry_after = max(1, int(retry_after))


class HostedLimitError(HostedError):
    status_code = 429


class HostedUnavailableError(HostedError):
    status_code = 503


class HostedInputError(HostedError):
    status_code = 400


@dataclass(frozen=True)
class HostedLimits:
    session_daily: int = 3
    ip_daily: int = 5
    global_daily: int = 20
    max_active: int = 1
    retention_seconds: int = 86_400
    lease_seconds: int = 300
    max_run_bytes: int = 1_048_576

    def __post_init__(self):
        for name in ("session_daily", "ip_daily", "global_daily"):
            if type(getattr(self, name)) is not int or not 1 <= getattr(self, name) <= 1000:
                raise ValueError(f"{name} must be an integer between 1 and 1000.")
        if type(self.max_active) is not int or self.max_active not in (1, 2):
            raise ValueError("max_active must be 1 or 2.")
        if (type(self.retention_seconds) is not int or type(self.lease_seconds) is not int
                or not 1 <= self.lease_seconds <= self.retention_seconds <= 86_400):
            raise ValueError("Lease and retention must be positive integer seconds, at most 24 hours.")
        if type(self.max_run_bytes) is not int or not 1024 <= self.max_run_bytes <= 2_097_152:
            raise ValueError("max_run_bytes must be between 1024 and 2097152.")


@dataclass(frozen=True)
class Reservation:
    run_id: str
    session_token: str = field(repr=False)
    session_expires_at: int
    session_created: bool
    lease_expires_at: int


def _token_hash(cookie: str | None) -> str | None:
    if not isinstance(cookie, str) or not _TOKEN.fullmatch(cookie):
        return None
    return hashlib.sha256(cookie.encode("ascii")).hexdigest()


class HostedRuntime:
    def __init__(self, db_path: str | Path, *, limits: HostedLimits | None = None,
                 initialize: bool = False, clock: Callable[[], float] = time.time):
        self.path = Path(db_path).absolute()
        self.limits = limits or HostedLimits()
        self._clock = clock
        if initialize:
            self._bootstrap()
        self._salt = self._validate_store()

    def _connect(self) -> sqlite3.Connection:
        if self.path.is_symlink() or not self.path.is_file():
            raise HostedUnavailableError("storage_unavailable", "The hosted audit store is unavailable.")
        connection = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                                     timeout=2, isolation_level=None)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA busy_timeout=2000")
            connection.execute("PRAGMA synchronous=FULL")
            connection.execute("PRAGMA foreign_keys=ON")
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def _bootstrap(self):
        """Create only a missing store; never reset or repair an existing one."""
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                return
            os.close(descriptor)
            connection = self._connect()
            try:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);
                    CREATE TABLE sessions (
                        token_hash TEXT PRIMARY KEY, created_at INTEGER NOT NULL,
                        expires_at INTEGER NOT NULL
                    );
                    CREATE TABLE quota_usage (
                        day TEXT NOT NULL, scope TEXT NOT NULL, subject TEXT NOT NULL,
                        used INTEGER NOT NULL CHECK (used >= 0),
                        PRIMARY KEY (day, scope, subject)
                    );
                    CREATE TABLE runs (
                        run_id TEXT PRIMARY KEY, owner_hash TEXT NOT NULL,
                        created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL,
                        expires_at INTEGER NOT NULL, lease_until INTEGER,
                        active INTEGER NOT NULL CHECK (active IN (0, 1)),
                        payload TEXT NOT NULL,
                        FOREIGN KEY (owner_hash) REFERENCES sessions(token_hash)
                    );
                    CREATE INDEX runs_active ON runs(active, lease_until);
                    CREATE INDEX runs_expiry ON runs(expires_at);
                """)
                connection.executemany("INSERT INTO metadata VALUES (?, ?)", [
                    ("schema_version", _SCHEMA_VERSION),
                    ("ip_salt", secrets.token_hex(32)),
                    ("latest_day", "1970-01-01"),
                ])
                connection.commit()
            finally:
                connection.close()
        except (OSError, sqlite3.Error):
            raise HostedUnavailableError("storage_unavailable", "The hosted audit store could not be initialized.") from None

    def _validate_store(self) -> bytes:
        connection = None
        try:
            connection = self._connect()
            metadata = dict(connection.execute("SELECT name, value FROM metadata").fetchall())
            if (metadata.get("schema_version") != _SCHEMA_VERSION
                    or not re.fullmatch(r"[a-f0-9]{64}", metadata.get("ip_salt", ""))
                    or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", metadata.get("latest_day", ""))
                    or connection.execute("PRAGMA quick_check").fetchone()[0] != "ok"):
                raise HostedUnavailableError("storage_invalid", "The hosted audit store needs operator attention.")
            for query in (
                "SELECT token_hash, created_at, expires_at FROM sessions LIMIT 0",
                "SELECT day, scope, subject, used FROM quota_usage LIMIT 0",
                "SELECT run_id, owner_hash, created_at, updated_at, expires_at, lease_until, active, payload FROM runs LIMIT 0",
            ):
                connection.execute(query)
            return bytes.fromhex(metadata["ip_salt"])
        except (OSError, sqlite3.Error, ValueError):
            raise HostedUnavailableError("storage_invalid", "The hosted audit store needs operator attention.") from None
        finally:
            if connection is not None:
                connection.close()

    def _now(self) -> int:
        value = self._clock()
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or not 0 < value < 253_402_214_400:
            raise HostedUnavailableError("clock_unavailable", "The hosted audit clock is unavailable.")
        return int(value)

    @contextmanager
    def _transaction(self):
        connection = None
        try:
            connection = self._connect()
            connection.execute("BEGIN IMMEDIATE")
            now = self._now()
            day = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
            metadata = dict(connection.execute("SELECT name, value FROM metadata").fetchall())
            if (metadata.get("schema_version") != _SCHEMA_VERSION
                    or metadata.get("ip_salt") != self._salt.hex()
                    or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", metadata.get("latest_day", ""))):
                raise HostedUnavailableError("storage_invalid", "The hosted audit store needs operator attention.")
            if day < metadata["latest_day"]:
                raise HostedUnavailableError("clock_unavailable", "The hosted audit clock moved backwards; audits are paused.")
            connection.execute("UPDATE metadata SET value=? WHERE name='latest_day'", (day,))
            yield connection, now, day
            connection.commit()
        except HostedError:
            if connection is not None:
                connection.rollback()
            raise
        except (OSError, sqlite3.Error, ValueError, TypeError, OverflowError):
            if connection is not None:
                connection.rollback()
            raise HostedUnavailableError("storage_unavailable", "The hosted audit store is unavailable; no audit was started.") from None
        finally:
            if connection is not None:
                connection.close()

    def _serialize(self, run: dict) -> str:
        if (not isinstance(run, dict) or not isinstance(run.get("id"), str)
                or not _RUN_ID.fullmatch(run["id"])
                or not isinstance(run.get("status"), str)
                or run["status"] not in _TERMINAL | {"pending", "running"}
                or not isinstance(run.get("mode"), str)
                or run["mode"] not in {"demo", "live"}
                or not isinstance(run.get("candidates"), list)
                or not isinstance(run.get("events"), list)
                or not isinstance(run.get("usage"), dict)):
            raise HostedInputError("invalid_run", "The audit record could not be stored.")
        try:
            payload = json.dumps(run, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            size = len(payload.encode("utf-8"))
        except (TypeError, ValueError, UnicodeError, RecursionError):
            raise HostedInputError("invalid_run", "The audit record could not be stored.") from None
        if size > self.limits.max_run_bytes:
            raise HostedInputError("run_too_large", "The audit record exceeded the hosted storage limit.")
        return payload

    def _cleanup(self, connection: sqlite3.Connection, now: int, day: str) -> dict:
        removed_runs = connection.execute("DELETE FROM runs WHERE expires_at<=?", (now,)).rowcount
        expired = connection.execute("SELECT run_id, payload FROM runs WHERE active=1 AND lease_until<=?", (now,)).fetchall()
        for row in expired:
            run = json.loads(row["payload"])
            run["status"] = "partial" if run.get("candidates") else "failed"
            run["error"] = EXPIRED_RUN_ERROR
            # The original request and observations remain intact; expiry adds
            # only this bounded server-generated error to an already bounded row.
            payload = json.dumps(run, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            connection.execute("UPDATE runs SET active=0, lease_until=NULL, updated_at=?, payload=? WHERE run_id=?",
                               (now, payload, row["run_id"]))
        removed_sessions = connection.execute("DELETE FROM sessions WHERE expires_at<=? AND token_hash NOT IN (SELECT owner_hash FROM runs)", (now,)).rowcount
        cutoff = (datetime.fromtimestamp(now, timezone.utc).date() - timedelta(days=2)).isoformat()
        removed_quotas = connection.execute("DELETE FROM quota_usage WHERE day<?", (cutoff,)).rowcount
        return {"expired_leases": len(expired), "removed_runs": removed_runs,
                "removed_sessions": removed_sessions, "removed_quota_rows": removed_quotas}

    def reserve_run(self, cookie_or_none: str | None, client_ip: str, run: dict) -> Reservation:
        payload = self._serialize(run)
        if run["status"] not in {"pending", "running"}:
            raise HostedInputError("invalid_run", "Only a new audit can be reserved.")
        try:
            if not isinstance(client_ip, str) or not client_ip or "%" in client_ip:
                raise ValueError("An unscoped IP address is required.")
            address = ipaddress.ip_address(client_ip)
            if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
                address = address.ipv4_mapped
            ip_key = hashlib.sha256(self._salt + b"\0" + address.compressed.encode("ascii")).hexdigest()
        except (ValueError, TypeError, UnicodeError):
            raise HostedUnavailableError("client_identity_unavailable", "The hosted service could not establish a client address.") from None
        with self._transaction() as (connection, now, day):
            self._cleanup(connection, now, day)
            if connection.execute("SELECT 1 FROM runs WHERE run_id=?", (run["id"],)).fetchone():
                raise HostedInputError("duplicate_run", "This audit has already been reserved.")
            owner = _token_hash(cookie_or_none)
            session = connection.execute("SELECT expires_at FROM sessions WHERE token_hash=? AND expires_at>?", (owner, now)).fetchone() if owner else None
            created = session is None
            token = secrets.token_urlsafe(32) if created else cookie_or_none
            owner = _token_hash(token)
            expiry = max(now + self.limits.retention_seconds, session["expires_at"] if session else 0)
            midnight = (datetime.fromtimestamp(now, timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).timestamp()
            scopes = [("global", "all", self.limits.global_daily),
                      ("ip", ip_key, self.limits.ip_daily),
                      ("session", owner, self.limits.session_daily)]
            for scope, subject, limit in scopes:
                row = connection.execute("SELECT used FROM quota_usage WHERE day=? AND scope=? AND subject=?", (day, scope, subject)).fetchone()
                if row and row["used"] >= limit:
                    raise HostedLimitError(f"{scope}_daily_limit", f"The hosted {scope} daily audit allowance has been used. Try again after midnight UTC.", int(midnight - now))
            active = connection.execute("SELECT COUNT(*) AS total, MIN(lease_until) AS earliest FROM runs WHERE active=1").fetchone()
            if active["total"] >= self.limits.max_active:
                raise HostedLimitError("concurrency_limit", "A hosted audit is already active. Try again shortly.", active["earliest"] - now)
            connection.execute("INSERT INTO sessions VALUES (?, ?, ?) ON CONFLICT(token_hash) DO UPDATE SET expires_at=excluded.expires_at", (owner, now, expiry))
            for scope, subject, _ in scopes:
                connection.execute("INSERT INTO quota_usage VALUES (?, ?, ?, 1) ON CONFLICT(day, scope, subject) DO UPDATE SET used=used+1", (day, scope, subject))
            lease = now + self.limits.lease_seconds
            connection.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
                               (run["id"], owner, now, now, now + self.limits.retention_seconds, lease, payload))
            return Reservation(run["id"], token, expiry, created, lease)

    def save_run(self, run: dict) -> bool:
        """Update a reserved audit. False means expired, missing, or already closed.

        A terminal save releases concurrency but never refunds daily allowances.
        The worker timeout must be shorter than ``lease_seconds``; saves do not
        extend the lease and cannot revive an expired worker's run.
        """
        payload = self._serialize(run)
        with self._transaction() as (connection, now, day):
            self._cleanup(connection, now, day)
            row = connection.execute("SELECT active, payload FROM runs WHERE run_id=?", (run["id"],)).fetchone()
            if row is None:
                return False
            if not row["active"]:
                return row["payload"] == payload
            terminal = run["status"] in _TERMINAL
            connection.execute("UPDATE runs SET payload=?, updated_at=?, active=?, lease_until=CASE WHEN ? THEN NULL ELSE lease_until END WHERE run_id=?",
                               (payload, now, 0 if terminal else 1, terminal, run["id"]))
            return True

    def get_run(self, cookie_or_none: str | None, run_id: str) -> dict | None:
        owner = _token_hash(cookie_or_none)
        if owner is None or not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
            return None
        with self._transaction() as (connection, now, day):
            self._cleanup(connection, now, day)
            row = connection.execute("SELECT r.payload FROM runs r JOIN sessions s ON s.token_hash=r.owner_hash WHERE r.run_id=? AND r.owner_hash=? AND s.expires_at>?", (run_id, owner, now)).fetchone()
            return json.loads(row["payload"]) if row else None

    def cleanup(self) -> dict:
        with self._transaction() as (connection, now, day):
            return self._cleanup(connection, now, day)
