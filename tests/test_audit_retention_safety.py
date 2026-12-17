"""ISSUE-AMS-DB-004 — audit retention must NEVER be able to delete business data.

The pre-fix implementation deleted *every* ``audit_log`` row older than
``AMS_AUDIT_RETENTION_DAYS``, whatever its action: reproduced on a copy, 30 days
pruned 595 rows including 91 business-critical ones (all 3 data-wipe baselines,
5 financial hard-delete trail rows that ``entries_register`` reads, 10
auth.logins, 40 account transactions).

The hardened implementation (this file pins it):

* default = disabled (env unset / 0) → deletes nothing;
* when enabled, the DELETE is restricted to the hardcoded technical allow-list
  ``_AUDIT_TECHNICAL_ACTIONS`` (heartbeat + UI/notification/tasker breadcrumbs);
* business rows are unreachable through this path — even an absurd
  ``AMS_AUDIT_RETENTION_DAYS=1`` cannot touch them;
* there is no environment variable that widens the allow-list.

Run:  python -m pytest tests/test_audit_retention_safety.py -q
"""
from __future__ import annotations

import pytest
from sqlalchemy import bindparam, text

from app import create_app, db
from app.services.schema import (
    _AUDIT_TECHNICAL_ACTIONS,
    _ensure_audit_log_retention,
)

ADMIN = "AuditRetentionAdmin"
PW = "audit-retention-test-pw"

OLD = "2026-11-01 00:00:00.000000"   # older than any cutoff used below
BUSINESS_ACTIONS = (
    "auth.login",
    "data.wipe.intentional_baseline",
    "payment.hard_delete",
    "account.transaction.receive",
    "transaction.void.DirectSale",
    "http.post.sales.add_direct_sale",   # business HTTP breadcrumb
    "http.post.masters.add_client",      # business HTTP breadcrumb
)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Fresh app + empty database (pattern shared with the other route tests)."""
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "audit_retention.db"))
    monkeypatch.setenv("AMS_SCHEMA_VERSION", "v44")
    monkeypatch.setenv("DB_HEALTH_SNAPSHOT_PATH", str(tmp_path / "health.json"))
    monkeypatch.setenv("SECRET_KEY", "audit-retention-test")
    monkeypatch.setenv("DEFAULT_ADMIN_USER", ADMIN)
    monkeypatch.setenv("DEFAULT_ADMIN_PASSWORD", PW)
    # Retention must start disabled — mandate: keep audit retention off.
    monkeypatch.delenv("AMS_AUDIT_RETENTION_DAYS", raising=False)
    app = create_app({
        "TESTING": True,
        "INSTANCE_PATH": tmp_path / "instance",
        "ENABLE_BACKGROUND_WORKERS": False,
        "DAILY_BACKUP_SCHEDULER": False,
        "SESSION_COOKIE_SECURE": False,
    })
    assert not app.config.get("AMS_BOOTSTRAP_ERROR")
    yield app


def _seed(app):
    """One old business row per action + one old heartbeat + one fresh heartbeat."""
    import uuid

    def _insert(action, ts):
        db.session.execute(
            text("INSERT INTO audit_log (id, action, timestamp, username) "
                 "VALUES (:i, :a, :ts, 'seed')"),
            {"i": str(uuid.uuid4()), "a": action, "ts": ts},
        )

    with app.app_context():
        for action in BUSINESS_ACTIONS:
            _insert(action, OLD)
        _insert("http.post.system.activity_heartbeat", OLD)
        _insert("http.post.system.activity_heartbeat", "2099-01-01 00:00:00.000000")
        db.session.commit()


def _counts(app):
    with app.app_context():
        business = db.session.execute(
            text("SELECT COUNT(*) FROM audit_log WHERE action NOT LIKE 'http.post.system.activity_heartbeat' "
                 "AND action NOT IN :tech")
            .bindparams(bindparam("tech", expanding=True)),
            {"tech": list(_AUDIT_TECHNICAL_ACTIONS)},
        ).scalar()
        heartbeat_old = db.session.execute(
            text("SELECT COUNT(*) FROM audit_log WHERE action = 'http.post.system.activity_heartbeat' "
                 "AND timestamp = :ts"),
            {"ts": OLD},
        ).scalar()
        heartbeat_total = db.session.execute(
            text("SELECT COUNT(*) FROM audit_log WHERE action = 'http.post.system.activity_heartbeat'")
        ).scalar()
        return business, heartbeat_old, heartbeat_total


def test_default_disabled_deletes_nothing(desk):
    _seed(desk)
    before = _counts(desk)
    with desk.app_context():
        _ensure_audit_log_retention()   # env unset → default 0 → no-op
    assert _counts(desk) == before


def test_enabled_retention_prunes_only_technical_rows(desk, monkeypatch):
    _seed(desk)
    monkeypatch.setenv("AMS_AUDIT_RETENTION_DAYS", "30")
    with desk.app_context():
        _ensure_audit_log_retention()
    business, heartbeat_old, heartbeat_total = _counts(desk)
    assert business == len(BUSINESS_ACTIONS), (
        f"business audit rows deleted: {business} != {len(BUSINESS_ACTIONS)}"
    )
    assert heartbeat_old == 0, "old heartbeat (technical) should be pruned"
    assert heartbeat_total == 1, "fresh heartbeat must survive"


def test_even_aggressive_days_cannot_touch_business_rows(desk, monkeypatch):
    """AMS_AUDIT_RETENTION_DAYS=1 must still leave every business row intact."""
    _seed(desk)
    monkeypatch.setenv("AMS_AUDIT_RETENTION_DAYS", "1")
    with desk.app_context():
        _ensure_audit_log_retention()
    business, heartbeat_old, _ = _counts(desk)
    assert business == len(BUSINESS_ACTIONS)
    assert heartbeat_old == 0


def test_allowlist_is_hardcoded_and_narrow(desk):
    """No env var widens the list; the allow-list holds only technical actions."""
    assert set(_AUDIT_TECHNICAL_ACTIONS) <= {
        "http.post.system.activity_heartbeat",
        "http.post.api.ui_theme_preference_api",
        "http.post.api.api_notifications_due_ack",
        "http.post.system.notifications_set_reminder",
        "http.post.system.notifications_resolve_due",
        "http.post.tasker.api_task_action",
        "http.post.tasker.api_task_delete",
        "http.post.tasker.api_create_task",
    }
    assert not any(a in _AUDIT_TECHNICAL_ACTIONS for a in BUSINESS_ACTIONS)
    # business classes are structurally excluded: no explicit action, no sales/
    # masters/accounts/ledgers breadcrumb may ever enter the list
    assert not any(a.startswith(("auth.", "account.", "transaction.", "data.",
                                 "payment.", "http.post.sales.", "http.post.masters.",
                                 "http.post.accounts.", "http.post.ledgers."))
                   for a in _AUDIT_TECHNICAL_ACTIONS)
