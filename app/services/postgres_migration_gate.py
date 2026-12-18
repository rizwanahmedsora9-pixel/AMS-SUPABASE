"""Fail-closed request gate for online schema updates."""
import logging

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user

from models import db
from app.services.postgres_migration_review import MigrationReviewError, check_for_updates


def register_migration_gate(app):
    @app.before_request
    def check_online_updates():
        endpoint = request.endpoint or ''
        if endpoint == 'static' or endpoint.startswith('static.'):
            return None
        try:
            status = check_for_updates(db.engine)
        except Exception as exc:
            logging.getLogger(__name__).warning('Database update check failed (%s)', type(exc).__name__)
            if isinstance(exc, MigrationReviewError):
                reason = str(exc)
            else:
                original = getattr(exc, 'orig', exc)
                code = getattr(original, 'pgcode', None) or getattr(original, 'sqlstate', None)
                if code in ('55P03', '40P01', '57014'):
                    reason = 'The database is busy. Stop other writers and retry.'
                elif code == '42501':
                    reason = 'The database account lacks a required permission.'
                elif code in ('42P07', '42701'):
                    reason = 'An object already exists and needs schema review.'
                elif code == '42P01':
                    reason = 'A required table does not exist and needs schema review.'
                else:
                    reason = 'Check the connection, permissions and migration files.'
            return render_template('postgres_migration_blocked.html',
                                   message='The online database update check failed. Normal app use is paused. ' + reason), 503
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
