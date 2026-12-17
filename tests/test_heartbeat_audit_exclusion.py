"""ISSUE-AMS-DB-001 — the presence heartbeat must not append ``audit_log`` rows.

Root cause pinned down here (see DB_GROWTH_FORENSIC_REPORT_2026-12-16.md):

* every visible browser tab POSTs ``/api/activity/heartbeat`` once a minute
  (``templates/layout.html``, ``HEARTBEAT_MS = 60000``);
* ``app/hooks.py::_stamp_actor_on_crud`` wrote one ``audit_log`` row for
  **every** authenticated 2xx/3xx mutating request, with no exclusion for the
  heartbeat — measured 16,480 rows (83.6 % of ``audit_log``, ~4.8 MB);
* presence tracking itself is **independent**: the endpoint calls
  ``app/services/presence.py::record_heartbeat`` which upserts
  ``activity_session`` on its own session, before the hook ever runs.

The fix under test is code-only: the hook now returns early for endpoint
``system.activity_heartbeat`` (path ``/api/activity/heartbeat``).  Nothing is
deleted; no schema changes; no retention enabled.

Run:  python -m pytest tests/test_heartbeat_audit_exclusion.py -q
"""
from __future__ import annotations

import pytest

from app import create_app
from models import ActivityEvent, ActivitySession, AuditLog, db

ADMIN = "HeartbeatAuditAdmin"
PW = "heartbeat-audit-test-pw"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Fresh app + empty database (pattern shared with the other route tests)."""
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "heartbeat_audit.db"))
    monkeypatch.setenv("AMS_SCHEMA_VERSION", "v44")
    monkeypatch.setenv("DB_HEALTH_SNAPSHOT_PATH", str(tmp_path / "health.json"))
    monkeypatch.setenv("SECRET_KEY", "heartbeat-audit-test")
    monkeypatch.setenv("DEFAULT_ADMIN_USER", ADMIN)
    monkeypatch.setenv("DEFAULT_ADMIN_PASSWORD", PW)
    app = create_app({
        "TESTING": True,
        "INSTANCE_PATH": tmp_path / "instance",
        "ENABLE_BACKGROUND_WORKERS": False,
        "DAILY_BACKUP_SCHEDULER": False,
        "SESSION_COOKIE_SECURE": False,
    })
    assert not app.config.get("AMS_BOOTSTRAP_ERROR")
    yield app


def _login(web):
    r = web.post("/login", data={"username": ADMIN, "password": PW})
    assert r.status_code == 302, f"login failed: {r.status_code}"


def _heartbeat(web, path="/"):
    return web.post(
        "/api/activity/heartbeat",
        json={"path": path, "title": "Test", "visible": True, "idle_sec": 0},
    )


def test_heartbeat_is_not_audited_but_presence_still_works(desk):
    """No audit row per beat; activity_session presence still upserts."""
    web = desk.test_client()
    _login(web)

    with desk.app_context():
        before_audit = AuditLog.query.filter_by(
            action="http.post.system.activity_heartbeat"
        ).count()
        assert before_audit == 0

    r1 = _heartbeat(web)
    assert r1.status_code == 200, r1.status_code
    assert r1.get_json() == {"ok": True}
    r2 = _heartbeat(web)
    assert r2.status_code == 200
    assert r2.get_json() == {"ok": True}

    with desk.app_context():
        # 1) the fix: zero heartbeat audit rows after two beats
        hb_audit = AuditLog.query.filter_by(
            action="http.post.system.activity_heartbeat"
        ).count()
        assert hb_audit == 0, f"heartbeat must not be audited, found {hb_audit} rows"
        # 2) presence is tracked independently: one session row.  beat_count is
        #    3 because a successful login already performs its own initial beat
        #    (app/blueprints/auth.py calls record_heartbeat) plus the two beats
        #    sent above — i.e. every beat is still counted, none are lost.
        sessions = ActivitySession.query.all()
        assert len(sessions) == 1, f"expected 1 presence row, got {len(sessions)}"
        assert sessions[0].beat_count == 3, sessions[0].beat_count
        assert sessions[0].last_heartbeat_at is not None
        assert sessions[0].username == ADMIN


def test_login_logout_activity_and_audit_survive(desk):
    """Login/logout tracking and their audit rows are untouched by the fix.

    Real behaviour pinned by the production snapshot (2026-12-16):
    login writes an ``auth.login`` audit row (``utils/sessions.py::
    open_login_session``) plus the hook's ``http.post.auth.login`` row and one
    successful-login activity row; logout writes ``auth.logout``
    (``utils/sessions.py::close_login_session``).  The hook's own logout
    branch never fires under Flask-Login 0.6 (``logout_user()`` clears
    ``current_user`` before ``after_request``) — production has 0
    ``action='logout'`` activity rows, so this test asserts the records that
    actually exist, not aspirational ones.
    """
    web = desk.test_client()
    _login(web)

    with desk.app_context():
        login_rows = ActivityEvent.query.filter_by(
            category="login", action="login", result="success"
        ).count()
        assert login_rows == 1, f"expected 1 successful-login activity row, got {login_rows}"
        explicit_login_audit = AuditLog.query.filter_by(action="auth.login").count()
        assert explicit_login_audit == 1, f"auth.login audit missing: {explicit_login_audit}"
        hook_login_audit = AuditLog.query.filter_by(
            action="http.post.auth.login"
        ).count()
        assert hook_login_audit == 1, f"http.post.auth.login audit missing: {hook_login_audit}"

    r = web.post("/logout")
    assert r.status_code in (302, 303), r.status_code

    with desk.app_context():
        logout_audit = AuditLog.query.filter_by(action="auth.logout").count()
        assert logout_audit == 1, f"logout audit row missing: {logout_audit}"
        # the heartbeat exclusion must not have touched login/logout history
        assert ActivityEvent.query.filter_by(
            category="login", action="login", result="success"
        ).count() == 1


def test_business_post_still_writes_audit_rows(desk):
    """Control: a normal authenticated POST still produces hook + explicit audit rows."""
    web = desk.test_client()
    _login(web)

    with desk.app_context():
        before_hook = AuditLog.query.filter_by(
            action="http.post.system.sidebar_settings_reset"
        ).count()
        before_explicit = AuditLog.query.filter_by(action="update").count()
        assert before_hook == 0 and before_explicit == 0

    r = web.post("/settings/sidebar/reset")
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:200])
    assert r.get_json().get("ok") is True

    with desk.app_context():
        hook_rows = AuditLog.query.filter_by(
            action="http.post.system.sidebar_settings_reset"
        ).count()
        assert hook_rows == 1, f"business POST must still be audited, got {hook_rows}"
        explicit_rows = AuditLog.query.filter_by(action="update").filter(
            AuditLog.details.like("%Sidebar layout reset%")
        ).count()
        assert explicit_rows == 1, f"explicit business audit missing: {explicit_rows}"


def test_existing_audit_rows_are_never_deleted(desk):
    """The exclusion only stops new rows — pre-existing audit history survives."""
    web = desk.test_client()
    _login(web)

    with desk.app_context():
        seed = AuditLog(
            user_id=1,
            username="seed",
            action="data.test.seed",
            details="pre-existing audit row that must survive every request",
        )
        db.session.add(seed)
        db.session.commit()
        seed_id = seed.id
        total_before = AuditLog.query.count()

    for _ in range(3):
        assert _heartbeat(web).status_code == 200
    assert web.post("/settings/sidebar/reset").status_code == 200

    with desk.app_context():
        surviving = AuditLog.query.get(seed_id)
        assert surviving is not None, "pre-existing audit row was deleted!"
        assert surviving.details.startswith("pre-existing audit row")
        total_after = AuditLog.query.count()
        # 3 heartbeats add 0 rows; sidebar reset adds exactly 2 (hook + explicit)
        assert total_after == total_before + 2, (total_before, total_after)
        assert AuditLog.query.filter_by(
            action="http.post.system.activity_heartbeat"
        ).count() == 0


def test_heartbeat_exclusion_does_not_leak_to_other_endpoints(desk):
    """Only the heartbeat endpoint is excluded; any other POST is still audited."""
    web = desk.test_client()
    _login(web)

    # two different paths on the excluded endpoint: still no audit rows
    assert _heartbeat(web, path="/direct_sales").status_code == 200
    assert _heartbeat(web, path="/tasker/").status_code == 200

    # a POST to a *different* endpoint with a heartbeat-ish method: audited
    r = web.post("/settings/sidebar/reset")
    assert r.status_code == 200

    with desk.app_context():
        assert AuditLog.query.filter_by(
            action="http.post.system.activity_heartbeat"
        ).count() == 0
        assert AuditLog.query.filter_by(
            action="http.post.system.sidebar_settings_reset"
        ).count() == 1
