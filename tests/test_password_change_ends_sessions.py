"""A password change must sign out every browser still using the old password.

Operator report: after the admin changed users' passwords in Supabase/the
app, browsers that were already signed in kept working (pages opened straight
into the account).  The sign-in session is now bound to the password that
verified it; any change to the stored hash ends that sign-in.
"""
import pytest

from app import create_app
from models import User, db
from werkzeug.security import generate_password_hash


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'pwchange.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'PwAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'pw-admin-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                      'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})
    with app.app_context():
        db.session.add(User(username='clerk', password_hash=generate_password_hash('clerk-pass-1'),
                            role='user', status='active', can_access_settings=True))
        db.session.commit()
    return app


def _login(client, username, password, remember=False):
    data = {'username': username, 'password': password}
    if remember:
        data['remember_me'] = '1'
    return client.post('/login', data=data)


def _signed_in(client):
    with client.session_transaction() as sess:
        return '_user_id' in sess


def test_admin_password_change_signs_out_existing_browser(app):
    clerk_browser = app.test_client()
    assert _login(clerk_browser, 'clerk', 'clerk-pass-1').status_code == 302
    assert clerk_browser.get('/').status_code == 200

    # Admin sets a new password for the user directly in the database.
    with app.app_context():
        u = User.query.filter_by(username='clerk').one()
        u.password_hash = generate_password_hash('clerk-pass-2')
        db.session.commit()

    resp = clerk_browser.get('/')
    assert resp.status_code == 302
    assert '/login' in resp.headers['Location']

    # The old password no longer works; the new one does.
    assert _login(app.test_client(), 'clerk', 'clerk-pass-1').status_code != 302
    assert _login(app.test_client(), 'clerk', 'clerk-pass-2').status_code == 302


def test_remember_me_cookie_cannot_restore_old_password_session(app):
    browser = app.test_client()
    assert _login(browser, 'clerk', 'clerk-pass-1', remember=True).status_code == 302
    # Simulate a fresh browser session that only has the remember cookie.
    with browser.session_transaction() as sess:
        sess.clear()
    with app.app_context():
        u = User.query.filter_by(username='clerk').one()
        u.password_hash = generate_password_hash('clerk-pass-2')
        db.session.commit()
    assert browser.get('/').status_code == 302
    assert browser.get_cookie('remember_token') is None or \
        browser.get_cookie('remember_token').value == ''


def test_user_changing_own_password_stays_signed_in_on_that_browser(app):
    browser = app.test_client()
    assert _login(browser, 'clerk', 'clerk-pass-1').status_code == 302
    resp = browser.post('/change_password', data={'password': 'clerk-pass-3'})
    assert resp.status_code == 302
    assert browser.get('/').status_code == 200
    # The change really happened: the new password signs in, old one does not.
    assert _login(app.test_client(), 'clerk', 'clerk-pass-3').status_code == 302
    # ...but another browser on the old password is out.
    other = app.test_client()
    assert _login(other, 'clerk', 'clerk-pass-1').status_code != 302


def test_unchanged_password_keeps_session_alive(app):
    browser = app.test_client()
    assert _login(browser, 'clerk', 'clerk-pass-1').status_code == 302
    for _ in range(3):
        assert browser.get('/').status_code == 200
