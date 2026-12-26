"""CHG-0085 login reliability fixes.

Covers the findings from the 2026-12-22 login review:

* a suspended duplicate ("twin") username row must not lock out its
  active twin when both share a password;
* the login throttle must survive process restarts / serverless cold
  starts (shared activity_log rows), while a success still resets it;
* no known default password is ever assigned to a new account;
* the *real* presence heartbeat writes no audit/activity rows and no
  longer appears in the Server request log;
* PostgreSQL transient errors are recognised for retry (and permanent
  ones are not), engine options carry connect/statement timeouts;
* redundant ``password_plain`` values are purged on PostgreSQL while
  plaintext-only legacy rows are preserved for first-sign-in upgrade.
"""
import logging
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash, generate_password_hash

from app import create_app
from app.services.errors import is_transient_db_error
from app.services.postgres_config import prepare_postgres_bind_config
from models import ActivityEvent, ActivitySession, AuditLog, User, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    from app.services import login_throttle
    login_throttle.reset_for_tests()
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('AMS_LOGIN_THROTTLE', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'chg0085.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'chg0085-tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'Manager')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'manager-test-password')
    application = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                              'SECRET_KEY': 'test-only-secret',
                              'ENABLE_BACKGROUND_WORKERS': False})
    yield application
    login_throttle.reset_for_tests()


def _seed_user(username, password_hash=None, password_plain=None,
               role='user', status='active'):
    user = User(username=username, password_hash=password_hash,
                password_plain=password_plain, role=role, status=status)
    db.session.add(user)
    db.session.commit()
    return user.id


def _login(client, username, password):
    return client.post('/login', data={'username': username, 'password': password})


# ---------------------------------------------------------------------------
# Twin usernames: active row must win over a suspended older twin
# ---------------------------------------------------------------------------

def test_suspended_twin_first_does_not_lock_out_active_twin(app):
    with app.app_context():
        suspended_id = _seed_user('dupuser', generate_password_hash('Dup@12345'),
                                  role='user', status='suspended')
        active_id = _seed_user('dupuser', generate_password_hash('Dup@12345'),
                               role='admin', status='active')
    client = app.test_client()
    resp = _login(client, 'dupuser', 'Dup@12345')
    assert resp.status_code == 302, 'active twin was locked out by suspended twin'
    with client.session_transaction() as sess:
        assert sess.get('_user_id') == str(active_id)
        assert sess.get('_user_id') != str(suspended_id)
        assert sess.get('role') == 'admin'


def test_suspended_only_account_still_fails_closed(app):
    with app.app_context():
        _seed_user('onlysus', generate_password_hash('Sus@12345'),
                   role='user', status='suspended')
    client = app.test_client()
    resp = _login(client, 'onlysus', 'Sus@12345')
    assert resp.status_code == 200, 'suspended-only account authenticated'
    assert b'Account suspended' in resp.data
    with client.session_transaction() as sess:
        assert '_user_id' not in sess


# ---------------------------------------------------------------------------
# Throttle: shared via activity rows, reset by a success
# ---------------------------------------------------------------------------

def test_throttle_lock_survives_memory_reset(app):
    """Simulates a Vercel cold start: in-process counters are gone, the
    lock recorded in activity_event must still refuse even the correct
    password."""
    from app.services import login_throttle
    with app.app_context():
        _seed_user('thruser', generate_password_hash('right-password'))
    client = app.test_client()
    for i in range(5):
        assert _login(client, 'thruser', f'wrong-{i}').status_code == 200
    login_throttle.reset_for_tests()  # "new instance"
    resp = _login(client, 'thruser', 'right-password')
    assert resp.status_code == 429, 'correct password accepted while DB-backed lock active'


def test_success_resets_shared_throttle_count(app):
    with app.app_context():
        _seed_user('resetuser', generate_password_hash('right-password'))
    client = app.test_client()
    for i in range(4):
        _login(client, 'resetuser', f'wrong-a-{i}')
    assert _login(client, 'resetuser', 'right-password').status_code == 302
    client.post('/logout')
    for i in range(4):
        _login(client, 'resetuser', f'wrong-b-{i}')
    # 8 failures inside the window overall, but only 4 since the success:
    # the account must not be locked.
    assert _login(client, 'resetuser', 'right-password').status_code == 302


# ---------------------------------------------------------------------------
# No known default password for new accounts
# ---------------------------------------------------------------------------

def test_new_user_requires_explicit_password(app):
    client = app.test_client()
    assert _login(client, 'Manager', 'manager-test-password').status_code == 302
    client.post('/add_user', data={'username': 'blankpw', 'password': '', 'role': 'user'})
    client.post('/add_user', data={'username': 'shortpw', 'password': 'short', 'role': 'user'})
    with app.app_context():
        assert User.query.filter_by(username='blankpw').first() is None
        assert User.query.filter_by(username='shortpw').first() is None
    client.post('/add_user', data={'username': 'goodpw', 'password': 'good-password-9', 'role': 'user'})
    with app.app_context():
        created = User.query.filter_by(username='goodpw').one()
        assert check_password_hash(created.password_hash, 'good-password-9')
        assert created.password_plain is None


# ---------------------------------------------------------------------------
# Heartbeat: real path writes no log rows and stays out of the request log
# ---------------------------------------------------------------------------

def test_real_heartbeat_writes_no_log_rows(app):
    client = app.test_client()
    assert _login(client, 'Manager', 'manager-test-password').status_code == 302
    with app.app_context():
        audit_before = AuditLog.query.count()
        events_before = ActivityEvent.query.count()
    for _ in range(3):
        resp = client.post('/api/activity/heartbeat',
                           json={'path': '/settings', 'title': 'Settings',
                                 'visible': True, 'idle_sec': 0})
        assert resp.status_code == 200
    with app.app_context():
        assert AuditLog.query.count() == audit_before
        assert ActivityEvent.query.count() == events_before
        # ...while presence itself still works (one row per session).
        assert ActivitySession.query.count() >= 1


def test_heartbeat_absent_from_request_log(app, caplog):
    client = app.test_client()
    assert _login(client, 'Manager', 'manager-test-password').status_code == 302
    with caplog.at_level(logging.INFO, logger='request'):
        client.post('/api/activity/heartbeat', json={'visible': True})
        client.get('/settings')
    messages = [r.getMessage() for r in caplog.records
                if r.name == 'request']
    assert not any('/api/activity/heartbeat' in m for m in messages), messages
    assert any('/settings' in m for m in messages), messages


# ---------------------------------------------------------------------------
# PostgreSQL transient classification + engine timeouts
# ---------------------------------------------------------------------------

def _pg_error(code):
    return OperationalError('SELECT 1', {}, SimpleNamespace(pgcode=code))


@pytest.mark.parametrize('code', ['08006', '08001', '57P03', '53300', '55P03',
                                  '40P01', '57014', '40001'])
def test_postgres_transient_sqlstates_retry(code):
    assert is_transient_db_error(_pg_error(code)) is True


@pytest.mark.parametrize('code', ['28P01', '28000', '3D000', '42P01', '42501',
                                  '23505'])
def test_postgres_permanent_sqlstates_do_not_retry(code):
    assert is_transient_db_error(_pg_error(code)) is False


def test_postgres_transient_wording_without_sqlstate():
    assert is_transient_db_error(
        RuntimeError('server closed the connection unexpectedly')) is True
    assert is_transient_db_error(RuntimeError('invalid password')) is False


def test_postgres_engine_options_have_timeouts(monkeypatch):
    monkeypatch.delenv('AMS_PG_CONNECT_TIMEOUT_SECONDS', raising=False)
    monkeypatch.delenv('AMS_PG_STATEMENT_TIMEOUT_MS', raising=False)
    config = prepare_postgres_bind_config(
        'postgres://user:secret@db.example:6543/erp', vercel=True)
    connect_args = config['SQLALCHEMY_ENGINE_OPTIONS']['connect_args']
    assert connect_args['connect_timeout'] == 5
    assert 'statement_timeout=120000' in connect_args['options']
    assert config['SQLALCHEMY_BINDS']['tracking']['connect_args'] == connect_args


def test_postgres_engine_timeout_env_overrides(monkeypatch):
    monkeypatch.setenv('AMS_PG_CONNECT_TIMEOUT_SECONDS', '9')
    monkeypatch.setenv('AMS_PG_STATEMENT_TIMEOUT_MS', '0')
    config = prepare_postgres_bind_config('postgresql://user:secret@db.example/erp')
    connect_args = config['SQLALCHEMY_ENGINE_OPTIONS']['connect_args']
    assert connect_args['connect_timeout'] == 9
    assert 'options' not in connect_args


# ---------------------------------------------------------------------------
# password_plain hygiene (purge redundant only)
# ---------------------------------------------------------------------------

def test_purge_redundant_password_plain_preserves_legacy_only(app):
    from app.services.startup_database_check import purge_redundant_password_plain
    with app.app_context():
        _seed_user('redundant', generate_password_hash('redundant-pw-9'),
                   password_plain='redundant-pw-9')
        _seed_user('plainonly', password_plain='legacy-pw-9')
        _seed_user('hashonly', generate_password_hash('hashonly-pw-9'))
        purge_redundant_password_plain._done = False
        assert purge_redundant_password_plain() == 1
        db.session.expire_all()
        redundant = User.query.filter_by(username='redundant').one()
        assert redundant.password_plain is None
        assert check_password_hash(redundant.password_hash, 'redundant-pw-9')
        assert User.query.filter_by(username='plainonly').one().password_plain == 'legacy-pw-9'


def test_user_warning_reports_plaintext_only_rows(app, caplog):
    from app.services.startup_database_check import warn_user_table_problems
    with app.app_context():
        _seed_user('plainonly2', password_plain='legacy-pw-9')
        warn_user_table_problems._done = False
        with caplog.at_level(logging.WARNING,
                             logger='app.services.startup_database_check'):
            warn_user_table_problems()
    text = ' '.join(r.getMessage() for r in caplog.records)
    assert 'rely only on legacy password_plain' in text


# ---------------------------------------------------------------------------
# Reviewed migration manifest: unique username index
# ---------------------------------------------------------------------------

def test_manifest_contains_unique_username_index():
    from app.services.postgres_migration_review import load_manifest, validate_sql
    manifest = load_manifest()
    assert [m.id for m in manifest] == [
        '0001_user_username_unique_index',
        '0002_bill_counter_namespace_unique_index',
    ]
    migration = manifest[0]
    assert migration.risk == 'approval_required'
    assert 'UNIQUE INDEX' in migration.sql.upper()
    validate_sql(migration.sql, migration.risk)  # must not raise
