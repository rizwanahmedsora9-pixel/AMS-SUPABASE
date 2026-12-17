# Atomic RPC migration inventory — in progress

`supabase_rpcs.sql` intentionally creates **no functions**. This is an initial
inventory of transaction entry points, not proof that every caller has been
identified. The atomic boundary is the full business operation, not each helper
or each row; map and test calls and commit points before implementation. Never
provide a generic arbitrary-SQL or table mutation RPC.

| Operation family requiring atomic handling | Existing source entry points / helpers to trace |
|---|---|
| Booking create/edit, item updates, payments | `app/blueprints/sales/bookings.py`: `add_booking`, `edit_booking`, `_apply_booking_item_updates`, `_sync_booking_paid_into_account` |
| Booking cancellation, allocation and reversal | `app/blueprints/ledgers/booking_cancel.py`; `app/services/booking_cancel_plan.py`: `build_client_booking_cancel_plan`; `app/services/booking_cancel_plan.py` allocation/return helpers |
| Sale creation/edit, stock/FIFO, payment, invoice and booking allocations | `app/blueprints/sales/_direct_sales_add_direct_sale.py`: `add_direct_sale`; `_direct_sales_edit_direct_sale.py`: `edit_direct_sale`; `app/services/sales_core.py`, `app/services/grn_consumption.py`, `app/services/accounting.py` |
| Sales void/delete and linked ledgers | `app/blueprints/sales/_bills_void_transaction.py`, `_bills_delete_bill.py`; `app/services/void_rebuild.py`, `void_purge.py` |
| Dispatch, delivery, edits/deletes and driver allocations | `app/blueprints/ops/_dispatch_add_record.py`, `_dispatch_edit_entry.py`, `_dispatch_delete_entry.py`, `app/blueprints/ops/delivery.py`; `app/services/driver_payments.py`: `save_driver_payment`, `delete_driver_payment`, `settle_driver_fifo` |
| GRN, lines, landed cost, payment, edit/recost and cancellation | `app/blueprints/ops/grn.py`: `grn`; `app/services/grn_edit.py`: `sync_items_from_form`, `recost_consuming_sales`; `app/services/grn_cancel.py`, `grn_costing.py`, `grn_payments.py` |
| Customer/supplier payments and account reconciliation | `app/services/payments_crud.py`: `save_client_payment`, `delete_client_payment`, `save_supplier_payment`, `delete_supplier_payment`, `reconcile_account`; `app/services/grn_payments.py`: `save_grn_payment`, `void_grn_payment`, `post_supplier_payment`, `pay_grn_payable_for_supplier` |
| Returns, waivers, pending bills and verification | `app/blueprints/sales/returns.py`: `add_material_return`, `edit_material_return`; `app/blueprints/misc/pending.py`; `app/services/waive.py`, `bill_verify.py`, `billing.py` |
| Account transfers, manual entries, loans | `blueprints/accounts/transactions.py`: `add_transaction`, `add_transfer`, `edit_account_transaction`, `void_transaction`, `delete_account_transaction`; `blueprints/accounts/loans.py`: `add_loan_movement`, `edit_loan_movement`, `delete_loan_movement` |
| Cash flow and cash-day closure | `app/services/cash_flow_svc.py`: `save_manual_cash_flow_entry`, `update_manual_cash_flow_entry`, `void_manual_cash_flow_entry`, `purge_cf_category_entries`; `app/services/cash_day_recon.py`: `close_shift`, `save_count`, `lock_day`, `unlock_day`, `delete_count` |
| Stock adjustments, physical counts, cement conversion/reversal | `app/services/stock_adjustments.py`: `create_stock_adjustment`, `update_stock_adjustment`, `hard_delete_stock_adjustment`, `save_physical_counts_batch`; `app/services/cement_conversion.py`: `create_conversion`, `reverse_conversion` |
| Wipes, restore/import and recovery | `app/services/full_wipe.py`, `app/services/wipe.py`, `full_db_sync/engine.py`, `blueprints/import_export/engine.py`; require separate administrative designs and cannot safely reuse SQLite file replacement semantics |

## Acceptance gates per RPC

Document the exact JSON input/output and error contract after tracing the whole
operation; validate authorization on the server, use a fixed search path and
restricted execution grants, and avoid trusting caller-supplied actor identities.
Test rollback after injected failures, retry/idempotency, duplicate requests,
concurrent FIFO and balance updates, cutoff/lock rules, rounding, deleted and
voided rows, audit trails and parity against representative SQLite fixtures.
There is no claim that this preliminary mapping exhausts all mutation paths.
