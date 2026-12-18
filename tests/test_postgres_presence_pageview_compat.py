"""Isolated disposable-PostgreSQL checks for the Phase-2 SQL fixes.

Never touches Supabase or any real database: spins up a local pgserver
instance, creates only the schema these code paths need, and runs the exact
SQL that used to fail on PostgreSQL (qmark binds, `username IS :u`,
`visible = 0`).
"""
import atexit
import tempfile
from pathlib import Path

import pytest
from flask import Flask


@pytest.fixture
def pg_app():
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-pg-compat-') as tmp:
        server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
        url = (server.get_uri()
               .replace('postgresql+psycopg://', 'postgresql+psycopg2://')
               .replace('postgresql://', 'postgresql+psycopg2://'))
        app = Flask(__name__)
        app.config.update(
            SQLALCHEMY_DATABASE_URI=url,
            SQLALCHEMY_BINDS={'tracking': url},
            SECRET_KEY='pg-compat-test',
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        from models import db
        db.init_app(app)
        try:
            with app.app_context():
                db.create_all()
                # migration 0017 columns are raw SQL only (not on the ORM model)
                with db.engine.begin() as conn:
                    conn.exec_driver_sql(
                        'ALTER TABLE user_login_session '
                        'ADD COLUMN IF NOT EXISTS last_active_at timestamp')
                    conn.exec_driver_sql(
                        'ALTER TABLE user_login_session '
                        'ADD COLUMN IF NOT EXISTS activity_state varchar(20)')
                yield app
                db.session.remove()
        finally:
            try:
                server.cleanup()
                atexit.unregister(server._cleanup)
            except Exception:
                pass


def test_page_view_bucket_upsert_works_on_postgresql(pg_app):
    from app.services.activity_capture import _upsert_bucket
    from models import ActivityEvent, db

    with pg_app.app_context():
        _upsert_bucket('202612171500', None, None, '/dashboard', 'Dashboard')
        _upsert_bucket('202612171500', None, None, '/dashboard', 'Dashboard')
        rows = ActivityEvent.query.filter_by(
            category='view', bucket_minute='202612171500', path='/dashboard',
        ).all()
        assert len(rows) == 1, f'duplicate buckets on PG: {len(rows)}'
        assert int(rows[0].hits or 0) == 2

        # Named-user bucket also aggregates (null-safe match branch)
        _upsert_bucket('202612171501', 1, 'Manager', '/clients', 'Clients')
        _upsert_bucket('202612171501', 1, 'Manager', '/clients', 'Clients')
        named = ActivityEvent.query.filter_by(
            category='view', bucket_minute='202612171501', path='/clients',
        ).all()
        assert len(named) == 1
        assert int(named[0].hits or 0) == 2


def test_presence_mirror_and_close_work_on_postgresql(pg_app):
    from datetime import timedelta

    from app.services.presence import _mirror_to_login_session, close_presence
    from models import ActivitySession, UserLoginSession, db, pk_model_now

    with pg_app.app_context():
        old = pk_model_now() - timedelta(minutes=10)
        db.session.add(UserLoginSession(
            sid='pg-sid', user_id=1, username='Manager',
            last_seen_at=old, ended_at=None,
        ))
        db.session.add(ActivitySession(
            activity_sid='pg-sid', user_id=1, username='Manager',
            visible=True,
        ))
        db.session.commit()

        now = pk_model_now()
        _mirror_to_login_session('pg-sid', now, now, visible=True)
        state, last_seen, last_active = db.session.execute(
            db.text('SELECT activity_state, last_seen_at, last_active_at '
                    'FROM user_login_session WHERE sid = :s'),
            {'s': 'pg-sid'},
        ).fetchone()
        assert state == 'working'
        assert last_seen is not None
        assert last_active is not None

        close_presence('pg-sid')
        db.session.expire_all()
        row = ActivitySession.query.filter_by(activity_sid='pg-sid').one()
        assert row.ended_at is not None
        assert row.visible is False


def test_preview_purge_runs_read_only_on_postgresql(pg_app):
    from datetime import timedelta

    from app.services.activity_capture import preview_purge
    from models import ActivityEvent, db, pk_model_now

    with pg_app.app_context():
        db.session.add(ActivityEvent(
            occurred_at=pk_model_now() - timedelta(days=60),
            category='view', action='view', result='success',
            bucket_minute='202610181200', path='/old', hits=1,
        ))
        db.session.commit()
        before = ActivityEvent.query.count()
        counts = preview_purge()
        assert counts['detail']['views'] >= 1
        assert ActivityEvent.query.count() == before, 'preview must not delete'
