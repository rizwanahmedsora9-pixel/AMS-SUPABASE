"""History & Search (/tracking) must render for a date range with any filter.

Operator report: the History section showed "Something went wrong" after a
date range was applied.  Yesterday's entries stored with HH:MM times (edit
form) and every filter the Filter button can send must load without error.
"""
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

import pytest

from app import create_app
from models import Client, Entry, Material, Payment, db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'history.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'HistoryAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'history-admin-pw')
    return create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                       'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})


@pytest.mark.parametrize('stored_time', ['14:30:00', '14:30'])
def test_history_yesterday_range_with_every_filter_renders(app, stored_time):
    day = (date.today() - timedelta(days=1)).isoformat()
    with app.app_context():
        db.session.add(Client(name='Ali Traders', code='TMPC-0001',
                              category='Credit Customer', is_active=True))
        db.session.add(Material(code='MAT-CEM', name='Cement'))
        db.session.add(Entry(date=day, time=stored_time, type='OUT', qty=1, material='Cement',
                             client='Ali Traders', client_code='TMPC-0001',
                             client_category='Credit Customer', nimbus_no='Direct Sale',
                             is_void=False, bill_no='#5', auto_bill_no='INV-1'))
        db.session.add(Payment(client_name='Ali Traders', amount=10,
                               date_posted=datetime(2026, 12, 25, 10, 0), method='Cash'))
        db.session.commit()
    client = app.test_client()
    assert client.post('/login', data={'username': 'HistoryAdmin',
                                       'password': 'history-admin-pw'}).status_code == 302
    filters = [
        {}, {'category': 'Credit Customer'}, {'category': 'Cash'}, {'material': 'Cement'},
        {'client': 'Ali Traders'}, {'bill_no': '5'}, {'type': 'PAYMENT'},
        {'has_bill': '1'}, {'has_bill': '0'},
        {'category': 'Credit Customer', 'material': 'Cement', 'type': 'OUT', 'has_bill': '1'},
    ]
    for extra in filters:
        query = {'start_date': day, 'end_date': day, **extra}
        resp = client.get('/tracking?' + urlencode(query))
        assert resp.status_code == 200, (extra, resp.status_code)
