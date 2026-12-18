"""PostgreSQL full reset; public and tracking are cleared on one connection.

This deliberately never uses CASCADE or resets sequences. Database constraints
remain authoritative, and any unlisted table that references the reset tables
blocks the entire operation instead of being silently modified.
"""
from sqlalchemy import inspect

from app.services.full_wipe import BUSINESS_TABLES, PRESERVED_TABLES
from full_db_sync.tracking import TRACKING_TABLES


class OnlineResetError(RuntimeError):
    pass


def full_reset(connection):
    """Clear classified app data other than users, in the caller's transaction."""
    if connection.dialect.name != 'postgresql':
        raise OnlineResetError('Online reset requires PostgreSQL.')
    connection.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(hashtext('ams_financial_write'))")
    inspector = inspect(connection)
    if 'tracking' not in inspector.get_schema_names():
        raise OnlineResetError('The tracking schema is missing. No data was deleted.')
    public = set(inspector.get_table_names(schema='public'))
    tracking = set(inspector.get_table_names(schema='tracking'))
    if public & set(TRACKING_TABLES):
        raise OnlineResetError('Tracking tables exist in public as well. No data was deleted.')
    missing = set(TRACKING_TABLES) - tracking
    if missing:
        raise OnlineResetError('Tracking tables are missing. No data was deleted.')
    known_public = BUSINESS_TABLES | PRESERVED_TABLES | {'__ams_full_db_meta__'}
    if public - known_public or tracking - set(TRACKING_TABLES):
        raise OnlineResetError('Unrecognized tables need review before reset. No data was deleted.')
    tables = [('public', name) for name in sorted(public - {'user'})]
    tables += [('tracking', name) for name in sorted(TRACKING_TABLES)]
    if 'client' not in public or 'user' not in public:
        raise OnlineResetError('The online database schema is incomplete. No data was deleted.')
    # Lock all app-schema tables first, including users, so
    # writers cannot add references during the operation. NOWAIT fails closed.
    quote = connection.dialect.identifier_preparer.quote
    def qualified(pair):
        return '.'.join(quote(part) for part in pair)
    all_tables = [('public', n) for n in sorted(public)] + [('tracking', n) for n in sorted(tracking)]
    connection.exec_driver_sql('LOCK TABLE ' + ', '.join(map(qualified, all_tables)) + ' IN ACCESS EXCLUSIVE MODE NOWAIT')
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
    # RESTRICT is intentional: even an empty unclassified FK table blocks this.
    connection.exec_driver_sql('TRUNCATE TABLE ' + ', '.join(map(qualified, tables)) + ' RESTRICT')
    return len(tables)
