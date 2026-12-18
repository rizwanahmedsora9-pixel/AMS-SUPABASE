#!/usr/bin/env python3
"""Read-only database storage report — no writes, no permanent log rows.

PostgreSQL (Supabase):
    python tools/storage_report.py --top 20
    python tools/storage_report.py --save /tmp/ams-storage-snapshot.json
    python tools/storage_report.py --compare /tmp/ams-storage-snapshot.json

SQLite (isolated tests only):
    python tools/storage_report.py

Everything this tool issues is a SELECT (or a read-only transaction setup);
it never creates tables, never inserts monitoring rows and never deletes
anything.  Growth is computed by comparing a locally saved JSON snapshot —
never by storing per-check events in the database.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PG_TABLE_SQL = """
SELECT c.relname AS table_name,
       pg_total_relation_size(c.oid) AS total_bytes,
       pg_relation_size(c.oid) AS heap_bytes,
       pg_indexes_size(c.oid) AS index_bytes,
       COALESCE(c.reltuples, -1)::bigint AS est_rows
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY total_bytes DESC
"""

PG_INDEX_SQL = """
SELECT schemaname || '.' || relname AS index_name,
       pg_relation_size(indexrelid) AS bytes
FROM pg_stat_user_indexes
JOIN pg_index USING (indexrelid)
ORDER BY bytes DESC
"""

PG_DB_SQL = """
SELECT pg_database_size(current_database()) AS db_bytes
"""


def _pg_report(conn, top: int) -> dict:
    # Every statement below is a SELECT; the read-only transaction makes that
    # a server-side guarantee even if this file is edited by mistake later.
    conn.exec_driver_sql("SET TRANSACTION READ ONLY")
    db_bytes = conn.exec_driver_sql(PG_DB_SQL).scalar()
    rows = conn.exec_driver_sql(PG_TABLE_SQL).fetchall()
    indexes = conn.exec_driver_sql(PG_INDEX_SQL).fetchall()
    tables = [
        {
            'table': r[0], 'total_bytes': int(r[1]), 'heap_bytes': int(r[2]),
            'index_bytes': int(r[3]), 'est_rows': int(r[4]),
        }
        for r in rows
    ]
    return {
        'backend': 'postgresql',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'database_bytes': int(db_bytes),
        'table_count': len(tables),
        'tables': tables[:top],
        'largest_indexes': [
            {'index': r[0], 'bytes': int(r[1])} for r in indexes[:top]
        ],
    }


def _sqlite_report(path: str, top: int) -> dict:
    size = os.path.getsize(path) if os.path.isfile(path) else 0
    return {
        'backend': 'sqlite',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'database_bytes': size,
        'note': 'SQLite file size only; row-level sizes need PostgreSQL.',
        'tables': [],
        'largest_indexes': [],
    }


def _pretty(n: int) -> str:
    value = float(n)
    for unit in ('B', 'KB', 'MB', 'GB'):
        if value < 1024 or unit == 'GB':
            return f'{value:.1f} {unit}' if unit != 'B' else f'{int(value)} B'
        value /= 1024
    return f'{n} B'


def _print_report(report: dict) -> None:
    print(f"Backend:   {report['backend']}")
    print(f"Generated: {report['generated_at']}")
    print(f"Database:  {_pretty(report['database_bytes'])}")
    if report['tables']:
        print(f"\nTop tables ({len(report['tables'])} shown):")
        print(f"{'table':40} {'total':>10} {'heap':>10} {'indexes':>10} {'rows':>10}")
        for t in report['tables']:
            print(f"{t['table'][:40]:40} {_pretty(t['total_bytes']):>10} "
                  f"{_pretty(t['heap_bytes']):>10} {_pretty(t['index_bytes']):>10} "
                  f"{t['est_rows']:>10}")
    if report['largest_indexes']:
        print('\nLargest indexes:')
        for i in report['largest_indexes']:
            print(f"  {i['index'][:70]:70} {_pretty(i['bytes']):>10}")
    if report.get('note'):
        print(f"\nNote: {report['note']}")


def _compare(current: dict, saved: dict) -> None:
    old_total = int(saved.get('database_bytes') or 0)
    new_total = int(current.get('database_bytes') or 0)
    delta = new_total - old_total
    print(f"\nGrowth since {saved.get('generated_at', 'unknown')}: "
          f"{_pretty(abs(delta))} {'increase' if delta >= 0 else 'decrease'} "
          f"({_pretty(old_total)} -> {_pretty(new_total)})")
    old_tables = {t['table']: t for t in saved.get('tables', [])}
    changes = []
    for t in current.get('tables', []):
        prev = old_tables.get(t['table'])
        if prev:
            d = t['total_bytes'] - int(prev.get('total_bytes') or 0)
            if d:
                changes.append((d, t['table']))
    changes.sort(reverse=True)
    if changes:
        print('Per-table changes:')
        for d, name in changes[:15]:
            sign = '+' if d >= 0 else '-'
            print(f"  {name[:50]:50} {sign}{_pretty(abs(d))}")


def main() -> int:
    parser = argparse.ArgumentParser(description='Read-only AMS storage report')
    parser.add_argument('--top', type=int, default=20,
                        help='how many tables/indexes to show (default 20)')
    parser.add_argument('--save', metavar='FILE',
                        help='write the JSON snapshot to a local file')
    parser.add_argument('--compare', metavar='FILE',
                        help='compare against a previously saved JSON snapshot')
    args = parser.parse_args()

    if not os.environ.get('DATABASE_URL'):
        # Never boot the app just to invent a database: report an existing
        # local SQLite file if there is one, otherwise stop without side effects.
        db_path = os.environ.get('APP_DB_PATH') or str(
            ROOT / 'instance' / 'ahmed_cement_v44_fresh.db')
        if not os.path.isfile(db_path):
            print('DATABASE_URL is not set and no local database file exists; '
                  'nothing to report.', file=sys.stderr)
            return 2
        report = _sqlite_report(db_path, args.top)
    else:
        from app import create_app
        app = create_app()
        with app.app_context():
            from models import db
            with db.engine.connect() as conn:
                report = _pg_report(conn, args.top)

    _print_report(report)
    if args.save:
        Path(args.save).write_text(json.dumps(report, indent=2))
        print(f'\nSnapshot saved to {args.save}')
    if args.compare:
        try:
            saved = json.loads(Path(args.compare).read_text())
        except (OSError, ValueError) as exc:
            print(f'\nCould not read snapshot {args.compare}: {exc}', file=sys.stderr)
            return 2
        _compare(report, saved)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
