"""History (/tracking) and Daily Breakdown must render when payment dates arrive as text.

Production report (E-dda219, E-176ae4): ``Payment.date_posted`` reached the
payment rows as a ``str`` and ``dt.strftime`` raised AttributeError, so the
page returned "Something went wrong".  These tests make the loaded value a
string, exactly as it arrives on that deployment.
"""
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

import pytest
from sqlalchemy import event

from app import create_app
from app.services.time_money import coerce_datetime
from models import Client, Entry, Payment, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'strdates.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'StrDateAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'strdate-admin-pw')
    application = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                              'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})
    # Simulate the deployment: Payment.date_posted is loaded as text.
    def _payment_date_as_text(target, _context, *_args):
        value = target.__dict__.get('date_posted')
        if isinstance(value, datetime):
            target.__dict__['date_posted'] = value.strftime('%Y-%m-%d %H:%M:%S.%f') + '+05:00'
    event.listen(Payment, 'load', _payment_date_as_text, insert=True)
    try:
        yield application
    finally:
        event.remove(Payment, 'load', _payment_date_as_text)


def _seed_and_login(app):
    day = (date.today() - timedelta(days=1)).isoformat()
    with app.app_context():
        db.session.add(Client(name='Ali Traders', code='TMPC-0001', is_active=True))
        db.session.add(Entry(date=day, time='14:30', type='OUT', qty=1, material='Cement',
                             client='Ali Traders', client_code='TMPC-0001',
                             nimbus_no='Direct Sale', is_void=False, bill_no='#5'))
        db.session.add(Payment(client_name='Ali Traders', amount=10,
                               date_posted=datetime(2026, 12, 25, 10, 30), method='Cash'))
        db.session.commit()
    client = app.test_client()
    assert client.post('/login', data={'username': 'StrDateAdmin',
                                       'password': 'strdate-admin-pw'}).status_code == 302
    return client, day


def test_tracking_renders_when_payment_dates_are_text(app):
    client, day = _seed_and_login(app)
    resp = client.get('/tracking?' + urlencode({'start_date': day, 'end_date': day}))
    assert resp.status_code == 200
    assert b'Ali Traders' in resp.data


def test_daily_breakdown_renders_when_payment_dates_are_text(app):
    client, day = _seed_and_login(app)
    resp = client.get('/inventory/daily_transactions?' + urlencode({'date_from': day, 'date_to': day}))
    assert resp.status_code == 200


@pytest.mark.parametrize('raw, expected', [
    (datetime(2026, 12, 25, 10, 30), datetime(2026, 12, 25, 10, 30)),
    ('2026-12-25 10:30:00', datetime(2026, 12, 25, 10, 30)),
    ('2026-12-25T10:30', datetime(2026, 12, 25, 10, 30)),
    ('2026-12-25 10:30:00.123456+05:00', datetime(2026, 12, 25, 10, 30, 0, 123456)),
    ('2026-12-25 10:30:00+05', datetime(2026, 12, 25, 10, 30)),
    ('2026-12-25', datetime(2026, 12, 25)),
    (date(2026, 12, 25), datetime(2026, 12, 25)),
])
def test_coerce_datetime_accepts_text_and_date_forms(raw, expected):
    assert coerce_datetime(raw) == expected


@pytest.mark.parametrize('raw', [None, '', '   ', 'not a date', 12345])
def test_coerce_datetime_returns_none_for_unusable_values(raw):
    assert coerce_datetime(raw) is None
