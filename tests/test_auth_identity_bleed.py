"""Cross-identity bleed: two users, two browsers, remember-me, A->B->A.

Operator report: "login systems not ok, bleeds". This file proves or
disproves every path where one identity could leak into another on a
shared shop-floor PC:

1. A and B in *separate* browser clients (separate cookie jars) never
   see each other's identity, even with remember-me on.
2. Same browser: A logs out completely, B signs in — B must never carry
   A's role, user id, or remember cookie (and vice versa on the way back).
3. A remember-me cookie from A must not authenticate B (and must be gone
   after A's logout).
4. Manual-Supabase user rows: NULL status / NULL role / duplicate
   usernames must behave predictably at login (fail closed, not bleed).
"""
import pytest

from app import create_app
from models import User, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'bleed.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'bleed-tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'BleedAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'bleed-admin-password')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})


def _seed(app):
    with app.app_context():
        db.session.add(User(username='Alice', password_hash=None,
                            password_plain='alice-pw', role='admin',
                            status='active'))
        db.session.add(User(username='Bob', password_hash=None,
                            password_plain='bob-pw', role='user',
                            status='active'))
        # Duplicate username (no UNIQUE constraint in the schema): login
        # verifies against every matching row, oldest first.
        db.session.add(User(username='Twin', password_hash=None,
                            password_plain='old-twin-pw', role='user',
                            status='active'))
        db.session.add(User(username='Twin', password_hash=None,
                            password_plain='new-twin-pw', role='admin',
                            status='active'))
        db.session.commit()
        # Rows shaped like a manual Supabase table-editor insert: raw SQL
        # bypasses the ORM, so the model defaults (status='active',
        # role='user') never fire — status/role really are NULL, exactly
        # like a row typed into the Supabase table editor.
        from sqlalchemy import text
        db.session.execute(text(
            "INSERT INTO \"user\" (username, password_plain) "
            "VALUES ('ManualNoStatus', 'manual-pw')"))
        db.session.execute(text(
            "INSERT INTO \"user\" (username, password_plain, status) "
            "VALUES ('NoRole', 'norole-pw', 'active')"))
        db.session.commit()


def _login(client, username, password, remember=False):
    data = {'username': username, 'password': password}
    if remember:
        data['remember_me'] = '1'
    return client.post('/login', data=data)


def _identity(client):
    with client.session_transaction() as sess:
        return sess.get('_user_id'), sess.get('role')


def test_two_browsers_never_share_identity(app):
    """A in browser 1 (remember on), B in browser 2: isolated cookie jars,
    isolated sessions — neither may see the other's id or role."""
    _seed(app)
    browser_a = app.test_client()
    browser_b = app.test_client()

    assert _login(browser_a, 'Alice', 'alice-pw', remember=True).status_code == 302
    assert _login(browser_b, 'Bob', 'bob-pw').status_code == 302

    assert _identity(browser_a)[0] != _identity(browser_b)[0]
    assert _identity(browser_a)[1] == 'admin'
    assert _identity(browser_b)[1] == 'user'

    # B hitting a page must render B, not Alice.
    resp = browser_b.get('/settings', follow_redirects=True)
    assert resp.status_code == 200
    assert b'Bob' in resp.data or b'bob' in resp.data.lower()

    # A's remember cookie lives only in browser A's jar.
    assert browser_a.get_cookie('remember_token') is not None
    assert browser_b.get_cookie('remember_token') is None


def test_same_browser_a_to_b_to_a_leaves_no_residue(app):
    """The owed Q13 sequence, end to end: A in, A out, B in, B out, A in.
    After every hop the session must carry only the current identity."""
    _seed(app)
    web = app.test_client()

    assert _login(web, 'Alice', 'alice-pw', remember=True).status_code == 302
    uid_a, role_a = _identity(web)
    assert (uid_a, role_a) != (None, None)

    assert web.post('/logout').status_code == 302
    uid, role = _identity(web)
    assert uid is None and role is None
    assert web.get_cookie('remember_token') is None

    assert _login(web, 'Bob', 'bob-pw').status_code == 302
    uid_b, role_b = _identity(web)
    assert uid_b != uid_a, 'B inherited A\'s user id — session bleed'
    assert role_b == 'user' and role_a == 'admin'
    assert web.get_cookie('remember_token') is None, \
        'A\'s remember cookie survived into B\'s login'

    assert web.post('/logout').status_code == 302
    assert _login(web, 'Alice', 'alice-pw', remember=True).status_code == 302
    uid_a2, role_a2 = _identity(web)
    assert uid_a2 == uid_a and role_a2 == 'admin'


def test_wrong_password_after_logout_never_restores_previous_user(app):
    """A logs out; a wrong-password attempt must leave the browser signed
    out — not quietly re-authenticated as A (the original bleed report)."""
    _seed(app)
    web = app.test_client()
    assert _login(web, 'Alice', 'alice-pw', remember=True).status_code == 302
    assert web.post('/logout').status_code == 302

    resp = _login(web, 'Alice', 'definitely-wrong')
    assert resp.status_code != 302, 'wrong password authenticated!'
    uid, _role = _identity(web)
    assert uid is None, 'previous identity restored after logout by a failed login'


def test_manual_row_without_status_fails_closed(app):
    """A Supabase-inserted user with NULL status must be refused with the
    suspended message — not granted access, not crashed into a 500."""
    _seed(app)
    web = app.test_client()
    resp = _login(web, 'ManualNoStatus', 'manual-pw')
    assert resp.status_code != 302, 'NULL-status user authenticated'
    uid, _ = _identity(web)
    assert uid is None


def test_duplicate_username_authenticates_against_any_twin_row(app):
    """No UNIQUE constraint exists on username (the operator's users-table
    problem): the typed password is verified against EVERY matching row,
    oldest first — so a password set on *either* twin works, and each
    login resolves to the row whose password matched (its own role)."""
    _seed(app)
    web = app.test_client()
    # Oldest twin's password authenticates and resolves to the oldest row.
    assert _login(web, 'Twin', 'old-twin-pw').status_code == 302
    _uid, role = _identity(web)
    assert role == 'user', 'oldest-twin login did not resolve to its row'
    assert web.post('/logout').status_code == 302
    # Newest twin's password must ALSO authenticate (it used to be
    # silently rejected — the "password I set doesn't work" report).
    assert _login(web, 'Twin', 'new-twin-pw').status_code == 302
    _uid2, role2 = _identity(web)
    assert role2 == 'admin', 'newest-twin login did not resolve to its row'
    # And a password that matches no twin still fails.
    assert web.post('/logout').status_code == 302
    resp = _login(web, 'Twin', 'no-such-password')
    assert resp.status_code != 302, 'wrong password authenticated'


def test_null_role_login_still_authenticates_but_without_admin(app):
    """NULL role (manual Supabase insert, raw SQL in _seed) must not crash
    the login path or grant admin: session role stays falsy and the
    admin-only settings guard refuses (302) while an admin gets 200."""
    _seed(app)
    web = app.test_client()
    assert _login(web, 'NoRole', 'norole-pw').status_code == 302
    _uid, role = _identity(web)
    assert not role, 'NULL role became a truthy role'
    resp = web.get('/settings')
    assert resp.status_code == 302, \
        'NULL-role user passed the admin settings guard'

    # The admin control case: the same route must open for role='admin'.
    admin = app.test_client()
    assert _login(admin, 'Alice', 'alice-pw').status_code == 302
    assert admin.get('/settings').status_code == 200


def test_logout_closes_presence_row(app):
    """The visible bleed: after logout the activity_session row must have
    ended_at set — otherwise live_sessions() keeps it forever and the
    Users tab shows the signed-out user as a session forever."""
    _seed(app)
    web = app.test_client()
    assert _login(web, 'Alice', 'alice-pw').status_code == 302
    with web.session_transaction() as sess:
        sid = sess.get('ams_sid')
    assert sid, 'login did not record ams_sid'

    from models.activity import ActivitySession
    with app.app_context():
        row = ActivitySession.query.filter_by(activity_sid=sid).first()
        assert row is not None, 'login did not create a presence row'
        assert row.ended_at is None, 'presence row closed before logout'

    assert web.post('/logout').status_code == 302

    with app.app_context():
        row = ActivitySession.query.filter_by(activity_sid=sid).first()
        assert row is not None, 'presence row vanished'
        assert row.ended_at is not None, \
            'presence row still open after logout — Users tab bleed'


def test_no_remember_login_clears_stale_remember_cookie(app):
    """A's remember cookie must not survive B's no-remember sign-in.

    Reachable edge: A's session expired (or A never logged out properly)
    while a logout `_remember='clear'` marker suppressed the cookie
    auto-load — so B reaches the login form with A's still-valid cookie in
    the jar. Without the CHG-0084 re-arm, session.clear() at B's login
    wipes the marker and A's cookie silently resurrects A as soon as B's
    session lapses."""
    _seed(app)
    web = app.test_client()
    assert _login(web, 'Alice', 'alice-pw', remember=True).status_code == 302
    assert web.get_cookie('remember_token') is not None

    # A's session is gone, but the cookie-deletion was lost: only the
    # session marker remains (flask-login skips cookie auto-load while
    # `_remember == 'clear'`, which is why B can reach the form at all).
    web.delete_cookie('ams_session')
    with web.session_transaction() as sess:
        sess.clear()
        sess['_remember'] = 'clear'
    assert web.get_cookie('remember_token') is not None

    assert _login(web, 'Bob', 'bob-pw').status_code == 302
    uid_b, role_b = _identity(web)
    assert uid_b is not None and role_b == 'user', 'B did not sign in'
    assert web.get_cookie('remember_token') is None, \
        'stale remember cookie survived a no-remember login'

    # Prove the resurrection is really blocked: let B's session lapse the
    # same way — the browser must come back anonymous, not as Alice.
    # (`/` is public, so the proof is the loaded identity, not the status.)
    web.delete_cookie('ams_session')
    web.get('/')
    uid, _role = _identity(web)
    assert uid is None, 'stale cookie auto-resurrected the previous identity'


def test_startup_warning_flags_manual_insert_problems(app, caplog):
    """Detect-only startup warning (CHG-0084): duplicate usernames, NULL
    status/role rows must be logged — never block, never write."""
    _seed(app)
    import logging as _logging
    from app.services import startup_database_check as sdc
    # The once-per-process flag may have been set by an earlier test.
    if getattr(sdc.warn_user_table_problems, '_done', False):
        del sdc.warn_user_table_problems._done
    with app.app_context(), caplog.at_level(
            _logging.WARNING, logger='app.services.startup_database_check'):
        sdc.warn_user_table_problems()   # read-only: must not raise
    text = ' '.join(record.getMessage() for record in caplog.records)
    # The duplicate query groups on lower(trim(username)) → 'twin×2'.
    assert 'duplicate username' in text and 'twin×2' in text, \
        'duplicate usernames not flagged'
    assert 'NULL/empty status' in text, 'NULL-status row not flagged'
    assert 'NULL/empty role' in text, 'NULL-role row not flagged'
