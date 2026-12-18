"""Phase-2 compatibility fixes — written for the verification phase.

Covers (written 2026-12-17, execution deferred until the testing phase):
  * close_presence closes a presence row with a portable boolean update
  * _mirror_to_login_session updates user_login_session with named binds
  * _upsert_bucket matches NULL usernames portably and never double-inserts
    the same minute bucket
  * preview_purge counts without deleting anything
"""
import pytest

from app import create_app


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'app.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'Manager')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'compat-test-password')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only', 'ENABLE_BACKGROUND_WORKERS': False})


def test_close_presence_ends_row_with_portable_boolean(app):
    from models import ActivitySession, db
    from app.services.presence import close_presence

    with app.app_context():
        row = ActivitySession(
            activity_sid='sid-close', user_id=1, username='Manager',
            visible=True,
        )
        db.session.add(row)
        db.session.commit()
        close_presence('sid-close')
        db.session.expire_all()
        row = ActivitySession.query.filter_by(activity_sid='sid-close').one()
        assert row.ended_at is not None
        assert row.visible is False


def test_mirror_updates_login_session_with_named_binds(app):
    from datetime import timedelta

    from models import UserLoginSession, db, pk_model_now
    from app.services.presence import _mirror_to_login_session

    old = pk_model_now() - timedelta(minutes=10)
    with app.app_context():
        row = UserLoginSession(
            sid='sid-mirror', user_id=1, username='Manager',
            last_seen_at=old, ended_at=None,
        )
        db.session.add(row)
        db.session.commit()
        now = pk_model_now()
        _mirror_to_login_session('sid-mirror', now, now, visible=True)
        # The mirror columns (migration 0017) are raw SQL only — the ORM model
        # does not map them, so read them through a direct SELECT.
        from sqlalchemy import text
        state, last_seen, last_active = db.session.execute(
            text('SELECT activity_state, last_seen_at, last_active_at '
                 'FROM user_login_session WHERE sid = :s'),
            {'s': 'sid-mirror'},
        ).fetchone()
        def _as_dt(value):
            # Raw text SELECTs return SQLite's stored ISO string; the ORM
            # fixture wrote a datetime. Normalise both before comparing.
            if isinstance(value, str):
                from datetime import datetime
                return datetime.fromisoformat(value)
            return value

        assert state == 'working'
        assert last_seen is not None and _as_dt(last_seen) >= old
        assert last_active is not None


def test_upsert_bucket_null_username_and_hit_aggregation(app):
    from app.services.activity_capture import _upsert_bucket
    from models import ActivityEvent, db

    with app.app_context():
        _upsert_bucket('202612171200', None, None, '/dashboard', 'Dashboard')
        _upsert_bucket('202612171200', None, None, '/dashboard', 'Dashboard')
        rows = ActivityEvent.query.filter_by(
            category='view', bucket_minute='202612171200', path='/dashboard',
        ).all()
        assert len(rows) == 1, f'duplicate buckets: {len(rows)}'
        assert int(rows[0].hits or 0) == 2


def test_preview_purge_counts_without_deleting(app):
    from datetime import timedelta

    from app.services.activity_capture import preview_purge
    from models import ActivityEvent, db, pk_model_now

    with app.app_context():
        stale = ActivityEvent(
            occurred_at=pk_model_now() - timedelta(days=60),
            category='view', action='view', result='success',
            bucket_minute='202610181200', path='/old', hits=1,
        )
        db.session.add(stale)
        db.session.commit()
        before = ActivityEvent.query.count()
        counts = preview_purge()
        assert counts['detail']['views'] >= 1
        assert ActivityEvent.query.count() == before, 'preview must not delete'
        assert counts['activity_event'] >= counts['detail']['views']
