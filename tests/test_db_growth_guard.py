"""DB growth guards — the fixes for the "database reached 23 MB in days" report.

Pins down (see DB_GROWTH_REPORT.md):

* the presence heartbeat (POST /api/activity/heartbeat, one per visible tab per
  60 s) must NOT write an ``audit_log`` row — before the fix this single hook
  wrote 96% of ALL rows a shop day produced;
* a real mutating request still writes exactly one audit row;
* boot-time retention actually prunes ``audit_log`` (default 365 days) and the
  log stores (``activity_event`` / ``activity_session`` / ``user_login_session``
  ended rows) without needing a cron;
* ``cleanup-db-copies`` removes stale full-DB copies from ``instance/`` with a
  dry-run default and never touches the live database;
* ``vacuum`` reclaims purged pages.
"""
from datetime import timedelta

import pytest

from app import create_app
from models import AuditLog, db, pk_model_now


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'growth.db'))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health_snapshot.json'))
    monkeypatch.setenv('SECRET_KEY', 'growth-guard-test')
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'GrowthAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'growth-admin-pass-1')
    monkeypatch.delenv('AMS_AUDIT_RETENTION_DAYS', raising=False)
    app = create_app({'TESTING': True, 'INSTANCE_PATH': tmp_path / 'instance',
                      'ENABLE_BACKGROUND_WORKERS': False, 'DAILY_BACKUP_SCHEDULER': False,
                      'SESSION_COOKIE_SECURE': False})
    assert not app.config.get('AMS_BOOTSTRAP_ERROR')
    web = app.test_client()
    assert web.post('/login', data={'username': 'GrowthAdmin',
                                    'password': 'growth-admin-pass-1'}).status_code == 302
    return app, web


def _audit_count(app):
    with app.app_context():
        return AuditLog.query.count()


def test_heartbeat_posts_write_no_audit_rows(desk):
    """60 heartbeats (one visible hour) must add zero audit_log rows."""
    app, web = desk
    before = _audit_count(app)
    for i in range(60):
        r = web.post('/api/activity/heartbeat',
                     json={'path': '/', 'title': 'Home', 'visible': True,
                           'idle_sec': i, 'session_sec': i})
        assert r.status_code in (200, 204)
    assert _audit_count(app) == before


def test_real_mutating_request_still_audited(desk):
    """The exemption is telemetry-only: a business POST keeps its audit row."""
    app, web = desk
    before = _audit_count(app)
    r = web.post('/add_client', data={'name': 'Growth Client', 'code': 'GC-1',
                                      'category': 'cement'}, follow_redirects=False)
    assert r.status_code in (302, 303)
    assert _audit_count(app) == before + 1


def test_heartbeat_presence_still_recorded(desk):
    """The heartbeat keeps its real record in activity_session."""
    app, web = desk
    from models import ActivitySession
    r = web.post('/api/activity/heartbeat',
                 json={'path': '/clients', 'title': 'Clients', 'visible': True,
                       'idle_sec': 0, 'session_sec': 5})
    assert r.status_code in (200, 204)
    with app.app_context():
        row = ActivitySession.query.first()
        assert row is not None
        assert row.current_path == '/clients'
        assert (row.beat_count or 0) >= 1


def test_audit_log_retention_prunes_old_rows(desk, monkeypatch):
    """Unset AMS_AUDIT_RETENTION_DAYS now means 365 days (was: keep for ever)."""
    app, web = desk
    with app.app_context():
        old = pk_model_now() - timedelta(days=400)
        fresh = pk_model_now()
        for when, tag in ((old, 'ancient'), (fresh, 'recent')):
            db.session.add(AuditLog(username='GrowthAdmin', action=f'test.{tag}',
                                    details='x', timestamp=when))
        db.session.commit()
    monkeypatch.delenv('AMS_AUDIT_RETENTION_DAYS', raising=False)
    from app.services.schema import _ensure_audit_log_retention
    with app.app_context():
        _ensure_audit_log_retention()
    with app.app_context():
        actions = {row.action for row in AuditLog.query.all()}
        assert 'test.ancient' not in actions
        assert 'test.recent' in actions


def test_audit_log_retention_zero_keeps_everything(desk, monkeypatch):
    """AMS_AUDIT_RETENTION_DAYS=0 is the explicit "keep for ever" escape hatch."""
    app, web = desk
    with app.app_context():
        db.session.add(AuditLog(username='GrowthAdmin', action='test.ancient',
                                details='x', timestamp=pk_model_now() - timedelta(days=4000)))
        db.session.commit()
    monkeypatch.setenv('AMS_AUDIT_RETENTION_DAYS', '0')
    from app.services.schema import _ensure_audit_log_retention
    with app.app_context():
        _ensure_audit_log_retention()
    with app.app_context():
        assert AuditLog.query.filter_by(action='test.ancient').count() == 1


def test_log_store_retention_prunes_ended_login_sessions(desk):
    """purge() now bounds user_login_session too (ended rows only)."""
    app, web = desk
    with app.app_context():
        from models import UserLoginSession
        ancient = pk_model_now() - timedelta(days=200)
        db.session.add(UserLoginSession(sid='a' * 32, user_id=1, username='GrowthAdmin',
                                        role='admin', created_at=ancient,
                                        last_seen_at=ancient, ended_at=ancient))
        db.session.add(UserLoginSession(sid='b' * 32, user_id=1, username='GrowthAdmin',
                                        role='admin', created_at=ancient,
                                        last_seen_at=ancient, ended_at=None))  # still open
        db.session.commit()
    from app.services.activity_capture import purge
    with app.app_context():
        removed = purge(retention_days_events=365, retention_days_views=30,
                        retention_days_sessions=90)
    assert removed['user_login_session'] == 1
    with app.app_context():
        from models import UserLoginSession
        # The ended ancient row is gone; the still-open row (and the fixture's
        # own live session) survive.
        assert UserLoginSession.query.filter_by(sid='a' * 32).count() == 0
        open_row = UserLoginSession.query.filter_by(sid='b' * 32).one()
        assert open_row.ended_at is None


def test_cleanup_db_copies_keeps_newest_and_never_touches_live_db(desk):
    app, web = desk
    from app.services.maintenance import cleanup_db_copies
    instance = app.instance_path
    from pathlib import Path
    import os
    inst = Path(instance)
    inst.mkdir(parents=True, exist_ok=True)
    (inst / 'migration').mkdir(exist_ok=True)
    for i in (1, 2, 3, 4):
        p = inst / f'backup-2026010{i}-000000.db'
        p.write_text('copy')
        os.utime(p, (1_000_000_000 + i, 1_000_000_000 + i))
    (inst / 'migration' / 'pre_full_db_import_20260101_090000.db').write_text('copy')
    # the live DB sits in the instance dir too (APP_DB_PATH) — must survive
    live = Path(os.environ['APP_DB_PATH'])

    dry = cleanup_db_copies(app, keep=2, apply=False)
    assert dry['applied'] is False
    assert len(dry['kept']) == 3          # 2 backups + 1 pre-import
    assert len(dry['would_remove']) == 2  # the 2 oldest backups
    assert live.exists()                  # dry run deletes nothing

    done = cleanup_db_copies(app, keep=2, apply=True)
    assert done['applied'] is True
    assert len(done['removed']) == 2
    assert live.exists()
    left = sorted(p.name for p in inst.glob('backup-*.db'))
    assert left == ['backup-20260103-000000.db', 'backup-20260104-000000.db']
    assert (inst / 'migration' / 'pre_full_db_import_20260101_090000.db').exists()


def test_vacuum_runs_and_reports_bytes(desk):
    app, web = desk
    from app.services.maintenance import vacuum_database
    result = vacuum_database(app)
    assert result['ok'] is True
    assert result['after_bytes'] > 0
    assert result['reclaimed_bytes'] >= 0
