"""Admin sidebar page wrapping the CSV round-trip (SQLite -> CSV -> Supabase).


Covers the route guards, the export panel against real SQLite files, the
confirmation-phrase gate, the glue that hands work to
``app.services.csv_migration`` (checked with the service stubbed on the
SQLite test app), and a full end-to-end on a factory PostgreSQL app where
the check really runs against ``public`` and the import really attempts a
transaction (and must roll back because the CSV intentionally omits a
NOT NULL column).
"""
import io
import json
import re
import sqlite3
from pathlib import Path

from app import create_app


def _make_sources(tmp_path):
    main = tmp_path / 'main_source.db'
    with sqlite3.connect(main) as db:
        db.executescript(
            "CREATE TABLE client(id INTEGER PRIMARY KEY, name TEXT);"
            "INSERT INTO client VALUES (1, 'Acme');")
    tracking = tmp_path / 'tracking_source.db'
    with sqlite3.connect(tracking) as db:
        db.executescript(
            "CREATE TABLE tasker_task(id INTEGER PRIMARY KEY, title TEXT);"
            "INSERT INTO tasker_task VALUES (1, 'demo');")
    return main, tracking


def _login_app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'live.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'csv-admin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'csv-test-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                      'SECRET_KEY': 'csv-test-secret', 'ENABLE_BACKGROUND_WORKERS': False})
    client = app.test_client()
    assert client.post('/login', data={
        'username': 'csv-admin', 'password': 'csv-test-password'}).status_code == 302
    return app, client


def test_page_guards_export_and_pipeline_glue(tmp_path, monkeypatch):
    main, tracking = _make_sources(tmp_path)
    out_dir = tmp_path / 'csv-out'

    # Anonymous visitors are sent to login before anything renders.
    anon = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance2'),
                       'SECRET_KEY': 'csv-test-secret', 'ENABLE_BACKGROUND_WORKERS': False})
    assert anon.test_client().get('/import_export/csv-to-supabase').status_code in (302, 401)

    app, client = _login_app(tmp_path, monkeypatch)
    page = client.get('/import_export/csv-to-supabase')
    assert page.status_code == 200
    for marker in (b'CSV to Supabase', b'Choose your database file',
                   b'Show tables', b'Choose tables to push',
                   b'Push to Supabase', b'Type <code>IMPORT</code>'):
        assert marker in page.data, marker
    # CHG-0070: the sidebar entry was delisted (System menu keeps only
    # Settings), so no anchor to this page may appear in the nav — and the
    # PR #23 protection stays on every sidebar anchor: a future label that
    # contains "CSV" must never be swallowed by the Download/Export modal.
    assert not re.search(
        rb'<a href="/import_export/csv-to-supabase"',
        page.data), 'delisted CSV link must not appear in the sidebar'
    assert re.search(
        rb'<a href="[^"]+"[^>]*data-no-file-intercept="1"',
        page.data), 'sidebar anchors must carry data-no-file-intercept="1"'

    # Step 1: a real export writes the manifest and per-table CSVs.
    exported = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': str(main), 'tracking_path': str(tracking),
        'out_dir': str(out_dir)})
    assert exported.status_code == 200
    assert b'Exported 2 table(s)' in exported.data
    assert (out_dir / 'manifest.json').is_file()
    assert (out_dir / 'main' / 'client.csv').is_file()
    assert (out_dir / 'tracking' / 'tasker_task.csv').is_file()

    # The export report offers the CSV set as a zip download (no path typing:
    # the button carries the folder in a hidden field).
    assert b'Download CSV set (.zip)' in exported.data
    zip_resp = client.get('/import_export/csv-to-supabase?action=download')
    assert zip_resp.status_code == 200
    assert 'attachment' in zip_resp.headers.get('Content-Disposition', '')
    assert zip_resp.data[:2] == b'PK', 'response must be a zip archive'

    # A second export into the same directory is refused (no silent overwrite).
    again = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': str(main), 'tracking_path': '',
        'out_dir': str(out_dir)})
    assert b'already contains a manifest' in again.data

    # A missing MAIN file fails with a clear message, not a raw WinError.
    missing = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': str(tmp_path / 'nope.db'),
        'tracking_path': '', 'out_dir': str(tmp_path / 'other-out')})
    assert b'Export failed' in missing.data
    assert b'Main database file not found' in missing.data

    # A stale tracking path (file not on this machine) must not break the
    # export: it is skipped with a note and only the main source is written.
    skip_out = tmp_path / 'csv-skip-out'
    skipped = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': str(main),
        'tracking_path': str(tmp_path / 'no-such-tracking.db'),
        'out_dir': str(skip_out)})
    assert skipped.status_code == 200
    assert b'tracking file not found, skipped' in skipped.data
    skip_manifest = json.loads(
        (skip_out / 'manifest.json').read_text(encoding='utf-8'))
    assert set(skip_manifest['sources']) == {'main'}
    assert not (skip_out / 'tracking').exists()

    # File picker flow: files picked from the device are uploaded and used
    # instead of the path boxes (paths left empty here on purpose).
    up_out = tmp_path / 'csv-upload-out'
    with main.open('rb') as f_main, tracking.open('rb') as f_tracking:
        uploaded = client.post('/import_export/csv-to-supabase', data={
            'action': 'export', 'main_path': '', 'tracking_path': '',
            'out_dir': str(up_out),
            'main_file': (f_main, 'main.amsdb'),
            'tracking_file': (f_tracking, 'tracking.db'),
        }, content_type='multipart/form-data')
    assert uploaded.status_code == 200
    assert b'Exported 2 table(s)' in uploaded.data
    assert (up_out / 'manifest.json').is_file()
    assert (up_out / 'main' / 'client.csv').is_file()

    # An uploaded non-database fails cleanly and writes no manifest.
    junk_out = tmp_path / 'csv-junk-out'
    junk = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': '', 'tracking_path': '',
        'out_dir': str(junk_out),
        'main_file': (io.BytesIO(b'this is not a sqlite database'), 'junk.db'),
    }, content_type='multipart/form-data')
    assert b'Export failed' in junk.data
    assert not (junk_out / 'manifest.json').is_file()

    # Neither a picked file nor a path is a clear usage error, not a crash.
    nothing = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': '', 'tracking_path': '',
        'out_dir': str(tmp_path / 'csv-empty-out')})
    assert b'Pick a SQLite file' in nothing.data

    # Without a Supabase connection the check refuses instead of guessing.
    no_url = client.post('/import_export/csv-to-supabase', data={
        'action': 'check', 'csv_dir': str(out_dir)})
    assert b'DATABASE_URL' in no_url.data

    # The import panel requires the typed confirmation phrase.
    phrase = client.post('/import_export/csv-to-supabase', data={
        'action': 'import', 'csv_dir': str(out_dir), 'mode': 'append',
        'confirmation': 'yes please'})
    assert b'Type IMPORT exactly' in phrase.data

    # With a connection available, the panels hand off to the reviewed
    # pipeline and render whatever it reports (service stubbed here; the
    # real pipeline runs against PostgreSQL in the test below).
    import sys

    csv_page = sys.modules['blueprints.import_export.csv_to_supabase']
    monkeypatch.setattr(csv_page, '_database_url', lambda: 'postgresql://stub')
    monkeypatch.setattr(csv_page.csv_migration, 'check_csv_target',
                        lambda directory, url: {
                            'ok': True, 'issues': [], 'warnings': ['1 uncovered'],
                            'tables': 2})
    checked = client.post('/import_export/csv-to-supabase', data={
        'action': 'check', 'csv_dir': str(out_dir)})
    assert b'Check passed' in checked.data
    # Without a csv_dir field, Steps 2/3 fall back to the session's export.
    checked2 = client.post('/import_export/csv-to-supabase', data={'action': 'check'})
    assert b'Check passed' in checked2.data

    monkeypatch.setattr(csv_page.csv_migration, 'import_csv_to_supabase',
                        lambda directory, url, **kwargs: {
                            'ok': True, 'stage': 'committed', 'mode': 'append',
                            'tables': 2, 'rows': 2, 'notes': [],
                            'per_table': {}})
    imported = client.post('/import_export/csv-to-supabase', data={
        'action': 'import', 'csv_dir': str(out_dir), 'mode': 'append',
        'confirmation': 'IMPORT'})
    assert b'Import committed' in imported.data

    # The single Push button runs selection + phrase gate + import in one
    # submission (the library still checks compatibility before writing).
    pushed = client.post('/import_export/csv-to-supabase', data={
        'action': 'push',
        'tables': ['main:client', 'tracking:tasker_task'],
        'mode': 'append', 'confirmation': 'IMPORT'})
    assert pushed.status_code == 200
    assert b'Pushed 2 table(s), 2 row(s) (append).' in pushed.data

    # The phrase gate applies to Push exactly as it did to Import.
    push_bad = client.post('/import_export/csv-to-supabase', data={
        'action': 'push', 'tables': ['main:client'],
        'mode': 'append', 'confirmation': 'nope'})
    assert b'Type IMPORT exactly' in push_bad.data

    def _conflict(directory, url, **kwargs):
        raise ValueError('append conflicts stop the import: client (1 conflicting row(s))')
    monkeypatch.setattr(csv_page.csv_migration, 'import_csv_to_supabase', _conflict)
    blocked = client.post('/import_export/csv-to-supabase', data={
        'action': 'import', 'csv_dir': str(out_dir), 'mode': 'append',
        'confirmation': 'IMPORT'})
    assert b'Import stopped' in blocked.data
    assert b'append conflicts stop the import' in blocked.data

    # Single-flow chooser: the page lists every exported table with its data
    # volume and the operator ticks the ones to push.
    listed = client.get('/import_export/csv-to-supabase')
    assert b'Choose tables to push' in listed.data
    assert b'name="tables"' in listed.data
    assert b'value="main:client"' in listed.data
    assert b'value="tracking:tasker_task"' in listed.data

    # Choosing a subset materialises <export>-selected with a manifest that
    # contains only the chosen tables (plus copies of their CSVs). The
    # active export is the LAST successful one — the upload export above
    # (up_out) replaced csv-out in the session.
    selected = client.post('/import_export/csv-to-supabase', data={
        'action': 'select', 'tables': ['main:client']})
    assert selected.status_code == 200
    assert b'1 of 2 table(s) ready to push' in selected.data
    sel_manifest_path = up_out.parent / (up_out.name + '-selected') / 'manifest.json'
    assert sel_manifest_path.is_file()
    sel_manifest = json.loads(sel_manifest_path.read_text(encoding='utf-8'))
    assert 'client' in sel_manifest['sources']['main']['tables']
    assert 'tracking' not in sel_manifest['sources']

    # With no csv_dir posted, check now runs against the chosen subset.
    used_dirs = []
    monkeypatch.setattr(
        csv_page.csv_migration, 'check_csv_target',
        lambda directory, url: (used_dirs.append(str(directory)),
                                {'ok': True, 'issues': [], 'warnings': [],
                                 'tables': 1})[1])
    checked_sel = client.post('/import_export/csv-to-supabase',
                              data={'action': 'check'})
    assert b'Check passed' in checked_sel.data
    assert used_dirs and used_dirs[-1].endswith('-selected')

    # Selecting nothing is refused.
    empty_sel = client.post('/import_export/csv-to-supabase',
                            data={'action': 'select'})
    assert b'Choose at least one table' in empty_sel.data

    # With no export in the session, Steps 2/3 refuse with a clear message
    # and the download offers nothing (redirects back with a warning).
    with client.session_transaction() as sess:
        sess.pop('csv_export', None)
        sess.pop('csv_selection', None)
    no_export = client.post('/import_export/csv-to-supabase', data={'action': 'check'})
    assert b'choose your database file first' in no_export.data
    no_zip = client.get('/import_export/csv-to-supabase?action=download')
    assert no_zip.status_code == 302

    # A signed-in non-admin (even with import/export permission) is refused.
    from models import db, User
    from werkzeug.security import generate_password_hash
    with app.app_context():
        db.session.add(User(username='csv-regular', password_hash=generate_password_hash('regular-password'),
                            status='active', role='user', can_import_export=True))
        db.session.commit()
    regular = app.test_client()
    assert regular.post('/login', data={
        'username': 'csv-regular', 'password': 'regular-password'}).status_code == 302
    denied = regular.get('/import_export/csv-to-supabase')
    assert denied.status_code in (302, 403)
    assert b'Push to Supabase' not in denied.data


def test_sidebar_entry_removed_from_system_menu():
    """Operator 2026-12-20: System menu keeps only Settings; the page stays."""
    from app.services.sidebar_nav import LINK_BY_KEY

    assert 'csv_to_supabase' not in LINK_BY_KEY
    assert 'settings' in LINK_BY_KEY


def test_full_page_flow_on_postgresql(tmp_path, monkeypatch):
    """Export -> real read-only check on ``public`` -> import attempt that must roll back."""
    import atexit

    from pgserver import get_server
    from sqlalchemy import create_engine, inspect, text

    from app.postgres_factory import create_postgres_app

    monkeypatch.delenv('DATABASE_URL', raising=False)
    server = get_server(Path(tmp_path) / 'pg', cleanup_mode='stop')
    atexit.unregister(server._cleanup)
    uri_raw = server.get_uri()
    socket_dir = uri_raw.split('host=', 1)[1].rstrip('/')
    uri = f'postgresql+psycopg2://postgres:@localhost/postgres?host={socket_dir}'
    engine = create_engine(uri)
    with engine.begin() as conn:
        for role in ('anon', 'authenticated'):
            conn.execute(text(f'CREATE ROLE {role} NOLOGIN'))
    engine.dispose()

    app = create_postgres_app(uri, test_config={
        'TESTING': True, 'ENABLE_BACKGROUND_WORKERS': False,
        'INSTANCE_PATH': str(tmp_path / 'instance'), 'SECRET_KEY': 'csv-pg-test'})
    from models import User, db
    from werkzeug.security import generate_password_hash
    with app.app_context():
        db.create_all()
        db.session.add(User(username='pgcsv-admin',
                            password_hash=generate_password_hash('pgcsv-password'),
                            status='active', role='admin'))
        db.session.commit()
        # CHG-0085: the reviewed manifest now contains an approval-required
        # unique-index migration.  On this disposable database the tables
        # were just created by create_all(), so baseline the migration the
        # way an administrator approval would — otherwise the request gate
        # correctly redirects every business page to the review screen.
        from app.services.postgres_migration_review import apply_pending, load_manifest
        for _migration in load_manifest():
            apply_pending(db.engine, approval=(_migration.id, _migration.checksum, 'test-admin'))
        # Pick a real target table with a mandatory column the CSV will omit,
        # so the import's transaction is guaranteed to fail and roll back.
        inspector = inspect(db.engine)
        chosen = None
        for candidate in sorted(inspector.get_table_names()):
            if candidate == 'user' or inspector.get_foreign_keys(candidate):
                continue
            pk = set(inspector.get_pk_constraint(candidate)['constrained_columns'])
            if len(pk) != 1:
                continue
            columns = inspector.get_columns(candidate)
            droppable = [c for c in columns
                         if c['nullable'] is False and c['name'] not in pk
                         and c['default'] is None]
            if droppable:
                chosen = (candidate, columns, pk, droppable[0])
                break
        assert chosen is not None, 'schema has no table with an optional-to-omit NOT NULL column'
        table, columns, pk, dropped = chosen

        source = tmp_path / 'pg_source.db'
        kept = [c for c in columns if c['name'] != dropped['name']]
        pk_name = next(iter(pk))
        ddl_cols = []
        for col in kept:
            decl = f'"{col["name"]}" {col["type"]}'
            if col['name'] == pk_name:
                decl += ' PRIMARY KEY'
            elif col['nullable'] is False:
                decl += ' NOT NULL'
            ddl_cols.append(decl)
        with sqlite3.connect(source) as src:
            src.execute(f'CREATE TABLE "{table}" ({", ".join(ddl_cols)})')
            values = []
            for col in kept:
                if col['name'] == pk_name:
                    values.append(1)
                elif col['nullable'] is False:
                    kind = str(col['type']).lower()
                    values.append(1 if 'int' in kind or 'numeric' in kind or 'real' in kind
                                  or 'double' in kind else 'Sample')
                else:
                    values.append(None)
            placeholders = ', '.join('?' * len(kept))
            src.execute(f'INSERT INTO "{table}" VALUES ({placeholders})', values)
    client = app.test_client()
    assert client.post('/login', data={
        'username': 'pgcsv-admin', 'password': 'pgcsv-password'}).status_code == 302

    out_dir = tmp_path / 'pg-csv-out'
    exported = client.post('/import_export/csv-to-supabase', data={
        'action': 'export', 'main_path': str(source), 'tracking_path': '',
        'out_dir': str(out_dir)})
    assert exported.status_code == 200
    assert b'Exported 1 table(s)' in exported.data

    # The check really runs against the factory PostgreSQL ``public`` schema.
    checked = client.post('/import_export/csv-to-supabase', data={
        'action': 'check', 'csv_dir': str(out_dir)})
    assert checked.status_code == 200
    assert b'DATABASE_URL' not in checked.data
    assert b'could not run' not in checked.data
    assert b'Check passed' in checked.data

    # Wrong phrase is refused before any connection is attempted.
    wrong = client.post('/import_export/csv-to-supabase', data={
        'action': 'import', 'csv_dir': str(out_dir), 'mode': 'append',
        'confirmation': 'REPLACE'})
    assert b'Type IMPORT exactly' in wrong.data

    # Real import attempt: the omitted NOT NULL column must abort the single
    # transaction, and the page must report the rollback (never a commit).
    attempted = client.post('/import_export/csv-to-supabase', data={
        'action': 'import', 'csv_dir': str(out_dir), 'mode': 'append',
        'confirmation': 'IMPORT'})
    assert attempted.status_code == 200
    assert b'Import committed' not in attempted.data
    assert b'Import failed unexpectedly' in attempted.data or b'Import stopped' in attempted.data

    with app.app_context():
        remaining = db.session.execute(
            text(f'SELECT count(*) FROM public."{table}"')).scalar()
    assert remaining == 0, 'failed import must leave the target table empty'
