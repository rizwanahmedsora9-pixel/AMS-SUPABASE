"""Offline transaction safety checks; these do not replace live PG tests."""
import sqlite3
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text

from app.services import cash_day_recon, cash_flow_svc
from app.services.errors import _sqlite_begin_immediate
from migrate_sqlite_to_supabase import inspect_source


class FakeSession:
    def __init__(self, dialect):
        self.dialect = dialect
        self.calls = []
    def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name=self.dialect))
    def execute(self, *args): self.calls.append('execute')
    def rollback(self): self.calls.append('rollback')
    def commit(self): self.calls.append('commit')


def test_no_cashflow_runtime_ddl_or_commit_on_postgres(monkeypatch):
    session = FakeSession('postgresql')
    monkeypatch.setattr(cash_flow_svc, 'db', SimpleNamespace(session=session))
    cash_flow_svc._cf_ensure_indexes(force=True)
    assert session.calls == []


def test_postgres_cleanup_stays_in_transaction(monkeypatch):
    session = FakeSession('postgresql')
    monkeypatch.setattr(cash_day_recon, 'db', SimpleNamespace(session=session))
    calls = []
    monkeypatch.setattr(cash_day_recon, 'purge_stale_reconciliation_state', lambda **kw: calls.append(kw))
    cash_day_recon._cleanup_before_balance_read()
    assert calls == [{'commit': False}]
    assert session.calls == []


def test_postgres_cleanup_error_is_not_swallowed_or_rolled_back(monkeypatch):
    session = FakeSession('postgresql')
    monkeypatch.setattr(cash_day_recon, 'db', SimpleNamespace(session=session))
    def fail(**kwargs): raise RuntimeError('cleanup failed')
    monkeypatch.setattr(cash_day_recon, 'purge_stale_reconciliation_state', fail)
    with pytest.raises(RuntimeError, match='cleanup failed'):
        cash_day_recon._cleanup_before_balance_read()
    assert session.calls == []


def test_sqlite_cleanup_retains_legacy_rollback(monkeypatch):
    session = FakeSession('sqlite')
    monkeypatch.setattr(cash_day_recon, 'db', SimpleNamespace(session=session))
    def fail(**kwargs): raise RuntimeError('cleanup failed')
    monkeypatch.setattr(cash_day_recon, 'purge_stale_reconciliation_state', fail)
    cash_day_recon._cleanup_before_balance_read()
    assert session.calls == ['rollback']


def test_sqlite_begin_guard_and_supported_execution():
    conn = SimpleNamespace(dialect=SimpleNamespace(name='postgresql'),
                           exec_driver_sql=lambda s: pytest.fail('SQL must not execute'))
    with pytest.raises(RuntimeError, match='only for SQLite'):
        _sqlite_begin_immediate(conn)
    engine = create_engine('sqlite://')
    with engine.connect() as connection:
        _sqlite_begin_immediate(connection)
        assert connection.execute(text('SELECT 1')).scalar_one() == 1
        connection.rollback()


def test_import_rejects_duplicate_cash_flow_keys():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE cash_flow_entry (id INTEGER PRIMARY KEY, idempotency_key TEXT)')
    db.executemany('INSERT INTO cash_flow_entry VALUES (?, ?)', [(1, 'same'), (2, 'same')])
    with pytest.raises(ValueError, match='duplicate non-NULL idempotency keys'):
        inspect_source(db)
