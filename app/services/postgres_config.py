"""Experimental PostgreSQL bind configuration, not yet used by create_app.

The runtime guard remains in force. Schema translation covers SQLAlchemy table
expressions, not raw SQL; this alone does not make tracking safe to run.
"""
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool


def prepare_postgres_bind_config(database_url, *, vercel=False):
    """Build isolated bind options without connecting or creating any schema.

    Both engines have separate transactions. `tracking` must already exist and
    must be created/migrated explicitly. Schema translation doesn't rewrite text
    SQL or stored procedures and should not be treated as an access boundary.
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
    common = {'pool_pre_ping': True}
    if vercel:
        common['poolclass'] = NullPool
    tracking = dict(common)
    tracking.update(url=url, execution_options={'schema_translate_map': {None: 'tracking'}})
    return {
        'SQLALCHEMY_DATABASE_URI': url,
        'SQLALCHEMY_ENGINE_OPTIONS': common,
        'SQLALCHEMY_BINDS': {'tracking': tracking},
    }
