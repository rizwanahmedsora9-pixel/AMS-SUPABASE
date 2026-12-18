"""Only disposable local PostgreSQL is used; no configured database is touched."""
import atexit
import sqlite3
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from app.services.sqlite_online_preflight import check_target


@pytest.fixture
def setup(tmp_path):
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-preflight-') as directory:
        server = pgserver.get_server(Path(directory) / 'pg', cleanup_mode='stop')
        uri = server.get_uri().replace('postgresql+psycopg://', 'postgresql+psycopg2://').replace('postgresql://', 'postgresql+psycopg2://')
        engine = create_engine(uri)
        main, tracking = tmp_path / 'main.db', tmp_path / 'tracking.db'
        with sqlite3.connect(main) as db:
            db.executescript("CREATE TABLE client(id INTEGER PRIMARY KEY, name TEXT, note TEXT); INSERT INTO client VALUES(1, 'long name', 'note'); CREATE TABLE missing(id INTEGER PRIMARY KEY);")
        with sqlite3.connect(tracking) as db:
            db.executescript('CREATE TABLE tasker_task(id INTEGER PRIMARY KEY); INSERT INTO tasker_task VALUES(1)')
        with engine.begin() as c:
            c.exec_driver_sql('CREATE SCHEMA tracking')
            c.exec_driver_sql('CREATE TABLE public.client(id integer primary key, name varchar(3), extra text not null)')
            c.exec_driver_sql("INSERT INTO public.client VALUES (99, 'abc', 'kept')")
        yield engine, main, tracking
        engine.dispose()
        server.cleanup()
        atexit.unregister(server._cleanup)


def test_schema_issues_are_reported_without_writes(setup):
    engine, main, tracking = setup
    original = main.read_bytes()
    issues = check_target(engine, main, tracking)
    assert any('public.missing' in item for item in issues)
    assert any('tracking.tasker_task' in item for item in issues)
    assert any('public.client.note' in item for item in issues)
    assert any('public.client.extra' in item for item in issues)
    assert any('public.client.name' in item and 'too long' in item for item in issues)
    assert main.read_bytes() == original
    with engine.connect() as c:
        assert c.exec_driver_sql('SELECT id, name, extra FROM public.client').all() == [(99, 'abc', 'kept')]


def test_optional_tracking_is_not_checked(setup):
    engine, main, _ = setup
    assert not any('tracking.' in item for item in check_target(engine, main))


def test_primary_key_mismatch_and_clean_target(setup):
    engine, main, _ = setup
    with engine.begin() as c:
        c.exec_driver_sql('DROP TABLE public.client')
        c.exec_driver_sql('CREATE TABLE public.client(id integer, name text, note text)')
        c.exec_driver_sql('CREATE TABLE public.missing(id integer primary key)')
    assert any('Primary key mismatch: public.client' == item for item in check_target(engine, main))
    with engine.begin() as c:
        c.exec_driver_sql('ALTER TABLE public.client ADD PRIMARY KEY (id)')
    assert check_target(engine, main) == []
