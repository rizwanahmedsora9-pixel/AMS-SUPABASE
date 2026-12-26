"""Daily Breakdown must not 500 when entry times are stored as HH:MM.

Operator report: setting the date range to yesterday showed "Something went
wrong".  The edit form stores an HTML time input as HH:MM, but the row sort
only accepted HH:MM:SS.
"""
from datetime import date, timedelta

import pytest

from app import create_app
from blueprints.inventory.daily import _row_sort_datetime
from models import Entry, db
from types import SimpleNamespace


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'daily.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'DailyAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'daily-admin-pw')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})


def _yesterday_page(app, time_value):
    day = (date.today() - timedelta(days=1)).isoformat()
    with app.app_context():
        db.session.add(Entry(date=day, time=time_value, type='OUT', qty=1, material='Cement',
                             client='Ali', nimbus_no='Direct Sale', is_void=False))
        db.session.commit()
    client = app.test_client()
    assert client.post('/login', data={'username': 'DailyAdmin',
                                       'password': 'daily-admin-pw'}).status_code == 302
    return client.get(f'/inventory/daily_transactions?date_from={day}&date_to={day}')


@pytest.mark.parametrize('stored_time', ['14:30:00', '14:30'])
def test_yesterday_range_renders_for_both_time_formats(app, stored_time):
    assert _yesterday_page(app, stored_time).status_code == 200


def test_sort_key_orders_mixed_formats_and_never_raises():
    rows = [
        SimpleNamespace(date='2026-12-25', time='14:30'),
        SimpleNamespace(date='2026-12-25', time='09:05:00'),
        SimpleNamespace(date='2026-12-25', time='garbage'),
        SimpleNamespace(date='2026-12-25', time=''),
    ]
    ordered = sorted(rows, key=_row_sort_datetime)
    # Unparseable/blank times tie at the minimum and sort first; the rest are chronological.
    assert {r.time for r in ordered[:2]} == {'', 'garbage'}
    assert [r.time for r in ordered[2:]] == ['09:05:00', '14:30']
