"""Session identity safety on shared browsers.

Operator report: after logging out one user and signing in another, the
previous user "auto-redirected" into the other account, and logins with a
wrong password sometimes reached the dashboard.  Root causes: a logout that
could die half-way (session + remember cookie left alive), remember-me being
forced on for everyone, and sign-in reusing whatever session keys were already
present.  Also: users added directly in Supabase with an empty password must
never authenticate — no matter which password is typed.
"""
from pathlib import Path

import pytest

from app import create_app
from models import User, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'auth_session.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'SessionAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'session-admin-password')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})


def _login(client, username='SessionAdmin', password='session-admin-password',
           remember=False):
    data = {'username': username, 'password': password}
    if remember:
        data['remember_me'] = '1'
    return client.post('/login', data=data)


def test_null_password_user_never_authenticates(app):
    """A user with no stored password (manual Supabase insert) must be
    rejected for every typed password — including the literal strings
    'null'/'none' that manual inserts sometimes contain."""
    with app.app_context():
        db.session.add(User(username='NoPassword', password_hash=None,
                            password_plain=None, role='user', status='active'))
        db.session.commit()
    client = app.test_client()
    for attempt in ('wrong-password', 'null', 'None', 'anything'):
        resp = _login(client, 'NoPassword', attempt)
        assert resp.status_code != 302, (
            f'null-password user authenticated with {attempt!r}')
        with client.session_transaction() as sess:
            assert '_user_id' not in sess


def test_logout_clears_identity_role_and_remember_cookie(app):
    client = app.test_client()
    assert _login(client, remember=True).status_code == 302
    with client.session_transaction() as sess:
        sess['leftover_key'] = 'stale-value'
    assert client.get_cookie('remember_token') is not None

    assert client.post('/logout').status_code == 302

    with client.session_transaction() as sess:
        assert '_user_id' not in sess
        assert 'role' not in sess
        assert 'leftover_key' not in sess
        assert 'ams_sid' not in sess
    assert client.get_cookie('remember_token') is None


def test_logout_succeeds_even_if_session_bookkeeping_fails(app, monkeypatch):
    """close_login_session blowing up (audit write, DB hiccup) must not
    leave the user signed in — that half-done logout was the mechanism
    behind 'it auto-redirects to the other user'."""
    import utils.sessions as us

    def _boom(user):
        raise RuntimeError('simulated bookkeeping failure')

    monkeypatch.setattr(us, 'close_login_session', _boom)
    client = app.test_client()
    assert _login(client).status_code == 302
    assert client.post('/logout').status_code == 302
    with client.session_transaction() as sess:
        assert '_user_id' not in sess
        assert 'role' not in sess


def test_new_login_starts_from_a_clean_session(app):
    client = app.test_client()
    assert _login(client).status_code == 302
    assert client.post('/logout').status_code == 302
    # Simulate the historical bug: stale keys survive into the next login.
    with client.session_transaction() as sess:
        sess['role'] = 'stale-role'
        sess['leftover_key'] = 'stale-value'
    assert _login(client).status_code == 302
    with client.session_transaction() as sess:
        assert sess.get('leftover_key') is None
        assert sess.get('role') != 'stale-role'
        assert '_user_id' in sess


def test_remember_me_checkbox_is_honoured(app):
    """remember must follow the checkbox — not be forced on for everyone."""
    client = app.test_client()
    assert _login(client, remember=False).status_code == 302
    assert client.get_cookie('remember_token') is None
    assert client.post('/logout').status_code == 302
    assert _login(client, remember=True).status_code == 302
    assert client.get_cookie('remember_token') is not None


def test_login_template_defaults_remember_me_on():
    """LAN users keep the old 'remember by default' behaviour via a checked
    box, while privacy-conscious users can now actually uncheck it."""
    html = (Path(__file__).resolve().parents[1] / 'templates'
            / 'login.html').read_text(encoding='utf-8')
    line = next(l for l in html.splitlines() if 'id="rememberMe"' in l)
    assert 'checked' in line
