"""An existing administrator may create an absent named Admin account."""
import pytest
from werkzeug.security import check_password_hash

from app import create_app
from models import User, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'test.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'Manager')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'manager-test-password')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})


def login(client):
    assert client.post('/login', data={'username': 'Manager', 'password': 'manager-test-password'}).status_code == 302


def test_admin_can_create_named_admin_without_existing_account(app):
    client = app.test_client()
    login(client)
    response = client.post('/add_user', data={'username': ' Admin ', 'password': 'test-new-password', 'role': 'user'}, follow_redirects=True)
    assert b'test-new-password' not in response.data
    assert b'User created' in response.data
    with app.app_context():
        user = User.query.filter_by(username='Admin').one()
        assert user.role == 'admin'
        assert check_password_hash(user.password_hash, 'test-new-password')
        assert user.password_plain is None
    client.post('/add_user', data={'username': 'aDmIn', 'password': 'other-password', 'role': 'admin'})
    with app.app_context():
        users = User.query.filter(db.func.lower(db.func.trim(User.username)) == 'admin').all()
        assert len(users) == 1
        assert check_password_hash(users[0].password_hash, 'test-new-password')


def test_admin_requires_password_and_root_remains_reserved(app):
    client = app.test_client()
    login(client)
    client.post('/add_user', data={'username': 'Admin', 'password': '', 'role': 'admin'})
    client.post('/add_user', data={'username': 'ROOT', 'password': 'test-password', 'role': 'admin'})
    with app.app_context():
        assert not User.query.filter(db.func.lower(User.username).in_(['admin', 'root'])).first()


def test_non_admin_cannot_create_admin(app):
    with app.app_context():
        from werkzeug.security import generate_password_hash
        user = User(username='Normal', password_hash=generate_password_hash('normal-password'), role='user', status='active')
        db.session.add(user)
        db.session.commit()
    client = app.test_client()
    assert client.post('/login', data={'username': 'Normal', 'password': 'normal-password'}).status_code == 302
    client.post('/add_user', data={'username': 'Admin', 'password': 'test-password', 'role': 'admin'})
    with app.app_context():
        assert not User.query.filter(db.func.lower(User.username) == 'admin').first()
