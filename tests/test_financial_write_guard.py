"""Tests for staged PostgreSQL entry-point coverage without a PostgreSQL server."""
from types import SimpleNamespace
import pytest
from flask import Flask
from app.services import financial_write_guard as guard
from app.services import errors
import models


@pytest.mark.parametrize('dialect,method,post_only,expected', [
    ('postgresql', 'POST', False, ['lock', 'body']),
    ('postgresql', 'GET', True, ['body']),
    ('postgresql', 'POST', True, ['lock', 'body']),
    ('sqlite', 'POST', False, ['body']),
])
def test_guard_runs_before_view_without_affecting_sqlite(monkeypatch, dialect, method, post_only, expected):
    events = []
    fake_session = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name=dialect)))
    monkeypatch.setattr(models, 'db', SimpleNamespace(session=fake_session))
    monkeypatch.setattr(errors, 'begin_write_transaction', lambda session: events.append('lock'))
    @guard.postgres_financial_write(post_only=post_only)
    def view(value):
        events.append('body')
        return value
    app = Flask(__name__)
    with app.test_request_context('/', method=method):
        assert view(123) == 123
    assert events == expected


def test_lock_failure_prevents_view(monkeypatch):
    fake_session = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name='postgresql')))
    monkeypatch.setattr(models, 'db', SimpleNamespace(session=fake_session))
    def fail(session): raise RuntimeError('lock failure')
    monkeypatch.setattr(errors, 'begin_write_transaction', fail)
    @guard.postgres_financial_write()
    def view(): pytest.fail('view should not run')
    with Flask(__name__).test_request_context('/'):
        with pytest.raises(RuntimeError, match='lock failure'): view()


def test_selected_routes_have_guard():
    from app.blueprints.sales import bookings, returns, payments, _direct_sales_edit_direct_sale, _bills_void_transaction
    import importlib
    grn = importlib.import_module("app.blueprints.ops.grn")
    _dispatch_add_record = importlib.import_module("app.blueprints.ops._dispatch_add_record")
    cement_conversion = importlib.import_module("blueprints.inventory.cement_conversion")
    views = [bookings.add_booking, bookings.edit_booking, returns.add_material_return,
             returns.edit_material_return, payments.add_payment, payments.edit_payment,
             _direct_sales_edit_direct_sale.edit_direct_sale, _bills_void_transaction.void_transaction,
             _bills_void_transaction.delete_transaction, grn.grn, _dispatch_add_record.add_record,
             cement_conversion.cement_conversion_save, cement_conversion.cement_conversion_reverse]
    assert all(getattr(v, '_postgres_financial_write_guard', False) for v in views)


def test_additional_accounts_and_stock_views_have_guard():
    from importlib import import_module
    routes = {
        'blueprints.accounts.transactions': ['void_transaction', 'delete_account_transaction', 'edit_account_transaction', 'add_transaction', 'add_transfer'],
        'blueprints.accounts.accounts_crud': ['reconcile_account'],
        'blueprints.accounts.payments': ['client_payment_void', 'client_payment_save', 'supplier_payment_save', 'supplier_payment_delete'],
        'blueprints.accounts.grn_payments': ['grn_payment_save', 'grn_payment_void', 'grn_expenses_pay_from_modal', 'pay_grn_save'],
        'blueprints.inventory.stock': ['stock_summary_save_physical'],
        'blueprints.inventory.lost_ledger': ['lost_ledger_add', 'lost_ledger_edit', 'lost_ledger_delete'],
    }
    for module_name, names in routes.items():
        module = import_module(module_name)
        for name in names:
            assert getattr(getattr(module, name), '_postgres_financial_write_guard', False), (module_name, name)


def test_service_guard_rejects_missing_or_stale_transaction(monkeypatch):
    txn = SimpleNamespace(is_active=True)
    session = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name='postgresql')),
                              get_transaction=lambda: txn, info={})
    monkeypatch.setattr(models, 'db', SimpleNamespace(session=session))
    calls = []
    @guard.require_postgres_financial_lock
    def write(): calls.append('write')
    with pytest.raises(RuntimeError, match='advisory lock'):
        write()
    session.info['_ams_financial_lock_transaction'] = txn
    write()
    assert calls == ['write']
    txn.is_active = False
    with pytest.raises(RuntimeError, match='advisory lock'):
        write()
    txn.is_active = True
    session.get_transaction = lambda: SimpleNamespace(is_active=True)
    with pytest.raises(RuntimeError, match='advisory lock'):
        write()


def test_selected_internal_financial_services_fail_closed():
    from app.services import stock_adjustments, payments_crud, cash_flow_svc
    for module, functions in [
        (stock_adjustments, ['create_stock_adjustment', 'update_stock_adjustment', 'hard_delete_stock_adjustment', 'save_physical_counts_batch']),
        (payments_crud, ['save_client_payment', 'delete_client_payment', 'save_supplier_payment', 'delete_supplier_payment', 'reconcile_account']),
        (cash_flow_svc, ['save_manual_cash_flow_entry', 'update_manual_cash_flow_entry', 'void_manual_cash_flow_entry']),
    ]:
        for name in functions:
            assert getattr(getattr(module, name), '_requires_postgres_financial_lock', False)


def test_additional_requested_routes_have_early_guard():
    from importlib import import_module
    routes = {
        'app.blueprints.ledgers.booking_cancel': ['client_booking_cancel', 'client_booking_cancel_revert'],
        'app.blueprints.misc.pending': ['edit_grn'],
        'app.blueprints.ops._dispatch_edit_entry': ['edit_entry'],
        'app.blueprints.ops._dispatch_delete_entry': ['delete_entry'],
        'blueprints.accounts.loans': ['add_loan_party', 'edit_loan_party', 'toggle_loan_party_route', 'delete_loan_party_route', 'add_loan_movement', 'edit_loan_movement', 'delete_loan_movement'],
        'app.blueprints.reports.cash': ['cash_flow', 'daily_reconciliation', 'daily_reconciliation_resolve_difference', 'daily_reconciliation_differences'],
    }
    for module_name, names in routes.items():
        module = import_module(module_name)
        for name in names:
            assert getattr(getattr(module, name), '_postgres_financial_write_guard', False), (module_name, name)


def test_additional_internal_services_fail_closed():
    from importlib import import_module
    services = {
        'app.services.accounting': ['_apply_account_tx_effect', '_reverse_account_tx_effect'],
        'app.services.void_rebuild': ['hard_delete_transaction', 'rebuild_pending_bills', '_set_booking_void_state', '_set_direct_sale_void_state'],
        'app.services.recon_counter': ['post_difference', 'reverse_posting', 'resolve_difference'],
        'app.services.grn_edit': ['sync_items_from_form', 'recost_consuming_sales'],
        'app.services.grn_costing': ['recompute_landed_costs'],
        'app.services.loan_register': ['record_principal_movement', 'update_principal_movement', 'delete_principal_movement'],
        'app.services.cash_day_recon': ['account_positions_for_date', 'save_count', 'lock_day', 'unlock_day'],
    }
    for module_name, names in services.items():
        module = import_module(module_name)
        for name in names:
            assert getattr(getattr(module, name), '_requires_postgres_financial_lock', False), (module_name, name)


def test_requested_services_fail_before_reading_without_pg_lock(monkeypatch):
    from importlib import import_module
    session = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name='postgresql')),
                              get_transaction=lambda: None, info={})
    monkeypatch.setattr(models, 'db', SimpleNamespace(session=session))
    for module_name, name in [
        ('app.services.accounting', '_apply_account_tx_effect'),
        ('app.services.void_rebuild', 'hard_delete_transaction'),
        ('app.services.recon_counter', 'post_difference'),
        ('app.services.grn_edit', 'recost_consuming_sales'),
        ('app.services.grn_costing', 'recompute_landed_costs'),
        ('app.services.loan_register', 'record_principal_movement'),
        ('app.services.cash_day_recon', 'save_count'),
    ]:
        with pytest.raises(RuntimeError, match='advisory lock'):
            getattr(import_module(module_name), name)()


@pytest.mark.parametrize('dialect,expected', [
    ('postgresql', ['lock', 'positions']),
    ('sqlite', ['positions']),  # the guard must stay inert on SQLite
])
def test_dr_build_context_locks_before_guarded_board_read(dialect, expected,
                                                          monkeypatch):
    """GET /cash_flow is ``post_only``, so the embedded Daily Reconciliation
    board builder must acquire the financial advisory lock itself before
    ``account_positions_for_date`` (which purges stale residue and fails
    closed without it).  Regression for the operator's live 500 on
    /cash_flow: ``RuntimeError: PostgreSQL financial write requires an
    advisory lock in the current transaction`` [E-6886bf].
    """
    from app.blueprints.reports import cash
    events = []
    fake_session = SimpleNamespace(
        get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name=dialect)))
    monkeypatch.setattr(models, 'db', SimpleNamespace(session=fake_session))
    monkeypatch.setattr(errors, 'begin_write_transaction',
                        lambda session: events.append('lock'))

    class _ReachedGuardedCall(Exception):
        pass

    def _boom(day):
        events.append('positions')
        raise _ReachedGuardedCall()

    monkeypatch.setattr('app.services.cash_day_recon.account_positions_for_date',
                        _boom)
    app = Flask(__name__)
    with app.test_request_context('/cash_flow'):
        with pytest.raises(_ReachedGuardedCall):
            cash._dr_build_context('2026-12-21', embed=True)
    assert events == expected
