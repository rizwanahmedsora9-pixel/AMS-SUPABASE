"""Do not silently deploy to an unintended SQLite file or expose errors."""
import os
import subprocess
import sys
from pathlib import Path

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
        # One database, one schema: the tracking engine renders in the
        # default (public) schema — no schema translation.
        assert 'schema_translate_map' not in db.engines['tracking'].get_execution_options()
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
    # The reason reaches the server logs — redacted — so the operator can act
    # on it; the browser body above must stay generic.
    assert 'AMS failed to start: RuntimeError' in proc.stderr, proc.stderr
    assert 'SECRET_KEY is required' in proc.stderr, proc.stderr
    assert 'fake-secret' not in proc.stderr, proc.stderr


def test_wsgi_exposes_toplevel_entrypoint_for_serverless_hosts():
    """Vercel's Python runtime finds the entrypoint by a STATIC module-level
    scan for app/application/handler — names nested inside try/except are
    invisible to it and fail the build with PYTHON_ENTRYPOINT_NOT_FOUND.
    """
    import ast
    source = (Path(__file__).resolve().parents[1] / 'wsgi.py').read_text(
        encoding='utf-8')
    tree = ast.parse(source)
    found = set()
    for node in tree.body:  # direct children of the module only
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    found.add(target.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.add(node.name)
    assert found & {'app', 'application', 'handler'}, (
        'wsgi.py must define app/application/handler at the top level')


def test_startup_survives_a_readonly_bundle():
    """Serverless bundles (Vercel: /var/task) are read-only except /tmp.

    Reproduce the platform exactly — every directory creation OUTSIDE the
    temp dir raises OSError EROFS — and require create_app() to succeed.
    This is the regression for `Read-only file system: '/var/task/instance'`
    raised by constants.py's import-time legacy-instance makedirs.
    """
    code = '''
import errno, os, pathlib, tempfile
tmp = tempfile.gettempdir()

def _check(path):
    if not str(path).startswith(tmp):
        raise OSError(errno.EROFS, 'Read-only file system', str(path))

_real_makedirs = os.makedirs
def _makedirs(path, *args, **kwargs):
    _check(path)
    return _real_makedirs(path, *args, **kwargs)
os.makedirs = _makedirs

_real_mkdir = pathlib.Path.mkdir
def _mkdir(self, *args, **kwargs):
    _check(self)
    return _real_mkdir(self, *args, **kwargs)
pathlib.Path.mkdir = _mkdir

from app import create_app
app = create_app({'SECRET_KEY': 'serverless-readonly-test', 'TESTING': True})
print('CREATE_APP_OK')
'''
    env = dict(os.environ,
               DATABASE_URL='postgresql+psycopg2://user:pass@localhost/ams')
    proc = subprocess.run([sys.executable, '-c', code], env=env,
                          capture_output=True, text=True,
                          cwd=str(Path(__file__).resolve().parents[1]))
    assert proc.returncode == 0, proc.stderr
    assert 'CREATE_APP_OK' in proc.stdout, proc.stdout


@pytest.mark.parametrize('override', [
    {'SQLALCHEMY_DATABASE_URI': 'postgresql://user:secret@example.invalid/db'},
    {'SQLALCHEMY_BINDS': {'tracking': 'postgresql://user:secret@example.invalid/db'}},
    {'SQLALCHEMY_BINDS': {'tracking': {'url': 'postgresql://user:secret@example.invalid/db'}}},
])
def test_config_override_cannot_bypass_startup_guard(tmp_path, monkeypatch, override):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    instance = tmp_path / 'must-not-exist'
    with pytest.raises(RuntimeError, match='DATABASE_URL is required') as error:
        create_app({'INSTANCE_PATH': str(instance), **override})
    assert 'secret' not in str(error.value)
    assert not instance.exists()


@pytest.mark.parametrize('value', [None, '', '   '])
def test_missing_database_url_fails_before_creating_sqlite_files(tmp_path, monkeypatch, value):
    if value is None:
        monkeypatch.delenv('DATABASE_URL', raising=False)
    else:
        monkeypatch.setenv('DATABASE_URL', value)
    instance = tmp_path / 'not-created'
    db_file = tmp_path / 'must-not-create.db'
    monkeypatch.setenv('APP_DB_PATH', str(db_file))
    with pytest.raises(RuntimeError, match='DATABASE_URL is required'):
        create_app({'INSTANCE_PATH': str(instance)})
    assert not instance.exists()
    assert not db_file.exists()


def test_explicit_testing_config_can_still_use_isolated_sqlite(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'test.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('SECRET_KEY', 'test-only-secret')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                      'ENABLE_BACKGROUND_WORKERS': False})
    from models import db
    with app.app_context():
        assert db.engine.dialect.name == 'sqlite'
        assert db.engines['tracking'].dialect.name == 'sqlite'


def test_invalid_database_url_never_falls_back_to_sqlite(tmp_path, monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///not-allowed.db')
    monkeypatch.setenv('SECRET_KEY', 'test-only-secret')
    instance = tmp_path / 'not-created'
    with pytest.raises(ValueError, match='DATABASE_URL must use PostgreSQL'):
        create_app({'INSTANCE_PATH': str(instance)})
    assert not instance.exists()
    assert not (tmp_path / 'not-allowed.db').exists()


def test_testing_config_cannot_use_remote_override_without_database_url(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    with pytest.raises(RuntimeError, match='Set DATABASE_URL'):
        create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'absent'),
                    'SQLALCHEMY_DATABASE_URI': 'postgresql://secret@invalid/database'})
    assert not (tmp_path / 'absent').exists()
