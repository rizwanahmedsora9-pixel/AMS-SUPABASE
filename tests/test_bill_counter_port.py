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


def test_postgres_allocator_uses_conflict_key_and_row_lock(monkeypatch):
    class Conn:
        dialect = SimpleNamespace(name='postgresql')
        def __init__(self): self.statements = []
        def execute(self, sql, params):
            self.statements.append((str(sql), params))
            return SimpleNamespace(fetchone=lambda: (1800,))
    conn = Conn()
    monkeypatch.setattr(billing, 'db', SimpleNamespace(session=SimpleNamespace(connection=lambda: conn)))
    monkeypatch.setattr(billing, '_max_used_auto_bill_seq', lambda ns: 0)
    monkeypatch.setattr(billing, 'find_bill_conflict', lambda bill: False)
    assert billing.get_next_bill_no('AB') == 'SB-AB-1800'
    assert 'ON CONFLICT (namespace) DO NOTHING' in conn.statements[0][0]
    assert 'FOR UPDATE' in conn.statements[1][0]
    assert conn.statements[2][1]['next'] == 1801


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
