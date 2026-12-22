"""Full CSV pipeline: any SQLite AMS database -> CSV files -> Supabase (public).

Export writes one UTF-8 CSV per table plus ``manifest.json`` (columns, declared
types, primary keys, foreign keys, row counts, sha256).  The source is validated
first with the direct importer's compatibility checks (foreign-key violations,
duplicate business keys, primary keys, parent tables), so a bad snapshot fails
before any network write.

Import is compatibility-checked read-only first, then writes inside one
transaction behind an advisory lock:

* ``append`` scans for primary-key conflicts under the lock and stops with a
  report before writing anything when conflicts exist;
* ``replace`` truncates only the tables named by the manifest in one TRUNCATE
  (no CASCADE), so user accounts are replaced by the backup's accounts and
  tables outside the chosen scope are untouched.

Per-table row counts must match the manifest after loading or the transaction
rolls back, and identity sequences are rebased afterwards.

Documented lossiness: NULL and the empty string both round-trip as an empty
CSV field.  Binary values are rejected at export (Storage migration owns them).
"""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from migrate_sqlite_to_supabase import BATCH_SIZE, inspect_source, quote

LOG = logging.getLogger(__name__)

MANIFEST_NAME = 'manifest.json'
MANIFEST_VERSION = 1
ADVISORY_LOCK = 'ams_csv_import'
_HASH = re.compile(r'[0-9a-f]{64}')
_SOURCES = ('main', 'tracking')


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _export_value(value, where):
    if value is None:
        return ''
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise ValueError(f'{where}: binary data requires Storage migration')
    return str(value)


def _safe_member(name: str, what: str) -> str:
    if not name or name in ('.', '..') or '/' in name or '\\' in name:
        raise ValueError(f'{what} {name!r} cannot be used as a CSV file name')
    return name


def export_to_csv(sources, out_dir):
    """Dump SQLite files to per-table CSVs plus manifest.json.

    ``sources`` maps a label (``main``/``tracking``) to a SQLite file path.
    Returns the manifest dict that was written.  Raises ValueError when the
    source fails the direct importer's compatibility checks.
    """
    if not sources:
        raise ValueError('At least one SQLite source is required')
    unknown = set(sources) - set(_SOURCES)
    if unknown:
        raise ValueError(f'Unknown source label(s): {sorted(unknown)}; use main and/or tracking')
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if (out / MANIFEST_NAME).exists():
        raise ValueError(f'{out} already contains a manifest; export into a fresh directory')
    manifest = {'version': MANIFEST_VERSION, 'created_at': _utcnow(), 'sources': {}}
    for label in _SOURCES:
        if label not in sources:
            continue
        path = Path(sources[label]).resolve(strict=True)
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            db.execute('BEGIN')
            order, meta = inspect_source(db)
            subdir = out / _safe_member(label, 'source label')
            subdir.mkdir()
            source_entry = {'path': str(path), 'tables': {}}
            for table in order:
                cols, pk = meta[table]
                names = [c[1] for c in cols]
                fks = [{'from': r[3], 'table': r[2], 'to': r[4]}
                       for r in db.execute(f'PRAGMA foreign_key_list({quote(table)})')]
                file_path = subdir / (_safe_member(table, 'table name') + '.csv')
                rows_written = 0
                with open(file_path, 'w', encoding='utf-8', newline='') as fh:
                    writer = csv.writer(fh, lineterminator='\n')
                    writer.writerow(names)
                    select = ', '.join(quote(n) for n in names)
                    for row in db.execute(f'SELECT {select} FROM {quote(table)}'):
                        writer.writerow(
                            [_export_value(v, f'{table}.{names[i]}')
                             for i, v in enumerate(row)])
                        rows_written += 1
                source_entry['tables'][table] = {
                    'file': f'{label}/{table}.csv',
                    'rows': rows_written,
                    'sha256': hashlib.sha256(file_path.read_bytes()).hexdigest(),
                    'columns': [{'name': c[1], 'type': c[2], 'notnull': bool(c[3]),
                                 'pk': int(c[5])} for c in cols],
                    'pk': pk,
                    'fks': fks,
                }
            manifest['sources'][label] = source_entry
    (out / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=1, sort_keys=True), encoding='utf-8')
    total = sum(len(s['tables']) for s in manifest['sources'].values())
    LOG.info('CSV export wrote %s table(s) to %s', total, out)
    return manifest


def load_manifest(csv_dir):
    """Read and structurally validate manifest.json from a CSV directory."""
    base = Path(csv_dir)
    try:
        raw = json.loads((base / MANIFEST_NAME).read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError(f'CSV manifest cannot be read: {exc}') from exc
    if not isinstance(raw, dict) or raw.get('version') != MANIFEST_VERSION:
        raise ValueError('CSV manifest has an unsupported version')
    sources = raw.get('sources')
    if not isinstance(sources, dict) or not set(sources) <= set(_SOURCES) or not sources:
        raise ValueError('CSV manifest must contain main and/or tracking sources')
    for label, entry in sources.items():
        if not isinstance(entry, dict) or not isinstance(entry.get('tables'), dict):
            raise ValueError(f'CSV manifest source {label!r} is invalid')
        for name, table in entry['tables'].items():
            if not isinstance(name, str) or not isinstance(table, dict):
                raise ValueError('CSV manifest table entries are invalid')
            required = {'file', 'rows', 'sha256', 'columns', 'pk', 'fks'}
            if not required <= set(table):
                raise ValueError(f'CSV manifest entry for {name} is missing {sorted(required - set(table))}')
            if not isinstance(table['rows'], int) or table['rows'] < 0:
                raise ValueError(f'CSV manifest row count for {name} is invalid')
            if not isinstance(table['sha256'], str) or not _HASH.fullmatch(table['sha256']):
                raise ValueError(f'CSV manifest checksum for {name} is invalid')
            if not isinstance(table['columns'], list) or not table['columns']:
                raise ValueError(f'CSV manifest columns for {name} are invalid')
            col_names = {c.get('name') for c in table['columns'] if isinstance(c, dict)}
            if None in col_names or not isinstance(table['pk'], list) or not table['pk']:
                raise ValueError(f'CSV manifest primary key for {name} is invalid')
            if not set(table['pk']) <= col_names:
                raise ValueError(f'CSV manifest primary key for {name} references unknown columns')
            if not isinstance(table['fks'], list) or any(
                    not isinstance(fk, dict) or not {'from', 'table', 'to'} <= set(fk)
                    for fk in table['fks']):
                raise ValueError(f'CSV manifest foreign keys for {name} are invalid')
    return raw


def _flatten_tables(manifest):
    """Merge sources into one table map using the direct importer's split rules."""
    from full_db_sync.tracking import TRACKING_TABLES

    tracking_names = set(TRACKING_TABLES)
    flat, notes = {}, []
    main_source = manifest['sources'].get('main')
    tracking_source = manifest['sources'].get('tracking')
    if not tracking_source:
        notes.append('manifest has no tracking source; tracking tables are not covered')
    if not main_source:
        notes.append('manifest has no main source; main tables are not covered')
    for label, source in (('main', main_source), ('tracking', tracking_source)):
        if not source:
            continue
        for name, entry in source['tables'].items():
            if label == 'main' and name in tracking_names:
                notes.append(f'{name}: taken from the tracking source (embedded copy in main ignored)')
                continue
            if label == 'tracking' and name not in tracking_names:
                raise ValueError(f'tracking source has unexpected table {name!r}; review before import')
            if name in flat:
                raise ValueError(f'table {name!r} appears in both sources; review before import')
            flat[name] = dict(entry, source=label)
    if not flat:
        raise ValueError('manifest contains no importable tables')
    return flat, notes


def _dependency_order(flat):
    """Parent-first order (mirrors inspect_source); rejects cycles and gaps."""
    deps = {}
    for name, entry in flat.items():
        parents = set()
        for fk in entry['fks']:
            if fk['table'] == name:
                column = next((c for c in entry['columns'] if c['name'] == fk['from']), None)
                if column is None:
                    raise ValueError(f"{name}: self-reference on unknown column {fk['from']!r}")
                if column['notnull'] or column['pk']:
                    raise ValueError(f"{name}.{fk['from']}: non-nullable self-reference cannot be deferred")
                continue
            if fk['table'] not in flat:
                raise ValueError(f"{name}: missing parent table {fk['table']!r} in the CSV set")
            parents.add(fk['table'])
        deps[name] = parents
    order = []
    while deps:
        ready = sorted(t for t, parents in deps.items() if not parents)
        if not ready:
            raise ValueError(f'Foreign-key cycle requires a separately planned import: {sorted(deps)}')
        order.extend(ready)
        for name in ready:
            del deps[name]
        for parents in deps.values():
            parents.difference_update(ready)
    return order


def _resolve_csv_path(base: Path, entry) -> Path:
    relative = Path(entry['file'])
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError(f'CSV file path {entry["file"]!r} must stay inside the CSV directory')
    path = (base / relative).resolve()
    try:
        path.relative_to(base.resolve())
    except ValueError as exc:
        raise ValueError(f'CSV file path {entry["file"]!r} must stay inside the CSV directory') from exc
    if not path.is_file():
        raise ValueError(f'CSV file missing: {entry["file"]}')
    return path


def _verify_files(base: Path, flat):
    """Checksum and row-count every CSV before touching the target."""
    for name, entry in sorted(flat.items()):
        path = _resolve_csv_path(base, entry)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry['sha256']:
            raise ValueError(f'{name}: CSV checksum does not match the manifest')
        with open(path, encoding='utf-8', newline='') as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            expected_header = [c['name'] for c in entry['columns']]
            if header != expected_header:
                raise ValueError(f'{name}: CSV header does not match the manifest')
            count = sum(1 for _ in reader)
        if count != entry['rows']:
            raise ValueError(f'{name}: CSV has {count} data rows, manifest says {entry["rows"]}')


def check_csv_target(csv_dir, database_url, *, manifest=None):
    """Read-only compatibility check of the CSV set against public in Supabase."""
    if not database_url:
        raise ValueError('DATABASE_URL is required for target checking')
    from psycopg2 import connect

    base = Path(csv_dir)
    manifest = manifest if manifest is not None else load_manifest(base)
    flat, notes = _flatten_tables(manifest)
    issues, warnings = [], list(notes)
    conn = connect(database_url, connect_timeout=10)
    try:
        conn.set_session(readonly=True, autocommit=True)
        with conn.cursor() as cur:
            cur.execute("SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'")
            target_tables = {row[0] for row in cur.fetchall()}
            for name, entry in sorted(flat.items()):
                if name not in target_tables:
                    issues.append(f'table missing in Supabase public schema: {name}')
                    continue
                cur.execute("SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = 'public' AND table_name = %s", (name,))
                target_columns = {row[0] for row in cur.fetchall()}
                missing = sorted({c['name'] for c in entry['columns']} - target_columns)
                if missing:
                    issues.append(f'{name}: target columns missing: {", ".join(missing)}')
            uncovered = sorted(target_tables - set(flat))
            if uncovered:
                shown = ', '.join(uncovered[:10])
                more = f' (+{len(uncovered) - 10} more)' if len(uncovered) > 10 else ''
                warnings.append(f'{len(uncovered)} target table(s) not covered by this CSV set: {shown}{more}')
    finally:
        conn.close()
    return {'ok': not issues, 'issues': issues, 'warnings': warnings, 'tables': len(flat)}


def _adapt(value, pg_type, where):
    if value is None or value == '':
        return None
    if pg_type == 'boolean':
        lowered = value.strip().lower()
        if lowered in ('1', 't', 'true', 'y', 'yes'):
            return True
        if lowered in ('0', 'f', 'false', 'n', 'no'):
            return False
        raise ValueError(f'{where}: invalid boolean {value!r}')
    if pg_type in ('smallint', 'integer', 'bigint'):
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f'{where}: invalid integer {value!r}') from exc
    if pg_type in ('numeric', 'real', 'double precision'):
        try:
            return float(value)
        except ValueError as exc:
            raise ValueError(f'{where}: invalid number {value!r}') from exc
    if pg_type in ('json', 'jsonb'):
        try:
            from psycopg2.extras import Json
            return Json(json.loads(value))
        except ValueError as exc:
            raise ValueError(f'{where}: invalid JSON') from exc
    if pg_type == 'bytea':
        raise ValueError(f'{where}: binary values are not supported by CSV import')
    return value


def _csv_rows(base: Path, entry):
    """Yield each CSV data row as a list of cells (header validated)."""
    path = _resolve_csv_path(base, entry)
    with open(path, encoding='utf-8', newline='') as fh:
        reader = csv.reader(fh)
        expected = [c['name'] for c in entry['columns']]
        header = next(reader, None)
        if header != expected:
            raise ValueError(f'{entry.get("file")}: CSV header does not match the manifest')
        for line_no, row in enumerate(reader, start=2):
            if len(row) != len(expected):
                raise ValueError(
                    f'{entry.get("file")}: line {line_no} has {len(row)} cells, expected {len(expected)}')
            yield row


def _read_pk_set(base: Path, entry):
    position = {c['name']: i for i, c in enumerate(entry['columns'])}
    ordered = [position[name] for name in entry['pk']]
    seen = set()
    for row in _csv_rows(base, entry):
        seen.add(tuple(str(row[i]) for i in ordered))
    return seen


def _scan_append_conflicts(base: Path, flat, order, connection):
    """Read-only primary-key overlap scan for append mode."""
    from psycopg2 import sql

    conflicts = {}
    with connection.cursor() as cur:
        for name in order:
            entry = flat[name]
            cur.execute(sql.SQL('SELECT count(*) FROM public.{}').format(sql.Identifier(name)))
            if cur.fetchone()[0] == 0:
                continue
            source_pks = _read_pk_set(base, entry)
            if not source_pks:
                continue
            projection = sql.SQL(', ').join(sql.Identifier(c) for c in entry['pk'])
            cur.execute(sql.SQL('SELECT {} FROM public.{}').format(
                projection, sql.Identifier(name)))
            target_pks = {tuple(str(v) for v in row) for row in cur.fetchall()}
            overlap = source_pks & target_pks
            if overlap:
                conflicts[name] = len(overlap)
    return conflicts


def _insert_pass(cur, sql, execute_values, base, entry, types, zero_out=()):
    """Stream the CSV into the target; self-reference columns start NULL."""
    names = [c['name'] for c in entry['columns']]
    zero = set(zero_out)
    insert = sql.SQL('INSERT INTO public.{} ({}) VALUES %s').format(
        sql.Identifier(entry['table']), sql.SQL(', ').join(
            sql.Identifier(c) for c in names))
    insert_sql = insert.as_string(cur.connection)
    batch = []
    # CHG-0085: never carry cleartext passwords into Supabase when the row
    # already has a usable hash (the common SQLite->Supabase case).  Legacy
    # plaintext-only rows keep their value so the first sign-in can upgrade
    # them to a hash; rows with a hash get password_plain = NULL.
    strip_plain = entry['table'] == 'user' and 'password_plain' in names and 'password_hash' in names
    hash_pos = names.index('password_hash') if strip_plain else -1
    for row in _csv_rows(base, entry):
        effective_zero = zero
        if strip_plain:
            stored_hash = (row[hash_pos] or '').strip()
            if stored_hash and stored_hash.lower() not in ('null', 'none'):
                effective_zero = zero | {'password_plain'}
        values = tuple(
            None if name in effective_zero else _adapt(row[i], types[name], f'{entry["table"]}.{name}')
            for i, name in enumerate(names))
        batch.append(values)
        if len(batch) >= BATCH_SIZE:
            execute_values(cur, insert_sql, batch, page_size=BATCH_SIZE)
            batch = []
    if batch:
        execute_values(cur, insert_sql, batch, page_size=BATCH_SIZE)


def _self_reference_pass(cur, sql, base, entry, types):
    names = [c['name'] for c in entry['columns']]
    self_cols = sorted({fk['from'] for fk in entry['fks'] if fk['table'] == entry['table']})
    if not self_cols:
        return 0
    pk = entry['pk']
    update = sql.SQL('UPDATE public.{} SET {} WHERE {}').format(
        sql.Identifier(entry['table']),
        sql.SQL(', ').join(sql.SQL('{} = %s').format(sql.Identifier(c)) for c in self_cols),
        sql.SQL(' AND ').join(sql.SQL('{} = %s').format(sql.Identifier(c)) for c in pk))
    updated = 0
    for row in _csv_rows(base, entry):
        raw = dict(zip(names, row))
        if all(raw[c] in (None, '') for c in self_cols):
            continue
        params = [_adapt(raw[c], types[c], f'{entry["table"]}.{c}') for c in self_cols]
        params.extend(_adapt(raw[c], types[c], f'{entry["table"]}.{c}') for c in pk)
        cur.execute(update, params)
        if cur.rowcount != 1:
            raise ValueError(f'{entry["table"]}: self-reference update mismatch')
        updated += 1
    return updated


def _execute_import(base: Path, flat, order, database_url, mode, notes):
    from psycopg2 import connect, sql
    from psycopg2.extras import execute_values

    conn = connect(database_url, connect_timeout=10)
    written = {}
    try:
        with conn:  # one transaction: commit on success, rollback on failure
            with conn.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout = '15s'")
                cur.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', (ADVISORY_LOCK,))
                types, counts = {}, {}
                for name in order:
                    entry = dict(flat[name], table=name)
                    cur.execute(sql.SQL('LOCK TABLE public.{} IN ACCESS EXCLUSIVE MODE').format(
                        sql.Identifier(name)))
                    cur.execute("SELECT column_name, data_type FROM information_schema.columns "
                                "WHERE table_schema = 'public' AND table_name = %s", (name,))
                    types[name] = dict(cur.fetchall())
                    missing = sorted({c['name'] for c in entry['columns']} - types[name].keys())
                    if missing:
                        raise ValueError(f'{name}: target columns missing: {", ".join(missing)}')
                    cur.execute(sql.SQL('SELECT count(*) FROM public.{}').format(
                        sql.Identifier(name)))
                    counts[name] = cur.fetchone()[0]
                if mode == 'append':
                    conflicts = _scan_append_conflicts(base, flat, order, conn)
                    if conflicts:
                        detail = ', '.join(f'{t} ({n} conflicting row(s))'
                                           for t, n in sorted(conflicts.items()))
                        raise ValueError(f'append conflicts stop the import: {detail}')
                else:
                    truncate = sql.SQL('TRUNCATE {} RESTART IDENTITY').format(sql.SQL(', ').join(
                        sql.SQL('public.{}').format(sql.Identifier(name)) for name in order))
                    cur.execute(truncate)
                    counts = {name: 0 for name in counts}
                for name in order:
                    entry = dict(flat[name], table=name)
                    _insert_pass(cur, sql, execute_values, base, entry, types[name])
                    _self_reference_pass(cur, sql, base, entry, types[name])
                    expected = counts[name] + entry['rows']
                    cur.execute(sql.SQL('SELECT count(*) FROM public.{}').format(
                        sql.Identifier(name)))
                    actual = cur.fetchone()[0]
                    if actual != expected:
                        raise ValueError(
                            f'{name}: expected {expected} rows after import, found {actual}')
                    written[name] = {'csv_rows': entry['rows'], 'target_rows': actual}
                for name in order:
                    for column in (c['name'] for c in flat[name]['columns']):
                        cur.execute('SELECT pg_get_serial_sequence(%s, %s)',
                                    (f'public.{name}', column))
                        sequence = cur.fetchone()[0]
                        if sequence:
                            cur.execute(sql.SQL(
                                'SELECT setval(%s::regclass, '
                                'GREATEST(COALESCE(MAX({col}), 0), 1), '
                                'COALESCE(MAX({col}), 0) >= 1) FROM public.{tbl}').format(
                                    col=sql.Identifier(column),
                                    tbl=sql.Identifier(name)), (sequence,))
    finally:
        conn.close()
    return {'ok': True, 'stage': 'committed', 'mode': mode, 'tables': len(written),
            'rows': sum(v['csv_rows'] for v in written.values()),
            'per_table': written, 'notes': notes}


def import_csv_to_supabase(csv_dir, database_url, *, mode='append', execute=True,
                           confirm_nonproduction=False):
    """Compatibility-check first, then (with ``execute``) import in one transaction."""
    if mode not in ('append', 'replace'):
        raise ValueError(f'Unknown CSV import mode {mode!r}; use append or replace')
    if not database_url:
        raise ValueError('DATABASE_URL is required for CSV import')
    base = Path(csv_dir).resolve(strict=True)
    manifest = load_manifest(base)
    flat, notes = _flatten_tables(manifest)
    order = _dependency_order(flat)
    _verify_files(base, flat)
    check = check_csv_target(base, database_url, manifest=manifest)
    report = {'mode': mode, 'tables': len(flat), 'rows': sum(e['rows'] for e in flat.values()),
              'notes': notes, 'check': check}
    if not check['ok']:
        report.update(ok=False, stage='compatibility', written=False)
        return report
    if not execute:
        from psycopg2 import connect
        conn = connect(database_url, connect_timeout=10)
        try:
            conn.set_session(readonly=True, autocommit=True)
            conflicts = (_scan_append_conflicts(base, flat, order, conn)
                         if mode == 'append' else {})
        finally:
            conn.close()
        report.update(ok=not conflicts, stage='dry-run', conflicts=conflicts, written=False)
        return report
    if not confirm_nonproduction:
        raise ValueError('--execute requires --confirm-nonproduction for CSV import')
    report.update(_execute_import(base, flat, order, database_url, mode, notes))
    return report
