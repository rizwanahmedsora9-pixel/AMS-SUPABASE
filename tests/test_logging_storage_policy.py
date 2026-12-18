"""Regression coverage to run during the verification phase."""
import pytest

from app import create_app
from models import AuditLog, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('AMS_CAPTURE_PAGE_VIEWS', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'app.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'Manager')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'storage-test-password')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only', 'ENABLE_BACKGROUND_WORKERS': False})


def login(client):
    assert client.post('/login', data={'username': 'Manager', 'password': 'storage-test-password'}).status_code == 302


def test_successful_heartbeat_has_no_generic_audit_row(app, monkeypatch):
    from app.services import presence
    client = app.test_client()
    login(client)
    beats = []
    monkeypatch.setattr(presence, 'record_heartbeat', lambda user, **kwargs: beats.append(user.id) or True)
    with app.app_context():
        before = AuditLog.query.count()
    for _ in range(3):
        assert client.post('/api/activity/heartbeat', json={'visible': True}).status_code == 200
    assert len(beats) == 3
    with app.app_context():
        assert AuditLog.query.count() == before


def test_business_post_still_reaches_generic_audit(app, monkeypatch):
    import utils.audit
    captured = []
    client = app.test_client()
    login(client)
    monkeypatch.setattr(utils.audit, 'audit_log', lambda user, action, *args: captured.append(action))
    client.post('/update_settings', data={})
    assert any(action.endswith('update_settings') for action in captured)


def test_page_views_off_by_default_and_explicitly_opt_in(app, monkeypatch):
    from app.services import activity_capture
    events = []
    client = app.test_client()
    login(client)
    monkeypatch.setattr(activity_capture, 'log_page_view', lambda **kwargs: events.append(kwargs))
    assert client.get('/settings').status_code == 200
    assert not events
    app.config['ACTIVITY_PAGE_VIEW_LOGGING'] = True
    assert client.get('/settings').status_code == 200
    assert len(events) == 1
