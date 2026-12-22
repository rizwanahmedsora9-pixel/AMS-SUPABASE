"""PostgreSQL bind configuration for the single-database, single-schema layout.

Owner decision 2026-12-17: the conversation-tracking tables (Tasker,
Payment Promises, Client Follow Up) live in the same database and the same
``public`` schema as every other table. The separate engine (and its own
transaction) is kept as a write-isolation boundary, but no schema translation
is applied anymore — the legacy ``tracking`` schema is only read by the
one-shot consolidation in ``app.services.tracking_consolidation``.
"""
import os

from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool


def _env_int(name, default):
    try:
        return int((os.environ.get(name) or '').strip() or default)
    except (TypeError, ValueError):
        return default


def prepare_postgres_bind_config(database_url, *, vercel=False):
    """Build bind options without connecting or creating any schema.

    Both engines have separate transactions (a write-isolation boundary, not
    an access boundary). Tables of both binds live in the same ``public``
    schema; a legacy ``tracking`` schema, if present, is consolidated into
    ``public`` on first request by ``app.services.tracking_consolidation``.
    """
    if not isinstance(database_url, str) or not database_url.strip():
        raise ValueError('A PostgreSQL DATABASE_URL is required')
    url = database_url.strip()
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    try:
        parsed = make_url(url)
    except Exception as exc:
        raise ValueError('Invalid PostgreSQL DATABASE_URL') from exc
    if parsed.drivername not in ('postgresql', 'postgresql+psycopg2'):
        raise ValueError('DATABASE_URL must use PostgreSQL and psycopg2')
    if not parsed.host or not parsed.database or '[' in parsed.host or ']' in parsed.host:
        raise ValueError('DATABASE_URL must include a valid host and database')
    # Never stringify a URL without explicitly retaining credentials.
    url = parsed.render_as_string(hide_password=False)
    # CHG-0085: bounded connections.  Previously no connect timeout was set,
    # so an unreachable or hung Supabase/pooler made the first query (often
    # the login lookup) hang until the platform killed the function instead
    # of failing fast with the login page's clean 503.  ``connect_timeout``
    # bounds the TCP/auth handshake; keepalives reap dead sockets on pooled
    # connections; a default statement timeout (overridable, 0 disables)
    # bounds a single runaway statement.  Values already present in the
    # DATABASE_URL query string are left alone (the URL is rendered as-is
    # above and SQLAlchemy merges query params under connect_args).
    connect_timeout = max(1, _env_int('AMS_PG_CONNECT_TIMEOUT_SECONDS', 5))
    statement_timeout_ms = max(0, _env_int('AMS_PG_STATEMENT_TIMEOUT_MS', 120000))
    connect_args = {
        'connect_timeout': connect_timeout,
        'keepalives': 1,
        'keepalives_idle': 30,
        'keepalives_interval': 10,
        'keepalives_count': 5,
    }
    if statement_timeout_ms:
        existing_options = (parsed.query.get('options') or '').strip()
        gucs = f'-c statement_timeout={statement_timeout_ms}'
        connect_args['options'] = f'{existing_options} {gucs}'.strip()
    common = {'pool_pre_ping': True, 'connect_args': connect_args}
    if vercel:
        common['poolclass'] = NullPool
    tracking = dict(common)
    # One database, one schema: the tracking bind shares the URL and renders
    # tables in the default (public) schema. No schema_translate_map.
    tracking.update(url=url)
    return {
        'SQLALCHEMY_DATABASE_URI': url,
        'SQLALCHEMY_ENGINE_OPTIONS': common,
        'SQLALCHEMY_BINDS': {'tracking': tracking},
    }
