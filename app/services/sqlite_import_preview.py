"""Read-only inspection of uploaded SQLite backups for a future PostgreSQL import.

This is deliberately *not* a restore implementation. Uploaded files are read
from request-scoped temporary storage; no database writes or persistent upload
artifacts are made by this service.
"""
from pathlib import Path
from contextlib import closing
import sqlite3

from full_db_sync.tracking import TRACKING_TABLES
from migrate_sqlite_to_supabase import inspect_source, rows


class PreviewError(ValueError):
    """An uploaded backup cannot safely be inspected."""


def inspect_backup(path, *, tracking=False):
    path = Path(path).resolve(strict=True)
    with path.open('rb') as f:
        if f.read(16) != b'SQLite format 3\x00':
            raise PreviewError('The uploaded file is not a SQLite database.')
    try:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as connection:
            connection.execute('PRAGMA query_only=ON')
            check = connection.execute('PRAGMA quick_check(1)').fetchone()
            if not check or check[0] != 'ok':
                raise PreviewError('The SQLite database failed its integrity check.')
            connection.execute('BEGIN')
            order, meta = inspect_source(connection)
            tracking_names = set(TRACKING_TABLES)
            if tracking:
                unexpected = set(order) - tracking_names
                if unexpected:
                    raise PreviewError('The tracking file contains non-tracking tables.')
                selected = order
            else:
                selected = [name for name in order if name not in tracking_names]
            counts = []
            for name in selected:
                counts.append({'table': name, 'rows': sum(len(batch) for batch in rows(connection, name, *meta[name]))})
            embedded_tracking = not tracking and bool(set(order) & tracking_names)
            return {'tables': counts, 'total_rows': sum(row['rows'] for row in counts),
                    'embedded_tracking_ignored': embedded_tracking}
    except PreviewError:
        raise
    except (sqlite3.Error, ValueError, OSError, OverflowError) as exc:
        # Do not expose uploaded record values, file paths, or parser details.
        raise PreviewError('The backup could not be validated. It may be corrupt or contain unsupported data.') from exc
