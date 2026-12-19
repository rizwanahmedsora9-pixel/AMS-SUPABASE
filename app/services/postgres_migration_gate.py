"""Fail-closed request gate for online schema updates."""
import logging
import re

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user

from models import db
from app.services.postgres_migration_review import MigrationReviewError, check_for_updates

# Credentials must never reach a log line or a page: mask URL userinfo and
# password-style key=value pairs before any exception text is written out.
_REDACTIONS = (
    (re.compile(r'://([^:/@\s]+):[^@\s]*@'), r'://\1:***@'),
    (re.compile(r'(?i)\b(password|passwd|pwd)\s*[=:]\s*\S+'), r'\1=***'),
)

_REACHABLE = ('08000', '08001', '08003', '08004', '08006', '08007', '08P01')


def _redact(text):
    """Strip credentials from an error string before it is logged or shown."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _reason_for(exc):
    """Classify a failed update check into a specific, secret-free sentence.

    The operator asked for a diagnosis: connection, permissions, or migration
    files. Known SQLSTATEs get their own line; DBAPI errors without a
    SQLSTATE are refused/reset/timed-out sockets, DNS or TLS failures —
    a reachability problem. Everything else keeps the generic sentence plus
    a pointer to the server console, which carries the redacted detail.
    """
    if isinstance(exc, MigrationReviewError):
        return str(exc)
    original = getattr(exc, 'orig', exc)
    code = getattr(original, 'pgcode', None) or getattr(original, 'sqlstate', None)
    if code in ('55P03', '40P01', '57014'):
        return 'The database is busy. Stop other writers and retry.'
    if code in ('28P01', '28000'):
        return 'The database login was rejected. Check the user and password in DATABASE_URL.'
    if code == '3D000':
        return 'The configured database does not exist.'
    if code == '53300':
        return 'The database has too many connections right now. Retry shortly.'
    if code in _REACHABLE:
        return ('Could not reach the database server. '
                'Check the network and the DATABASE_URL host and port.')
    if code == '42501':
        return 'The database account lacks a required permission.'
    if code in ('42P07', '42701'):
        return 'An object already exists and needs schema review.'
    if code == '42P01':
        return 'A required table does not exist and needs schema review.'
    if code is None and (isinstance(exc, (OSError, TimeoutError))
                         or original.__class__.__name__ in ('OperationalError', 'InterfaceError')):
        return ('Could not reach the database server. '
                'Check the network and the DATABASE_URL host and port.')
    return ('Check the connection, permissions and migration files. '
            'The exact error is on the server console.')


def register_migration_gate(app):
    @app.before_request
    def check_online_updates():
        endpoint = request.endpoint or ''
        if endpoint == 'static' or endpoint.startswith('static.'):
            return None
        try:
            status = check_for_updates(db.engine)
        except Exception as exc:
            logging.getLogger(__name__).warning(
                'Database update check failed (%s): %s',
                type(exc).__name__, _redact(str(exc))[:500])
            return render_template('postgres_migration_blocked.html',
                                   message='The online database update check failed. Normal app use is paused. '
                                           + _reason_for(exc)), 503
        if not status['pending']:
            return None
        # Only login/logout and migration review/approval are available while
        # an administrator must approve a potentially destructive change.
        if endpoint in ('auth.login', 'login', 'auth.logout', 'logout',
                        'postgres_migration_review.online_updates',
                        'postgres_migration_review.approve_update'):
            return None
        if not current_user.is_authenticated:
            flash('A database update requires administrator approval. Sign in to review it.', 'warning')
            return redirect(url_for('login', next=url_for('postgres_migration_review.online_updates')))
        if getattr(current_user, 'role', None) not in ('admin', 'root'):
            return render_template('postgres_migration_blocked.html',
                                   message='A database update requires administrator approval. Ask an administrator to sign in.'), 503
        return redirect(url_for('postgres_migration_review.online_updates'))
