#!/usr/bin/env python3
"""Careful, opt-in SQLite-to-Supabase importer; dry-run by default.

Import requires a separately reviewed compatible PostgreSQL schema and a fresh,
non-production destination. Individual HTTPS batches are not a transaction.
"""
import argparse
import datetime as dt
from decimal import Decimal, InvalidOperation
import json
import math
import os
from contextlib import ExitStack
import sqlite3
import sys
from pathlib import Path

BATCH_SIZE = 500


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def inspect_source(db):
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    if not tables:
        raise ValueError('No tables found')
    issues = db.execute('PRAGMA foreign_key_check').fetchmany(10)
    if issues:
        raise ValueError(f'Source contains foreign-key violations (first 10): {issues!r}')
    # Never begin a partial import that cannot satisfy the PostgreSQL cash-flow
    # idempotency constraint. The operator must reconcile duplicate keys.
    if 'cash_flow_entry' in tables:
        cols = {row[1] for row in db.execute('PRAGMA table_info("cash_flow_entry")')}
        if 'idempotency_key' in cols:
            duplicate = db.execute('SELECT 1 FROM cash_flow_entry WHERE idempotency_key IS NOT NULL '
                                   'GROUP BY idempotency_key HAVING COUNT(*) > 1 LIMIT 1').fetchone()
            if duplicate:
                raise ValueError('cash_flow_entry: duplicate non-NULL idempotency keys; reconcile before import')
    if 'delivery_person' in tables:
        cols = {row[1] for row in db.execute('PRAGMA table_info("delivery_person")')}
        if 'name' in cols:
            duplicate = db.execute('SELECT 1 FROM delivery_person WHERE name IS NOT NULL '
                                   'GROUP BY lower(trim(name)) HAVING COUNT(*) > 1 LIMIT 1').fetchone()
            if duplicate:
                raise ValueError('delivery_person: duplicate normalized names; reconcile before import')
    meta, deps = {}, {}
    for t in tables:
        cols = db.execute(f'PRAGMA table_info({quote(t)})').fetchall()
        pk = [c[1] for c in sorted((c for c in cols if c[5]), key=lambda c: c[5])]
        if not pk:
            raise ValueError(f'{t}: no primary key; safe upsert is not defined')
        fks = db.execute(f'PRAGMA foreign_key_list({quote(t)})').fetchall()
        parents = {fk[2] for fk in fks if fk[2] != t}
        if parents - set(tables):
            raise ValueError(f'{t}: missing parent tables {sorted(parents - set(tables))}')
        for fk in fks:
            if fk[2] != t:
                continue
            col = next(c for c in cols if c[1] == fk[3])
            if col[3] or col[5]:
                raise ValueError(f'{t}.{fk[3]}: non-nullable self-reference cannot be deferred')
        deps[t] = parents
        meta[t] = (cols, pk)
    order = []
    while deps:
        ready = sorted(t for t, parents in deps.items() if not parents)
        if not ready:
            raise ValueError(f'Foreign-key cycle requires a separately planned import: {sorted(deps)}')
        order.extend(ready)
        for t in ready:
            del deps[t]
        for parents in deps.values():
            parents.difference_update(ready)
    return order, meta


def self_fk_columns(db, table):
    return sorted({fk[3] for fk in db.execute(f'PRAGMA foreign_key_list({quote(table)})')
                   if fk[2] == table})


def convert(value, typ, where, nullable=True):
    typ = typ.upper().strip()
    if isinstance(value, bytes):
        raise ValueError(f'{where}: binary data requires Storage migration')
    numeric = any(x in typ for x in ('INT', 'REAL', 'FLOAT', 'DOUBLE', 'NUMERIC', 'DECIMAL', 'BOOL'))
    temporal = typ in ('DATETIME', 'TIMESTAMP', 'TIMESTAMPTZ', 'DATE')
    if isinstance(value, str) and not value.strip() and (numeric or temporal):
        value = None
    if value is None:
        if not nullable:
            raise ValueError(f'{where}: NULL or empty value in required column')
        return None
    if 'BOOL' in typ:
        if value in (0, 1, False, True, '0', '1'):
            return value in (1, True, '1')
        raise ValueError(f'{where}: invalid boolean')
    if typ in ('DATETIME', 'TIMESTAMP', 'TIMESTAMPTZ'):
        try:
            value = dt.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        except ValueError as exc:
            raise ValueError(f'{where}: invalid timestamp') from exc
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone(dt.timedelta(hours=5)))
        return value.isoformat()
    if typ == 'DATE':
        try:
            return dt.date.fromisoformat(str(value)).isoformat()
        except ValueError as exc:
            raise ValueError(f'{where}: invalid date') from exc
    if typ == 'JSON' and isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError as exc:
            raise ValueError(f'{where}: invalid JSON') from exc
    if numeric:
        try:
            number = Decimal(str(value))
            if not number.is_finite():
                raise ValueError(f'{where}: non-finite numeric value')
            if 'INT' in typ:
                if number != number.to_integral_value() or not -(2**63) <= number < 2**63:
                    raise ValueError(f'{where}: invalid or out-of-range integer')
                return int(number)
            if 'NUMERIC' in typ or 'DECIMAL' in typ:
                return str(number)  # exact decimal text, accepted by PostgreSQL
            value = float(number)
        except (InvalidOperation, OverflowError) as exc:
            raise ValueError(f'{where}: invalid numeric value') from exc
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f'{where}: non-finite numeric value')
    return value


def rows(db, table, cols, pk):
    names = [col[1] for col in cols]
    ordering = ', '.join(map(quote, pk))
    if table == 'bill_counter':
        # Legacy SQLite does not enforce namespace uniqueness. Keep the lowest
        # id and the greatest next-counter value, independent of batch size.
        # Fail closed if the source schema differs from the reviewed snapshot.
        if names != ['id', 'namespace', 'count'] or pk != ['id']:
            raise ValueError('bill_counter: unexpected schema; cannot safely deduplicate')
        duplicates = db.execute('SELECT 1 FROM bill_counter GROUP BY namespace HAVING COUNT(*) > 1 LIMIT 1').fetchone()
        if duplicates:
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
            for (other,) in tables:
                for fk in db.execute(f'PRAGMA foreign_key_list({quote(other)})'):
                    if fk[2].lower() == 'bill_counter':
                        raise ValueError(f'{other}: references duplicated bill_counter rows; manual migration required')
        cursor = db.execute('SELECT MIN(id), namespace, MAX(count) FROM bill_counter '
                            'GROUP BY namespace ORDER BY MIN(id)')
    else:
        cursor = db.execute(f'SELECT {", ".join(map(quote, names))} FROM {quote(table)} ORDER BY {ordering}')
    while True:
        batch = cursor.fetchmany(BATCH_SIZE)
        if not batch:
            break
        yield [{col[1]: convert(value, col[2], f'{table}.{col[1]}', not (col[3] or col[5])) for col, value in zip(cols, row)} for row in batch]


def identity_sql(table, column):
    # SQL identifiers and string literals have different escaping rules.
    ident = f'public.{quote(table)}'
    seq_name = ident.replace("'", "''")
    col_literal = column.replace("'", "''")
    col = quote(column)
    return (f"SELECT setval(pg_get_serial_sequence('{seq_name}', '{col_literal}'), "
            f'GREATEST(COALESCE(MAX({col}), 0), 1), COALESCE(MAX({col}), 0) >= 1) FROM {ident};')


def import_batches(db, client, order, meta):
    # Pass 1: defer self references until every row exists. The source is
    # a read transaction, so pass 2 sees exactly the same values.
    for table in order:
        cols, pk = meta[table]
        self_cols = self_fk_columns(db, table)
        for batch in rows(db, table, cols, pk):
            first_pass = [{**row, **{key: None for key in self_cols}} for row in batch]
            client.table(table).upsert(first_pass, on_conflict=','.join(pk)).execute()
            print(f'{table}: sent {len(batch)} rows', flush=True)
    # UPDATE, not partial upsert: partial inserts can violate NOT NULL or
    # replace missing fields with defaults. Filter by every PK component.
    for table in order:
        cols, pk = meta[table]
        self_cols = self_fk_columns(db, table)
        if not self_cols:
            continue
        for batch in rows(db, table, cols, pk):
            for row in batch:
                if all(row[c] is None for c in self_cols):
                    continue
                query = client.table(table).update({c: row[c] for c in self_cols})
                for col in pk:
                    query = query.eq(col, row[col])
                result = query.execute()
                if not result.data or len(result.data) != 1:
                    raise ValueError(f'{table}: self-reference update did not return exactly one row; target is partial')
        print(f'{table}: restored self-references', flush=True)


def direct_postgres_import(primary, tracking, database_url):
    """Import into empty reviewed schemas in one transaction (experimental).

    A duplicate driver is rejected rather than silently merging linked history.
    PostgreSQL sequence changes are not transactional. A real integration test
    and reconciliation are required before using the result for business data.
    """
    from psycopg2 import connect, sql
    from psycopg2.extras import Json, execute_values
    from full_db_sync.tracking import TRACKING_TABLES

    tracking_names = set(TRACKING_TABLES)
    with ExitStack() as stack:
        sources = []
        # One database, one schema: both the main file and the tracking file
        # import into public (the legacy tracking schema is not written).
        for path, schema, is_tracking in ((primary, 'public', False),
                                          (tracking, 'public', True)):
            path = path.resolve(strict=True)
            db = stack.enter_context(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True))
            db.execute('BEGIN')
            order, meta = inspect_source(db)
            if not is_tracking:
                order = [name for name in order if name not in tracking_names]
            elif set(order) - tracking_names:
                raise ValueError('tracking source has unexpected tables; review before import')
            for name in order:
                for _ in rows(db, name, *meta[name]):
                    pass  # fully validate before opening target transaction
            sources.append((db, schema, order, meta))
        if not database_url:
            raise ValueError('DATABASE_URL is required for direct import')
        # Session-pooler/direct connection is required for schema introspection,
        # table locks and a single transaction; do not use transaction pooler.
        target = stack.enter_context(connect(database_url, connect_timeout=10))
        with target.cursor() as cur:
            column_types = {}
            for db, schema, order, meta in sources:
                for table in order:
                    cols, pk = meta[table]
                    cur.execute("SELECT column_name, data_type FROM information_schema.columns "
                                "WHERE table_schema = %s AND table_name = %s", (schema, table))
                    types = dict(cur.fetchall())
                    missing = {c[1] for c in cols} - types.keys()
                    if missing:
                        raise ValueError(f'{schema}.{table}: missing target columns {sorted(missing)}')
                    column_types[(schema, table)] = types
                    ident = sql.SQL('.').join(map(sql.Identifier, (schema, table)))
                    cur.execute(sql.SQL('LOCK TABLE {} IN ACCESS EXCLUSIVE MODE').format(ident))
                    cur.execute(sql.SQL('SELECT 1 FROM {} LIMIT 1').format(ident))
                    if cur.fetchone():
                        raise ValueError(f'{schema}.{table}: target must be empty')
            def adapt(value, typ, where):
                if value is None:
                    return None
                if typ == 'boolean':
                    if value in (0, 1, False, True, '0', '1'):
                        return value in (1, True, '1')
                    raise ValueError(f'{where}: invalid boolean')
                if typ in ('json', 'jsonb'):
                    return Json(value if not isinstance(value, str) else json.loads(value))
                return value
            for db, schema, order, meta in sources:
                for table in order:
                    cols, pk = meta[table]
                    names = [c[1] for c in cols]
                    self_cols = self_fk_columns(db, table)
                    types = column_types[(schema, table)]
                    ident = sql.SQL('.').join(map(sql.Identifier, (schema, table)))
                    insert = sql.SQL('INSERT INTO {} ({}) VALUES %s').format(
                        ident, sql.SQL(', ').join(map(sql.Identifier, names)))
                    for batch in rows(db, table, cols, pk):
                        # CHG-0085: do not copy cleartext passwords into
                        # Supabase when the row already carries a usable
                        # hash (plaintext-only legacy rows keep their value
                        # so first sign-in can upgrade them).
                        def _strip_plain(row):
                            if table != 'user':
                                return False
                            stored = str(row.get('password_hash') or '').strip()
                            return bool(stored) and stored.lower() not in ('null', 'none')
                        vals = [tuple(None if n in self_cols or (n == 'password_plain' and _strip_plain(row)) else adapt(row[n], types[n], f'{table}.{n}')
                                      for n in names) for row in batch]
                        execute_values(cur, insert.as_string(target), vals, page_size=BATCH_SIZE)
                    print(f'{schema}.{table}: copied', flush=True)
            for db, schema, order, meta in sources:
                for table in order:
                    cols, pk = meta[table]
                    self_cols = self_fk_columns(db, table)
                    if not self_cols:
                        continue
                    ident = sql.SQL('.').join(map(sql.Identifier, (schema, table)))
                    assignments = sql.SQL(', ').join(sql.SQL('{} = %s').format(sql.Identifier(c)) for c in self_cols)
                    condition = sql.SQL(' AND ').join(sql.SQL('{} = %s').format(sql.Identifier(c)) for c in pk)
                    query = sql.SQL('UPDATE {} SET {} WHERE {}').format(ident, assignments, condition)
                    for batch in rows(db, table, cols, pk):
                        for row in batch:
                            if all(row[c] is None for c in self_cols):
                                continue
                            cur.execute(query, [row[c] for c in self_cols] + [row[c] for c in pk])
                            if cur.rowcount != 1:
                                raise ValueError(f'{schema}.{table}: self-reference update mismatch')
            for db, schema, order, meta in sources:
                for table in order:
                    ident = sql.SQL('.').join(map(sql.Identifier, (schema, table)))
                    for col in (c[1] for c in meta[table][0]):
                        cur.execute('SELECT pg_get_serial_sequence(%s, %s)',
                                    (f'{quote(schema)}.{quote(table)}', col))
                        seq = cur.fetchone()[0]
                        if seq:
                            cur.execute(sql.SQL('SELECT setval(%s::regclass, GREATEST(COALESCE(MAX({}), 0), 1), '
                                                'COALESCE(MAX({}), 0) >= 1) FROM {}').format(
                                                    sql.Identifier(col), sql.Identifier(col), ident), (seq,))
        # The psycopg2 context manager commits on success, rolls back on error.
    print('Direct copy complete; verify counts, constraints and financial totals before use.')



def check_direct_target(primary, tracking, database_url):
    """Read-only staging preflight; report all detectable issues without values.

    This is not a proof of schema compatibility or financial correctness.
    PostgreSQL permissions and writes are deliberately not exercised.
    """
    from psycopg2 import connect, sql
    from full_db_sync.tracking import TRACKING_TABLES

    if not database_url:
        raise ValueError('DATABASE_URL is required for target checking')
    issues = 0
    with ExitStack() as stack:
        target = stack.enter_context(connect(database_url, connect_timeout=10))
        target.set_session(readonly=True, autocommit=False)
        cur = stack.enter_context(target.cursor())
        # One database, one schema: validate both sources against public.
        for path, is_tracking in ((primary, False), (tracking, True)):
            schema = 'public'
            db = stack.enter_context(sqlite3.connect(path.resolve(strict=True).as_uri() + '?mode=ro', uri=True))
            db.execute('BEGIN')
            order, meta = inspect_source(db)
            if not is_tracking:
                order = [name for name in order if name not in TRACKING_TABLES]
            elif set(order) - set(TRACKING_TABLES):
                raise ValueError('tracking source has unexpected tables; review before import')
            for table in order:
                cols, pk = meta[table]
                cur.execute('SELECT column_name, character_maximum_length, is_nullable, '
                            'column_default, is_identity, is_generated '
                            'FROM information_schema.columns WHERE table_schema=%s AND table_name=%s',
                            (schema, table))
                target_cols = {row[0]: row[1:] for row in cur.fetchall()}
                if not target_cols:
                    print(f'MISSING TABLE: {schema}.{table}')
                    issues += 1
                    continue
                source_names = {c[1] for c in cols}
                for name in sorted(source_names - target_cols.keys()):
                    print(f'MISSING COLUMN: {schema}.{table}.{name}')
                    issues += 1
                for name, (limit, nullable, default, identity, generated) in target_cols.items():
                    if name not in source_names:
                        if nullable == 'NO' and default is None and identity != 'YES' and generated == 'NEVER':
                            print(f'EXTRA REQUIRED COLUMN: {schema}.{table}.{name}')
                            issues += 1
                        continue
                    if limit is not None:
                        query = (f'SELECT COUNT(*), MAX(length({quote(name)})) FROM {quote(table)} '
                                 f'WHERE length({quote(name)}) > ?')
                        count, maximum = db.execute(query, (limit,)).fetchone()
                        if count:
                            print(f'OVERSIZED TEXT: {schema}.{table}.{name}: '
                                  f'{count} rows, maximum {maximum}, target limit {limit}')
                            issues += 1
                cur.execute("SELECT a.attname FROM pg_catalog.pg_index i "
                            "JOIN pg_catalog.pg_class t ON t.oid=i.indrelid "
                            "JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace "
                            "JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, ord) ON true "
                            "JOIN pg_catalog.pg_attribute a ON a.attrelid=t.oid AND a.attnum=k.attnum "
                            "WHERE i.indisprimary AND n.nspname=%s AND t.relname=%s ORDER BY k.ord",
                            (schema, table))
                if pk != [row[0] for row in cur.fetchall()]:
                    print(f'PRIMARY KEY MISMATCH: {schema}.{table}')
                    issues += 1
                ident = sql.SQL('.').join(map(sql.Identifier, (schema, table)))
                cur.execute(sql.SQL('SELECT EXISTS (SELECT 1 FROM {} LIMIT 1)').format(ident))
                if cur.fetchone()[0]:
                    print(f'NONEMPTY TARGET: {schema}.{table}')
                    issues += 1
                # Reuse full value validation from direct import without writing.
                for _ in rows(db, table, cols, pk):
                    pass
    print(f'Read-only target check complete: {issues} issue(s).')
    print('This check does not verify all types, constraints, permissions, or financial totals.')
    return issues

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path, nargs='?',
                        help='frozen SQLite snapshot or database (not automatically both binds); required unless --csv-import is used')
    parser.add_argument('--direct', action='store_true', help='copy via DATABASE_URL into the single public schema')
    parser.add_argument('--tracking-database', type=Path, help='frozen SQLite tracking database (required for --direct)')
    parser.add_argument('--execute', action='store_true', help='send batches to Supabase; default is dry-run')
    parser.add_argument('--check-target', action='store_true', help='read-only source and PostgreSQL compatibility preflight (requires --direct)')
    parser.add_argument('--confirm-nonproduction', action='store_true', help='confirm destination is a disposable, reviewed test project')
    parser.add_argument('--csv-export', metavar='DIR', help='export the given SQLite database(s) to per-table CSV files plus manifest.json in DIR')
    parser.add_argument('--csv-import', metavar='DIR', help='import the CSV files from DIR into the public schema of DATABASE_URL (dry-run without --execute)')
    parser.add_argument('--mode', choices=('append', 'replace'), default='append',
                        help='CSV import policy: append stops on primary-key conflicts; replace truncates only the manifest tables first')
    args = parser.parse_args(argv)
    if args.check_target and (not args.direct or args.execute):
        parser.error('--check-target requires --direct and cannot be combined with --execute')
    if args.execute and not args.confirm_nonproduction:
        parser.error('--execute requires --confirm-nonproduction')
    if args.csv_export and args.csv_import:
        parser.error('--csv-export and --csv-import cannot be combined')
    if (args.csv_export or args.csv_import) and (args.direct or args.check_target):
        parser.error('--csv-export/--csv-import cannot be combined with --direct/--check-target')
    if args.csv_export:
        if not args.database:
            parser.error('--csv-export requires the SQLite database argument')
        sources = {'main': args.database}
        if args.tracking_database:
            sources['tracking'] = args.tracking_database
        from app.services.csv_migration import export_to_csv
        manifest = export_to_csv(sources, args.csv_export)
        total = sum(len(source['tables']) for source in manifest['sources'].values())
        print(f'Exported {total} table(s) from {len(manifest["sources"])} database file(s) '
              f'to {args.csv_export}')
        return 0
    if args.csv_import:
        from app.services.csv_migration import import_csv_to_supabase
        report = import_csv_to_supabase(
            args.csv_import, os.environ.get('DATABASE_URL'), mode=args.mode,
            execute=args.execute, confirm_nonproduction=args.confirm_nonproduction)
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0 if report.get('ok') else 1
    if not args.database:
        parser.error('the database argument is required (or use --csv-import)')
    if args.direct:
        if not args.tracking_database:
            parser.error('--direct requires --tracking-database')
        if args.check_target:
            return 1 if check_direct_target(args.database, args.tracking_database, os.environ.get('DATABASE_URL')) else 0
        if args.execute:
            if check_direct_target(args.database, args.tracking_database, os.environ.get('DATABASE_URL')):
                print('Import stopped before writing: resolve the preflight issues above.')
                return 1
            direct_postgres_import(args.database, args.tracking_database, os.environ.get('DATABASE_URL'))
            return 0
        for path in (args.database, args.tracking_database):
            with sqlite3.connect(path.resolve(strict=True).as_uri() + '?mode=ro', uri=True) as db:
                db.execute('BEGIN')
                order, meta = inspect_source(db)
                for table in order:
                    print(f'{table}: {sum(len(batch) for batch in rows(db, table, *meta[table]))} rows')
        print('Direct-import dry run complete; no network writes performed.')
        return 0
    path = args.database.resolve(strict=True)
    uri = path.as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True) as db:
        db.execute('BEGIN')  # consistent snapshot while validating and reading
        order, meta = inspect_source(db)
        # Validate all values before making any changes.
        for table in order:
            count = sum(len(batch) for batch in rows(db, table, *meta[table]))
            print(f'{table}: {count} rows', flush=True)
        if not args.execute:
            print('Dry-run complete; no network writes performed.')
            return 0
        from supabase_client import get_supabase_client
        client = get_supabase_client()
        import_batches(db, client, order, meta)
        print('\nRun the following only after reviewing identity columns on the target:')
        for table in order:
            cols, pk = meta[table]
            if len(pk) == 1:
                col = next(c for c in cols if c[1] == pk[0])
                if col[2].upper() == 'INTEGER':
                    print(identity_sql(table, pk[0]))
        print('Batches committed separately. Reconcile counts and financial totals before use.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, sqlite3.Error, OSError) as exc:
        print(f'Import stopped: {exc}', file=sys.stderr)
        sys.exit(1)
