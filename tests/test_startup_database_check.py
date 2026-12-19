"""Disposable local PostgreSQL only; never touches Supabase or DATABASE_URL.

Covers the reload/fresh-start confirmation: exactly one database, allowed
schemas, and a public table set that matches the build — plus the fail-closed
request hook that pauses app use and lists the offending names.
"""
import atexit
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


@pytest.fixture
def engine():
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-startupcheck-') as tmp:
        server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
        # The factory validates a non-empty host, so present the unix socket as
        # localhost with the socket directory as a query parameter (query wins
        # inside the SQLAlchemy/psycopg2 dialect).
        raw = server.get_uri()
        if '?host=' in raw:
            socket_dir = raw.split('?host=', 1)[1]
            url = f'postgresql+psycopg2://postgres:@localhost/postgres?host={socket_dir}'
        else:
            url = raw.replace('postgresql+psycopg://',
                              'postgresql+psycopg2://').replace(
                'postgresql://', 'postgresql+psycopg2://')
        eng = create_engine(url)
        yield eng
        eng.dispose()
        server.cleanup()
        atexit.unregister(server._cleanup)


def _verify(engine, tracking=None, **kwargs):
    from app.services.startup_database_check import verify_startup_database
    return verify_startup_database(engine, tracking, **kwargs)


def test_ok_when_all_expected_tables_exist(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.a (id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE TABLE public.b (id integer PRIMARY KEY)')
    report = _verify(engine, expected={'a', 'b'})
    assert report['ok'], report['issues']
    assert report['database'] and report['public_tables'] == 2


def test_missing_tables_are_listed_by_name(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.a (id integer PRIMARY KEY)')
    report = _verify(engine, expected={'a', 'ghost_table', 'other_missing'})
    assert not report['ok']
    assert any('missing from public schema' in issue
               and 'ghost_table' in issue and 'other_missing' in issue
               for issue in report['issues'])


def test_unknown_tables_are_listed_by_name(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.expected_one (id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE TABLE public.stray_table (id integer PRIMARY KEY)')
    report = _verify(engine, expected={'expected_one'})
    assert not report['ok']
    assert any('unknown table(s) in public schema' in issue and 'stray_table' in issue
               for issue in report['issues'])


def test_marker_archive_and_migration_tables_are_allowed(engine):
    from app.services import postgres_migration_review as review
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.app_table (id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE TABLE public.ams_tracking_consolidation '
                             '(id smallint PRIMARY KEY, status text)')
        conn.exec_driver_sql('CREATE SCHEMA tracking')
        conn.exec_driver_sql('CREATE TABLE tracking.legacy_task '
                             '(id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE SCHEMA ams_migration')
        conn.exec_driver_sql('CREATE TABLE ams_migration.history '
                             '(migration_id text PRIMARY KEY)')
        conn.exec_driver_sql(
            "INSERT INTO ams_migration.history VALUES ('0001_extra')")
        conn.exec_driver_sql('CREATE TABLE public.extra_from_migration '
                             '(id integer PRIMARY KEY)')
    original = review.load_manifest
    fake = [SimpleNamespace(id='0001_extra',
                            sql='CREATE TABLE public.extra_from_migration (id integer);')]
    review.load_manifest = lambda: fake
    try:
        report = _verify(engine, expected={'app_table'})
    finally:
        review.load_manifest = original
    assert report['ok'], report['issues']


def test_supabase_platform_schemas_and_bookkeeping_are_allowed(engine):
    """A real Supabase project: auth/storage/realtime/vault plus known
    bookkeeping tables in public must pass the reload check."""
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.app_table (id integer PRIMARY KEY)')
        # Supabase-managed platform schemas (never written by the app).
        for schema, table in (('auth', 'audit_log_entries'),
                              ('realtime', 'subscription'),
                              ('storage', 'buckets'),
                              ('vault', 'secrets'),
                              ('extensions', 'pg_stat_statements'),
                              ('graphql', 'catalog')):  # noqa: F401 - illustrative
            conn.exec_driver_sql(f'CREATE SCHEMA {schema}')
            conn.exec_driver_sql(f'CREATE TABLE {schema}.{table} (id integer PRIMARY KEY)')
        # Known bookkeeping carried by real databases.
        conn.exec_driver_sql('CREATE TABLE public.migration_history '
                             '(id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE TABLE public."__ams_full_db_meta__" '
                             '(id integer PRIMARY KEY)')
    report = _verify(engine, expected={'app_table'})
    assert report['ok'], report['issues']


def test_unexpected_schema_with_tables_is_blocked(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.app_table (id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE SCHEMA experiments')
        conn.exec_driver_sql('CREATE TABLE experiments.side_table '
                             '(id integer PRIMARY KEY)')
    report = _verify(engine, expected={'app_table'})
    assert not report['ok']
    assert any("unexpected schema 'experiments'" in issue and 'side_table' in issue
               for issue in report['issues'])


def test_second_database_configuration_is_blocked(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.app_table (id integer PRIMARY KEY)')
    matching = SimpleNamespace(url=engine.url)
    assert _verify(engine, matching, expected={'app_table'})['ok']
    other = SimpleNamespace(url=make_url('postgresql://user@localhost/some_other_db'))
    report = _verify(engine, other, expected={'app_table'})
    assert not report['ok']
    assert any('two databases are configured' in issue for issue in report['issues'])


def test_hook_blocks_with_names_and_recovers_without_restart(engine, monkeypatch):
    from flask import Flask
    from models import db
    from app.services import startup_database_check as sdb
    from app.services.startup_database_check import register_startup_database_check

    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.survivor (id integer PRIMARY KEY)')
        conn.exec_driver_sql('CREATE TABLE public.missing_piece '
                             '(id integer PRIMARY KEY)')
        conn.exec_driver_sql('DROP TABLE public.missing_piece')

    # Scope the expected set to this toy database (the factory test below uses
    # the real full model set).
    monkeypatch.setattr(sdb, 'expected_public_tables',
                        lambda: {'survivor', 'missing_piece'})
    app = Flask(__name__, template_folder=str(
        Path(__file__).resolve().parents[1] / 'templates'))
    app.config.update(
        SQLALCHEMY_DATABASE_URI=str(engine.url),
        SQLALCHEMY_BINDS={'tracking': str(engine.url)},
        SECRET_KEY='startup-check-test',
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    db.init_app(app)
    register_startup_database_check(app)
    client = app.test_client()

    # Fresh start: the table is missing -> blocked page naming it.
    resp = client.get('/startup-check-probe')
    assert resp.status_code == 503
    assert b'missing_piece' in resp.data
    assert b'paused for review' in resp.data

    # The database is fixed: the very next reload passes (no restart needed).
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE public.missing_piece '
                             '(id integer PRIMARY KEY)')
    assert client.get('/startup-check-probe-2').status_code == 404
    with app.app_context():
        db.session.remove()


def test_full_factory_reload_check_blocks_and_recovers(engine):
    """create_postgres_app: every request re-confirms one database + tables."""
    from app.postgres_factory import create_postgres_app
    from models import db

    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE ROLE anon; CREATE ROLE authenticated')

    app = create_postgres_app(str(engine.url),
                              {'SECRET_KEY': 'factory-startup-check',
                               'TESTING': True})
    with app.app_context():
        db.create_all()
    client = app.test_client()

    # Gate + consolidation + startup check all pass on a healthy database.
    first = client.get('/login')
    assert first.status_code == 200, first.data[:500]

    # Drop an application table: the next reload pauses and names it.
    with engine.begin() as conn:
        conn.exec_driver_sql('DROP TABLE public.settings')
    blocked = client.get('/login')
    assert blocked.status_code == 503
    assert b'settings' in blocked.data

    # Recreate the table (as a migration or import would): reload recovers.
    with app.app_context():
        db.create_all()
    assert client.get('/login').status_code == 200
    with app.app_context():
        db.session.remove()
