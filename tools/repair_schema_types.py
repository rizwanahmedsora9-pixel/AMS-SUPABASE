"""Repair wrong column types in the live PostgreSQL/Supabase schema.

The SQLAlchemy models are the source of truth for column types. A database
provisioned with ``text``/``varchar`` columns for dates, numbers or booleans
breaks the app in two ways:

* SQL comparisons fail — ``operator does not exist: text < timestamp
  without time zone`` (e.g. the payment-promises alarm poll);
* templates receive raw strings — ``'str' object has no attribute
  'strftime'`` (e.g. the Direct Sales page).

This tool diffs the live ``public`` schema against the models and repairs
**data** columns that are stored as text/varchar but must be typed.

Safety rules
------------
* Only columns whose LIVE type is ``text``/``character varying`` and whose
  model type is date/time/boolean/numeric/integer/float are touched.
* Every conversion runs in its own transaction: a value that cannot be cast
  rolls back **that column only** and is reported — everything else still
  converts.
* Primary-key / ``id`` columns are reported but never changed automatically
  (they may need identity/sequence repair by hand).
* Tables missing from the database are ignored (the startup check owns that)
  and text columns the model also declares as text are left alone.
* The database URL is read from the environment and never printed.

Usage (from the repository root, on the machine that owns ``.env``)::

    python -m dotenv -f .env run -- python tools/repair_schema_types.py
    python -m dotenv -f .env run -- python tools/repair_schema_types.py --apply
    python -m dotenv -f .env run -- python tools/repair_schema_types.py --only payment_promise --apply

Exit codes: 0 = clean / everything converted, 1 = some columns failed,
2 = cannot run (no DATABASE_URL, connection problem).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

# Running ``python tools/repair_schema_types.py`` puts ``tools/`` — not the
# repository root — on sys.path, so ``models`` would not import. Restore the
# root (cwd-independent; the operator may run this from any directory).
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, Integer, \
    Numeric, SmallInteger, Time, create_engine, text

_REDACTIONS = (
    (re.compile(r'://([^:/@\s]+):[^@\s]*@'), r'://\1:***@'),
    (re.compile(r'(?i)\b(password|passwd|pwd)\s*[=:]\s*\S+'), r'\1=***'),
)

#: Per-column budget inside each conversion transaction. The session may
#: carry a low statement_timeout (the operator's live run was cancelled by
#: one); maintenance work gets a generous but bounded window instead, and a
#: lock held by the running app fails fast with a distinguishable message
#: rather than hanging the scan.
STATEMENT_TIMEOUT = '600s'
LOCK_TIMEOUT = '120s'

_CONNECTION_LOSS_MARKERS = (
    'server closed the connection',
    'connection refused',
    'connection reset',
    'terminating connection',
    'broken pipe',
    'could not connect',
)


def _is_connection_loss(exc) -> bool:
    """True when the server/pool dropped us — worth exactly one retry."""
    original = getattr(exc, 'orig', exc)
    code = getattr(original, 'pgcode', None) or getattr(original, 'sqlstate', None)
    if code in ('08000', '08001', '08003', '08004', '08006', '08007'):
        return True
    message = str(original).lower()
    return any(marker in message for marker in _CONNECTION_LOSS_MARKERS)


def _redact(message: str) -> str:
    for pattern, replacement in _REDACTIONS:
        message = pattern.sub(replacement, message)
    return message


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def expected_pg_type(column) -> str | None:
    """PostgreSQL type the model requires, or None when out of scope.

    Checked most-specific first because SQLAlchemy types subclass each other
    (DateTime < Date, Float < Numeric on some versions).
    """
    t = column.type
    if isinstance(t, DateTime):
        return 'timestamp with time zone' if getattr(t, 'timezone', False) \
            else 'timestamp without time zone'
    if isinstance(t, Time):
        return 'time with time zone' if getattr(t, 'timezone', False) \
            else 'time without time zone'
    if isinstance(t, Date):
        return 'date'
    if isinstance(t, Float):
        return 'double precision'
    if isinstance(t, SmallInteger):
        return 'smallint'
    if isinstance(t, BigInteger):
        return 'bigint'
    if isinstance(t, Integer):
        return 'integer'
    if isinstance(t, Numeric):
        if getattr(t, 'precision', None) is not None:
            return f'numeric({t.precision}, {t.scale if t.scale is not None else 0})'
        return 'numeric'
    if isinstance(t, Boolean):
        return 'boolean'
    return None  # String/Text/JSON/Binary/Enum/... — text family or out of scope


def _cast_token(expected: str) -> str:
    """Type token usable after ``::`` in the USING expression."""
    if expected.startswith('numeric('):
        return 'numeric'
    return {
        'timestamp with time zone': 'timestamptz',
        'timestamp without time zone': 'timestamp',
        'time with time zone': 'timetz',
        'time without time zone': 'time',
    }.get(expected, expected)


def _live_schema(engine):
    """{(table, column): data_type} plus the primary-key column set, public only."""
    columns, pks = {}, set()
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT table_name, column_name, data_type "
            "FROM information_schema.columns WHERE table_schema = 'public'"))
        for table, column, data_type in rows:
            columns[(table, column)] = data_type
        pk_rows = conn.execute(text(
            "SELECT tc.table_name, kcu.column_name "
            "FROM information_schema.table_constraints tc "
            "JOIN information_schema.key_column_usage kcu "
            "  ON kcu.constraint_name = tc.constraint_name "
            " AND kcu.table_schema = tc.table_schema "
            "WHERE tc.table_schema = 'public' AND tc.constraint_type = 'PRIMARY KEY'"))
        pks = {(table, column) for table, column in pk_rows}
    return columns, pks


def _model_tables():
    """[(table_name, [(column_name, expected_type), ...])] for every ORM model."""
    from models import db
    out = []
    for mapper in db.Model.registry.mappers:
        table = mapper.local_table
        if table is None:
            continue
        if table.schema not in (None, 'public'):
            continue
        cols = []
        for column in table.columns:
            expected = expected_pg_type(column)
            if expected is None:
                continue
            cols.append((column.name, expected))
        if cols:
            out.append((table.name, cols))
    return out


def collect(engine, only=None):
    """Mismatches: model columns stored as text/varchar in the live database."""
    live, pks = _live_schema(engine)
    only = set(only) if only else None
    report = []
    for table, columns in sorted(_model_tables()):
        if only is not None and table not in only:
            continue
        for column, expected in columns:
            current = live.get((table, column))
            if current not in ('text', 'character varying'):
                continue  # missing table, or already typed correctly
            kind = 'primary_key' if (table, column) in pks else 'data'
            report.append({'table': table, 'column': column, 'current': current,
                           'expected': expected, 'kind': kind,
                           'status': 'manual' if kind == 'primary_key' else 'pending',
                           'detail': None})
    return report


def repair(engine, entries, apply=False, progress=None):
    """Convert every data entry; validate-and-rollback unless ``apply``.

    ``progress(entry)`` is invoked the moment each column's outcome is known,
    so a long scan streams its results instead of going silent until the end.
    """
    for entry in entries:
        if entry['kind'] == 'primary_key':
            pass  # reported, never auto-changed
        else:
            expected = entry['expected']
            cast = _cast_token(expected)
            sql = (f"ALTER TABLE public.{_quote(entry['table'])} "
                   f"ALTER COLUMN {_quote(entry['column'])} TYPE {expected} "
                   f"USING NULLIF({_quote(entry['column'])}::text, '')::{cast}")
            # One transaction per column: convert (apply) or validate-and-
            # rollback (dry run). A bad value rolls back this column only.
            # Session timeouts are overridden for the transaction, and a
            # dropped connection is retried exactly once.
            for attempt in (1, 2):
                with engine.connect() as conn:
                    trans = conn.begin()
                    try:
                        conn.execute(text(
                            f"SET LOCAL statement_timeout = '{STATEMENT_TIMEOUT}'"))
                        conn.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
                        conn.execute(text(sql))
                    except Exception as exc:  # noqa: BLE001 - one bad column must not stop the rest
                        trans.rollback()
                        if attempt == 1 and _is_connection_loss(exc):
                            continue  # transient drop — one retry
                        entry['status'] = 'failed'
                        entry['detail'] = _redact(str(getattr(exc, 'orig', exc)))[:300]
                        break
                    else:
                        if apply:
                            trans.commit()
                            entry['status'] = 'fixed'
                        else:
                            trans.rollback()
                            entry['status'] = 'validated'
                        break
        if progress is not None:
            progress(entry)
    return entries


def _format_line(entry) -> str:
    where = f"{entry['table']}.{entry['column']}"
    if entry['status'] == 'manual':
        return (f"  MANUAL   {where}: {entry['current']} -> {entry['expected']}  "
                f"(primary key — not changed; may need identity/sequence repair)")
    if entry['status'] == 'failed':
        return (f"  FAILED   {where}: {entry['current']} -> {entry['expected']}  "
                f"({entry['detail']})")
    if entry['status'] == 'fixed':
        return f"  FIXED    {where}: {entry['current']} -> {entry['expected']}"
    return f"  OK       {where}: {entry['current']} -> {entry['expected']} (would convert)"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description='Repair text-typed date/number/boolean columns to the types the models require.')
    parser.add_argument('--apply', action='store_true',
                        help='keep the conversions (default: validate and roll back)')
    parser.add_argument('--only', default=None,
                        help='comma-separated table names to limit the repair')
    args = parser.parse_args(argv)

    url = (os.environ.get('DATABASE_URL') or '').strip()
    if not url:
        print('DATABASE_URL is not set. Run through dotenv, e.g.:')
        print('  python -m dotenv -f .env run -- python tools/repair_schema_types.py')
        return 2
    if url.startswith('postgresql://'):
        url = url.replace('postgresql://', 'postgresql+psycopg2://', 1)
    try:
        engine = create_engine(url)
        with engine.connect() as conn:
            conn.execute(text('SELECT 1'))
            others = conn.execute(text(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND pid <> pg_backend_pid()"
            )).scalar_one()
    except Exception as exc:  # noqa: BLE001
        print('Cannot reach the database:', _redact(str(getattr(exc, 'orig', exc)))[:300])
        return 2
    if others:
        # A running app can hold table locks that stall a conversion; say so
        # up front instead of letting columns time out one by one.
        print(f'Note: {others} other session(s) are connected to this database — '
              'stop the app for the cleanest run.', flush=True)

    only = [t.strip() for t in args.only.split(',') if t.strip()] if args.only else None
    entries = collect(engine, only=only)

    if not entries:
        print('No text-typed model columns found — schema types already match the models.')
        return 0

    mode = 'APPLY' if args.apply else 'DRY RUN (validates, then rolls back)'
    print(f'Schema type repair — {len(entries)} column(s) to check  [{mode}]',
          flush=True)

    def _stream(entry):
        # One line per column, the moment its outcome is known — a long scan
        # must never look frozen.
        print(_format_line(entry), flush=True)

    repair(engine, entries, apply=args.apply, progress=_stream)

    failures = sum(1 for e in entries if e['status'] == 'failed')
    fixed = sum(1 for e in entries if e['status'] == 'fixed')
    manual = sum(1 for e in entries if e['status'] == 'manual')
    if args.apply:
        print(f'Done: {fixed} converted, {failures} failed, {manual} left for manual repair.')
        if fixed:
            print('Restart the app to pick up the fixed schema.')
    else:
        print(f'Dry run complete: {fixed + sum(1 for e in entries if e["status"] == "validated")} '
              f'validated (nothing changed), {failures} would fail, {manual} manual.')
        print('Re-run with --apply to keep the conversions.')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
