"""Read-only schema comparison for an uploaded SQLite backup.

This deliberately does not authorize an import: it cannot establish complete
constraint, type, permissions, conflict or financial compatibility.
"""
from contextlib import closing
from pathlib import Path
import sqlite3

from sqlalchemy import text

from full_db_sync.tracking import TRACKING_TABLES
from migrate_sqlite_to_supabase import inspect_source, quote


def check_target(engine, main_path, tracking_path=None):
    if engine.dialect.name != 'postgresql':
        raise ValueError('An online PostgreSQL database is required for the target check.')
    issues = []
    with engine.connect() as target:
        target.exec_driver_sql('SET TRANSACTION READ ONLY')
        # One database, one schema: both the main file and the separate
        # tracking file are validated against the public schema.
        for path, is_tracking in ((main_path, False), (tracking_path, True)):
            if path is None:
                continue
            schema = 'public'
            path = Path(path).resolve(strict=True)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as source:
                source.execute('PRAGMA query_only=ON')
                source.execute('BEGIN')
                order, meta = inspect_source(source)
                names = set(TRACKING_TABLES)
                if not is_tracking:
                    order = [table for table in order if table not in names]
                elif set(order) - names:
                    raise ValueError('Tracking file contains non-tracking tables.')
                for table in order:
                    columns, pk = meta[table]
                    rows = target.execute(text('''SELECT column_name, character_maximum_length,
                        is_nullable, column_default, is_identity, is_generated
                        FROM information_schema.columns
                        WHERE table_schema=:schema AND table_name=:table'''),
                        {'schema': schema, 'table': table}).all()
                    target_cols = {row[0]: row[1:] for row in rows}
                    label = f'{schema}.{table}'
                    if not target_cols:
                        issues.append(f'Missing table or inaccessible table: {label}')
                        continue
                    source_cols = {c[1] for c in columns}
                    for name in sorted(source_cols - target_cols.keys()):
                        issues.append(f'Missing target column: {label}.{name}')
                    for name, (limit, nullable, default, identity, generated) in target_cols.items():
                        if name not in source_cols:
                            if nullable == 'NO' and default is None and identity != 'YES' and generated == 'NEVER':
                                issues.append(f'Extra required target column: {label}.{name}')
                        elif limit is not None:
                            count = source.execute(f'SELECT COUNT(*) FROM {quote(table)} WHERE length({quote(name)}) > ?', (limit,)).fetchone()[0]
                            if count:
                                issues.append(f'Text too long for target: {label}.{name} ({count} rows; limit {limit})')
                    target_pk = target.execute(text('''SELECT a.attname FROM pg_catalog.pg_index i
                        JOIN pg_catalog.pg_class t ON t.oid=i.indrelid
                        JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
                        JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, ord) ON true
                        JOIN pg_catalog.pg_attribute a ON a.attrelid=t.oid AND a.attnum=k.attnum
                        WHERE i.indisprimary AND n.nspname=:schema AND t.relname=:table ORDER BY k.ord'''),
                        {'schema': schema, 'table': table}).scalars().all()
                    if pk != target_pk:
                        issues.append(f'Primary key mismatch: {label}')
    return issues
