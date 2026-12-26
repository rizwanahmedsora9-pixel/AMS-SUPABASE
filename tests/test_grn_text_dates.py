"""GRN page must render when GRN dates arrive as text.

Production report (E-4ce89a): GET /grn raised UndefinedError because
``grn.date_posted.strftime`` ran on a ``str``.  The simulation below loads the
GRN date columns as text, exactly as the deployment does, before the app is
built.  The app's date normaliser must then turn them back into dates.
"""
from datetime import date, datetime
from sqlalchemy import event

import pytest

from app import create_app
from models import GRN, db


def _stringify_grn_dates(target, _context, *_args):
    for key in ('date_posted', 'bill_date', 'due_date'):
        value = target.__dict__.get(key)
        if isinstance(value, datetime):
            target.__dict__[key] = value.strftime('%Y-%m-%d %H:%M:%S.%f') + '+05:00'
        elif isinstance(value, date):
            target.__dict__[key] = value.isoformat()


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'grn_text.db'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'GrnTextAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'grn-text-admin-pw')
    # insert=True puts the text simulation ahead of any normaliser that an
    # earlier test may already have attached, so the simulated text is what
    # the normaliser receives.
    event.listen(GRN, 'load', _stringify_grn_dates, insert=True)
    event.listen(GRN, 'refresh', _stringify_grn_dates, insert=True)
    try:
        application = create_app({'TESTING': True, 'INSTANCE_PATH': str(tmp_path / 'instance'),
                                  'SECRET_KEY': 'test-only-secret', 'ENABLE_BACKGROUND_WORKERS': False})
        yield application
    finally:
        event.remove(GRN, 'load', _stringify_grn_dates)
        event.remove(GRN, 'refresh', _stringify_grn_dates)


def test_grn_page_renders_when_grn_dates_are_text(app):
    with app.app_context():
        db.session.add(GRN(supplier='Acme Cement', manual_bill_no='GRN-900',
                           date_posted=datetime(2026, 12, 25, 10, 30),
                           bill_date=date(2026, 12, 24), due_date=date(2027, 1, 10)))
        db.session.commit()
    client = app.test_client()
    assert client.post('/login', data={'username': 'GrnTextAdmin',
                                       'password': 'grn-text-admin-pw'}).status_code == 302
    resp = client.get('/grn')
    assert resp.status_code == 200
    assert b'Acme Cement' in resp.data
