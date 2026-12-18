import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.postgres_migration_review import MigrationReviewError, load_manifest, review_history


def add_entry(directory, name='0001_create_example', risk='additive', content='CREATE TABLE public.example (id integer);'):
    filename = name + '.sql'
    (directory / filename).write_text(content)
    entry = {'id': name, 'description': 'Create example', 'risk': risk,
             'filename': filename, 'checksum': hashlib.sha256(content.encode()).hexdigest()}
    (directory / 'manifest.json').write_text(json.dumps([entry]))
    return entry


def test_manifest_is_empty_and_never_creates_schema(tmp_path):
    (tmp_path / 'manifest.json').write_text('[]')
    assert load_manifest(tmp_path) == []
    class Connection:
        dialect = SimpleNamespace(name='postgresql')
        def execute(self, statement):
            assert 'pg_class' in str(statement)
            return SimpleNamespace(scalar_one=lambda: False)
    assert review_history(Connection(), [])['state'] == 'uninitialized'


def test_manifest_detects_tampering_and_path_traversal(tmp_path):
    entry = add_entry(tmp_path)
    assert len(load_manifest(tmp_path)) == 1
    (tmp_path / entry['filename']).write_text('DROP TABLE example;')
    with pytest.raises(MigrationReviewError, match='checksum'):
        load_manifest(tmp_path)
    entry['filename'] = '../outside.sql'
    (tmp_path / 'manifest.json').write_text(json.dumps([entry]))
    with pytest.raises(MigrationReviewError, match='metadata'):
        load_manifest(tmp_path)


def test_review_detects_changed_or_unknown_history(tmp_path):
    entry = add_entry(tmp_path)
    migrations = load_manifest(tmp_path)
    class Result:
        def __init__(self, rows): self.rows = rows
        def scalar_one(self): return True
        def all(self): return self.rows
    class Connection:
        dialect = SimpleNamespace(name='postgresql')
        def __init__(self, rows): self.rows = rows
        def execute(self, statement): return Result(self.rows)
    assert review_history(Connection([]), migrations)['pending'] == migrations
    assert review_history(Connection([(entry['id'], entry['checksum'], entry['risk'])]), migrations)['pending'] == []
    with pytest.raises(MigrationReviewError, match='history'):
        review_history(Connection([(entry['id'], 'f' * 64, 'additive')]), migrations)
    with pytest.raises(MigrationReviewError, match='history'):
        review_history(Connection([('9999_unknown', 'f' * 64, 'additive')]), migrations)


def test_review_page_is_admin_only_and_read_only(monkeypatch):
    from flask import Flask
    from flask_login import LoginManager, UserMixin
    from app.blueprints import postgres_migration_review as route

    app = Flask(__name__)
    app.secret_key = 'test-only'
    app.register_blueprint(route.bp)
    login = LoginManager(app)
    login.login_view = 'fake_login'
    app.add_url_rule('/login', 'fake_login', lambda: 'login')

    class Person(UserMixin):
        def __init__(self, identifier, role): self.id, self.role = identifier, role
    users = {'1': Person('1', 'admin'), '2': Person('2', 'user')}
    login.user_loader(lambda identifier: users.get(identifier))
    class Connection:
        dialect = SimpleNamespace(name='postgresql')
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, statement):
            assert 'pg_class' in str(statement)
            return SimpleNamespace(scalar_one=lambda: False)
    monkeypatch.setattr(route, 'db', SimpleNamespace(engine=SimpleNamespace(connect=lambda: Connection())))
    monkeypatch.setattr(route, 'load_manifest', lambda: [])
    monkeypatch.setattr(route, 'render_template', lambda template, **kw: kw['status']['state'])
    client = app.test_client()
    assert client.get('/settings/online-updates').status_code == 302
    with client.session_transaction() as session: session['_user_id'] = '2'
    assert client.get('/settings/online-updates').status_code == 403
    with client.session_transaction() as session: session['_user_id'] = '1'
    response = client.get('/settings/online-updates')
    assert response.status_code == 200 and response.data == b'uninitialized'
    assert client.post('/settings/online-updates').status_code == 405


def test_postgres_factory_registers_review_at_expected_paths():
    from app.postgres_factory import create_postgres_app
    app = create_postgres_app('postgresql://user:password@localhost/test',
                              {'SECRET_KEY': 'test-only', 'TESTING': True})
    rules = {rule.endpoint: rule.rule for rule in app.url_map.iter_rules()}
    assert rules['postgres_migration_review.online_updates'] == '/settings/online-updates'
    assert rules['postgres_migration_review.approve_update'] == '/settings/online-updates/approve'
