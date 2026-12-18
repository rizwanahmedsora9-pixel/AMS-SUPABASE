"""Administrator-only, read-only SQLite-to-PostgreSQL import preparation."""
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import abort, render_template, request
from flask_login import current_user, login_required

from app.services.sqlite_import_preview import PreviewError, inspect_backup
from app.services.sqlite_online_preflight import check_target
from models import db
from ._common import import_export_bp


@import_export_bp.route('/sqlite-supabase', methods=['GET', 'POST'])
@login_required
def sqlite_supabase_preview():
    if getattr(current_user, 'role', None) != 'admin':
        abort(403)
    result = None
    error = None
    mode = request.form.get('mode', 'append')
    if request.method == 'POST':
        if mode not in ('append', 'replace'):
            abort(400)
        main_file = request.files.get('main_file')
        tracking_file = request.files.get('tracking_file')
        if not main_file or not main_file.filename:
            error = 'Select a main SQLite backup file.'
        else:
            try:
                # Use generated filenames in a private directory; original upload
                # names are never trusted or persisted. Flask enforces the total
                # request MAX_CONTENT_LENGTH before or during file processing.
                with TemporaryDirectory(prefix='ams-sqlite-preview-') as directory:
                    main_path = Path(directory) / 'main.sqlite'
                    main_file.save(main_path)
                    main = inspect_backup(main_path)
                    tracking = None
                    if tracking_file and tracking_file.filename:
                        tracking_path = Path(directory) / 'tracking.sqlite'
                        tracking_file.save(tracking_path)
                        tracking = inspect_backup(tracking_path, tracking=True)
                    result = {'main': main, 'tracking': tracking, 'mode': mode, 'target_issues': None, 'target_error': None}
                    if db.engine.dialect.name == 'postgresql':
                        try:
                            result['target_issues'] = check_target(db.engine, main_path, tracking_path if tracking else None)
                        except Exception:
                            logging.getLogger(__name__).warning('Online target check could not be completed')
                            result['target_error'] = 'The online target could not be checked. Check the connection and database permissions.'
            except PreviewError as exc:
                error = str(exc)
            except Exception:
                logging.getLogger(__name__).exception('SQLite backup preview failed')
                error = 'The backup could not be inspected. No records were imported.'
    return render_template('sqlite_supabase_preview.html', result=result, error=error, mode=mode)
