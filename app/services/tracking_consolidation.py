"""One database, one schema: consolidate the legacy PostgreSQL ``tracking`` schema.

Owner decision 2026-12-17 (scope: PostgreSQL only; SQLite keeps its separate
tracking file):

* The tracking bind no longer schema-translates, so the Tasker / Payment
  Promises / Client Follow Up tables live in ``public`` like every other
  table — one database, one schema.
* On the first request of each process, if a legacy ``tracking`` schema still
  holds those tables, their rows are copied into ``public`` inside a single
  transaction: missing public tables are created from the source structure
  (``LIKE ... INCLUDING ALL``, parent-first), rows are inserted parent-first
  with explicit column lists, and identity/serial sequences are re-based.
* Counts are verified against the source before the marker row is written.
  The legacy schema is **never** dropped, altered or re-read afterwards — it
  stays as a dormant archive, and the marker guarantees rows are never
  re-copied (a later full reset cannot resurrect archived rows).
* Failures fail closed: structural mismatches or copy errors pause normal app
  use with the table names on screen. Data divergence (both sides non-empty
  with different counts) does not block: ``public`` is the live location and
  wins, the archive is left untouched, and the divergence is recorded in the
  marker detail for review.
"""
from __future__ import annotations

import json
import logging

from flask import render_template, request
from sqlalchemy import inspect, text

from models import db
from full_db_sync.tracking import TRACKING_TABLES

LOG = logging.getLogger('tracking_consolidation')

_MARKER_TABLE = 'public.ams_tracking_consolidation'
#: Serialised with the advisory lock so concurrent workers boot consistently.
_LOCK_KEY = 'ams_tracking_consolidation'


class ConsolidationError(RuntimeError):
    """A legacy tracking schema cannot be consolidated safely; app use pauses."""


def _q(identifier: str) -> str:
    return '"' + str(identifier).replace('"', '""') + '"'


def _record_marker(connection, status: str, detail: dict) -> None:
    connection.execute(
        text(f'INSERT INTO {_MARKER_TABLE} (id, status, detail) VALUES (1, :s, :d)'),
        {'s': status, 'd': json.dumps(detail, sort_keys=True)},
    )


def _count(connection, schema: str, table: str) -> int:
    return int(connection.execute(
        text(f'SELECT count(*) FROM {_q(schema)}.{_q(table)}')
    ).scalar_one() or 0)


def _source_columns(inspector, table: str) -> list[str]:
    return [c['name'] for c in inspector.get_columns(table, schema='tracking')]


def _ensure_public_table(connection, inspector, table: str, source_cols: list[str]) -> bool:
    """Create ``public.<table>`` from the legacy structure when missing."""
    if table in set(inspector.get_table_names(schema='public')):
        return False
    connection.exec_driver_sql(
        f'CREATE TABLE public.{_q(table)} (LIKE tracking.{_q(table)} INCLUDING ALL)'
    )
    return True


def _copy_rows(connection, inspector, table: str, source_cols: list[str]) -> int:
    public_cols = [c['name'] for c in inspector.get_columns(table, schema='public')]
    missing = [c for c in source_cols if c not in public_cols]
    if missing:
        raise ConsolidationError(
            f'public.{table} exists but is missing columns required by the '
            f'legacy copy: {", ".join(sorted(missing))}. No data was changed.'
        )
    col_list = ', '.join(_q(c) for c in source_cols)
    connection.execute(text(
        f'INSERT INTO public.{_q(table)} ({col_list}) '
        f'SELECT {col_list} FROM tracking.{_q(table)}'
    ))
    return _count(connection, 'public', table)


def _rebase_sequences(connection, table: str, columns: list[str]) -> None:
    for col in columns:
        seq = connection.execute(
            text('SELECT pg_get_serial_sequence(:tbl, :col)'),
            {'tbl': f'public.{_q(table)}', 'col': col},
        ).scalar()
        if not seq:
            continue
        # CAST instead of `::` — SQLAlchemy text() treats `::` as an escape
        # and psycopg2 would receive a literal `:seq` bind.
        connection.execute(text(
            f'SELECT setval(CAST(:seq AS regclass), '
            f'GREATEST(COALESCE(MAX({_q(col)}), 0), 1), '
            f'COALESCE(MAX({_q(col)}), 0) >= 1) FROM public.{_q(table)}'
        ), {'seq': seq})


def ensure_consolidated(engine) -> dict:
    """Run (or re-confirm) the one-shot consolidation. Never touches the archive."""
    if engine.dialect.name != 'postgresql':
        return {'status': 'not_postgresql'}
    with engine.begin() as connection:
        connection.exec_driver_sql("SET LOCAL lock_timeout = '15s'")
        connection.exec_driver_sql(
            f"SELECT pg_advisory_xact_lock(hashtext('{_LOCK_KEY}'))"
        )
        connection.exec_driver_sql(
            f'CREATE TABLE IF NOT EXISTS {_MARKER_TABLE} ('
            ' id smallint PRIMARY KEY'
            ', status text NOT NULL'
            ', detail text'
            ', completed_at timestamptz NOT NULL DEFAULT now())'
        )
        marker = connection.execute(
            text(f'SELECT status, detail FROM {_MARKER_TABLE} WHERE id = 1')
        ).first()
        if marker:
            try:
                detail = json.loads(marker[1] or '{}')
            except ValueError:
                detail = {}
            return {'status': marker[0], 'detail': detail, 'already_recorded': True}

        inspector = inspect(connection)
        schemas = set(inspector.get_schema_names())
        if 'tracking' not in schemas:
            _record_marker(connection, 'no_legacy_schema', {})
            return {'status': 'no_legacy_schema', 'detail': {}}

        legacy_all = set(inspector.get_table_names(schema='tracking'))
        source_tables = [t for t in TRACKING_TABLES if t in legacy_all]
        unknown = sorted(legacy_all - set(TRACKING_TABLES))
        if not source_tables:
            detail = {'unknown_legacy_tables': unknown}
            _record_marker(connection, 'no_legacy_tables', detail)
            return {'status': 'no_legacy_tables', 'detail': detail}

        # Parent-first: every child table is created and filled after the
        # tables it references (mirrors the reverse of TRACKING_TABLES).
        order = [t for t in reversed(TRACKING_TABLES) if t in source_tables]
        copied: dict[str, int] = {}
        created: list[str] = []
        diverged: dict[str, dict[str, int]] = {}
        verified: dict[str, int] = {}

        for table in order:
            source_cols = _source_columns(inspector, table)
            src = _count(connection, 'tracking', table)
            public_exists = table in set(inspector.get_table_names(schema='public'))
            pub = _count(connection, 'public', table) if public_exists else 0
            if public_exists and pub > 0 and src > 0 and pub != src:
                # Live public data and a differing archive: public wins, the
                # archive stays untouched, no copy, recorded for review.
                diverged[table] = {'public': pub, 'legacy': src}
                continue
            if not public_exists:
                _ensure_public_table(connection, inspector, table, source_cols)
                created.append(table)
                inspector = inspect(connection)  # refresh after DDL
            if src > 0 and pub == 0:
                try:
                    final = _copy_rows(connection, inspector, table, source_cols)
                except ConsolidationError:
                    raise
                except Exception as exc:  # noqa: BLE001 - one clear owner message
                    raise ConsolidationError(
                        f'Copying legacy rows into public.{table} failed '
                        f'({type(exc).__name__}). The transaction was rolled '
                        'back; no data was changed.'
                    ) from exc
                if final != src:
                    raise ConsolidationError(
                        f'public.{table} now holds {final} rows but the legacy '
                        f'tracking copy has {src}. No data was changed.'
                    )
                copied[table] = final
                _rebase_sequences(connection, table, source_cols)
            verified[table] = _count(connection, 'public', table)

        detail = {
            'copied': copied,
            'created': sorted(created),
            'diverged': diverged,
            'unknown_legacy_tables': unknown,
            'verified_public_counts': verified,
        }
        status = 'archive_diverged' if diverged else 'consolidated'
        _record_marker(connection, status, detail)
        return {'status': status, 'detail': detail}


def register_tracking_consolidation(app) -> None:
    """Fail-closed first-request hook (PostgreSQL factory only)."""
    @app.before_request
    def _consolidate_tracking():
        cached = app.extensions.get('ams_tracking_consolidation_done')
        if cached is not None:
            return None
        endpoint = request.endpoint or ''
        if endpoint == 'static' or endpoint.startswith('static.'):
            return None
        try:
            report = ensure_consolidated(db.engine)
        except ConsolidationError as exc:
            LOG.error('Tracking consolidation blocked: %s', exc)
            return render_template(
                'postgres_migration_blocked.html',
                message='The legacy tracking schema could not be merged into '
                        'the single database schema. Normal app use is paused '
                        'so no data is written in a half-migrated state. '
                        + str(exc),
            ), 503
        except Exception as exc:  # noqa: BLE001 - fail closed, never guess
            original = getattr(exc, 'orig', exc)
            code = getattr(original, 'pgcode', None) or getattr(original, 'sqlstate', None)
            if code in ('55P03', '40P01', '57014'):
                reason = 'The database is busy. Stop other writers and retry.'
            elif code == '42501':
                reason = 'The database account lacks a required permission.'
            else:
                reason = 'Check the connection, permissions and the legacy tracking schema.'
            LOG.warning('Tracking consolidation failed (%s)', type(exc).__name__)
            return render_template(
                'postgres_migration_blocked.html',
                message='The one-database/one-schema consolidation check '
                        'failed. Normal app use is paused. ' + reason,
            ), 503
        app.extensions['ams_tracking_consolidation_done'] = report
        if report.get('status') == 'archive_diverged':
            tables = sorted((report.get('detail') or {}).get('diverged', {}))
            LOG.warning(
                'Tracking consolidation: legacy archive differs from live '
                'public data for %s; archive left untouched for review.',
                ', '.join(tables) or '(unknown)',
            )
        elif report.get('status') == 'consolidated':
            LOG.info('Tracking consolidation complete: %s', json.dumps(
                report.get('detail') or {}, sort_keys=True))
        return None
