from datetime import datetime
from importlib import import_module
from types import SimpleNamespace

import pytest

from app import create_app
from app.blueprints.system.settings import _format_audit_timestamp


@pytest.mark.parametrize('value, expected', [
    (datetime(2026, 12, 18, 18, 21), '12-18 18:21'),
    ('2026-12-18 18:21:34', '12-18 18:21'),
    ('2026-12-18T18:21:34+05:00', '12-18 18:21'),
    ('2026-12-18T18:21:34Z', '12-18 18:21'),
    (None, ''), ('unknown date', 'unknown date'),
])
def test_format_audit_timestamp(value, expected):
    assert _format_audit_timestamp(value) == expected


def test_settings_renders_audit_timestamp_returned_as_text(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'main.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'Manager')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'test-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                      'SECRET_KEY': 'test-secret', 'ENABLE_BACKGROUND_WORKERS': False})
    client = app.test_client()
    assert client.post('/login', data={'username': 'Manager', 'password': 'test-password'}).status_code == 302
    route = import_module('app.blueprints.system.settings')
    audit = SimpleNamespace(timestamp='2026-12-18 18:21:34', username='Manager', action='test')
    query = SimpleNamespace(order_by=lambda *args: SimpleNamespace(limit=lambda *args: SimpleNamespace(all=lambda: [audit])))
    monkeypatch.setattr(route, 'AuditLog', SimpleNamespace(timestamp=SimpleNamespace(desc=lambda: None), query=query))
    response = client.get('/settings')
    assert response.status_code == 200
    assert b'12-18 18:21' in response.data
