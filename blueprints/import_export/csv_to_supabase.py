"""Administrator-only CSV round-trip page: SQLite file(s) -> CSV -> Supabase.

Three panels over the reviewed ``app.services.csv_migration`` pipeline:

* **Export** reads local SQLite file(s) (read-only) into a timestamped CSV
  directory with a checksummed manifest — no network involved.
* **Check** compares a CSV directory against the live Supabase ``public``
  schema, read-only, and reports issues/warnings before anything is written.
* **Import** runs the one-transaction import into the app's own database.
  It requires the operator to type the confirmation phrase (``IMPORT`` for
  append, ``REPLACE`` for replace) — the in-app equivalent of the CLI's
  ``--confirm-nonproduction``. Append stops and reports primary-key
  conflicts before writing; replace truncates only the CSV-set tables
  (backup accounts replace online accounts); counts must match the
  manifest or everything rolls back.

Everything renders on the same page (POST-render, like the SQLite-to-Online
preview). Value errors raised by the pipeline are shown verbatim (they are
our own messages); driver/connection failures are logged server-side and
shown as a generic message so no connection details leak to the browser.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import abort, current_app, render_template, request
from flask_login import current_user, login_required

from app.services import csv_migration
from models import db
from ._common import import_export_bp

LOG = logging.getLogger(__name__)

_EXPECTED_PHRASE = {'append': 'IMPORT', 'replace': 'REPLACE'}


def _admin_guard():
    if getattr(current_user, 'role', None) not in ('admin', 'root'):
        abort(403)


def _default_main_path() -> str:
    return os.environ.get('APP_DB_PATH') or str(
        Path(current_app.instance_path) / 'ahmed_cement_v44_fresh.db')


def _default_tracking_path() -> str:
    return os.environ.get('TRACKING_DB_PATH') or str(
        Path(current_app.instance_path) / 'ams_tracking.db')


def _default_out_dir() -> str:
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    return str(Path(current_app.instance_path) / 'csv-exports' / stamp)


def _database_url():
    """The Supabase connection this page reads/writes, or None."""
    url = (os.environ.get('DATABASE_URL') or '').strip()
    if url:
        if url.startswith('postgres://'):
            url = 'postgresql://' + url[len('postgres://'):]
        return url
    try:
        if db.engine.dialect.name == 'postgresql':
            return db.engine.url.set(
                drivername='postgresql').render_as_string(hide_password=False)
    except Exception:  # noqa: BLE001 - fail closed to the "not configured" path
        LOG.debug('Engine URL unavailable for CSV page', exc_info=True)
    return None


def _connection_error() -> str:
    return ('Check and import need the Supabase connection. Start the app '
            'with DATABASE_URL in .env (the normal Supabase deployment) and '
            'reload this page.')


@import_export_bp.route('/csv-to-supabase', methods=['GET', 'POST'])
@login_required
def csv_to_supabase():
    _admin_guard()
    report = None
    error = None
    csv_dir = ''
    form_values = {
        'main_path': _default_main_path(),
        'tracking_path': _default_tracking_path(),
        'out_dir': _default_out_dir(),
    }
    if request.method == 'POST':
        action = request.form.get('action')
        csv_dir = (request.form.get('csv_dir') or '').strip()
        form_values['main_path'] = (request.form.get('main_path') or '').strip()
        form_values['tracking_path'] = (request.form.get('tracking_path') or '').strip()
        form_values['out_dir'] = (request.form.get('out_dir') or '').strip()
        if action == 'export':
            try:
                # Per source: a file picked in the browser wins over the
                # server-side path box; the upload is written under a private
                # temp name (client filenames are never trusted) and deleted
                # as soon as the export finishes.
                with TemporaryDirectory(prefix='ams-csv-upload-') as tmp:
                    sources = {}
                    for label in ('main', 'tracking'):
                        slot = request.files.get(f'{label}_file')
                        if slot and slot.filename:
                            dest = Path(tmp) / f'{label}.sqlite'
                            slot.save(dest)
                            sources[label] = dest
                        elif form_values[f'{label}_path']:
                            sources[label] = Path(form_values[f'{label}_path'])
                    if not sources:
                        raise ValueError(
                            'Pick a SQLite file to upload, or enter a main database path.')
                    manifest = csv_migration.export_to_csv(sources, form_values['out_dir'])
                files = sorted(
                    str(p.relative_to(form_values['out_dir']))
                    for p in Path(form_values['out_dir']).rglob('*.csv'))
                tables = sum(len(s['tables']) for s in manifest['sources'].values())
                report = {
                    'action': 'export',
                    'ok': True,
                    'summary': f'Exported {tables} table(s) to {form_values["out_dir"]}',
                    'out_dir': form_values['out_dir'],
                    'tables': tables,
                    'files': files,
                }
                # Prefill the check/import panels with the directory just written.
                csv_dir = form_values['out_dir']
            except (ValueError, OSError, sqlite3.Error) as exc:
                error = f'Export failed: {exc}'
            except Exception:  # noqa: BLE001 - never leak internals
                LOG.exception('CSV export failed')
                error = 'Export failed unexpectedly. Check the file paths and server logs.'
        elif action == 'check':
            url = _database_url()
            if not url:
                error = _connection_error()
            else:
                try:
                    result = csv_migration.check_csv_target(csv_dir, url)
                    report = {
                        'action': 'check',
                        'ok': bool(result['ok']),
                        'summary': ('Check passed — CSV set matches the target.'
                                    if result['ok'] else
                                    'Check found problems. Nothing was written.'),
                        **result,
                    }
                except ValueError as exc:
                    error = str(exc)
                except Exception:  # noqa: BLE001
                    LOG.exception('CSV target check failed')
                    error = ('The check could not run. Check the Supabase '
                             'connection and database permissions.')
        elif action == 'import':
            mode = request.form.get('mode', 'append')
            if mode not in _EXPECTED_PHRASE:
                abort(400)
            phrase = (request.form.get('confirmation') or '').strip()
            if phrase != _EXPECTED_PHRASE[mode]:
                error = (f'Type {_EXPECTED_PHRASE[mode]} exactly in the '
                         f'confirmation box to run a {mode} import.')
            else:
                url = _database_url()
                if not url:
                    error = _connection_error()
                else:
                    try:
                        result = csv_migration.import_csv_to_supabase(
                            csv_dir, url, mode=mode, execute=True,
                            confirm_nonproduction=True)
                        report = {
                            'action': 'import',
                            'ok': bool(result.get('ok')),
                            'summary': (
                                f'Import committed — {result.get("tables", 0)} '
                                f'table(s), {result.get("rows", 0)} row(s) '
                                f'({mode}).'
                                if result.get('ok') else
                                'Import stopped before writing. Review the report.'),
                            **result,
                        }
                    except ValueError as exc:
                        error = f'Import stopped: {exc}'
                    except Exception:  # noqa: BLE001
                        LOG.exception('CSV import failed')
                        error = ('Import failed unexpectedly; the transaction '
                                 'was rolled back. Check the Supabase '
                                 'connection and server logs.')
        else:
            abort(400)
    report_json = json.dumps(report, indent=2, sort_keys=True, default=str) if report else ''
    return render_template(
        'csv_to_supabase.html',
        report=report,
        report_json=report_json,
        error=error,
        csv_dir=csv_dir,
        form=form_values,
        is_postgresql=db.engine.dialect.name == 'postgresql',
    )
