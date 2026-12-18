"""Administrator review and explicit approval of online schema updates."""
import logging
import secrets

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from models import db
from app.services.postgres_migration_review import apply_pending, load_manifest, review_history

# The module loader scans all blueprints, including in SQLite test mode.
# Register this PostgreSQL-only route explicitly in the PostgreSQL factory.
MODULE_CONFIG = {'enabled': False}
bp = Blueprint('postgres_migration_review', __name__)


@bp.get('/settings/online-updates')
@login_required
def online_updates():
    if getattr(current_user, 'role', None) not in ('admin', 'root'):
        abort(403)
    try:
        manifest = load_manifest()
        with db.engine.connect() as connection:
            status = review_history(connection, manifest)
        return render_template('postgres_migration_review.html', status=status, error=None)
    except Exception as exc:
        logging.getLogger(__name__).warning('Online update review failed (%s)', type(exc).__name__)
        return render_template('postgres_migration_review.html', status=None,
                               error='Could not verify the update manifest or database history. No changes were made.'), 503


@bp.post('/settings/online-updates/approve')
@login_required
def approve_update():
    if getattr(current_user, 'role', None) not in ('admin', 'root'):
        abort(403)
    expected = session.get('_csrf_token') or ''
    supplied = request.form.get('_csrf_token') or ''
    if not expected or not secrets.compare_digest(str(expected), str(supplied)):
        abort(400)
    if request.form.get('backup_confirmed') != '1' or request.form.get('confirm_text') != 'APPLY UPDATE':
        flash('Confirm your backup and type APPLY UPDATE before approving.', 'danger')
        return redirect(url_for('postgres_migration_review.online_updates'))
    migration_id = request.form.get('migration_id', '')
    checksum = request.form.get('checksum', '')
    try:
        apply_pending(db.engine, approval=(migration_id, checksum, str(current_user.username)))
    except Exception as exc:
        # No driver messages/SQL/credentials in page or logs.
        logging.getLogger(__name__).warning('Online update failed (%s)', type(exc).__name__)
        flash('Update could not be confirmed. Check the update history before retrying; contact support if the problem persists.', 'danger')
    else:
        flash('Update applied. The app will check for remaining updates.', 'success')
    return redirect(url_for('postgres_migration_review.online_updates'))
