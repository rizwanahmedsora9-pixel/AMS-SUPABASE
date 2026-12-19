"""CSV export/manifest rules for the SQLite -> CSV -> Supabase pipeline.

No network and no PostgreSQL: builds tiny SQLite files, exports them and
verifies the manifest, the source compatibility checks, the flatten rules and
the dependency ordering that the import relies on.
"""
import csv
import json
import sqlite3
from pathlib import Path

import pytest

from app.services import csv_migration


def _make_main(path):
    con = sqlite3.connect(path)
    con.executescript(
        'CREATE TABLE client (id INTEGER PRIMARY KEY AUTOINCREMENT, '
        'name TEXT NOT NULL, note TEXT);'
        'CREATE TABLE audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, '
        'client_id INTEGER NOT NULL REFERENCES client(id), detail TEXT);'
        "INSERT INTO client (name, note) VALUES ('Alpha', NULL), ('Beta', 'x');"
        "INSERT INTO audit_log (client_id, detail) VALUES (1, 'opened'), (2, 'closed');")
    con.commit()
    con.close()


def _make_tracking(path):
    con = sqlite3.connect(path)
    con.executescript(
        'CREATE TABLE tasker_task (id INTEGER PRIMARY KEY AUTOINCREMENT, '
        "status TEXT NOT NULL DEFAULT 'NEW');"
        "INSERT INTO tasker_task (status) VALUES ('OPEN');")
    con.commit()
    con.close()


def _export(tmp_path):
    main = tmp_path / 'main.db'
    tracking = tmp_path / 'tracking.db'
    _make_main(main)
    _make_tracking(tracking)
    out = tmp_path / 'csv'
    manifest = csv_migration.export_to_csv({'main': main, 'tracking': tracking}, out)
    return out, manifest


def test_export_writes_csv_and_manifest(tmp_path):
    out, manifest = _export(tmp_path)
    assert manifest['version'] == csv_migration.MANIFEST_VERSION
    assert set(manifest['sources']) == {'main', 'tracking'}
    client = manifest['sources']['main']['tables']['client']
    assert client['rows'] == 2
    assert client['pk'] == ['id']
    assert len(client['sha256']) == 64
    assert [c['name'] for c in client['columns']] == ['id', 'name', 'note']
    audit = manifest['sources']['main']['tables']['audit_log']
    assert audit['fks'] == [{'from': 'client_id', 'table': 'client', 'to': 'id'}]
    task = manifest['sources']['tracking']['tables']['tasker_task']
    assert task['rows'] == 1
    # Values round-trip through the CSV files.
    with open(out / 'main' / 'client.csv', encoding='utf-8', newline='') as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ['id', 'name', 'note']
    assert rows[1] == ['1', 'Alpha', '']
    assert rows[2] == ['2', 'Beta', 'x']
    assert (out / 'manifest.json').is_file()


def test_export_into_existing_manifest_is_rejected(tmp_path):
    out, _ = _export(tmp_path)
    main = tmp_path / 'main.db'
    with pytest.raises(ValueError, match='fresh directory'):
        csv_migration.export_to_csv({'main': main}, out)


def test_export_rejects_binary_values(tmp_path):
    main = tmp_path / 'blob.db'
    con = sqlite3.connect(main)
    con.executescript('CREATE TABLE blobbed (id INTEGER PRIMARY KEY, payload BLOB);'
                      "INSERT INTO blobbed VALUES (1, X'0102');")
    con.commit()
    con.close()
    with pytest.raises(ValueError, match='binary data'):
        csv_migration.export_to_csv({'main': main}, tmp_path / 'csv')


def test_export_rejects_missing_primary_key(tmp_path):
    main = tmp_path / 'nopk.db'
    con = sqlite3.connect(main)
    con.executescript('CREATE TABLE no_pk (name TEXT);')
    con.commit()
    con.close()
    with pytest.raises(ValueError, match='primary key'):
        csv_migration.export_to_csv({'main': main}, tmp_path / 'csv')


def test_export_rejects_missing_parent_table(tmp_path):
    main = tmp_path / 'orphan.db'
    con = sqlite3.connect(main)
    con.executescript('CREATE TABLE child (id INTEGER PRIMARY KEY, '
                      'owner_id INTEGER NOT NULL REFERENCES missing(id));')
    con.commit()
    con.close()
    with pytest.raises(ValueError, match='missing parent'):
        csv_migration.export_to_csv({'main': main}, tmp_path / 'csv')


def test_export_rejects_duplicate_business_keys(tmp_path):
    main = tmp_path / 'dups.db'
    con = sqlite3.connect(main)
    con.executescript(
        'CREATE TABLE delivery_person (id INTEGER PRIMARY KEY, name TEXT, '
        'normalized TEXT);'
        "INSERT INTO delivery_person VALUES (1, 'Bob ', NULL), (2, 'bob', NULL);")
    con.commit()
    con.close()
    with pytest.raises(ValueError, match='duplicate normalized names'):
        csv_migration.export_to_csv({'main': main}, tmp_path / 'csv')


def test_load_manifest_rejects_structural_damage(tmp_path):
    out, _ = _export(tmp_path)
    raw = json.loads((out / 'manifest.json').read_text())
    del raw['sources']['main']['tables']['client']['sha256']
    (out / 'manifest.json').write_text(json.dumps(raw))
    with pytest.raises(ValueError, match='missing'):
        csv_migration.load_manifest(out)
    raw['version'] = 99
    (out / 'manifest.json').write_text(json.dumps(raw))
    with pytest.raises(ValueError, match='version'):
        csv_migration.load_manifest(out)


def test_verify_files_detects_tampered_csv(tmp_path):
    out, _ = _export(tmp_path)
    flat, _ = csv_migration._flatten_tables(csv_migration.load_manifest(out))
    csv_file = out / flat['client']['file']
    csv_file.write_text(csv_file.read_text() + '99,Injected,now\n', encoding='utf-8')
    with pytest.raises(ValueError, match='checksum'):
        csv_migration._verify_files(out, flat)


def test_flatten_prefers_tracking_source_and_rejects_strangers(tmp_path):
    out, _ = _export(tmp_path)
    manifest = csv_migration.load_manifest(out)
    # Embedded tracking copy inside main must lose to the tracking source.
    embedded = dict(manifest['sources']['main']['tables']['client'],
                    file='main/tasker_task.csv')
    manifest['sources']['main']['tables']['tasker_task'] = embedded
    flat, notes = csv_migration._flatten_tables(manifest)
    assert flat['tasker_task']['source'] == 'tracking'
    assert any('embedded copy in main ignored' in note for note in notes)
    # A non-tracking table inside the tracking source is refused.
    manifest['sources']['tracking']['tables']['client'] = embedded
    with pytest.raises(ValueError, match='unexpected table'):
        csv_migration._flatten_tables(manifest)


def test_dependency_order_parents_first_and_cycles_rejected():
    def entry(fks, *, nullable_self=False):
        return {'columns': [{'name': 'id', 'type': 'INTEGER', 'notnull': 1, 'pk': 1},
                            {'name': 'parent_id', 'type': 'INTEGER',
                             'notnull': 0 if nullable_self else 1, 'pk': 0}],
                'pk': ['id'], 'fks': fks, 'rows': 0}

    flat = {
        'child': entry([{'from': 'parent_id', 'table': 'parent', 'to': 'id'}]),
        'parent': entry([]),
        'selfy': entry([{'from': 'parent_id', 'table': 'selfy', 'to': 'id'}],
                       nullable_self=True),
    }
    order = csv_migration._dependency_order(flat)
    assert order.index('parent') < order.index('child')

    with pytest.raises(ValueError, match='missing parent'):
        csv_migration._dependency_order({'child': entry(
            [{'from': 'parent_id', 'table': 'ghost', 'to': 'id'}])})

    with pytest.raises(ValueError, match='cycle'):
        csv_migration._dependency_order({
            'a': entry([{'from': 'parent_id', 'table': 'b', 'to': 'id'}]),
            'b': entry([{'from': 'parent_id', 'table': 'a', 'to': 'id'}]),
        })

    with pytest.raises(ValueError, match='non-nullable self-reference'):
        csv_migration._dependency_order({'rigid': entry(
            [{'from': 'parent_id', 'table': 'rigid', 'to': 'id'}])})


def test_cli_csv_export_and_import_without_database_url(tmp_path, capsys, monkeypatch):
    from migrate_sqlite_to_supabase import main

    main_db = tmp_path / 'main.db'
    tracking_db = tmp_path / 'tracking.db'
    _make_main(main_db)
    _make_tracking(tracking_db)
    out = tmp_path / 'csv'
    assert main([str(main_db), '--tracking-database', str(tracking_db),
                 '--csv-export', str(out)]) == 0
    assert 'Exported 3 table(s)' in capsys.readouterr().out
    assert (out / 'manifest.json').is_file()
    monkeypatch.delenv('DATABASE_URL', raising=False)
    with pytest.raises(ValueError, match='DATABASE_URL'):
        main([str(main_db), '--csv-import', str(out)])
    with pytest.raises(SystemExit):
        main(['--csv-import'])
