from datetime import datetime
import os
from pathlib import Path
import shutil

import pytest
from flask import template_rendered

from app import create_app
from app.services.booking_cancel_plan import build_client_booking_cancel_plan
from models import (
    Booking, BookingAllocation, BookingAllocationRepairArchive, BookingItem, Client,
    DirectSale, DirectSaleItem, Entry, MaterialReturn, User, db,
)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'booking-cancel.db'))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health.json'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('SECRET_KEY', 'booking-cancel-test')
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'CancelAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'cancel-test-only-password')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': tmp_path / 'instance',
                      'ENABLE_BACKGROUND_WORKERS': False, 'DAILY_BACKUP_SCHEDULER': False,
                      'SESSION_COOKIE_SECURE': False})
    assert not app.config.get('AMS_BOOTSTRAP_ERROR')
    web = app.test_client()
    assert web.post('/login', data={'username': 'CancelAdmin', 'password': 'cancel-test-only-password'}).status_code == 302
    return app, web


def _client(name='Cancel Client', code='CANCEL-01'):
    return Client(name=name, code=code, category='General')


def _booking(client, lines, bill='SB-BK-1001', day=1):
    booking = Booking(client_name=client.name, amount=sum(qty * rate for _, qty, rate in lines),
                      auto_bill_no=bill, date_posted=datetime(2026, 12, day), is_void=False)
    booking.items = [BookingItem(material_name=mat, qty=qty, price_at_time=rate) for mat, qty, rate in lines]
    db.session.add_all([client, booking])
    db.session.flush()
    return booking


def _sale(client, material, qty, lots, *, bill='SB-SL-1001', sale_void=False, allocation_void=False,
          entry=True, linked_entry=True):
    sale = DirectSale(client_name=client.name, client_code=client.code, category='Booking Delivery',
                      auto_bill_no=bill, amount=0, paid_amount=0, is_void=sale_void)
    sale.items = [DirectSaleItem(product_name=material, qty=qty, price_at_time=0)]
    db.session.add(sale)
    db.session.flush()
    for item, allocated in lots:
        db.session.add(BookingAllocation(sale_id=sale.id, sale_item_id=sale.items[0].id,
                                         booking_item_id=item.id, qty=allocated, is_void=allocation_void))
    if entry:
        db.session.add(Entry(type='OUT', material=material, client=client.name, client_code=client.code,
                             client_category='Booking Delivery', nimbus_no='Direct Sale', qty=qty,
                             bill_no=bill, source_module='sales' if linked_entry else None,
                             source_table='direct_sale' if linked_entry else None,
                             source_id=sale.id if linked_entry else None, date='2026-12-09', is_void=False))
    return sale


def _return(client, material, qty, sale=None):
    ret = None
    if sale:
        ret = MaterialReturn(client_name=client.name, return_type='booked', source_sale_id=sale.id,
                             auto_bill_no='SB-RTN-1001', date_posted=datetime(2026, 12, 9), is_void=False)
        db.session.add(ret)
        db.session.flush()
    db.session.add(Entry(type='IN', material=material, client=client.name, client_code=client.code,
                         client_category='Booked Return', transaction_category='Booked Return',
                         nimbus_no='Material Return', qty=qty, date='2026-12-09', is_void=False,
                         bill_no=ret.auto_bill_no if ret else 'RTN-LEGACY',
                         source_module='sales' if ret else None,
                         source_table='material_return' if ret else None, source_id=ret.id if ret else None))
    return ret


def _plan(app, client_id):
    with app.app_context():
        rows, total, qty = build_client_booking_cancel_plan(db.session.get(Client, client_id))
        return [(row['item_id'], row['remaining_qty'], row['net_allocated_qty']) for row in rows], total, qty


def _post(web, client_id, ids):
    return web.post(f'/client_booking_cancel/{client_id}', data={
        'has_selection_ui': '1', 'selected_item_ids_csv': ','.join(map(str, ids)),
    })


def _flashes(web):
    with web.session_transaction() as session:
        return [message for _, message in session.get('_flashes', [])]


def test_returned_split_allocation_can_cancel_and_revert_exact_lots(desk):
    app, web = desk
    with app.app_context():
        client = _client()
        booking = _booking(client, [('10mm Steel ISM', 20.3, 228), ('10mm Steel ISM', 6.7, 228)])
        older, newer = booking.items
        sale = _sale(client, '10mm Steel ISM', 27, [(older, 20.3), (newer, 6.699999999999999)])
        _return(client, '10mm Steel ISM', 13.5, sale)
        client_id, booking_id, older_id, newer_id, sale_id = client.id, booking.id, older.id, newer.id, sale.id
        db.session.commit()

    rows, total, qty = _plan(app, client_id)
    assert rows == [(newer_id, 6.7, 0), (older_id, 6.8, 13.5)]
    assert (total, qty) == (3078, 13.5)
    rendered = {}

    def capture(sender, template, context, **extra):
        rendered[template.name] = context

    with template_rendered.connected_to(capture, app):
        assert web.get(f'/ledger/{client_id}').status_code == 200
    assert {row['item_id']: row['qty_remaining'] for row in rendered['client_ledger.html']['cancel_rows']} == {
        older_id: 6.8, newer_id: 6.7,
    }
    assert rendered['client_ledger.html']['cancel_total'] == 3078
    assert _post(web, client_id, [older_id, newer_id]).status_code == 302
    assert any('Total cancelled: 13.50 items, value 3078.00' in message for message in _flashes(web))
    with app.app_context():
        assert db.session.get(BookingItem, older_id).qty == pytest.approx(13.5)
        assert db.session.get(BookingItem, older_id).cancelled_qty == pytest.approx(6.8)
        assert db.session.get(BookingItem, newer_id).qty == 0
        assert db.session.get(BookingItem, newer_id).cancelled_qty == pytest.approx(6.7)
        assert db.session.get(Booking, booking_id).amount == pytest.approx(3078)
        assert db.session.get(DirectSale, sale_id).is_void is False
        assert BookingAllocation.query.filter_by(sale_id=sale_id, is_void=False).count() == 2
        assert BookingAllocationRepairArchive.query.count() == 0
        cancellations = {entry.note.rsplit('=', 1)[-1]: entry.id for entry in Entry.query.filter_by(type='CANCEL').all()}
        assert set(cancellations) == {str(older_id), str(newer_id)}
        older_entry, newer_entry = cancellations[str(older_id)], cancellations[str(newer_id)]
    assert _plan(app, client_id) == ([], 0, 0)

    assert web.post(f'/client_booking_cancel_revert/{client_id}/{newer_entry}').status_code == 302
    with app.app_context():
        assert db.session.get(BookingItem, older_id).qty == pytest.approx(13.5)
        assert db.session.get(BookingItem, newer_id).qty == pytest.approx(6.7)
        assert db.session.get(BookingItem, newer_id).cancelled_qty == 0
        assert db.session.get(Entry, newer_entry) is None
    assert _plan(app, client_id) == ([(newer_id, 6.7, 0)], 1527.6, 6.7)

    assert web.post(f'/client_booking_cancel_revert/{client_id}/{older_entry}').status_code == 302
    with app.app_context():
        assert db.session.get(BookingItem, older_id).qty == pytest.approx(20.3)
        assert db.session.get(BookingItem, older_id).cancelled_qty == 0
    assert _plan(app, client_id)[1:] == (3078, 13.5)


def test_selection_flash_reports_only_selected_lines(desk):
    app, web = desk
    with app.app_context():
        client = _client()
        booking = _booking(client, [('Steel', 10, 100), ('Cement', 5, 200)])
        steel, cement = booking.items
        client_id, steel_id, cement_id = client.id, steel.id, cement.id
        db.session.commit()
    assert _post(web, client_id, [steel_id]).status_code == 302
    assert any('Total cancelled: 10.00 items, value 1000.00' in message for message in _flashes(web))
    with app.app_context():
        assert db.session.get(BookingItem, steel_id).qty == 0
        assert db.session.get(BookingItem, cement_id).qty == 5
        assert db.session.get(BookingItem, cement_id).cancelled_qty == 0


def test_genuine_active_sale_is_not_offered_and_guard_is_atomic(desk, monkeypatch):
    app, web = desk
    with app.app_context():
        client = _client()
        booking = _booking(client, [('Steel', 10, 100), ('Cement', 5, 200)])
        steel, cement = booking.items
        _sale(client, 'Steel', 10, [(steel, 10)])
        client_id, steel_id, cement_id = client.id, steel.id, cement.id
        db.session.commit()
    assert _plan(app, client_id) == ([(cement_id, 5, 0)], 1000, 5)

    def stale_plan(client):
        item = db.session.get(BookingItem, steel_id)
        return [{'item': item, 'remaining_qty': 10, 'amount': 1000, 'net_allocated_qty': 10}], 1000, 10

    monkeypatch.setattr('app.services.booking_cancel_plan.build_client_booking_cancel_plan', stale_plan)
    assert _post(web, client_id, [steel_id]).status_code == 302
    assert any('Cancellation blocked: a booking line still has an active sale allocation' in m for m in _flashes(web))
    with app.app_context():
        assert db.session.get(BookingItem, steel_id).qty == 10
        assert db.session.get(BookingItem, cement_id).qty == 5
        assert Entry.query.filter_by(type='CANCEL').count() == 0
        assert BookingAllocation.query.count() == 1


@pytest.mark.parametrize('sale_void,allocation_void', [(True, False), (False, True)])
def test_voided_sale_or_allocation_does_not_block_full_cancellation(desk, sale_void, allocation_void):
    app, web = desk
    with app.app_context():
        client = _client()
        booking = _booking(client, [('Steel', 10, 100)])
        item = booking.items[0]
        _sale(client, 'Steel', 10, [(item, 10)], sale_void=sale_void, allocation_void=allocation_void,
              entry=sale_void)
        client_id, item_id = client.id, item.id
        db.session.commit()
    assert _plan(app, client_id) == ([(item_id, 10, 0)], 1000, 10)
    assert _post(web, client_id, [item_id]).status_code == 302
    assert any('Booking cancellation applied' in m for m in _flashes(web))
    with app.app_context():
        assert db.session.get(BookingItem, item_id).qty == 0
        assert BookingAllocation.query.count() == (0 if allocation_void else 1)
        assert BookingAllocationRepairArchive.query.count() == (1 if allocation_void else 0)


def test_return_restores_backdated_allocation_lot_not_oldest_unallocated_lot(desk):
    app, web = desk
    with app.app_context():
        client = _client()
        older = _booking(client, [('Steel', 10, 100)], bill='SB-BK-1001', day=1).items[0]
        newer = _booking(client, [('Steel', 10, 150)], bill='SB-BK-1002', day=2).items[0]
        sale = _sale(client, 'Steel', 10, [(newer, 10)])
        _return(client, 'Steel', 2, sale)
        client_id, older_id, newer_id = client.id, older.id, newer.id
        db.session.commit()
    assert _plan(app, client_id) == ([(newer_id, 2, 8), (older_id, 10, 0)], 1300, 12)
    assert _post(web, client_id, [newer_id]).status_code == 302
    assert any('Total cancelled: 2.00 items, value 300.00' in m for m in _flashes(web))
    with app.app_context():
        assert db.session.get(BookingItem, newer_id).qty == 8
        assert db.session.get(BookingItem, older_id).qty == 10
        assert BookingAllocation.query.filter_by(is_void=False).count() == 1


def test_legacy_dispatch_is_added_once_and_returns_net_legacy_before_known(desk):
    app, web = desk
    with app.app_context():
        client = _client()
        item = _booking(client, [('Steel', 20, 100)]).items[0]
        _sale(client, 'Steel', 5, [(item, 5)], linked_entry=False)  # same sale identified by bill
        db.session.add(Entry(type='OUT', material='Steel', client=client.name, client_code=client.code,
                             nimbus_no='Dispatch', qty=3, date='2026-12-09', is_void=False))
        _return(client, 'Steel', 2)  # legacy return with no source sale
        client_id, item_id = client.id, item.id
        db.session.commit()
    assert _plan(app, client_id) == ([(item_id, 14, 5)], 1400, 14)


def test_cancel_revert_fallback_bill_and_exact_rate_for_duplicate_material(desk):
    from app.services.finance_clients import _resolve_cancel_display_amount

    app, web = desk
    with app.app_context():
        client = _client()
        booking = _booking(client, [('Steel', 2, 100), ('Steel', 3, 150)])
        older, newer = booking.items
        client_id, booking_id, older_id, newer_id = client.id, booking.id, older.id, newer.id
        db.session.commit()
    assert _post(web, client_id, [older_id]).status_code == 302
    with app.app_context():
        entry = Entry.query.filter_by(type='CANCEL').one()
        assert entry.bill_no == 'SB-BK-1001'
        assert _resolve_cancel_display_amount('cancel client', entry.bill_no, 'Steel', 2, entry.note) == 200
        entry.bill_no = f'BK-{booking_id}'  # legacy reference for a booking with no stored bill
        entry_id = entry.id
        db.session.commit()
    assert web.post(f'/client_booking_cancel_revert/{client_id}/{entry_id}').status_code == 302
    with app.app_context():
        assert db.session.get(BookingItem, older_id).qty == 2
        assert db.session.get(BookingItem, newer_id).qty == 3
        assert db.session.get(BookingItem, older_id).cancelled_qty == 0
        assert Entry.query.filter_by(type='CANCEL').count() == 0


def test_tiny_float_remainder_is_not_a_cancellable_row(desk):
    app, web = desk
    with app.app_context():
        client = _client()
        item = _booking(client, [('Steel', 6.7, 228)]).items[0]
        _sale(client, 'Steel', 6.7, [(item, 6.699999999999999)])
        client_id = client.id
        db.session.commit()
    assert _plan(app, client_id) == ([], 0, 0)


def test_provided_snapshot_mirza_cancellation(tmp_path, monkeypatch):
    configured = os.environ.get('AMS_BOOKING_REGRESSION_SNAPSHOT')
    if not configured:
        pytest.skip('Set AMS_BOOKING_REGRESSION_SNAPSHOT to a private authorized test fixture')
    snapshot = Path(configured)
    if not snapshot.is_file():
        pytest.fail('AMS_BOOKING_REGRESSION_SNAPSHOT does not point to a file')
    copy = tmp_path / 'snapshot-copy.db'
    shutil.copy2(snapshot, copy)
    monkeypatch.setenv('APP_DB_PATH', str(copy))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health.json'))
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'tracking.db'))
    monkeypatch.setenv('SECRET_KEY', 'snapshot-cancel-test')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': tmp_path / 'instance',
                      'ENABLE_BACKGROUND_WORKERS': False, 'DAILY_BACKUP_SCHEDULER': False,
                      'SESSION_COOKIE_SECURE': False})
    assert not app.config.get('AMS_BOOTSTRAP_ERROR')
    web = app.test_client()
    with app.app_context():
        admin = User.query.filter_by(username='Admin').first()
        assert admin is not None
        admin_id = admin.id
    with web.session_transaction() as session:
        session['_user_id'] = str(admin_id)
        session['_fresh'] = True

    with app.app_context():
        client = Client.query.filter_by(code='FBMCL-00076').first()
        assert client.name == 'Mirza Imtiaz Baig Koankh (Madrissa)'
        client_id = client.id
        before_archives = BookingAllocationRepairArchive.query.count()
    assert _plan(app, client_id) == ([(398, 6.7, 0), (396, 6.8, 13.5)], 3078, 13.5)
    assert _post(web, client_id, [396, 398]).status_code == 302
    assert any('Total cancelled: 13.50 items, value 3078.00' in m for m in _flashes(web))
    with app.app_context():
        assert db.session.get(BookingItem, 396).qty == pytest.approx(13.5)
        assert db.session.get(BookingItem, 398).qty == 0
        assert db.session.get(Booking, 164).amount == pytest.approx(27068)
        assert BookingAllocation.query.filter_by(sale_id=756, is_void=False).count() == 5
        assert BookingAllocation.query.filter_by(sale_id=758, is_void=False).count() == 2
        assert BookingAllocationRepairArchive.query.count() == before_archives
        assert Entry.query.filter_by(type='CANCEL', client_code='FBMCL-00076').count() == 2
    assert _plan(app, client_id) == ([], 0, 0)
