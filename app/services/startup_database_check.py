"""Every reload / fresh start: confirm exactly one database with matching tables.

The PostgreSQL factory registers this as a fail-closed request hook after the
migration gate and the tracking consolidation hook.  On each request it checks:

1. the default and tracking binds point at the *same* database (one database);
2. every schema that holds base tables is one of the allowed ones
   (``public``, ``ams_migration``, the dormant ``tracking`` archive, and the
   Supabase-managed platform schemas ``auth``/``storage``/``realtime``/
   ``vault``/… which the application never writes);
3. every table this version of the code expects exists in ``public``, and no
   unknown table sits in ``public`` (known bookkeeping — the consolidation
   marker, ``migration_history``, ``__ams_full_db_meta__`` — and tables
   created by already-applied additive migrations are allowed).

A database that is merely *missing* tables this build knows how to build (a
fresh Supabase project or an older copy) is completed automatically: the
missing tables are created in one transaction, secured exactly like
migration-created tables (row-level security, no ``anon``/``authenticated``
access), and the request proceeds normally.  Any *other* mismatch — unknown
tables, unexpected schemas, two configured databases — still renders the
blocked page listing the offending names and pauses normal app use until an
administrator reviews the database; nothing existing is ever dropped or
rewritten.  The verification itself is read-only and runs again on the next
request, so fixing the database unblocks the app without a restart.
"""
from __future__ import annotations

import logging
import re

from flask import render_template, request

from models import db

LOG = logging.getLogger(__name__)

#: Supabase platform namespaces managed by Supabase itself (Auth, Realtime,
#: Storage, Vault, pg_graphql, extensions, pooler, pg_net/pg_cron, edge
#: functions, supabase CLI history).  The application never writes here.
SUPABASE_PLATFORM_SCHEMAS = frozenset({
    'auth', 'storage', 'realtime', 'extensions', 'vault', 'graphql',
    'graphql_public', 'pgbouncer', 'net', 'cron', 'supabase_functions',
    'supabase_migrations', 'pgsodium',
})
#: Known bookkeeping tables whose presence is fine (never required):
#: the consolidation marker (created on demand), SQLite auto-migrate history
#: carried over by restored databases, and full_db_sync snapshot metadata.
OPTIONAL_PUBLIC_TABLES = frozenset({
    'ams_tracking_consolidation',
    'migration_history',
    '__ams_full_db_meta__',
})
#: Schemas allowed to hold base tables (plus system schemas, filtered out).
ALLOWED_SCHEMAS = frozenset({'public', 'ams_migration', 'tracking'}) \
    | SUPABASE_PLATFORM_SCHEMAS
_MAX_NAMES = 15
_CREATE_TABLE_RE = re.compile(
    r'\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?'
    r'(?:(?:public|tracking)\.)?"?([A-Za-z_][A-Za-z0-9_]*)"?',
    re.IGNORECASE)


def expected_public_tables():
    """Table names every ORM model expects to find in ``public`` on PostgreSQL."""
    return {mapper.local_table.name for mapper in db.Model.registry.mappers}


def _names(names) -> str:
    ordered = sorted(names)
    shown = ', '.join(ordered[:_MAX_NAMES])
    if len(ordered) > _MAX_NAMES:
        shown += f' (+{len(ordered) - _MAX_NAMES} more)'
    return shown


def _migration_created_tables(connection):
    """Tables already created by applied additive migrations (best effort)."""
    try:
        applied = {row[0] for row in connection.exec_driver_sql(
            'SELECT migration_id FROM ams_migration.history').fetchall()}
        from app.services.postgres_migration_review import load_manifest
        created = set()
        for migration in load_manifest():
            if migration.id in applied:
                created.update(_CREATE_TABLE_RE.findall(migration.sql))
        return created
    except Exception:  # noqa: BLE001 - the gate owns migration failures
        LOG.debug('Migration-created table allowlist unavailable', exc_info=True)
        return set()


def verify_startup_database(engine, tracking_engine=None, *, expected=None,
                            allowed_schemas=None):
    """Read-only structural check; returns a report dict with ``ok`` and ``issues``."""
    expected = set(expected) if expected is not None else expected_public_tables()
    allowed = set(allowed_schemas) if allowed_schemas is not None else set(ALLOWED_SCHEMAS)
    issues = []
    if tracking_engine is not None:
        def location(url):
            return (url.database or '', url.host or '', url.port or 0)
        if location(engine.url) != location(tracking_engine.url):
            issues.append(
                'two databases are configured (default='
                f'{engine.url.database!r}, tracking={tracking_engine.url.database!r}); '
                'exactly one database is required')
    with engine.connect() as connection:
        current = connection.exec_driver_sql('SELECT current_database()').scalar_one()
        # left() instead of LIKE 'pg\_%': a literal % would trip psycopg2's
        # parameter formatting on this driver-level statement.
        rows = connection.exec_driver_sql(
            "SELECT n.nspname, c.relname FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE c.relkind = 'r' AND n.nspname <> 'information_schema' "
            "AND left(n.nspname, 3) <> 'pg_'").fetchall()
        by_schema = {}
        for schema, table in rows:
            by_schema.setdefault(schema, set()).add(table)
        for schema in sorted(set(by_schema) - allowed):
            issues.append(f'unexpected schema {schema!r} holds table(s): '
                          f'{_names(by_schema[schema])}')
        public_tables = by_schema.get('public', set())
        missing = expected - public_tables
        if missing:
            issues.append(f'missing from public schema: {_names(missing)}')
        extra = public_tables - expected - OPTIONAL_PUBLIC_TABLES \
            - _migration_created_tables(connection)
        if extra:
            issues.append(f'unknown table(s) in public schema: {_names(extra)}')
    return {'ok': not issues, 'database': current, 'expected_tables': len(expected),
            'public_tables': len(public_tables), 'issues': issues,
            'missing': sorted(missing)}


_REDACTIONS = (
    (re.compile(r'://([^:/@\s]+):[^@\s]*@'), r'://\1:***@'),
    (re.compile(r'(?i)\b(password|passwd|pwd)\s*[=:]\s*\S+'), r'\1=***'),
)


def _redact(text):
    """Strip credentials from an error string before it is logged."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _sqlstate(exc):
    original = getattr(exc, 'orig', exc)
    return getattr(original, 'pgcode', None) or getattr(original, 'sqlstate', None)


def _create_missing_tables(missing):
    """Create exactly the named tables this build knows how to build.

    Tables are gathered from the model registry (not just the default
    metadata): Flask-SQLAlchemy keeps one MetaData per bind key, so the
    ``tracking``-bind family (payment promises, tasker, client follow-up)
    lives in its own metadata and must be created with it.  Each metadata's
    batch runs in the same transaction — either every missing table exists
    (secured like every newly created table: row-level security, no
    ``anon``/``authenticated`` access) or nothing changed.  Names without a
    model are left to the review path.  Returns the names created.
    """
    wanted = set(missing)
    groups = {}
    for mapper in db.Model.registry.mappers:
        table = mapper.local_table
        if table.name in wanted:
            group = groups.setdefault(id(table.metadata),
                                     (table.metadata, {}))
            group[1][table.name] = table
    if not groups:
        return []
    from app.services.postgres_migration_review import secure_table
    created = []
    with db.engine.begin() as connection:
        for metadata, tables in groups.values():
            batch = list(tables.values())
            metadata.create_all(bind=connection, tables=batch, checkfirst=True)
            for table in batch:
                secure_table(connection, table.schema or 'public', table.name)
                created.append(table.name)
    return sorted(created)


def warn_user_table_problems() -> None:
    """Detect-only: log (never block, never write) user-table rows that
    cannot work — the CHG-0084 follow-up to "database has problem of users".

    * duplicate usernames (no UNIQUE constraint on ``username``) — login
      verifies a password against every matching row, but role/status then
      come from whichever row matched, so twins should be merged;
    * NULL/empty ``status`` or ``role`` from manual Supabase table-editor
      inserts (ORM defaults never fire outside the ORM) — NULL status
      fails closed at login ("Account suspended"), NULL role means no
      permissions;
    * rows with no usable password (NULL/empty/`'null'`/`'none'` in both
      ``password_hash`` and ``password_plain``) — those can never sign in.

    Read-only SELECTs; runs once per process on PostgreSQL after the
    structural gate passes.  Fixes are the operator's to run (SQL is
    supplied in the change notes) — this only makes the problem visible
    in the logs instead of silent.
    """
    if getattr(warn_user_table_problems, '_done', False):
        return
    warn_user_table_problems._done = True
    try:
        with db.engine.connect() as connection:
            dupes = connection.exec_driver_sql(
                'SELECT lower(trim(username)) AS uname, count(*) AS n '
                'FROM "user" GROUP BY lower(trim(username)) '
                'HAVING count(*) > 1').fetchall()
            if dupes:
                LOG.warning(
                    'user table: %d duplicate username(s) (no UNIQUE '
                    'constraint): %s — merge the twin rows',
                    len(dupes),
                    ', '.join(f'{u}×{n}' for u, n in dupes[:_MAX_NAMES]))
            bad = connection.exec_driver_sql(
                'SELECT '
                'sum(CASE WHEN status IS NULL OR trim(status) = \'\' '
                'THEN 1 ELSE 0 END) AS null_status, '
                'sum(CASE WHEN role IS NULL OR trim(role) = \'\' '
                'THEN 1 ELSE 0 END) AS null_role, '
                'sum(CASE WHEN (password_hash IS NULL OR '
                'trim(password_hash) = \'\' OR lower(trim(password_hash)) '
                'IN (\'null\',\'none\')) AND (password_plain IS NULL OR '
                'trim(password_plain) = \'\' OR lower(trim(password_plain)) '
                'IN (\'null\',\'none\')) THEN 1 ELSE 0 END) '
                'AS no_password, '
                # CHG-0085: plaintext hygiene split — redundant (a usable
                # hash exists; cleared by purge_redundant_password_plain)
                # vs only (legacy rows that still need the plaintext to
                # sign in once and be upgraded by the login route).
                'sum(CASE WHEN password_plain IS NOT NULL AND '
                'trim(password_plain) <> \'\' AND '
                'lower(trim(password_plain)) NOT IN (\'null\',\'none\') '
                'AND password_hash IS NOT NULL AND '
                'trim(password_hash) <> \'\' AND '
                'lower(trim(password_hash)) NOT IN (\'null\',\'none\') '
                'THEN 1 ELSE 0 END) AS plain_redundant, '
                'sum(CASE WHEN password_plain IS NOT NULL AND '
                'trim(password_plain) <> \'\' AND '
                'lower(trim(password_plain)) NOT IN (\'null\',\'none\') '
                'AND (password_hash IS NULL OR '
                'trim(password_hash) = \'\' OR lower(trim(password_hash)) '
                'IN (\'null\',\'none\')) THEN 1 ELSE 0 END) '
                'AS plain_only '
                'FROM "user"').fetchone()
            null_status, null_role, no_password = (
                int(bad[0] or 0), int(bad[1] or 0), int(bad[2] or 0))
            plain_redundant = int(bad[3] or 0)
            plain_only = int(bad[4] or 0)
            if null_status:
                LOG.warning(
                    'user table: %d row(s) have NULL/empty status '
                    '(manual table-editor insert) — those accounts fail '
                    'closed at login ("Account suspended"); '
                    'UPDATE "user" SET status=\'active\' WHERE status IS '
                    'NULL OR trim(status) = \'\';', null_status)
            if null_role:
                LOG.warning(
                    'user table: %d row(s) have NULL/empty role — those '
                    'accounts get no permissions; set role=\'user\' '
                    '(or \'admin\') explicitly', null_role)
            if no_password:
                LOG.warning(
                    'user table: %d row(s) have no usable password '
                    '(NULL/empty/\'null\'/\'none\') — they can never sign '
                    'in; set a password for them', no_password)
            if plain_redundant:
                LOG.warning(
                    'user table: %d row(s) carry redundant password_plain '
                    'although a usable password_hash exists — cleared '
                    'automatically (hashes are authoritative)',
                    plain_redundant)
            if plain_only:
                LOG.warning(
                    'user table: %d row(s) rely only on legacy '
                    'password_plain (no usable password_hash) — a '
                    'successful sign-in upgrades them to a hash and '
                    'clears the plaintext; rows that never sign in keep '
                    'cleartext until then', plain_only)
    except Exception:  # noqa: BLE001 - detect-only, never block a request
        LOG.debug('user table warning skipped', exc_info=True)


def purge_redundant_password_plain() -> int:
    """Clear ``password_plain`` only where a usable hash already exists.

    CHG-0085.  The SQLite bootstrap purges plaintext wholesale, but the
    PostgreSQL factory never did, so cleartext could sit in Supabase
    indefinitely (old rows, CSV imports).  This runs once per process
    after the structural gate passes: rows with a real ``password_hash``
    lose their redundant plaintext; plaintext-*only* rows are left alone
    because the login route upgrades them on first successful sign-in —
    deleting those here would lock those users out.  Never blocks a
    request; returns the number of rows cleared.
    """
    if getattr(purge_redundant_password_plain, '_done', False):
        return 0
    purge_redundant_password_plain._done = True
    try:
        with db.engine.begin() as connection:
            result = connection.exec_driver_sql(
                'UPDATE "user" SET password_plain = NULL '
                'WHERE password_plain IS NOT NULL '
                'AND trim(password_plain) <> \'\' '
                'AND lower(trim(password_plain)) NOT IN (\'null\',\'none\') '
                'AND password_hash IS NOT NULL '
                'AND trim(password_hash) <> \'\' '
                'AND lower(trim(password_hash)) NOT IN (\'null\',\'none\')')
            cleared = int(result.rowcount or 0)
        if cleared:
            LOG.warning(
                'user table: cleared redundant password_plain on %d '
                'row(s) that already have a usable password_hash', cleared)
        return cleared
    except Exception:  # noqa: BLE001 - hygiene only, never block a request
        LOG.debug('redundant password_plain purge skipped', exc_info=True)
        return 0


def register_startup_database_check(app) -> None:
    """Fail-closed per-request confirmation (PostgreSQL factory only)."""

    @app.before_request
    def _confirm_single_database_and_tables():
        endpoint = request.endpoint or ''
        if endpoint == 'static' or endpoint.startswith('static.'):
            return None
        try:
            report = verify_startup_database(db.engine, db.engines.get('tracking'))
        except Exception as exc:  # noqa: BLE001 - fail closed, never guess
            LOG.warning('Startup database check failed (%s)', type(exc).__name__)
            return render_template(
                'postgres_migration_blocked.html',
                message='The database could not be verified on this request. '
                        'Normal app use is paused. Reload after checking the '
                        'Supabase connection. Never share passwords or '
                        'connection strings.'), 503
        if report['ok']:
            # Detect-only user-row warning (once per process) — see
            # warn_user_table_problems. Never blocks.
            warn_user_table_problems()
            # CHG-0085: clear redundant cleartext passwords (once per
            # process, only where a usable hash exists). Never blocks.
            purge_redundant_password_plain()
            return None
        if report['missing'] and len(report['issues']) == 1:
            # Only tables this build knows are missing (fresh or older
            # database): build them and carry on.  Any other mismatch —
            # unknown tables, extra schemas, two databases — still pauses
            # for review without writing anything.
            try:
                created = _create_missing_tables(report['missing'])
            except Exception as exc:  # noqa: BLE001 - fail closed, never guess
                if _sqlstate(exc) == '42P07':
                    created = []  # a concurrent request created it; re-check
                else:
                    LOG.warning('Automatic table creation failed (%s): %s',
                                type(exc).__name__, _redact(str(exc))[:300])
                    return render_template(
                        'postgres_migration_blocked.html',
                        message='Some tables this app needs are missing and '
                                'could not be created automatically. Normal '
                                'app use is paused. Check the database '
                                'permissions on the server console. Never '
                                'share passwords or connection strings.'), 503
            if created:
                LOG.warning('Created missing table(s): %s', ', '.join(created))
            report = verify_startup_database(db.engine,
                                             db.engines.get('tracking'))
            if report['ok']:
                return None
        LOG.error('Startup database check blocked the app: %s', report['issues'])
        return render_template(
            'postgres_migration_blocked.html',
            message='This application must run on exactly one database whose '
                    'public tables match this version of the app. Normal app '
                    'use is paused for review. '
                    + ' '.join(report['issues'])), 503
