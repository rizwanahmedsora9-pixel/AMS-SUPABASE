"""Offline checks for the opt-in preparation tooling."""
import importlib.util
import json
import sqlite3
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'migrate_sqlite_to_supabase.py'
spec = importlib.util.spec_from_file_location('migration_prep', path)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


class MigrationPrepTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')

    def tearDown(self):
        self.db.close()

    def test_parent_first_and_batch_size(self):
        self.db.executescript('CREATE TABLE parent(id INTEGER PRIMARY KEY); CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id));')
        self.db.executemany('INSERT INTO parent(id) VALUES (?)', [(i,) for i in range(501)])
        order, meta = migration.inspect_source(self.db)
        self.assertLess(order.index('parent'), order.index('child'))
        self.assertEqual([len(x) for x in migration.rows(self.db, 'parent', *meta['parent'])], [500, 1])

    def test_populated_self_reference_two_pass(self):
        from types import SimpleNamespace
        self.db.executescript("CREATE TABLE node(id INTEGER PRIMARY KEY, parent INTEGER REFERENCES node(id), label TEXT NOT NULL); INSERT INTO node VALUES(1,NULL,'first'); INSERT INTO node VALUES(2,1,'second');")
        order, meta = migration.inspect_source(self.db)
        calls = []
        class Builder:
            def __init__(self, table): self.table, self.filters = table, []
            def upsert(self, batch, **kwargs): calls.append(('upsert', self.table, batch, kwargs)); return self
            def update(self, data): self.data = data; return self
            def eq(self, key, value): self.filters.append((key, value)); return self
            def execute(self):
                if hasattr(self, 'data'): calls.append(('update', self.table, self.data, self.filters))
                return SimpleNamespace(data=[{}])
        class Client:
            def table(self, table): return Builder(table)
        migration.import_batches(self.db, Client(), order, meta)
        self.assertEqual(calls[0][2][1]['parent'], None)
        self.assertEqual(calls[1], ('update', 'node', {'parent': 1}, [('id', 2)]))

    def test_self_reference_across_batches_and_update_failure(self):
        from types import SimpleNamespace
        self.db.execute('CREATE TABLE node(id INTEGER PRIMARY KEY, parent INTEGER REFERENCES node(id))')
        self.db.executemany('INSERT INTO node VALUES (?, ?)', [(i, 501 if i == 1 else None) for i in range(1, 502)])
        order, meta = migration.inspect_source(self.db)
        calls = []
        class Builder:
            def upsert(self, batch, **kwargs):
                calls.append(('upsert', len(batch), batch[0]['parent']))
                return self
            def update(self, data): calls.append(('update', data)); return self
            def eq(self, key, value): return self
            def execute(self): return SimpleNamespace(data=[] if calls[-1][0] == 'update' else [{}])
        class Client:
            def table(self, table): return Builder()
        with self.assertRaisesRegex(ValueError, 'target is partial'):
            migration.import_batches(self.db, Client(), order, meta)
        self.assertEqual(calls[:2], [('upsert', 500, None), ('upsert', 1, None)])
        self.assertEqual(calls[2], ('update', {'parent': 501}))

    def test_nonnullable_self_reference_rejected(self):
        self.db.executescript('CREATE TABLE node(id INTEGER PRIMARY KEY, parent INTEGER NOT NULL REFERENCES node(id));')
        with self.assertRaisesRegex(ValueError, 'non-nullable self-reference'):
            migration.inspect_source(self.db)

    def test_empty_values_and_numeric_validation(self):
        self.assertIsNone(migration.convert('', 'INTEGER', 'x.y'))
        self.assertIsNone(migration.convert('  ', 'DATETIME', 'x.y'))
        with self.assertRaises(ValueError): migration.convert('', 'INTEGER', 'x.y', False)
        with self.assertRaises(ValueError): migration.convert('1.2', 'INTEGER', 'x.y')
        self.assertEqual(migration.convert('42', 'INTEGER', 'x.y'), 42)
        self.assertEqual(migration.convert('1.20', 'NUMERIC(16,2)', 'x.y'), '1.20')

    def test_reject_invalid_data(self):
        for value, typ in [(b'photo', 'TEXT'), (2, 'BOOLEAN'), ('bad', 'DATETIME'), ('bad', 'JSON')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                migration.convert(value, typ, 't.c')

    def test_datetime_json_boolean_conversion(self):
        self.assertEqual(migration.convert('2026-01-01 10:00:00', 'DATETIME', 't.c'), '2026-01-01T10:00:00+05:00')
        self.assertEqual(migration.convert('{"a": 1}', 'JSON', 't.c'), json.loads('{"a": 1}'))
        self.assertIs(migration.convert(0, 'BOOLEAN', 't.c'), False)

    def test_identity_sql_escaping(self):
        sql = migration.identity_sql('weird"name', 'id')
        self.assertIn('public."weird""name"', sql)
        self.assertIn('COALESCE(MAX("id"), 0) >= 1', sql)

    def test_missing_parent_and_unkeyed_table_fail(self):
        self.db.execute('CREATE TABLE nope (value TEXT)')
        with self.assertRaisesRegex(ValueError, 'no primary key'):
            migration.inspect_source(self.db)


if __name__ == '__main__':
    unittest.main()


def test_direct_dry_run_reads_both_snapshots_without_network(tmp_path, capsys, monkeypatch):
    primary = tmp_path / 'primary.db'
    tracking = tmp_path / 'tracking.db'
    for path, table in ((primary, 'client'), (tracking, 'tasker_task')):
        with sqlite3.connect(path) as conn:
            conn.execute(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY)')
            conn.execute(f'INSERT INTO {table} VALUES (1)')
    monkeypatch.delenv('DATABASE_URL', raising=False)
    assert migration.main([str(primary), '--direct', '--tracking-database', str(tracking)]) == 0
    out = capsys.readouterr().out
    assert 'client: 1 rows' in out and 'tasker_task: 1 rows' in out
    assert 'no network writes' in out


def test_target_check_cli_rejects_execute_or_missing_direct():
    import pytest
    with pytest.raises(SystemExit):
        migration.main(['primary.db', '--check-target'])
    with pytest.raises(SystemExit):
        migration.main(['primary.db', '--direct', '--tracking-database', 'track.db',
                        '--check-target', '--execute', '--confirm-nonproduction'])


def test_target_check_cli_delegates_and_reports_issues(monkeypatch, tmp_path):
    monkeypatch.setenv('DATABASE_URL', 'postgres://example')
    calls = []
    monkeypatch.setattr(migration, 'check_direct_target',
                        lambda primary, tracking, url: calls.append((primary, tracking, url)) or 2)
    assert migration.main([str(tmp_path / 'a'), '--direct', '--tracking-database',
                           str(tmp_path / 'b'), '--check-target']) == 1
    assert calls[0][2] == 'postgres://example'


def test_execute_requires_successful_read_only_preflight(monkeypatch, tmp_path):
    monkeypatch.setenv('DATABASE_URL', 'postgres://example')
    monkeypatch.setattr(migration, 'check_direct_target', lambda *args: 1)
    executed = []
    monkeypatch.setattr(migration, 'direct_postgres_import', lambda *args: executed.append(True))
    result = migration.main([str(tmp_path / 'primary'), '--direct', '--tracking-database',
                             str(tmp_path / 'tracking'), '--execute', '--confirm-nonproduction'])
    assert result == 1
    assert not executed
