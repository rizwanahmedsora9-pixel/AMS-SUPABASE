"""Entry-list screens order by permanent entry_seq DESC; ledgers stay chronological."""
from datetime import datetime, timedelta

import pytest
from flask import template_rendered
from app import create_app
from app.services.ledgers import client_movement_rows
from models import (
    Booking,
    Client,
    DirectSale,
    Entry,
    GRN,
    MaterialReturn,
    Payment,
    PendingBill,
    Supplier,
    SupplierPayment,
    db,
)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'order.db'))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health.json'))
    monkeypatch.setenv('SECRET_KEY', 'test')
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'OrderAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'order-test-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': tmp_path / 'instance',
                      'ENABLE_BACKGROUND_WORKERS': False, 'DAILY_BACKUP_SCHEDULER': False,
                      'SESSION_COOKIE_SECURE': False})
    web = app.test_client()
    assert web.post('/login', data={'username': 'OrderAdmin', 'password': 'order-test-password'}).status_code == 302
    with app.app_context():
        client = Client(name='Order Client', code='ORDER-1', category='General')
        supplier = Supplier(name='Order Supplier')
        db.session.add_all([client, supplier])
        db.session.flush()
        # Insert newest date first in a SINGLE commit (no per-row flush):
        # entry_seq must still increment cleanly 1..16 (KI-016 regression) and
        # conflict with date_posted so ordering regressions cannot hide.
        for i in range(16, 0, -1):
            dt = datetime(2026, 1, 1) + timedelta(days=i)
            db.session.add_all([
                Booking(client_name=client.name, date_posted=dt, amount=1, is_void=False),
                DirectSale(client_name=client.name, client_code=client.code, category='Cash', date_posted=dt, amount=1, is_void=False),
                GRN(supplier=supplier.name, supplier_id=supplier.id, date_posted=dt, is_void=False),
                MaterialReturn(client_name=client.name, date_posted=dt, is_void=False),
                Payment(client_name=client.name, client_id=client.id, date_posted=dt, amount=1, is_void=False),
                SupplierPayment(supplier_id=supplier.id, date_posted=dt, amount=1, is_void=False),
                PendingBill(client_name=client.name, client_code=client.code, created_at=dt.strftime('%Y-%m-%d %H:%M'), amount=1, is_void=False),
            ])
        db.session.commit()
    return app, web


def test_entry_seq_batched_commit_assigns_unique_series(desk):
    app, _web = desk
    with app.app_context():
        for model in (Booking, DirectSale, GRN, MaterialReturn, Payment, SupplierPayment, PendingBill):
            seqs = [r.entry_seq for r in model.query.order_by(model.id.asc()).all()]
            assert seqs == list(range(1, 17)), f'{model.__name__}: {seqs}'

        # Explicit entry_seq in the same flush bumps the high-water mark so the
        # following row never collides with it.
        client = Client.query.filter_by(code='ORDER-1').one()
        p_explicit = Payment(client_name=client.name, client_id=client.id, date_posted=datetime(2026, 2, 1), amount=1, is_void=False, entry_seq=25)
        p_auto = Payment(client_name=client.name, client_id=client.id, date_posted=datetime(2026, 2, 2), amount=1, is_void=False)
        db.session.add_all([p_explicit, p_auto])
        db.session.commit()
        assert (p_explicit.entry_seq, p_auto.entry_seq) == (25, 26)

        # A rolled-back flush must not leave stale high-water marks behind.
        p_bad = Payment(client_name=client.name, client_id=client.id, date_posted=datetime(2026, 2, 3), amount=1, is_void=False)
        db.session.add(p_bad)
        db.session.flush()
        assert p_bad.entry_seq == 27
        db.session.rollback()

        p_after = Payment(client_name=client.name, client_id=client.id, date_posted=datetime(2026, 2, 4), amount=1, is_void=False)
        db.session.add(p_after)
        db.session.commit()
        assert p_after.entry_seq == 27


@pytest.mark.parametrize('path,template,key,expected_len', [
    ('/bookings?per_page=10', 'bookings.html', 'bookings', 10),
    ('/direct_sales?per_page=10', 'direct_sales.html', 'sales', 10),
    ('/grn?per_page=25', 'grn_wizard.html', 'grns', 16),
    ('/material_returns?per_page=10', 'material_returns.html', 'returns', 10),
    ('/pending_bills', 'pending_bills.html', 'bills', 15),
    ('/payments?party=all&page_customer=1', 'payments.html', 'payments', 10),
    ('/payments?party=all&page_supplier=1', 'payments.html', 'supplier_payments', 10),
])
def test_entry_lists_order_by_entry_seq_desc(desk, path, template, key, expected_len):
    app, web = desk
    captured = {}
    def capture(sender, template, context, **kwargs):
        captured[template.name] = context
    with template_rendered.connected_to(capture, app):
        response = web.get(path)
    assert response.status_code == 200
    rows = captured[template][key]
    seqs = [row.entry_seq for row in rows]
    assert seqs == list(range(16, 16 - expected_len, -1))


def test_entry_lists_paginate_by_entry_seq_desc_and_nulls_last(desk):
    app, web = desk
    with app.app_context():
        client = Client.query.filter_by(code='ORDER-1').one()
        legacy = DirectSale(client_name=client.name, client_code=client.code, category='Cash', date_posted=datetime(2026, 3, 1), amount=1, is_void=False)
        db.session.add(legacy)
        db.session.flush()
        db.session.execute(db.text('UPDATE direct_sale SET entry_seq = NULL WHERE id = :id'), {'id': legacy.id})
        db.session.commit()
        legacy_id = legacy.id

    captured = {}
    def capture(sender, template, context, **kwargs):
        if template.name == 'direct_sales.html':
            captured['sales'] = [(s.entry_seq, s.id) for s in context['sales']]
    with template_rendered.connected_to(capture, app):
        assert web.get('/direct_sales?per_page=10&page=1').status_code == 200
        first = captured['sales'][:]
        assert web.get('/direct_sales?per_page=10&page=2').status_code == 200
        second = captured['sales'][:]
    assert [seq for seq, _ in first] == list(range(16, 6, -1))
    assert [seq for seq, _ in second] == [6, 5, 4, 3, 2, 1, None]
    assert second[-1] == (None, legacy_id)


def test_grn_list_and_edit_share_entry_seq_desc_order(desk):
    app, web = desk
    with app.app_context():
        grn_id = GRN.query.first().id
    captured = {}
    def capture(sender, template, context, **kwargs):
        if template.name == 'grn_wizard.html':
            captured['grns'] = [g.entry_seq for g in context['grns']]
    with template_rendered.connected_to(capture, app):
        r_list = web.get('/grn?per_page=25')
        list_seqs = captured['grns'][:]
        r_edit = web.get(f'/edit_grn/{grn_id}')
        edit_seqs = captured['grns'][:]
    assert r_list.status_code == 200 and r_edit.status_code == 200
    assert list_seqs == edit_seqs == list(range(16, 0, -1))
    assert b'<td colspan="13">' in r_list.data


def test_payments_and_empty_state_colspans(desk):
    app, web = desk
    r_pay = web.get('/payments?party=all&client=NO-SUCH-CLIENT')
    assert r_pay.status_code == 200
    assert b'<td class="ps-4">\n                    <td class="text-center"' not in r_pay.data
    assert b'colspan="8"' in r_pay.data

    r_bk = web.get('/bookings?client=NO-SUCH-CLIENT')
    assert r_bk.status_code == 200 and b'colspan="10"' in r_bk.data

    r_pb = web.get('/pending_bills?bill_no=NO-SUCH-BILL')
    assert r_pb.status_code == 200 and b'colspan="9"' in r_pb.data

    r_mr = web.get('/material_returns?client=NO-SUCH-CLIENT')
    assert r_mr.status_code == 200 and b'colspan="9"' in r_mr.data


@pytest.mark.parametrize('path,template', [
    ('/accounts/payments/clients', 'accounts/client_payments.html'),
    ('/accounts/payments/suppliers', 'accounts/supplier_payments.html'),
])
def test_account_payment_lists_sort_by_date(desk, path, template):
    app, web = desk
    captured = {}
    def capture(sender, template, context, **kwargs):
        captured[template.name] = context
    with template_rendered.connected_to(capture, app):
        response = web.get(path + '?from=2026-01-01&to=2026-02-28&per_page=10')
    assert response.status_code == 200
    dates = [row.date_posted for row in captured[template]['payments'].items]
    assert len(dates) == 10
    assert dates == sorted(dates)
    assert dates[0] == datetime(2026, 1, 2)


def test_material_and_tracking_lists_and_print_share_chronological_order(desk):
    app, web = desk
    with app.app_context():
        client = Client.query.filter_by(code='ORDER-1').one()
        client_id = client.id
        for day in (3, 1, 2):
            db.session.add(Entry(client=client.name, client_code=client.code, material='Cement',
                                 date=f'2026-01-0{day}', time='09:00:00', type='OUT', qty=1, is_void=False))
        # Same timestamp tie-break must stay deterministic by id ASC.
        db.session.add_all([
            Entry(client=client.name, client_code=client.code, material='Sand',
                  date='2026-01-02', time='09:00:00', type='OUT', qty=2, is_void=False),
        ])
        db.session.commit()
        movement_order = [(r['date'], r['material']) for r in client_movement_rows(client)]
        assert movement_order == [
            ('2026-01-01', 'Cement'),
            ('2026-01-02', 'Cement'),
            ('2026-01-02', 'Sand'),
            ('2026-01-03', 'Cement'),
        ]
    captured = {}
    def capture(sender, template, context, **kwargs):
        captured[template.name] = context
    with template_rendered.connected_to(capture, app):
        for url, template in [
            (f'/client_ledger/{client_id}', 'ledger.html'),
            ('/tracking?client=Order+Client&type=OUT', 'tracking.html'),
            ('/inventory/daily_transactions?date_from=2026-01-01&date_to=2026-01-03&client=Order+Client', 'daily_transactions.html'),
        ]:
            assert web.get(url).status_code == 200
            pairs = [(row.date, row.material) for row in captured[template]['entries'] if getattr(row, 'type', '') == 'OUT']
            assert pairs == movement_order
