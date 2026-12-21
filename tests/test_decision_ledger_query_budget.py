"""Decision Ledger query budget — the page must not scale with client count.

The pre-batch implementation ran ~10 queries **per client** (three separate
``bookings_q.all()`` fetches among them): on the operator's remote
PostgreSQL a roster of any size took minutes to render.  The batched
``_client_snapshots`` serves the whole roster with a fixed number of grouped
queries, so this test pins the contract — adding clients must not add
queries, and the whole page must stay inside a small absolute budget.
"""
from collections import Counter
from datetime import datetime

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app import create_app
from models import Booking, Client, Payment, db


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'decision-budget.db'))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health_snapshot.json'))
    monkeypatch.setenv('SECRET_KEY', 'isolated-decision-budget-test')
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'DecisionBudgetAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'decision-budget-test-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': tmp_path / 'instance',
                      'ENABLE_BACKGROUND_WORKERS': False, 'DAILY_BACKUP_SCHEDULER': False,
                      'SESSION_COOKIE_SECURE': False})
    assert not app.config.get('AMS_BOOTSTRAP_ERROR')
    web = app.test_client()
    assert web.post('/login', data={'username': 'DecisionBudgetAdmin',
                                    'password': 'decision-budget-test-password'}).status_code == 302
    return app, web


def _seed_clients(app, start, count):
    with app.app_context():
        for i in range(start, start + count):
            name = f'Budget Client {i}'
            db.session.add(Client(name=name, code=f'BUD{i}', is_active=True))
            db.session.add(Booking(client_name=name, amount=1000 + i,
                                   paid_amount=100 + i, discount=5,
                                   date_posted=datetime.now(), is_void=False))
            db.session.add(Payment(client_name=name, amount=50 + i,
                                   date_posted=datetime.now(), is_void=False))
        db.session.commit()


def _measure_queries(web, path):
    statements = []

    def _before(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(Engine, 'before_cursor_execute', _before)
    try:
        resp = web.get(path)
    finally:
        event.remove(Engine, 'before_cursor_execute', _before)
    assert resp.status_code == 200, resp.status_code
    return statements


def test_query_count_does_not_scale_with_roster(desk):
    app, web = desk
    _seed_clients(app, start=0, count=3)
    _measure_queries(web, '/decision_ledger')  # warm-up (caches, first-touch work)
    small = Counter(_measure_queries(web, '/decision_ledger'))

    _seed_clients(app, start=3, count=12)      # roster grows 3 -> 15 clients
    large = Counter(_measure_queries(web, '/decision_ledger'))

    # A fixed-cost batch: +12 clients must not mean +120 queries (the old
    # per-client implementation would grow by ~10 per client here).
    growth = sum((large - small).values()) - sum((small - large).values())
    assert growth <= 10, (
        f'query count grew with roster: {sum(small.values())} -> '
        f'{sum(large.values())}; new statements: '
        f'{list((large - small).elements())[:5]}')
    # Absolute budget for the entire page (auth, roster, batches, rendering).
    total = sum(large.values())
    assert total < 100, f'decision ledger page issued {total} queries'
