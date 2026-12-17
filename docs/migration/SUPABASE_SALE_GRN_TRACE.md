# Direct-sale and GRN RPC parity trace

**Status: research and SQLite reference tests only. No financial RPCs have been
implemented or verified.** This document is not a complete implementation
contract: source and fixture parity must be traced further before deployment.

## Direct sale

- Create: `app/blueprints/sales/_direct_sales_add_direct_sale.py:add_direct_sale`
  takes an SQLite immediate write transaction before stock reads; handles
  payment-account selection, permissions, idempotency/payload hash, posted time,
  booking balances, alternate materials, services, negative-stock override,
  discounts, delivery allocations and possible invoice. It deduplicates lines,
  expands chargeable goods to FIFO lots, checks aggregate stock, creates sale,
  lines and stock entries, applies booking and GRN allocations, and calls
  `finalize_transaction` before commit. Draft removal is a separate later commit.
- FIFO: `app/services/sales_core.py:_expand_chargeable_items_fifo` uses the
  chronological replay from `app/services/grn_consumption.py`; already
  reserved quantities are subtracted across lines within a sale. Fallback lots
  order by GRN posting date, GRN ID, item ID; exclude voided rows and optionally
  the sale being edited. A shortfall may yield a residual line with no lot.
  A SQL implementation must cover the replay's returns, adjustments and legacy
  movements; simply summing `grn_allocation` is not equivalent.
- Edit: `app/blueprints/sales/_direct_sales_edit_direct_sale.py:edit_direct_sale`
  accounts for the sale's existing booking allocations when calculating the
  editable booking balance. It archives old booking allocations, deletes old
  GRN allocations before replacing sale lines, reapplies allocations and
  rebuilds dependent effects.
- Void: `app/blueprints/sales/_bills_void_transaction.py:void_transaction` checks
  access and requires a reason; `app/services/void_rebuild.py`'s
  `_set_direct_sale_void_state` cascades associated returns, voids both allocation
  families, rebuilds effects, and marks delivery-rent/person rows void. The route
  records an audit entry in the same session. Restore and hard-delete are distinct.
- Derived effects: `app/services/void_rebuild.py:rebuild_direct_sale_effects`
  updates or regenerates source-scoped entries, pending bills, delivery rent,
  waive-offs, account transactions and material totals. `_rebuild_material_totals`
  derives stock from active entry movements. Client ledger is a live projection;
  do not assume there is a single mutable customer balance to increment.
- Cross-cutting: `models/events.py` normalizes bill identifiers and synchronizes
  money/minor-unit fields before SQLAlchemy flush. `app/services/entry_seq.py`
  and `activity_capture.py` also use session hooks. PostgreSQL will not run those
  hooks automatically; reproduce necessary invariants in the RPC or database.

## GRN

- Create: `app/blueprints/ops/grn.py:grn` resolves supplier and bill identity,
  validates money and backdating, creates a LANDED GRN and charge lines, rejects
  services and internally converted open cement, skips nonpositive quantities,
  writes GRN items and stock IN entries, calls `recompute_landed_costs`, then
  commits. LANDED receiving is not a payment; settlement is separate.
- Landed cost: `app/services/grn_costing.py:recompute_landed_costs` skips
  inapplicable/non-material/legacy charges, separates expense treatment, and
  allocates inventory charges using quantity, value or validated manual
  allocation; invalid manual allocations fall back to value. Minor-unit shares
  use `app/services/pricing.py:allocate_cents` (largest remainder, deterministic
  ties). Per-unit landed cost rounds to six decimals using half-up, while totals
  and allocation shares use integer paisa.
- Edit: `app/services/grn_edit.py:sync_items_from_form` considers consumed
  quantities, updates or removes source lines and rewrites entries; its caller
  must include landed-cost recalculation and `recost_consuming_sales` when
  applicable. Re-cost updates GRN allocations and sale-item weighted cost.
- Void: `app/services/void_rebuild.py:_set_grn_void_state` marks GRN and linked
  IN entries void, adjusts materials and synchronizes legacy supplier payment.
  This differs from hard delete in `app/blueprints/ops/grn.py`, which invokes
  `hard_delete_transaction` and rejects consumed lots or linked payments.

## Verification before any production migration

1. Define a narrow input/output and stable error contract for each operation,
   including permission enforcement and actor provenance. Privileged Supabase
   service keys bypass RLS; functions must not accept an unverified actor as
   authorization. Restrict EXECUTE and set a safe search path.
2. Trace all side effects and fixture variants, including source-scoped legacy
   records, nulls, backdating, concurrent bill number/idempotency races, negative
   stock, cash and booking/alternate splits, GRN cost changes and void reversals.
3. Establish a consistent lock order for shared material, lot, booking and
   account rows. A lock on currently existing lots alone does not serialize
   absence of matching lots or every other mutation path. Verify concurrent
   different-document operations, retry and deadlock handling.
4. Compare full relevant SQLite and PostgreSQL state before/after each case,
   inject failures at multiple points to verify rollback, and assert accounting,
   stock, cost, permissions, audit and pending-bill invariants. No such parity
   or concurrency test has been run against PostgreSQL yet.

## Current local evidence

`.venv/bin/python -m pytest -q tests/test_supabase_financial_reference.py
 tests/test_direct_sale_booked_due_flow.py tests/test_booking_fifo.py
 tests/test_supabase_migration_prep.py`: 27 passed, 4 subtests passed. These
are SQLite/reference-only tests and do not validate a PostgreSQL RPC.
