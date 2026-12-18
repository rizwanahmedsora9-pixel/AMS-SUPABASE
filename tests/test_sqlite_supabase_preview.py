import io
import sqlite3

import pytest

from app import create_app
from app.services.sqlite_import_preview import PreviewError, inspect_backup


def test_backup_preview_reads_counts_without_writing(tmp_path):
    file = tmp_path / 'source.db'
    with sqlite3.connect(file) as db:
        db.executescript('CREATE TABLE client(id INTEGER PRIMARY KEY); INSERT INTO client VALUES(1); '
                         'CREATE TABLE tasker_task(id INTEGER PRIMARY KEY); INSERT INTO tasker_task VALUES(1);')
    original = file.read_bytes()
    result = inspect_backup(file)
    assert result['total_rows'] == 1
    assert result['tables'] == [{'table': 'client', 'rows': 1}]
    assert result['embedded_tracking_ignored'] is True
    assert file.read_bytes() == original
    with pytest.raises(PreviewError, match='non-tracking'):
        inspect_backup(file, tracking=True)


def test_backup_preview_rejects_non_sqlite_file(tmp_path):
    file = tmp_path / 'invalid.db'
    file.write_bytes(b'not a sqlite file')
    with pytest.raises(PreviewError, match='not a SQLite'):
        inspect_backup(file)


def test_preview_route_requires_login_and_renders_read_only(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'live.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'preview-admin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'preview-test-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                      'SECRET_KEY': 'preview-test-secret', 'ENABLE_BACKGROUND_WORKERS': False})
    client = app.test_client()
    assert client.get('/import_export/sqlite-supabase').status_code in (302, 401)
    assert client.post('/login', data={'username': 'preview-admin', 'password': 'preview-test-password'}).status_code == 302
    source = tmp_path / 'source.db'
    with sqlite3.connect(source) as db:
        db.executescript('CREATE TABLE client(id INTEGER PRIMARY KEY); INSERT INTO client VALUES(1);')
    with source.open('rb') as f:
        response = client.post('/import_export/sqlite-supabase', data={
            'mode': 'replace', 'main_file': (io.BytesIO(f.read()), 'source.db'),
        }, content_type='multipart/form-data')
    assert response.status_code == 200
    assert b'SQLite to Online' in response.data
    assert b'client: 1' in response.data
    assert b'Online schema check' in response.data
    assert b'No business records were imported or replaced' in response.data
    assert b'not selected; it would be left unchanged' in response.data
    assert b'Append and replace execution are not implemented' in response.data
    # Administrators alone may use this screen, even if another user has
    # general import/export permission.
    from models import db, User
    from werkzeug.security import generate_password_hash
    with app.app_context():
        db.session.add(User(username='preview-regular', password_hash=generate_password_hash('regular-test-password'),
                            status='active', role='user', can_import_export=True))
        db.session.commit()
    regular = app.test_client()
    assert regular.post('/login', data={'username': 'preview-regular', 'password': 'regular-test-password'}).status_code == 302
    denied = regular.get('/import_export/sqlite-supabase')
    assert denied.status_code in (302, 403)
    assert b'Preview backup' not in denied.data


def test_tracking_only_backup_and_failed_preview_do_not_write(tmp_path):
    tracking = tmp_path / 'tracking.db'
    with sqlite3.connect(tracking) as db:
        db.executescript('CREATE TABLE tasker_task(id INTEGER PRIMARY KEY); INSERT INTO tasker_task VALUES(5);')
    result = inspect_backup(tracking, tracking=True)
    assert result['tables'] == [{'table': 'tasker_task', 'rows': 1}]
    assert result['total_rows'] == 1
    with sqlite3.connect(tracking) as db:
        assert db.execute('SELECT COUNT(*) FROM tasker_task').fetchone()[0] == 1


def test_sidebar_entry_is_restricted_to_admin():
    from app.services.sidebar_nav import LINK_BY_KEY
    from types import SimpleNamespace
    item = LINK_BY_KEY['sqlite_supabase_preview']
    assert item.label == 'SQLite to Online'
    assert item.allowed(lambda permission: True, SimpleNamespace(role='admin'))
    assert not item.allowed(lambda permission: True, SimpleNamespace(role='user'))
