"""Offline SQL-shape and maintenance safety checks, no PostgreSQL server."""
import sqlite3
from types import SimpleNamespace
import pytest
from sqlalchemy import create_engine, text
from app.services import lookups, import_artifacts
from migrate_sqlite_to_supabase import inspect_source


def test_reject_duplicate_delivery_people_before_any_import():
    conn = sqlite3.connect(':memory:')
    conn.execute('CREATE TABLE delivery_person (id INTEGER PRIMARY KEY, name TEXT NOT NULL)')
    conn.executemany('INSERT INTO delivery_person VALUES (?, ?)', [(1, 'Alice'), (2, '  ALICE ')])
    with pytest.raises(ValueError, match='duplicate normalized names'):
        inspect_source(conn)


def test_no_fake_integrity_success_on_postgres(monkeypatch):
    class Session:
        def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
        def execute(self, *args): pytest.fail('no SQLite audit SQL should run')
    monkeypatch.setattr(import_artifacts, 'db', SimpleNamespace(session=Session()))
    ok, reason = import_artifacts.verify_post_import_integrity()
    assert not ok and 'unavailable' in reason


def test_delivery_postgres_insert_uses_upsert_and_boolean(monkeypatch):
    class Query:
        def filter(self, *args): return self
        def first(self): return None
    class Model:
        query = Query()
        name = lookups.DeliveryPerson.name
    class Result:
        def __init__(self, row): self.row = row
        def fetchone(self): return self.row
    class Connection:
        dialect = SimpleNamespace(name='postgresql')
        def __init__(self): self.calls = []
        def execute(self, sql, params):
            self.calls.append((str(sql), params))
            return Result((17,)) if str(sql).startswith('SELECT') else Result(None)
    conn = Connection()
    person = SimpleNamespace(is_active=True, phone=None, name_ur=None)
    class Session:
        def execute(self, sql, params): return Result(None)
        def connection(self): return conn
        def get(self, model, id): assert id == 17; return person
    monkeypatch.setattr(lookups, 'DeliveryPerson', Model)
    monkeypatch.setattr(lookups, 'db', SimpleNamespace(session=Session()))
    assert lookups.get_or_create_delivery_person('Alice') is person
    sql = conn.calls[0][0]
    assert 'ON CONFLICT DO NOTHING' in sql and 'TRUE' in sql
    assert 'INSERT OR IGNORE' not in sql


def test_sqlite_import_integrity_still_checks(monkeypatch):
    engine = create_engine('sqlite://')
    with engine.connect() as conn:
        class Session:
            def get_bind(self): return conn.engine
            def execute(self, sql): return conn.execute(sql)
        monkeypatch.setattr(import_artifacts, 'db', SimpleNamespace(session=Session()))
        assert import_artifacts.verify_post_import_integrity() == (True, 'ok')


def test_data_reset_rejects_non_sqlite_before_form_and_file_access(monkeypatch):
    from importlib import import_module
    route = import_module('app.blueprints.misc._wipe_delete_selected_data')
    monkeypatch.setattr(route, 'current_user', SimpleNamespace(role='admin'))
    monkeypatch.setattr(route, 'db', SimpleNamespace(engine=SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))))
    message, status = route.delete_selected_data.__wrapped__()
    assert status == 400 and 'Supabase' in message


def test_sqlite_heartbeat_cannot_create_local_file_on_postgres(monkeypatch, tmp_path):
    from flask import Flask
    from utils import sessions
    session = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name='postgresql')))
    monkeypatch.setattr(sessions, 'db', SimpleNamespace(session=session))
    app = Flask(__name__)
    app.config['APP_DB_PATH'] = str(tmp_path / 'must-not-exist.db')
    with app.app_context():
        with pytest.raises(RuntimeError, match='unavailable'):
            sessions._write_heartbeat_sqlite('sid', 'time', None)
    assert not (tmp_path / 'must-not-exist.db').exists()


def test_grn_date_filter_compiles_on_both_dialects():
    from datetime import date
    from sqlalchemy import func, select
    from sqlalchemy.dialects import postgresql, sqlite
    from models import GRN
    statement = select(GRN.id).where(func.date(GRN.date_posted) >= date(2026, 1, 1))
    for dialect in (sqlite.dialect(), postgresql.dialect()):
        assert 'date(' in str(statement.compile(dialect=dialect)).lower()
