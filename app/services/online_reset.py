"""PostgreSQL full reset; public (incl. consolidated tracking tables) and any legacy tracking archive are cleared on one connection.

This deliberately never uses CASCADE or resets sequences. Database constraints
remain authoritative, and any unlisted table that references the reset tables
blocks the entire operation instead of being silently modified.
"""
import re

from sqlalchemy import inspect

from app.services.full_wipe import BUSINESS_TABLES, PRESERVED_TABLES
from full_db_sync.tracking import TRACKING_TABLES


LOCK_TIMEOUT_MS = 8000


class OnlineResetError(RuntimeError):
    """Safe, operator-facing reset preflight failure."""


def _safe_names(names):
    """Show a bounded list of ordinary schema identifiers, never raw SQL."""
    safe = sorted(name for name in names if re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,62}', name))
    shown = ', '.join(safe[:8]) or '(names unavailable)'
    return shown + (' and others' if len(names) > len(safe[:8]) else '')


def full_reset(connection):
    """Clear classified app data other than users, in the caller's transaction."""
    if connection.dialect.name != 'postgresql':
        raise OnlineResetError('Online reset requires PostgreSQL.')
    connection.exec_driver_sql(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT_MS}ms'")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(hashtext('ams_financial_write'))")
    inspector = inspect(connection)
    schemas = set(inspector.get_schema_names())
    public = set(inspector.get_table_names(schema='public'))
    # Two valid layouts: consolidated (tracking tables in public — the
    # one-database/one-schema target) and legacy split (tracking tables in
    # the tracking schema). A legacy schema still holding the dormant
    # archive is cleared too — reset wipes all data, structures stay.
    tracking = (set(inspector.get_table_names(schema='tracking'))
                if 'tracking' in schemas else set())
    tracking_names = set(TRACKING_TABLES)
    missing = tracking_names - public - tracking
    if missing:
        raise OnlineResetError('Tracking tables are missing: ' + _safe_names(missing) + '. No data was deleted.')
    # The consolidation marker is known bookkeeping: it is recognized so the
    # wipe is not blocked by it, and its row survives the wipe (reset-safe —
    # a restored legacy archive must never be re-copied into public).
    known_public = (BUSINESS_TABLES | PRESERVED_TABLES
                    | {'__ams_full_db_meta__', 'ams_tracking_consolidation'}
                    | tracking_names)
    unknown_public = public - known_public
    unknown_tracking = tracking - tracking_names
    if unknown_public or unknown_tracking:
        details = []
        if unknown_public:
            details.append('public: ' + _safe_names(unknown_public))
        if unknown_tracking:
            details.append('tracking: ' + _safe_names(unknown_tracking))
        raise OnlineResetError('Unrecognized tables need review before reset (' + '; '.join(details) + '). No data was deleted.')
    tables = [('public', name) for name in sorted(public - {'user', 'ams_tracking_consolidation'})]
    tables += [('tracking', name) for name in sorted(tracking & tracking_names)]
    if 'client' not in public or 'user' not in public:
        raise OnlineResetError('The online database schema is incomplete. No data was deleted.')
    # Lock all app-schema tables, including users. Brief polling queries can
    # finish within the bounded timeout; persistent contention still aborts.
    # Locks remain held through the single transaction and are never bypassed.
    quote = connection.dialect.identifier_preparer.quote
    def qualified(pair):
        return '.'.join(quote(part) for part in pair)
    all_tables = ([('public', n) for n in sorted(public)]
                  + ([('tracking', n) for n in sorted(tracking)] if tracking else []))
    connection.exec_driver_sql('LOCK TABLE ' + ', '.join(map(qualified, all_tables)) + ' IN ACCESS EXCLUSIVE MODE')
    # User-defined TRUNCATE triggers could mutate preserved data or call outside
    # services; do not run them without a separate review.
    has_trigger = connection.exec_driver_sql("""
        SELECT EXISTS (SELECT 1 FROM pg_trigger t
          JOIN pg_class c ON c.oid = t.tgrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace
          WHERE NOT t.tgisinternal AND (t.tgtype & 32) = 32
            AND n.nspname IN ('public', 'tracking'))
    """).scalar_one()
    if has_trigger:
        raise OnlineResetError('A custom truncate trigger needs review. No data was deleted.')
    # The lock prevents concurrent user changes. Keep a transaction-local,
    # private snapshot inside PostgreSQL, not in logs or application files.
    # Compare complete rows, including passwords and permissions, before commit.
    connection.exec_driver_sql('CREATE TEMPORARY TABLE ams_reset_user_snapshot ON COMMIT DROP AS '
                               'SELECT to_jsonb(u) AS row_data FROM public."user" AS u')
    # RESTRICT is intentional: even an empty unclassified FK table blocks this.
    connection.exec_driver_sql('TRUNCATE TABLE ' + ', '.join(map(qualified, tables)) + ' RESTRICT')
    users_changed = connection.exec_driver_sql("""
        SELECT EXISTS (
            (SELECT to_jsonb(u) FROM public."user" AS u
             EXCEPT ALL SELECT row_data FROM pg_temp.ams_reset_user_snapshot)
            UNION ALL
            (SELECT row_data FROM pg_temp.ams_reset_user_snapshot
             EXCEPT ALL SELECT to_jsonb(u) FROM public."user" AS u)
        )
    """).scalar_one()
    if users_changed:
        raise OnlineResetError('User accounts changed during reset. Reset stopped; no data was deleted.')
    return len(tables)
