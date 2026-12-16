"""Editing account payments must never reset or drift their creation timestamp."""
from datetime import datetime, timedelta

import pytest

from app import create_app
from app.services.driver_payments import save_driver_payment
from app.services.grn_payments import save_grn_payment
from app.services.payments_crud import save_client_payment, save_supplier_payment
from app.services.time_money import pk_now, pk_today, resolve_edited_posted_datetime
from models import (
    Account,
    AccountTransaction,
    CashDayLock,
    Client,
    DeliveryPerson,
    GRN,
    GRNItem,
    Payment,
    Supplier,
    SupplierPayment,
    db,
)
from utils.money import to_minor


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'pay_time.db'))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health.json'))
    monkeypatch.setenv('SECRET_KEY', 'test-secret')
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'PayTimeAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'paytime-test-password')
    app = create_app({
        'TESTING': True,
        'INSTANCE_PATH': tmp_path / 'instance',
        'ENABLE_BACKGROUND_WORKERS': False,
        'DAILY_BACKUP_SCHEDULER': False,
        'SESSION_COOKIE_SECURE': False,
    })
    web = app.test_client()
    assert web.post('/login', data={
        'username': 'PayTimeAdmin',
        'password': 'paytime-test-password',
    }).status_code == 302
    with app.app_context():
        cash = Account(
            name='Main Cash',
            type='cash',
            category='cash',
            account_type='company',
            source_category='Cash',
            balance=100000.0,
            balance_minor=to_minor(100000.0),
            is_active=True,
        )
        client = Client(name='Time Client', code='TC-1', category='General', is_active=True)
        supplier = Supplier(name='Time Supplier', is_active=True)
        driver = DeliveryPerson(name='Time Driver', is_active=True)
        db.session.add_all([cash, client, supplier, driver])
        db.session.commit()
        ids = {
            'cash_id': cash.id,
            'client_id': client.id,
            'client_code': client.code,
            'client_name': client.name,
            'supplier_id': supplier.id,
            'driver_id': driver.id,
        }
    return app, web, ids


def _linked_tx(kind, src_id):
    return (
        AccountTransaction.query
        .filter_by(source_type=kind, source_id=src_id, is_void=False)
        .order_by(AccountTransaction.id.desc())
        .first()
    )


def test_resolve_edited_posted_datetime_edge_cases():
    existing = datetime(2026, 12, 10, 14, 35, 47, 123456)
    today = pk_today()
    existing_today = datetime(today.year, today.month, today.day, 8, 12, 33, 654321)

    assert resolve_edited_posted_datetime(None, existing) == existing
    assert resolve_edited_posted_datetime('', existing) == existing
    assert resolve_edited_posted_datetime('   ', existing) == existing
    assert resolve_edited_posted_datetime('2026-12-10', existing) == existing
    assert resolve_edited_posted_datetime(today.strftime('%Y-%m-%d'), existing_today) == existing_today
    assert resolve_edited_posted_datetime('2026-12-09', existing) == datetime(2026, 12, 9, 14, 35, 47, 123456)
    assert resolve_edited_posted_datetime('2026-12-10T14:35', existing) == existing
    assert resolve_edited_posted_datetime('2026-12-10T14:35:00', existing) == existing
    assert resolve_edited_posted_datetime('2026-12-10T16:20', existing) == datetime(2026, 12, 10, 16, 20, 0)
    assert resolve_edited_posted_datetime('not-a-date', existing) == existing
    assert resolve_edited_posted_datetime(existing, existing) == existing


def test_client_payment_edit_preserves_time_via_api_and_date_only(desk):
    app, web, ids = desk
    past_dt = datetime(2026, 12, 10, 14, 35, 47)

    with app.app_context():
        p, created = save_client_payment(
            client_code=ids['client_code'],
            client_name=ids['client_name'],
            amount=500,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=past_dt.strftime('%Y-%m-%dT%H:%M:%S'),
            note='initial',
        )
        db.session.commit()
        payment_id = p.id

    # Shared modal HTML uses datetime-local, and JSON payload includes HH:MM.
    page = web.get('/accounts/payments/clients?from=2026-12-01&to=2026-12-31')
    assert page.status_code == 200
    assert b'type="datetime-local" name="date" id="cpDate"' in page.data

    data_resp = web.get(f'/accounts/payments/clients/{payment_id}/data')
    assert data_resp.status_code == 200
    payload = data_resp.get_json()
    assert payload['date'] == '2026-12-10T14:35'

    # Round-tripping the modal's unchanged datetime-local keeps exact seconds.
    resp = web.post('/accounts/payments/clients/save', data={
        'payment_id': str(payment_id),
        'revision': str(payload['revision']),
        'client_code': payload['client_code'],
        'client_name': payload['client_name'],
        'payment_type': payload['payment_type'],
        'amount': str(payload['amount']),
        'discount': '0',
        'method': payload['method'],
        'payment_account_id': str(payload['payment_account_id']),
        'date': payload['date'],
        'note': 'updated note',
    })
    assert resp.status_code == 302
    with app.app_context():
        p = db.session.get(Payment, payment_id)
        tx = _linked_tx('Payment', payment_id)
        assert p.date_posted == past_dt
        assert tx is not None and tx.date_posted == past_dt
        rev = p.revision

    # Submitting a legacy date-only string must also keep 14:35:47 (not 00:00:00).
    resp = web.post('/accounts/payments/clients/save', data={
        'payment_id': str(payment_id),
        'revision': str(rev),
        'client_code': ids['client_code'],
        'client_name': ids['client_name'],
        'payment_type': 'Receipt',
        'amount': '750.00',
        'discount': '0',
        'method': 'Cash',
        'payment_account_id': str(ids['cash_id']),
        'date': '2026-12-10',
        'note': 'amount changed from date-only form',
    })
    assert resp.status_code == 302
    with app.app_context():
        p = db.session.get(Payment, payment_id)
        tx = _linked_tx('Payment', payment_id)
        assert p.date_posted == past_dt
        assert tx is not None and tx.date_posted == past_dt
        assert tx.amount == 750.0
        rev = p.revision

    # Explicit date+time change still works.
    new_dt = datetime(2026, 12, 11, 9, 20, 0)
    resp = web.post('/accounts/payments/clients/save', data={
        'payment_id': str(payment_id),
        'revision': str(rev),
        'client_code': ids['client_code'],
        'client_name': ids['client_name'],
        'payment_type': 'Receipt',
        'amount': '750.00',
        'discount': '0',
        'method': 'Cash',
        'payment_account_id': str(ids['cash_id']),
        'date': new_dt.strftime('%Y-%m-%dT%H:%M'),
        'note': 'explicitly moved',
    })
    assert resp.status_code == 302
    with app.app_context():
        p = db.session.get(Payment, payment_id)
        tx = _linked_tx('Payment', payment_id)
        assert p.date_posted == new_dt
        assert tx is not None and tx.date_posted == new_dt


def test_client_payment_today_date_only_edit_and_day_lock_note_edit(desk):
    app, web, ids = desk
    now = pk_now()
    # Earlier today (or 1 minute earlier if right after midnight).
    earlier_today = now - timedelta(minutes=2) if (now.hour > 0 or now.minute >= 2) else now.replace(second=0, microsecond=0)
    locked_dt = datetime(2026, 11, 5, 11, 42, 19)

    with app.app_context():
        p_today, _ = save_client_payment(
            client_code=ids['client_code'],
            client_name=ids['client_name'],
            amount=300,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=earlier_today.strftime('%Y-%m-%dT%H:%M:%S'),
            note='today',
        )
        p_locked, _ = save_client_payment(
            client_code=ids['client_code'],
            client_name=ids['client_name'],
            amount=400,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=locked_dt.strftime('%Y-%m-%dT%H:%M:%S'),
            note='locked day',
        )
        db.session.add(CashDayLock(lock_date=locked_dt.date(), total_expected=0, total_counted=0, difference=0))
        db.session.commit()
        today_id, locked_id = p_today.id, p_locked.id

    with app.app_context():
        save_client_payment(
            payment_id=today_id,
            client_code=ids['client_code'],
            client_name=ids['client_name'],
            amount=300,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=earlier_today.strftime('%Y-%m-%d'),
            note='edited today note',
        )
        # Note-only edit inside a locked day must NOT fail as a date change.
        save_client_payment(
            payment_id=locked_id,
            client_code=ids['client_code'],
            client_name=ids['client_name'],
            amount=400,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=locked_dt.strftime('%Y-%m-%d'),
            note='edited locked note',
        )
        db.session.commit()
        assert db.session.get(Payment, today_id).date_posted == earlier_today.replace(microsecond=0)
        assert db.session.get(Payment, locked_id).date_posted == locked_dt
        assert _linked_tx('Payment', locked_id).date_posted == locked_dt


def test_supplier_payment_edit_preserves_time_via_api_and_date_only(desk):
    app, web, ids = desk
    past_dt = datetime(2026, 12, 8, 17, 5, 29)

    with app.app_context():
        sp, _ = save_supplier_payment(
            supplier_id=ids['supplier_id'],
            amount=1200,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=past_dt.strftime('%Y-%m-%dT%H:%M:%S'),
            note='initial supplier',
        )
        db.session.commit()
        sp_id = sp.id

    page = web.get('/accounts/payments/suppliers?from=2026-12-01&to=2026-12-31')
    assert page.status_code == 200
    assert b'type="datetime-local" name="date" id="spDate"' in page.data

    data_resp = web.get(f'/accounts/payments/suppliers/{sp_id}/data')
    assert data_resp.status_code == 200
    payload = data_resp.get_json()
    assert payload['date'] == '2026-12-08T17:05'

    # Unchanged datetime-local round-trip keeps exact seconds.
    resp = web.post('/accounts/payments/suppliers/save', data={
        'payment_id': str(sp_id),
        'revision': str(payload['revision']),
        'supplier_id': str(payload['supplier_id']),
        'amount': str(payload['amount']),
        'method': payload['method'],
        'payment_account_id': str(payload['payment_account_id']),
        'date': payload['date'],
        'note': 'updated supplier note',
    })
    assert resp.status_code == 302
    with app.app_context():
        sp = db.session.get(SupplierPayment, sp_id)
        tx = _linked_tx('SupplierPayment', sp_id)
        assert sp.date_posted == past_dt
        assert tx is not None and tx.date_posted == past_dt
        rev = sp.revision

    # Legacy date-only edit with changed amount keeps 17:05:29 on payment & recreated tx.
    resp = web.post('/accounts/payments/suppliers/save', data={
        'payment_id': str(sp_id),
        'revision': str(rev),
        'supplier_id': str(ids['supplier_id']),
        'amount': '1500.00',
        'method': 'Cash',
        'payment_account_id': str(ids['cash_id']),
        'date': '2026-12-08',
        'note': 'supplier amount changed',
    })
    assert resp.status_code == 302
    with app.app_context():
        sp = db.session.get(SupplierPayment, sp_id)
        tx = _linked_tx('SupplierPayment', sp_id)
        assert sp.date_posted == past_dt
        assert tx is not None and tx.date_posted == past_dt
        assert tx.amount == 1500.0


def test_driver_grn_and_account_tx_edit_preserve_time(desk):
    app, web, ids = desk
    past_dt = datetime(2026, 12, 7, 13, 22, 41)

    with app.app_context():
        dp, _ = save_driver_payment(
            delivery_person_id=ids['driver_id'],
            amount_paid=250,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=past_dt.strftime('%Y-%m-%dT%H:%M:%S'),
            note='driver initial',
        )
        dp_id = dp.id
        save_driver_payment(
            payment_id=dp_id,
            delivery_person_id=ids['driver_id'],
            amount_paid=250,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted='2026-12-07',
            note='driver edited',
        )
        assert db.session.get(type(dp), dp_id).date_posted == past_dt
        assert _linked_tx('DeliveryPersonPayment', dp_id).date_posted == past_dt

        tx = AccountTransaction(
            from_account_id=ids['cash_id'],
            to_account_id=None,
            amount=100.0,
            amount_minor=to_minor(100.0),
            description='Manual expense',
            note='initial',
            transaction_type='Expense',
            date_posted=past_dt,
            is_void=False,
        )
        db.session.add(tx)
        db.session.commit()
        tx_id = tx.id

    resp = web.post(f'/accounts/transactions/{tx_id}/edit', data={
        'amount': '125.00',
        'description': 'Manual expense edited',
        'note': 'updated',
        'date_posted': '2026-12-07T13:22',
    })
    assert resp.status_code == 302
    with app.app_context():
        tx = db.session.get(AccountTransaction, tx_id)
        assert tx.date_posted == past_dt
        assert tx.amount == 125.0

    # Client-ledger Payment edit endpoint also preserves seconds when minute is unchanged.
    with app.app_context():
        p, _ = save_client_payment(
            client_code=ids['client_code'],
            client_name=ids['client_name'],
            amount=200,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=past_dt.strftime('%Y-%m-%dT%H:%M:%S'),
            note='ledger initial',
        )
        db.session.commit()
        ledger_pay_id = p.id

    resp = web.post(f'/edit_ledger_transaction/Payment/{ledger_pay_id}', data={
        'amount': '200.00',
        'method': 'Cash',
        'note': 'ledger edited',
        'date_posted': '2026-12-07T13:22',
    })
    assert resp.status_code == 302
    with app.app_context():
        assert db.session.get(Payment, ledger_pay_id).date_posted == past_dt
        assert _linked_tx('Payment', ledger_pay_id).date_posted == past_dt

    # GRN payment edit preserves time on date-only submission.
    with app.app_context():
        grn = GRN(
            supplier='Time Supplier',
            supplier_id=ids['supplier_id'],
            date_posted=past_dt,
            paid_amount=0.0,
            is_void=False,
        )
        db.session.add(grn)
        db.session.flush()
        db.session.add(GRNItem(
            grn_id=grn.id,
            mat_name='Cement',
            qty=10,
            price_at_time=500.0,
            base_rate_minor=to_minor(500.0),
            line_landed_cost_minor=to_minor(5000.0),
            landed_unit_cost=500.0,
            landed_unit_cost_minor=to_minor(500.0),
        ))
        db.session.commit()
        grn_id = grn.id
        from app.services.grn_payments import grn_payment_obligations
        obligations = grn_payment_obligations(grn)
        ob_key = obligations[0]['key']
        gp, _ = save_grn_payment(
            grn_id=grn_id,
            obligation_key=ob_key,
            amount=100,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted=past_dt.strftime('%Y-%m-%dT%H:%M:%S'),
            note='grn pay initial',
        )
        db.session.commit()
        gp_id = gp.id
        save_grn_payment(
            payment_id=gp_id,
            grn_id=grn_id,
            obligation_key=ob_key,
            amount=100,
            method='Cash',
            payment_account_id=ids['cash_id'],
            date_posted='2026-12-07',
            note='grn pay edited',
        )
        db.session.commit()
        assert db.session.get(SupplierPayment, gp_id).date_posted == past_dt
        assert _linked_tx('GRN_PAYMENT', gp_id).date_posted == past_dt
