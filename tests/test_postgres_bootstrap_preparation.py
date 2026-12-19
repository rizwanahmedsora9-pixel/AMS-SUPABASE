"""Offline configuration and fail-closed tests: no PostgreSQL is contacted."""
from types import SimpleNamespace

import pytest
from sqlalchemy import Column, Integer, MetaData, Table, insert
from sqlalchemy.dialects import postgresql
from sqlalchemy.pool import NullPool

from app.services.postgres_config import prepare_postgres_bind_config
from app.services.errors import begin_write_transaction


def test_normalized_dual_bind_options_for_serverless():
    config = prepare_postgres_bind_config('postgres://user:secret@db.example:6543/erp', vercel=True)
    assert config['SQLALCHEMY_DATABASE_URI'] == 'postgresql://user:secret@db.example:6543/erp'
    assert config['SQLALCHEMY_ENGINE_OPTIONS']['poolclass'] is NullPool
    tracking = config['SQLALCHEMY_BINDS']['tracking']
    assert tracking['url'] == config['SQLALCHEMY_DATABASE_URI']
    assert tracking['poolclass'] is NullPool
    # One database, one schema: no schema translation — the tracking bind
    # renders bare table names in the default (public) schema.
    assert 'execution_options' not in tracking or \
        'schema_translate_map' not in (tracking.get('execution_options') or {})
    table = Table('tasker_task', MetaData(), Column('id', Integer, primary_key=True))
    sql = str(insert(table).compile(dialect=postgresql.dialect()))
    assert 'tracking.' not in sql
    assert 'tasker_task' in sql


def test_non_vercel_does_not_force_null_pool():
    config = prepare_postgres_bind_config('postgresql+psycopg2://host/erp')
    assert 'poolclass' not in config['SQLALCHEMY_ENGINE_OPTIONS']
    assert 'poolclass' not in config['SQLALCHEMY_BINDS']['tracking']


@pytest.mark.parametrize('url', ['', 'sqlite:///test.db', 'postgresql+asyncpg://host/db', 'postgres://[invalid'])
def test_reject_bad_or_non_psycopg_urls(url):
    with pytest.raises(ValueError):
        prepare_postgres_bind_config(url)


def test_postgres_financial_lock_without_rollback():
    class Session:
        def __init__(self):
            self.statements = []
            self.info = {}
            self.transaction = SimpleNamespace(is_active=True)
        def get_transaction(self): return self.transaction
        def get_nested_transaction(self): return None
        def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
        def rollback(self): raise AssertionError('must not roll back')
        def connection(self): return self
        def exec_driver_sql(self, sql): self.statements.append(sql)
    session = Session()
    assert begin_write_transaction(session) >= 0
    assert session.statements == ["SELECT pg_advisory_xact_lock(hashtext('ams_financial_write'))"]
    assert session.info['_ams_financial_lock_transaction'] is session.transaction


def test_other_dialects_refuse_before_rollback():
    class Session:
        def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name='mysql'))
        def rollback(self): raise AssertionError('must not roll back')
    with pytest.raises(RuntimeError, match='not implemented'):
        begin_write_transaction(Session())


def test_postgres_lock_failure_propagates():
    class Session:
        def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
        def get_nested_transaction(self): return None
        def connection(self): return self
        def exec_driver_sql(self, sql): raise RuntimeError('lock failed')
        def rollback(self): raise AssertionError('must not roll back')
    with pytest.raises(RuntimeError, match='lock failed'):
        begin_write_transaction(Session())


def test_full_db_routes_refuse_postgres_before_file_operations(monkeypatch):
    from flask import Flask
    from blueprints.import_export import _pages_full_db as routes
    app = Flask(__name__)
    monkeypatch.setattr(routes, '_require_admin_root', lambda: None)
    monkeypatch.setattr(routes, 'db', SimpleNamespace(engine=SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))))
    monkeypatch.setattr(routes, '_target_db_path', lambda: pytest.fail('local path accessed'))
    with app.test_request_context('/full_db_export'):
        message, status = routes.full_db_export.__wrapped__()
        assert status == 409 and 'Supabase' in message
    with app.test_request_context('/full_db_import', method='POST', headers={'Accept': 'application/json'}):
        response, status = routes.full_db_import.__wrapped__()
        assert status == 409 and b'Supabase' in response.get_data()


def test_daily_backup_routes_refuse_postgres(monkeypatch):
    from app.blueprints.system import daily_backup as routes
    monkeypatch.setattr(routes, '_backup_admin_guard', lambda: None)
    monkeypatch.setattr(routes, 'db', SimpleNamespace(engine=SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))))
    for fn in (routes.daily_backup_settings_save, routes.daily_backup_run_now, routes.daily_backup_download):
        message, status = fn.__wrapped__()
        assert status == 409 and 'Supabase' in message


def test_postgres_financial_lock_rejects_savepoint_before_sql():
    class Session:
        def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
        def get_nested_transaction(self): return object()
        def connection(self): raise AssertionError('must not acquire lock inside savepoint')
    with pytest.raises(RuntimeError, match='outside a savepoint'):
        begin_write_transaction(Session())
