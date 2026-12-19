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
import shutil
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import (abort, current_app, flash, redirect, render_template,
                   request, send_file, session, url_for)
from flask_login import current_user, login_required

from app.services import csv_migration
from models import db
from ._common import import_export_bp

LOG = logging.getLogger(__name__)

_EXPECTED_PHRASE = {'append': 'IMPORT', 'replace': 'REPLACE'}
_NO_EXPORT_MSG = ('There is no exported CSV set yet — choose your '
                  'database file first.')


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
    return ('Pushing to Supabase needs the database connection. Start the '
            'app with DATABASE_URL in .env (the normal Supabase deployment) '
            'and reload this page.')


def _session_export_dir() -> str:
    """The CSV folder from this operator's last successful export.

    Steps 2 and 3 read it from the session so the page never asks the
    operator to type (or read) a server path.
    """
    return str((session.get('csv_export') or {}).get('dir') or '').strip()


def _active_csv_dir(posted: str) -> str:
    """Folder check/import run against: explicit value, then the chosen
    table subset, then the whole last export."""
    posted = (posted or '').strip()
    if posted:
        return posted
    selected = str((session.get('csv_selection') or {}).get('dir') or '').strip()
    if selected:
        return selected
    return _session_export_dir()


def _with_fk_parents(manifest, chosen: set) -> set:
    """Close the selection over foreign-key parents.

    The importer orders tables parent-first and refuses a child whose parent
    is not in the set, so ticking a table must pull in its ancestors too.
    """
    parents = {}
    for label, entry in manifest['sources'].items():
        for name, table in entry['tables'].items():
            key = f'{label}:{name}'
            parents[key] = {
                f'{label}:{fk["table"]}'
                for fk in (table.get('fks') or [])
                if fk.get('table') and fk['table'] != name
            }
    result = set(chosen)
    changed = True
    while changed:
        changed = False
        for key in list(result):
            for parent in parents.get(key, ()):
                if parent in parents and parent not in result:
                    result.add(parent)
                    changed = True
    return result


def _build_selection(out_dir: Path, manifest, chosen: set) -> Path:
    """Materialise the chosen subset as ``<out_dir>-selected``.

    Contains a manifest with only the chosen tables plus copies of just
    their CSVs, so the unchanged library (load/check/import) runs against
    it exactly like a full export. Re-selecting rebuilds the folder.
    """
    filtered_sources = {}
    for label, entry in manifest['sources'].items():
        tables = {
            name: table for name, table in entry['tables'].items()
            if f'{label}:{name}' in chosen
        }
        if tables:
            filtered_sources[label] = dict(entry, tables=tables)
    if not filtered_sources:
        raise ValueError('none of the chosen tables exist in this export')
    filtered = dict(manifest, sources=filtered_sources)
    sel_dir = Path(str(out_dir) + '-selected')
    if sel_dir.exists():
        shutil.rmtree(sel_dir)
    sel_dir.mkdir(parents=True)
    (sel_dir / 'manifest.json').write_text(
        json.dumps(filtered, indent=2, sort_keys=True), encoding='utf-8')
    for label, entry in filtered_sources.items():
        for table in entry['tables'].values():
            relative = Path(table['file'])
            destination = sel_dir / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out_dir / relative, destination)
    return sel_dir


def _remember_export(out_dir: str, tables: int, file_count: int) -> None:
    session['csv_export'] = {
        'dir': str(out_dir),
        'tables': int(tables),
        'files': int(file_count),
        'at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }


def _unlink_quiet(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def _download_zip(csv_dir_arg: str):
    """Send the exported CSV set as a .zip attachment (GET ``action=download``).

    Works with or without JavaScript: the browser navigates to an attachment
    and saves it, while the app's file-action handler fetches the same URL as
    a blob. The temp archive is deleted when the response closes.
    """
    raw = (csv_dir_arg or '').strip() or _session_export_dir()
    base = Path(raw) if raw else None
    if base is None or not (base / 'manifest.json').is_file():
        flash(_NO_EXPORT_MSG, 'warning')
        return redirect(url_for('import_export.csv_to_supabase'))
    fd, zip_path = tempfile.mkstemp(suffix='.zip')
    os.close(fd)
    os.remove(zip_path)
    try:
        shutil.make_archive(zip_path[:-4], 'zip', str(base))
    except OSError:
        LOG.exception('Could not package CSV set at %s', base)
        flash('The CSV set could not be packaged for download. Check the '
              'server logs.', 'danger')
        return redirect(url_for('import_export.csv_to_supabase'))
    response = send_file(
        zip_path, as_attachment=True,
        download_name=f'csv-export-{datetime.now().strftime("%Y%m%d-%H%M%S")}.zip')
    response.call_on_close(lambda: _unlink_quiet(zip_path))
    return response


@import_export_bp.route('/csv-to-supabase', methods=['GET', 'POST'])
@login_required
def csv_to_supabase():
    _admin_guard()
    if request.method == 'GET' and request.args.get('action') == 'download':
        return _download_zip(request.args.get('csv_dir', ''))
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
        if action in ('check', 'import'):
            # No visible path box: the chosen table subset (if any), else
            # the whole last export.
            csv_dir = _active_csv_dir(csv_dir)
        form_values['main_path'] = (request.form.get('main_path') or '').strip()
        form_values['tracking_path'] = (request.form.get('tracking_path') or '').strip()
        form_values['out_dir'] = (request.form.get('out_dir') or '').strip()
        if not form_values['out_dir']:
            form_values['out_dir'] = _default_out_dir()
        if action == 'export':
            try:
                # Per source: a file picked in the browser wins over the
                # server-side path box; the upload is written under a private
                # temp name (client filenames are never trusted) and deleted
                # as soon as the export finishes.
                with TemporaryDirectory(prefix='ams-csv-upload-') as tmp:
                    sources = {}
                    skipped = []
                    for label in ('main', 'tracking'):
                        slot = request.files.get(f'{label}_file')
                        if slot and slot.filename:
                            dest = Path(tmp) / f'{label}.sqlite'
                            slot.save(dest)
                            sources[label] = dest
                        elif form_values[f'{label}_path']:
                            candidate = Path(form_values[f'{label}_path'])
                            if candidate.is_file():
                                sources[label] = candidate
                            elif label == 'main':
                                raise ValueError(
                                    f'Main database file not found: {candidate} '
                                    '— pick the file above, or fix the path '
                                    'under Advanced.')
                            else:
                                # Tracking is optional: a stale default path
                                # must not break the export.
                                skipped.append(str(candidate))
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
                    'summary': (
                        f'Exported {tables} table(s) to {form_values["out_dir"]}'
                        + (f' — tracking file not found, skipped: '
                           f'{", ".join(skipped)}' if skipped else '')),
                    'out_dir': form_values['out_dir'],
                    'tables': tables,
                    'files': files,
                }
                if skipped:
                    report['skipped'] = skipped
                # Steps 2 and 3 pick this export up automatically (session).
                # A new export invalidates any previous table selection.
                csv_dir = form_values['out_dir']
                _remember_export(form_values['out_dir'], tables, len(files))
                session.pop('csv_selection', None)
            except (ValueError, OSError, sqlite3.Error) as exc:
                error = f'Export failed: {exc}'
            except Exception:  # noqa: BLE001 - never leak internals
                LOG.exception('CSV export failed')
                error = 'Export failed unexpectedly. Check the file paths and server logs.'
        elif action == 'select':
            full_dir = _session_export_dir()
            if not full_dir or not (Path(full_dir) / 'manifest.json').is_file():
                error = _NO_EXPORT_MSG
            else:
                try:
                    manifest = csv_migration.load_manifest(Path(full_dir))
                    valid = {
                        f'{label}:{name}'
                        for label, entry in manifest['sources'].items()
                        for name in entry['tables']
                    }
                    chosen = {key for key in request.form.getlist('tables')
                              if key in valid}
                    if not chosen:
                        error = 'Choose at least one table to push.'
                    else:
                        final = _with_fk_parents(manifest, chosen)
                        sel_dir = _build_selection(
                            Path(full_dir), manifest, final)
                        added = len(final) - len(chosen)
                        session['csv_selection'] = {
                            'dir': str(sel_dir),
                            'count': len(final),
                            'total': len(valid),
                            'added': added,
                            'tables': sorted(final),
                        }
                        csv_dir = str(sel_dir)
                        report = {
                            'action': 'select',
                            'ok': True,
                            'summary': (
                                f'{len(final)} of {len(valid)} table(s) ready '
                                'to push'
                                + (f' — {added} required parent table(s) added'
                                   if added else '')),
                            'selected': sorted(chosen),
                            'count': len(final),
                        }
                except (ValueError, OSError) as exc:
                    error = f'Selection failed: {exc}'
                except Exception:  # noqa: BLE001
                    LOG.exception('Table selection failed')
                    error = ('The selection could not be prepared. Check the '
                             'server logs.')
        elif action == 'push':
            # One button: phrase gate -> build the chosen subset -> the
            # library runs its read-only check first and only then imports
            # in one transaction (check failures stop before any write).
            mode = request.form.get('mode', 'append')
            if mode not in _EXPECTED_PHRASE:
                abort(400)
            phrase = (request.form.get('confirmation') or '').strip()
            if phrase != _EXPECTED_PHRASE[mode]:
                error = (f'Type {_EXPECTED_PHRASE[mode]} exactly in the '
                         f'confirmation box to run a {mode} import.')
            else:
                full_dir = _session_export_dir()
                if not full_dir or not (Path(full_dir) / 'manifest.json').is_file():
                    error = _NO_EXPORT_MSG
                else:
                    try:
                        manifest = csv_migration.load_manifest(Path(full_dir))
                        valid = {
                            f'{label}:{name}'
                            for label, entry in manifest['sources'].items()
                            for name in entry['tables']
                        }
                        chosen = {key for key in request.form.getlist('tables')
                                  if key in valid}
                        if not chosen:
                            error = 'Choose at least one table to push.'
                        else:
                            final = _with_fk_parents(manifest, chosen)
                            sel_dir = _build_selection(
                                Path(full_dir), manifest, final)
                            added = len(final) - len(chosen)
                            session['csv_selection'] = {
                                'dir': str(sel_dir),
                                'count': len(final),
                                'total': len(valid),
                                'added': added,
                                'tables': sorted(final),
                            }
                            csv_dir = str(sel_dir)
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
                                            f'Pushed {result.get("tables", 0)} '
                                            f'table(s), {result.get("rows", 0)} '
                                            f'row(s) ({mode}).'
                                            if result.get('ok') else
                                            'Push stopped before writing. Review '
                                            'the report.'),
                                        **result,
                                    }
                                except ValueError as exc:
                                    error = f'Push stopped: {exc}'
                                except Exception:  # noqa: BLE001
                                    LOG.exception('CSV push failed')
                                    error = (
                                        'Push failed unexpectedly; the '
                                        'transaction was rolled back. Check '
                                        'the Supabase connection and server '
                                        'logs.')
                    except (ValueError, OSError) as exc:
                        error = f'Push failed: {exc}'
                    except Exception:  # noqa: BLE001
                        LOG.exception('Table selection for push failed')
                        error = ('The selection could not be prepared. Check '
                                 'the server logs.')
        elif action in ('check', 'import') and not csv_dir:
            error = _NO_EXPORT_MSG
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
    selection = session.get('csv_selection')
    tables_list = _tables_for_chooser()
    return render_template(
        'csv_to_supabase.html',
        report=report,
        report_json=report_json,
        error=error,
        csv_dir=_active_csv_dir(csv_dir),
        export_info=session.get('csv_export'),
        selection=selection,
        tables_list=tables_list,
        form=form_values,
        is_postgresql=db.engine.dialect.name == 'postgresql',
    )


def _tables_for_chooser():
    """Every table of the last export with its data volume, for the chooser."""
    full_dir = _session_export_dir()
    if not full_dir or not (Path(full_dir) / 'manifest.json').is_file():
        return []
    try:
        manifest = csv_migration.load_manifest(Path(full_dir))
    except Exception:  # noqa: BLE001 - a broken manifest just hides the list
        LOG.exception('Could not list tables for the chooser')
        return []
    checked_keys = (session.get('csv_selection') or {}).get('tables')
    checked_keys = set(checked_keys) if checked_keys else None
    rows = []
    for label, entry in manifest['sources'].items():
        for name, table in entry['tables'].items():
            key = f'{label}:{name}'
            rows.append({
                'key': key,
                'name': name,
                'source': label,
                'rows': table.get('rows', 0),
                'cols': len(table.get('columns') or []),
                'checked': (key in checked_keys) if checked_keys is not None else True,
            })
    rows.sort(key=lambda item: (item['source'], item['name']))
    return rows
