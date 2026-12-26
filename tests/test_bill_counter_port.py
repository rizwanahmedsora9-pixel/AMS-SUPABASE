"""Offline allocator and legacy counter import tests; no PostgreSQL server."""
import sqlite3
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text

from app.services import billing
from migrate_sqlite_to_supabase import rows


def test_import_deduplicates_counter_across_batches():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE bill_counter (id INTEGER PRIMARY KEY, namespace TEXT NOT NULL, count INTEGER)')
    db.executemany('INSERT INTO bill_counter VALUES (?, ?, ?)', [
        (5, 'AB', 1500), (2, 'AB', 1200), (8, 'CD', 1700), (9, 'AB', 1400)])
    cols = db.execute('PRAGMA table_info(bill_counter)').fetchall()
    assert list(rows(db, 'bill_counter', cols, ['id'])) == [[
        {'id': 2, 'namespace': 'AB', 'count': 1500},
        {'id': 8, 'namespace': 'CD', 'count': 1700},
    ]]


def test_sqlite_allocator_uses_maximum_and_does_not_add_duplicate(monkeypatch):
    engine = create_engine('sqlite://')
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE bill_counter (id INTEGER PRIMARY KEY, namespace TEXT NOT NULL, count INTEGER)'))
        conn.execute(text("INSERT INTO bill_counter (namespace, count) VALUES ('AB', 1200), ('AB', 1600)"))
        monkeypatch.setattr(billing, 'db', SimpleNamespace(session=SimpleNamespace(connection=lambda: conn)))
        monkeypatch.setattr(billing, '_max_used_auto_bill_seq', lambda ns: 0)
        monkeypatch.setattr(billing, 'find_bill_conflict', lambda bill: False)
        assert billing.get_next_bill_no('AB') == 'SB-AB-1600'
        assert billing.get_next_bill_no('AB') == 'SB-AB-1601'
        assert conn.execute(text("SELECT count(*), min(count), max(count) FROM bill_counter WHERE namespace='AB'")).one() == (2, 1602, 1602)


def _mock_pg_conn(monkeypatch, counts):
    class Conn:
        dialect = SimpleNamespace(name='postgresql')
        def __init__(self): self.statements = []
        def execute(self, sql, params):
            self.statements.append((str(sql), params))
            return SimpleNamespace(fetchall=lambda: [(c,) for c in counts])
    conn = Conn()
    monkeypatch.setattr(billing, 'db', SimpleNamespace(session=SimpleNamespace(connection=lambda: conn)))
    monkeypatch.setattr(billing, '_max_used_auto_bill_seq', lambda ns: 0)
    monkeypatch.setattr(billing, 'find_bill_conflict', lambda bill: False)
    return conn


def test_postgres_allocator_needs_no_unique_constraint(monkeypatch):
    # Regression: ON CONFLICT (namespace) requires a unique constraint that
    # live model-created databases do not have (SQLSTATE 42P10), which made
    # every sale save roll back. The insert must instead be conditional on
    # the row being absent, with only a target-less ON CONFLICT as a guard.
    conn = _mock_pg_conn(monkeypatch, [1800])
    assert billing.get_next_bill_no('AB') == 'SB-AB-1800'
    sql = [s for s, _ in conn.statements]
    assert any('pg_advisory_xact_lock' in s for s in sql)
    insert = next(s for s in sql if s.startswith('INSERT'))
    assert 'WHERE NOT EXISTS' in insert
    assert 'ON CONFLICT DO NOTHING' in insert
    assert 'ON CONFLICT (namespace)' not in insert
    assert any('FOR UPDATE' in s for s in sql)
    assert conn.statements[-1][1]['next'] == 1801


def test_postgres_allocator_uses_max_of_duplicate_counter_rows(monkeypatch):
    conn = _mock_pg_conn(monkeypatch, [1200, 1600])
    assert billing.get_next_bill_no('AB') == 'SB-AB-1600'
    assert conn.statements[-1][1]['next'] == 1601


def test_postgres_allocator_covers_every_entry_section_namespace(monkeypatch):
    # GRN, booking, material return, payments, supplier payments, dispatch
    # entries, stock adjustments and cement conversions all allocate
    # through this one function — each namespace must use the
    # constraint-free insert (never a targeted ON CONFLICT).
    namespaces = sorted(set(billing.AUTO_BILL_NAMESPACES.values()) | {'GP', 'GEN'})
    for ns in namespaces:
        conn = _mock_pg_conn(monkeypatch, [1800])
        assert billing.get_next_bill_no(ns) == f'SB-{ns}-1800'
        sql = [s for s, _ in conn.statements]
        assert any('pg_advisory_xact_lock' in s for s in sql), ns
        insert = next(s for s in sql if s.startswith('INSERT'))
        assert 'WHERE NOT EXISTS' in insert, ns
        assert 'ON CONFLICT (namespace)' not in insert, ns
        assert any('FOR UPDATE' in s for s in sql), ns


def test_legacy_accounts_allocator_delegates_to_central(monkeypatch):
    calls = []
    monkeypatch.setattr(billing, 'get_next_bill_no',
                        lambda ns: calls.append(ns) or f'SB-{ns}-4242')
    from blueprints.accounts.extra import get_next_bill_no as legacy_alloc
    assert legacy_alloc('CP') == 'SB-CP-4242'
    assert legacy_alloc('GP') == 'SB-GP-4242'
    assert calls == ['CP', 'GP']


def test_bill_counter_model_namespace_is_unique():
    from models import BillCounter
    assert BillCounter.__table__.c.namespace.unique is True


def test_postgres_manifest_ships_bill_counter_unique_index():
    from app.services.postgres_migration_review import load_manifest
    migrations = load_manifest()
    fix = migrations[-1]
    assert fix.id == '0002_bill_counter_namespace_unique_index'
    assert fix.risk == 'approval_required'
    assert 'CREATE UNIQUE INDEX IF NOT EXISTS uq_bill_counter_namespace' in fix.sql
    assert 'public."bill_counter" (namespace)' in fix.sql


def test_import_rejects_unreviewed_counter_schema():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE bill_counter (id INTEGER PRIMARY KEY, namespace TEXT, count INTEGER, other TEXT)')
    cols = db.execute('PRAGMA table_info(bill_counter)').fetchall()
    with pytest.raises(ValueError, match='unexpected schema'):
        list(rows(db, 'bill_counter', cols, ['id']))


def test_import_rejects_counter_dedup_when_referenced():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE bill_counter (id INTEGER PRIMARY KEY, namespace TEXT NOT NULL, count INTEGER)')
    db.execute('CREATE TABLE ref (id INTEGER PRIMARY KEY, counter_id INTEGER REFERENCES bill_counter(id))')
    db.executemany('INSERT INTO bill_counter VALUES (?, ?, ?)', [(1, 'AB', 1000), (2, 'AB', 2000)])
    cols = db.execute('PRAGMA table_info(bill_counter)').fetchall()
    with pytest.raises(ValueError, match='manual migration required'):
        list(rows(db, 'bill_counter', cols, ['id']))
