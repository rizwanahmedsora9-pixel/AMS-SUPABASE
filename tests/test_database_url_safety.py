"""Do not silently deploy to an unintended SQLite file or expose errors."""
import os
import subprocess
import sys

import pytest

from app import create_app


def test_database_url_uses_postgres_without_creating_local_files(tmp_path, monkeypatch):
    from models import db
    from sqlalchemy.pool import NullPool
    monkeypatch.setenv('DATABASE_URL', 'postgres://user:password@invalid:6543/staging')
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('SECRET_KEY', 'test-only-secret')
    instance = tmp_path / 'not-created'
    app = create_app({'INSTANCE_PATH': str(instance), 'TESTING': True})
    with app.app_context():
        assert db.engine.dialect.name == 'postgresql'
        assert isinstance(db.engine.pool, NullPool)
        assert isinstance(db.engines['tracking'].pool, NullPool)
        assert db.engines['tracking'].get_execution_options()['schema_translate_map'] == {None: 'tracking'}
    assert not instance.exists()


def test_postgres_requires_stable_secret_before_creating_files(tmp_path, monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'postgres://user:password@invalid/staging')
    monkeypatch.delenv('SECRET_KEY', raising=False)
    instance = tmp_path / 'not-created'
    with pytest.raises(RuntimeError, match='SECRET_KEY is required'):
        create_app({'INSTANCE_PATH': str(instance)})
    assert not instance.exists()


def test_wsgi_startup_failure_does_not_return_traceback(tmp_path):
    env = dict(os.environ, DATABASE_URL='postgres://fake-secret@invalid/db', SECRET_KEY='')
    code = '''
import wsgi
captured = []
body = b''.join(wsgi.application({}, lambda status, headers: captured.append(status)))
assert captured[0].startswith('500')
assert b'fake-secret' not in body
assert b'Traceback' not in body
assert b'server logs' in body
'''
    proc = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize('override', [
    {'SQLALCHEMY_DATABASE_URI': 'postgresql://user:secret@example.invalid/db'},
    {'SQLALCHEMY_BINDS': {'tracking': 'postgresql://user:secret@example.invalid/db'}},
    {'SQLALCHEMY_BINDS': {'tracking': {'url': 'postgresql://user:secret@example.invalid/db'}}},
])
def test_config_override_cannot_bypass_startup_guard(tmp_path, monkeypatch, override):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    instance = tmp_path / 'must-not-exist'
    with pytest.raises(RuntimeError, match='Set DATABASE_URL') as error:
        create_app({'INSTANCE_PATH': str(instance), **override})
    assert 'secret' not in str(error.value)
    assert not instance.exists()
