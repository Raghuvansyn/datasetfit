"""Offline hosted ownership, quota, retention and failure checks; no live calls."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
import threading
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hosted_runtime import (EXPIRED_RUN_ERROR, HostedInputError, HostedLimits,
                            HostedLimitError, HostedRuntime, HostedUnavailableError)


class Clock:
    def __init__(self):
        self.now = int(datetime(2026, 1, 2, 12, tzinfo=timezone.utc).timestamp())

    def __call__(self):
        return self.now


def audit():
    brief = {"question": "Compare observed daily rainfall in Delhi.", "region": "Delhi",
             "start_date": "2024-01-01", "end_date": "2024-01-31",
             "required_columns": ["date", "rainfall"], "mode": "live"}
    return {"id": uuid.uuid4().hex, "status": "pending", "mode": "live",
            "request": brief, "question": brief["question"], "summary": "",
            "candidates": [], "events": [], "usage": {}, "error": None}


class HostedRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "runtime.sqlite3"
        self.clock = Clock()

    def store(self, limits=None, *, initialize=True):
        return HostedRuntime(self.path, limits=limits, initialize=initialize, clock=self.clock)

    def stored_counts(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            return (connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
                    connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0],
                    connection.execute("SELECT COALESCE(SUM(used), 0) FROM quota_usage").fetchone()[0])

    def complete(self, store, run, status="completed"):
        run["status"] = status
        self.assertTrue(store.save_run(run))

    def test_defaults_are_bounded_and_invalid_limits_are_rejected(self):
        limits = HostedLimits()
        self.assertEqual((limits.max_active, limits.session_daily, limits.ip_daily,
                          limits.global_daily, limits.retention_seconds), (1, 3, 5, 20, 86_400))
        for change in ({"max_active": 3}, {"global_daily": 0}, {"session_daily": True},
                       {"retention_seconds": 86_401}, {"lease_seconds": 86_401}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                HostedLimits(**change)

    def test_owner_cookie_is_required_and_returned_records_are_detached(self):
        store = self.store()
        run = audit()
        original = json.loads(json.dumps(run))
        reservation = store.reserve_run(None, "192.0.2.1", run)
        self.assertTrue(reservation.session_created)
        self.assertEqual(reservation.session_expires_at, self.clock.now + 86_400)
        self.assertEqual(reservation.lease_expires_at, self.clock.now + 300)
        for cookie in (None, "malformed", secrets.token_urlsafe(32)):
            self.assertIsNone(store.get_run(cookie, run["id"]))
        self.assertIsNone(store.get_run(reservation.session_token, "../private"))
        stored = store.get_run(reservation.session_token, run["id"])
        self.assertEqual(stored, original)
        stored["request"]["question"] = "Changed by caller"
        self.assertEqual(store.get_run(reservation.session_token, run["id"]), original)
        self.assertEqual(run, original)

    def test_raw_cookie_and_ip_are_not_persisted_or_exposed_in_repr(self):
        store = self.store()
        reservation = store.reserve_run(None, "192.0.2.99", audit())
        self.assertNotIn(reservation.session_token, repr(reservation))
        for path in self.path.parent.glob("runtime.sqlite3*"):
            raw = path.read_bytes()
            self.assertNotIn(reservation.session_token.encode(), raw)
            self.assertNotIn(b"192.0.2.99", raw)
        if os.name == "posix":
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_valid_session_is_reused_and_its_ownership_expiry_is_renewed(self):
        store = self.store()
        first = audit()
        reservation = store.reserve_run(None, "192.0.2.1", first)
        self.complete(store, first)
        self.clock.now += 60
        second = store.reserve_run(reservation.session_token, "192.0.2.1", audit())
        self.assertFalse(second.session_created)
        self.assertEqual(second.session_token, reservation.session_token)
        self.assertEqual(second.session_expires_at, reservation.session_expires_at + 60)
        self.assertIsNotNone(store.get_run(second.session_token, first["id"]))
        self.assertEqual(self.stored_counts(), (1, 2, 6))

    def test_each_daily_limit_rejects_atomically_with_midnight_retry(self):
        for scope in ("session", "ip", "global"):
            with self.subTest(scope=scope), tempfile.TemporaryDirectory() as directory:
                self.path = Path(directory) / "runtime.sqlite3"
                store = self.store(replace(HostedLimits(), **{f"{scope}_daily": 1}))
                first = audit()
                reservation = store.reserve_run(None, "192.0.2.1", first)
                self.complete(store, first, "failed")
                before = self.stored_counts()
                cookie = reservation.session_token if scope == "session" else None
                ip = "192.0.2.1" if scope == "ip" else "192.0.2.2"
                with self.assertRaises(HostedLimitError) as caught:
                    store.reserve_run(cookie, ip, audit())
                self.assertEqual(caught.exception.status_code, 429)
                self.assertEqual(caught.exception.code, f"{scope}_daily_limit")
                self.assertEqual(caught.exception.retry_after, 43_200)
                self.assertEqual(self.stored_counts(), before)

    def test_concurrent_reservations_respect_one_or_two_slots(self):
        for active_limit in (1, 2):
            with self.subTest(max_active=active_limit), tempfile.TemporaryDirectory() as directory:
                self.path = Path(directory) / "runtime.sqlite3"
                store = self.store(replace(HostedLimits(), max_active=active_limit))
                barrier = threading.Barrier(6)

                def reserve(index):
                    barrier.wait(timeout=5)
                    try:
                        return store.reserve_run(None, f"192.0.2.{index + 1}", audit())
                    except HostedLimitError as error:
                        return error

                with ThreadPoolExecutor(max_workers=6) as pool:
                    results = list(pool.map(reserve, range(6)))
                failures = [result for result in results if isinstance(result, HostedLimitError)]
                self.assertEqual(len(results) - len(failures), active_limit)
                self.assertTrue(all(error.code == "concurrency_limit" for error in failures))
                self.assertEqual(self.stored_counts(), (active_limit, active_limit, active_limit * 3))

    def test_restart_preserves_active_lease_ownership_salt_and_daily_budget(self):
        store = self.store(replace(HostedLimits(), global_daily=2))
        first = audit()
        reservation = store.reserve_run(None, "192.0.2.1", first)
        reopened = self.store(store.limits, initialize=False)
        self.assertEqual(reopened.get_run(reservation.session_token, first["id"]), first)
        with self.assertRaises(HostedLimitError) as active:
            reopened.reserve_run(None, "192.0.2.2", audit())
        self.assertEqual(active.exception.code, "concurrency_limit")
        self.complete(reopened, first)
        second = audit()
        next_reservation = reopened.reserve_run(reservation.session_token, "192.0.2.1", second)
        self.assertFalse(next_reservation.session_created)
        self.complete(reopened, second, "failed")
        with self.assertRaises(HostedLimitError) as quota:
            self.store(store.limits, initialize=False).reserve_run(None, "192.0.2.3", audit())
        self.assertEqual(quota.exception.code, "global_daily_limit")

    def test_terminal_failure_releases_slot_but_does_not_refund_attempt(self):
        store = self.store(replace(HostedLimits(), session_daily=1))
        first = audit()
        reservation = store.reserve_run(None, "192.0.2.1", first)
        self.complete(store, first, "failed")
        with self.assertRaises(HostedLimitError) as caught:
            store.reserve_run(reservation.session_token, "192.0.2.2", audit())
        self.assertEqual(caught.exception.code, "session_daily_limit")
        store.reserve_run(None, "192.0.2.3", audit())
        self.assertEqual(self.stored_counts(), (2, 2, 6))

    def test_lease_expiry_preserves_evidence_and_late_worker_cannot_revive_run(self):
        store = self.store()
        first = audit()
        reservation = store.reserve_run(None, "192.0.2.1", first)
        first["status"] = "running"
        first["candidates"] = [{"name": "Recorded sample", "checks": []}]
        self.assertTrue(store.save_run(first))
        self.clock.now += 300
        next_run = audit()
        store.reserve_run(None, "192.0.2.2", next_run)
        expired = store.get_run(reservation.session_token, first["id"])
        self.assertEqual(expired["status"], "partial")
        self.assertEqual(expired["error"], EXPIRED_RUN_ERROR)
        self.assertEqual(expired["request"], first["request"])
        self.assertEqual(expired["candidates"], first["candidates"])
        first["status"] = "completed"
        self.assertFalse(store.save_run(first))
        self.assertEqual(store.get_run(reservation.session_token, first["id"]), expired)
        with self.assertRaises(HostedLimitError):
            store.reserve_run(None, "192.0.2.3", audit())

    def test_empty_expired_run_is_failed_and_saves_do_not_extend_lease(self):
        store = self.store()
        run = audit()
        reservation = store.reserve_run(None, "192.0.2.1", run)
        self.clock.now += 299
        run["status"] = "running"
        self.assertTrue(store.save_run(run))
        self.clock.now += 1
        self.assertEqual(store.cleanup()["expired_leases"], 1)
        self.assertEqual(store.get_run(reservation.session_token, run["id"])["status"], "failed")
        self.assertEqual(store.cleanup()["expired_leases"], 0)

    def test_retention_cleanup_never_resets_todays_quota_after_restart(self):
        limits = replace(HostedLimits(), retention_seconds=10, lease_seconds=5, global_daily=1)
        store = self.store(limits)
        first = audit()
        reservation = store.reserve_run(None, "192.0.2.1", first)
        self.complete(store, first)
        self.clock.now += 10
        removed = store.cleanup()
        self.assertEqual((removed["removed_runs"], removed["removed_sessions"]), (1, 1))
        self.assertIsNone(store.get_run(reservation.session_token, first["id"]))
        self.assertEqual(self.stored_counts(), (0, 0, 3))
        with self.assertRaises(HostedLimitError) as caught:
            self.store(limits, initialize=False).reserve_run(None, "192.0.2.2", audit())
        self.assertEqual(caught.exception.code, "global_daily_limit")

    def test_daily_allowance_rolls_over_at_utc_midnight(self):
        self.clock.now = int(datetime(2026, 1, 2, 23, 59, 59, tzinfo=timezone.utc).timestamp())
        store = self.store(replace(HostedLimits(), session_daily=1, ip_daily=1, global_daily=1))
        first = audit()
        reservation = store.reserve_run(None, "192.0.2.1", first)
        self.complete(store, first)
        with self.assertRaises(HostedLimitError) as caught:
            store.reserve_run(reservation.session_token, "192.0.2.1", audit())
        self.assertEqual(caught.exception.retry_after, 1)
        self.clock.now += 1
        next_reservation = store.reserve_run(reservation.session_token, "192.0.2.1", audit())
        self.assertFalse(next_reservation.session_created)

    def test_clock_rollback_cannot_reopen_a_previous_days_budget(self):
        store = self.store()
        store.cleanup()
        self.clock.now -= 86_400
        with self.assertRaises(HostedUnavailableError) as caught:
            store.reserve_run(None, "192.0.2.1", audit())
        self.assertEqual(caught.exception.code, "clock_unavailable")
        self.assertEqual(self.stored_counts(), (0, 0, 0))

    def test_invalid_and_oversized_runs_do_not_consume_allowances(self):
        store = self.store(replace(HostedLimits(), max_run_bytes=1024))
        malformed = [None, {}, {**audit(), "status": []}, {**audit(), "mode": []},
                     {**audit(), "id": "../bad"}, {**audit(), "usage": {"bad": float("nan")}},
                     {**audit(), "summary": "x" * 1025}]
        for run in malformed:
            with self.subTest(run=type(run).__name__), self.assertRaises(HostedInputError):
                store.reserve_run(None, "192.0.2.1", run)
        self.assertEqual(self.stored_counts(), (0, 0, 0))

    def test_duplicate_id_cannot_consume_another_allowance_or_change_owner(self):
        store = self.store()
        run = audit()
        reservation = store.reserve_run(None, "192.0.2.1", run)
        with self.assertRaises(HostedInputError) as caught:
            store.reserve_run(None, "192.0.2.2", run)
        self.assertEqual(caught.exception.code, "duplicate_run")
        self.assertEqual(store.get_run(reservation.session_token, run["id"]), run)
        self.assertEqual(self.stored_counts(), (1, 1, 3))

    def test_missing_database_requires_explicit_bootstrap_and_never_recreates_per_request(self):
        with self.assertRaises(HostedUnavailableError) as caught:
            self.store(initialize=False)
        self.assertEqual(caught.exception.status_code, 503)
        self.assertFalse(self.path.exists())
        store = self.store()
        self.path.unlink()
        with self.assertRaises(HostedUnavailableError):
            store.reserve_run(None, "192.0.2.1", audit())
        self.assertFalse(self.path.exists())

    def test_bootstrap_does_not_reset_corrupt_existing_store(self):
        original = b"Not a SQLite database."
        self.path.write_bytes(original)
        for initialize in (False, True):
            with self.subTest(initialize=initialize), self.assertRaises(HostedUnavailableError) as caught:
                self.store(initialize=initialize)
            self.assertNotIn(str(self.path), str(caught.exception))
            self.assertEqual(self.path.read_bytes(), original)

    def test_wrong_version_or_incomplete_schema_fail_closed(self):
        self.store()
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET value='999' WHERE name='schema_version'")
        with self.assertRaises(HostedUnavailableError):
            self.store(initialize=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET value='1' WHERE name='schema_version'")
            connection.execute("DROP TABLE runs")
        with self.assertRaises(HostedUnavailableError):
            self.store(initialize=True)

    def test_invalid_ip_fails_closed_and_mapped_ipv6_cannot_bypass_ip_limit(self):
        store = self.store(replace(HostedLimits(), ip_daily=1))
        for value in (None, True, "unknown", "192.0.2.1, 192.0.2.2", "fe80::1%en0"):
            with self.subTest(value=value), self.assertRaises(HostedUnavailableError) as caught:
                store.reserve_run(None, value, audit())
            self.assertEqual(caught.exception.code, "client_identity_unavailable")
        self.assertEqual(self.stored_counts(), (0, 0, 0))
        run = audit()
        store.reserve_run(None, "192.0.2.1", run)
        self.complete(store, run)
        with self.assertRaises(HostedLimitError) as caught:
            store.reserve_run(None, "::ffff:192.0.2.1", audit())
        self.assertEqual(caught.exception.code, "ip_daily_limit")

    def test_terminal_records_are_immutable_and_unknown_saves_create_nothing(self):
        store = self.store()
        missing = audit()
        self.assertFalse(store.save_run(missing))
        run = audit()
        reservation = store.reserve_run(None, "192.0.2.1", run)
        self.complete(store, run)
        self.assertTrue(store.save_run(run))  # An identical retry is harmless.
        run["question"] = "A stale worker attempted to overwrite the result."
        self.assertFalse(store.save_run(run))
        self.assertNotEqual(store.get_run(reservation.session_token, run["id"])["question"], run["question"])
        self.assertEqual(self.stored_counts(), (1, 1, 3))


if __name__ == "__main__":
    unittest.main()
