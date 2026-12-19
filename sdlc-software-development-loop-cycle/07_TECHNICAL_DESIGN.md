---
title: Technical Design
doc_version: 1.0.25
last_updated: 2026-12-17
owner: UNVERIFIED
status: living
update_triggers: module design/algorithm/sequence change
---

# 07 · Technical Design

On PostgreSQL the due-reminder poll casts its reminder timestamp to a timestamp for chronological comparison when the stored column is text, and formats either text or datetime results. Malformed stored dates fail rather than being silently skipped.

Settings formats audit timestamps from datetime objects or ISO strings without altering stored values; unknown text is displayed safely.

SQLite-to-Online previews perform a read-only partial target comparison (table and column existence, required extra columns, primary keys and text limits). This is not a full compatibility check and import execution remains unavailable.

The PostgreSQL request gate applies checksummed, reviewed safe DDL transactionally, with an advisory lock and history in ams_migration. Supported destructive DDL requires administrator approval. Missing history is initialized, not an inferred schema baseline; arbitrary drift is not detected.

Online full reset compares complete user rows against a transaction-local PostgreSQL snapshot before commit; discrepancies abort the whole transaction. (module-by-module)

Companion to [06_SYSTEM_ARCHITECTURE](06_SYSTEM_ARCHITECTURE.md). Key algorithms,
sequences and module internals. All `VERIFIED` unless tagged.


> Sale and GRN migration source trace is documented in `../docs/migration/SUPABASE_SALE_GRN_TRACE.md`; no financial RPC implementation or route cutover exists yet.


> The bill-counter namespace is not unique in the snapshot/model; a safe PostgreSQL port requires duplicate reconciliation, a unique constraint and locking, not only an ON CONFLICT rewrite.


> Draft PostgreSQL bill counters now declare unique namespace; the allocator uses upsert and row locks on PostgreSQL, and SQLite uses maximum legacy duplicate count. PostgreSQL execution remains untested.


> PostgreSQL dual-bind options are wired into the factory (Vercel NullPool optional). Since the one-database/one-schema decision (2026-12-17) the tracking bind uses **no schema translation**: Tasker / Payment Promises / Client Follow Up tables live in `public` like every other table. A legacy `tracking` schema is copied into `public` on first request by `app/services/tracking_consolidation.py` (verified counts, archive kept, fail-closed on structural mismatch). Raw SQL, cross-engine atomicity, schema creation and transaction locking remain unsolved.


> Financial write helper supports a transaction-scoped PostgreSQL advisory lock and direct-sale creation invokes it. Other financial writers must cooperate before this provides system-wide serialization.


> Selected authenticated financial view bodies acquire the PostgreSQL advisory lock at entry; other writers and any transaction following a mid-request commit or rollback require explicit review. SQLite behavior is unchanged.


> Additional account, payment, GRN payment and inventory view entry guards are staged; cash-flow index setup and reconciliation cleanup can end a transaction before later work and remain unported.


> PostgreSQL cash-flow requests skip runtime index DDL; reconciliation balance-read cleanup participates in the existing transaction and propagates failures. Lock acquisition remains the caller responsibility.


> Selected financial services require an advisory lock marker tied to the same active PostgreSQL outer transaction. This does not guarantee pre-lock reads were avoided or cover all writers.


> Delivery-person creation has dialect-specific upsert SQL and a draft PostgreSQL normalized-name unique index; live concurrency/collation tests remain required.


> Selected booking cancellation, GRN edit, daily reconciliation, loan and dispatch views acquire advisory locks; related accounting, rebuild, reconciliation, GRN and loan services enforce a transaction marker. Coverage and mid-request transaction audits remain incomplete.


> Shared photo saver uses private Supabase Storage when configured; authenticated redirects sign only keys referenced by known records. Delivery upload integration is not verified.


> Experimental direct import handles primary/tracking sources and self-references in separate schemas; duplicate drivers require manual reconciliation and no live PostgreSQL validation has occurred.


> A delivery photo upload endpoint uses shared Storage/local validation. PostgreSQL factory requires pre-provisioned schemas and has not been integrated with a real database.


> Direct migration has a read-only --check-target mode to surface column-length, schema and target-emptiness issues in one run; it does not change constraints or values.


> Guided staging assistant checks both backups and target before explicit confirmation; it never changes schema constraints or truncates data. Direct execute enforces the read-only check.


> Documentation is grouped by purpose under `docs/`; root runtime and migration commands retain their existing paths. Historical records may refer to earlier locations.

## 1. Service layer map (96 modules in `app/services/`)

| Cluster | Modules | Role |
|---------|---------|------|
| Sales core | `sales_core`, `billing`, `entry_seq`, `codes`, `drafts`, `pricing` | sale save, bill numbering, drafts |
| Booking | `booking_fifo`, `booking_rates`, `booking_cancel_plan`, `allocation_integrity` | FIFO planner (partial), cancel plans |
| GRN | `grn_svc`, `grn_costing`, `grn_costs`, `grn_edit`, `grn_cancel`, `grn_payments`, `grn_consumption`, `grn_allocation` helpers | landed cost lifecycle |
| Ledgers | `ledgers`, `financial_ledgers`, `finance_clients`, `supplier_ledger_pdf`, `supplier_ledger_shift`, `loan_register`, `decision_ledger` | ledger computation/render |
| Money | `accounting`, `payments_crud`, `cash_flow_svc`, `cash_day_recon`, `recon_counter`, `waive`, `return_discounts`, `driver_payments`, `delivery_rent_groups` | cash bookkeeping |
| P&L | `profit_loss` (3850 l), `profit_loss_breakdown`, `profit_loss_exports` | reporting |
| Stock | `stock_adjustments`, `open_cement`, `cement_conversion`, `void_rebuild`, `void_purge`, `entries_register` | stock + derived rebuilds |
| Platform | `schema`, `auto_migrate`, `v44_schema`, `tracking_db`, `instance_files`, `db_busy`, `locks`, `errors`, `health`, `maintenance`, `backup`, `backup_crypto`, `daily_backup`, `full_wipe`, `wipe`, `edit_policy`, `permissions`, `login_throttle`, `notify`, `activity_capture`, `system_logs`, `sidebar_nav`, `presence`, `state`, `constants`, `errors` | boot, safety, policy |
| I/O | `import_jobs`, `import_artifacts`, `files_pdf`, `pdf_layout`, `pdf_fallback`, `qr_code`, `client_qr`, `urdu_receipt`, `urdu_material_analysis`, `urdu_text`, `urdu_names`, `bill_urdu`, `bilingual`, `terms`, `public_url` | exports, QR, Urdu |
| Legacy | `erp_core`(?), `legacy_migration`, `client_identity`, `lookups`, `followup_access`, `time_money`, `recovery`, `risk`, `api` | glue |

## 2. Key algorithms

### 2.1 Booking allocation (sale save)
`sales_core.py::_allocate_booking_quantities_for_sale_item` — orders candidate
`BookingItem`s by (`date_posted`, `booking_id`, `item_id`), consumes FIFO, writes
`BookingAllocation(sale_id, sale_item_id, booking_item_id, qty)`.
**Known gap:** returns handled as customer/material aggregate, not per-allocation;
planned exact model in `BOOKING_FIFO_RATE_AND_RETURNS_PLAN.md` (Phase A–D, not merged).

`booking_cancel_plan.py` separately computes cancellation/undelivered balances: active
sale allocations retain their lot placement even when booked returns exist; an existing
return header can identify its sale, otherwise credits net Entry-only dispatches first,
then known lots newest-first. Wholly legacy materials still replay net dispatch FIFO.
`booking_cancel.py` checks effective (not gross) allocation consumption before zeroing a
retained lot, preserves active links, and records `booking_item_id` in the cancellation
note so revert restores the exact lot and reverses `cancelled_qty`. No return-to-lot
schema or data backfill is introduced (ADR-0006).

### 2.2 GRN landed costing
Charges (`grn_charge`) carry `cost_treatment` (capitalise vs expense), `allocation_basis`
and `allocation_json`; costing writes per-item `landed_unit_cost_minor`
(`grn_costing.py`, migration 0003–0005). Edit path re-costs `grn_allocation` consumers
(`grn_edit.py`) so sale COGS follows corrected cost.

### 2.3 Void & rebuild
`void_rebuild.py` (2216 lines): voiding a document recomputes pending bills, allocations,
stock and account rows in one transaction; `void_purge.py` hard-deletes only admin-approved
purges; repair archives keep original rows (`booking_allocation_repair_archive`).

### 2.4 Daily reconciliation
```mermaid
sequenceDiagram
    participant U as User
    participant C as reports/cash.py
    participant R as cash_day_recon.py
    participant M as models/cash.py
    U->>C: /daily_reconciliation (enter counted per account)
    C->>R: compute expected from cash_flow_entry + transfers
    R-->>C: positions (opening/in/out/expected)
    C->>M: upsert cash_day_account_position + cash_day_difference
    U->>C: /differences/<id>/resolve
    C->>M: status→resolved, post adjustment tx (out/in) to accounts
    Note over M: cash_day_lock freezes after close
```

### 2.5 Busy-retry (SQLite writes)
`db_busy.py::install_busy_retry` wraps every mutating view: on `database is locked`
retries within `AMS_BUSY_RETRY_BUDGET_SECONDS` (default from `app/__init__.py` config),
else surfaces the error page (`TROUBLESHOOT_500.md` context).

### 2.6 Error handling
`errors.py::install_error_handling`: `got_request_exception` listener → reference code,
bounded rotating error log (`ERROR_LOG_MAX_BYTES`), transaction rollback, one retry for
transient lock; factory failure at boot returns plain-text traceback (`wsgi.py:64–77`).

### 2.7 Import job pipeline
`import_jobs.py` registers dynamic routes: upload → `import_upload` row → start job →
`import_job` progress (rows processed) → `import_history_entry` events → report file.
Progress polled by `/import_export/jobs/<id>/progress`.

### 2.8 Full-DB snapshot round-trip
`full_db_sync/engine.py` — stdlib SQLite page/table copy into single `.amsdb`, with
tracking tables merged at export and split at restore (`tracking.py::TRACKING_TABLES`);
checksums via `hash_io.py`.

### 2.9 CSV round-trip and reload verification
`app/services/csv_migration.py` — export any SQLite bind to per-table UTF-8 CSVs plus
`manifest.json` (columns, declared types, PKs, FKs, row counts, sha256), validated first
with the direct importer's source checks (FK violations, duplicate business keys,
unkeyed tables, missing parents, binary values refused). Import into `public` runs a
read-only compatibility check, then one transaction behind
`pg_advisory_xact_lock(hashtext('ams_csv_import'))`: `append` scans PK conflicts under
the lock and stops with a report before writing anything; `replace` TRUNCATEs only the
tables named by the manifest in one statement (no CASCADE — backup user accounts replace
online accounts, out-of-scope tables untouched); per-table counts must match the
manifest or the transaction rolls back; identity sequences are rebased afterwards.
CLI: `--csv-export DIR`, `--csv-import DIR` (dry-run by default), `--mode append|replace`,
writes gated by `--execute --confirm-nonproduction`.

`app/services/startup_database_check.py` — registered last in the PostgreSQL factory
(after the migration gate and the tracking-consolidation hook): every request confirms
the default and tracking binds share exactly one database, only allowed schemas
(`public`, `ams_migration`, dormant `tracking` archive, Supabase platform schemas)
hold base tables, and the
`public` table set matches the build (known bookkeeping — the consolidation marker,
`migration_history`, `__ams_full_db_meta__` — and tables created by already-applied
additive migrations are allowed). Supabase platform schemas (`auth`, `storage`,
`realtime`, `vault`, `extensions`, `graphql`, …) are recognized as platform-managed
and never flagged. Any mismatch renders
`postgres_migration_blocked.html` listing the offending names and pauses normal use;
the check is read-only and re-runs next request, so fixing the database unblocks the
app without a restart.

## 3. Frontend design

- Single `templates/layout.html` shell; data-driven sidebar (`sidebar_nav.py` seed list,
  user-customizable via `sidebar_settings.js`).
- Page partials in `templates/_ui/` (`kpi_tile`, `filter_bar`, `data_table_card`, `page_header`).
- Vanilla JS per feature (`static/*.js`, 20 files): `ui.js` (tables/modals), `theme.js`
  (dark_navy theme), `ledger_live.js` (revision polling via `/api/ledger_revision`),
  `tasker*.js`, `grn_*.js`, `lazy_modal_loader.js`.
- No SPA framework, no bundler, no Node — static files served as-is. `VERIFIED`
- Design tokens: `static/theme.css`, `static/ui.css` (colors/spacing for dark navy UI).

## 4. Cross-cutting sequence (mutation)

See [06_SYSTEM_ARCHITECTURE §4](06_SYSTEM_ARCHITECTURE.md). Additional guards in order:
CSRF → login required (view decorator) → permission map / read-only hook → busy-retry
wrapper → service transaction → audit/activity capture → response stamping.

- **Edit timestamp preservation:** `app/services/time_money.py` provides
  `resolve_edited_posted_datetime(date_input, existing_dt)` (used by `payments_crud`,
  `driver_payments`, `grn_payments`, `transactions.edit_account_transaction`, and
  `Payment` edits in `_bills_edit_ledger_transaction`). Bare `YYYY-MM-DD` strings keep the
  existing clock time (instead of resetting past dates to `00:00:00` or today to `pk_now()`),
  and `datetime-local` values matching `existing_dt` at minute precision keep the original
  seconds and microseconds intact so editing never drifts the creating time or falsely flips
  `accounting_changed`. `_POSTED_DATE_FORMATS` also accepts `%Y-%m-%dT%H:%M:%S`.

## 5. Performance notes (VERIFIED mechanisms; measured numbers `UNVERIFIED`)

- Template bytecode cache persisted + warm-up at boot (`app/__init__.py:347–349`).
- Missing indexes added by migration 0013.
- P&L and ledgers load full client history — potential hot path (`INFERRED` risk: large
  clients ⇒ slow pages; no pagination seen in `_client_financial_ledger.py`).
- Single process ⇒ concurrent heavy pages serialize (PA free-tier constraint).

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Technical design from service/route study | AI agent (Arena) | CHG-0001 |
| 2026-12-16 | Documented allocation-aware cancellation, legacy reconciliation and exact revert | AI agent (Arena) | CHG-0010 |
| 2026-12-16 | Added `resolve_edited_posted_datetime` edit-timestamp preservation contract | AI agent (Arena) | CHG-0011 |
| 2026-12-17 | Documented CSV round-trip migration (§2.9) and per-request single-database/table reload verification | AI agent (Arena) | CHG-0059 |
| 2026-12-16 | `entry_seq.py` tracks per-table high-water marks in `session.info` per flush (cleared on flush/commit/rollback) to prevent duplicate numbers in batched inserts; `client_movement_rows()` aligned to `ASC` + `id ASC` | AI agent (Arena) | CHG-0013 |

| 2026-12-17 | Sale/GRN RPC parity trace and SQLite reference tests | AI agent (Arena) | CHG-0017 |

| 2026-12-17 | Private photo-storage preparation and bill-counter migration audit | AI agent (Arena) | CHG-0019 |

| 2026-12-17 | Prepare bill-counter locking and legacy duplicate import | AI agent (Arena) | CHG-0020 |

| 2026-12-17 | Prepare dual-bind config and fail-closed financial lock guard | AI agent (Arena) | CHG-0021 |

| 2026-12-17 | PostgreSQL advisory lock and selected backup route guards | AI agent (Arena) | CHG-0022 |

| 2026-12-17 | Stage PostgreSQL financial lock on selected views | AI agent (Arena) | CHG-0023 |

| 2026-12-17 | Extend staged view locks and audit transaction boundaries | AI agent (Arena) | CHG-0024 |

| 2026-12-17 | Prepare cash-flow and reconciliation transaction safety | AI agent (Arena) | CHG-0025 |

| 2026-12-17 | Block config guard bypass and stage service lock checks | AI agent (Arena) | CHG-0026 |

| 2026-12-17 | Stage PostgreSQL driver upsert and selected maintenance guards | AI agent (Arena) | CHG-0027 |

| 2026-12-17 | Stage named financial guards and SQLite heartbeat check | AI agent (Arena) | CHG-0028 |

| 2026-12-17 | Wire shared photo Storage and signed redirect | AI agent (Arena) | CHG-0029 |

| 2026-12-17 | Prepare experimental direct importer and Vercel routing | AI agent (Arena) | CHG-0030 |

| 2026-12-17 | Enable experimental PostgreSQL bootstrap and delivery photo endpoint | AI agent (Arena) | CHG-0031 |

| 2026-12-17 | Add read-only target preflight | AI agent (Arena) | CHG-0032 |

| 2026-12-17 | Guided staging migration and local PostgreSQL testing | AI agent (Arena) | CHG-0033 |

| 2026-12-17 | Organize documentation by purpose | AI agent (Arena) | CHG-0036 |
