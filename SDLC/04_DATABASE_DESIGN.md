# 04 · Database Design

> Last updated: 2026-12-16 · Doc version: 1.0.1

> **LIVING DOCUMENT** — see [README THE RULE](README.md).
> **New table → add it here AND classify it in `app/services/full_wipe.py`
> (BUSINESS / PRESERVED / TRACKING) in the same change.**

## 1. Engine and files

* SQLite via SQLAlchemy 3; journal mode WAL (or DELETE on network/PA hosts).
* Two physical databases (SQLAlchemy binds):

| Bind | File (default) | Contents |
|---|---|---|
| `None` (default) | `instance/ahmed_cement_v44_fresh.db` | all business + system tables |
| `tracking` | `instance/ams_tracking.db` | the 3 conversation-tracking modules only |

Schema version: **v44** (`schema_version` table + `AMS_SCHEMA_VERSION` env).
Timestamps: naive **Asia/Karachi** (`pk_model_now`).

## 2. Main database — 87 tables by domain

| Domain | Tables |
|---|---|
| Identity/config | `user`, `user_login_session`, `settings`, `terms_and_conditions`, `sidebar_category`, `sidebar_item`, `system_lock`, `root_recovery_code` |
| Masters | `client`, `client_category`, `supplier`, `material`, `material_category`, `service`, `delivery_person`, `account`, `account_category` |
| Sales/booking | `booking`, `booking_item`, `booking_allocation`, `booking_allocation_repair_archive`, `direct_sale`, `direct_sale_item`, `direct_sale_draft`, `invoice`, `pending_bill`, `payment`, `waive_off`, `material_return`, `material_return_item`, `bill_counter`, `sale_delivery_persons` |
| Stock/purchasing | `entry`, `stock_adjustment`, `grn`, `grn_item`, `grn_allocation`, `grn_charge`, `cement_conversion`, `cement_conversion_layer` |
| Delivery | `delivery`, `delivery_item`, `delivery_rent`, `delivery_person_payment` |
| Accounts/cash | `account_transaction`, `account_reconciliation`, `loan_party`, `loan_movement`, `cash_flow_entry`, `cash_flow_entry_audit`, `cash_flow_category`, `cash_flow_subcategory`, `cash_flow_party`, `cash_flow_difference_adjustment`, `cash_flow_reconciliation_audit`, `cash_day_account_position`, `cash_day_difference`, `cash_day_lock`, `cash_day_shift_close`, `cash_day_shift_close_position`, `fbm_cash_drawer_entry`, `fbm_cash_drawer_category` |
| Rentals (FBM) | `fbm_client`, `fbm_rental`, `fbm_rental_item` |
| Notifications | `follow_up_contact`, `follow_up_reminder`, `staff_email` |
| Import/migration | `import_upload`, `import_job`, `import_history_entry`, `migration_run`, `migration_row`, `migration_mapping` |
| Logs/audit | `audit_log`, `accounting_audit_log`, `future_account_audit_log`, `activity_event`, `activity_session` |
| Backup/system | `daily_db_backup_settings`, `daily_db_backup_history`, `root_backup_settings`, `root_backup_email_history`, `tenant_wipe_backup_history`, `recon_basket`, `schema_version` |

## 3. Tracking database — 11 tables (bind `tracking`)

Owned by Tasker, Payment Promises and Client Follow Up
(models carry `__bind_key__ = 'tracking'`; registry in
`full_db_sync/tracking.py::TRACKING_TABLES`, pinned by
`tests/test_tracking_db.py::test_registry_matches_models`).

**Storage by backend (owner decision 2026-12-17 — one database, one schema):**

* **PostgreSQL / Supabase:** all 11 tables live in the **`public` schema of
  the single database** — the `tracking` bind keeps its own engine (write
  isolation) but performs no schema translation. On first request,
  `app/services/tracking_consolidation.py` copies any legacy `tracking`
  schema into `public` (single transaction, count-verified, marker row,
  archive schema never dropped) and fails closed with table names if the
  public structure cannot accept the copy. An explicit online full reset
  clears both the live public tables and any dormant archive rows.
* **SQLite (local/tests/backups):** separate `ams_tracking.db` file, merged
  into single-file backups at export and split on restore.

| Module | Tables |
|---|---|
| Tasker | `tasker_task`, `tasker_item`, `tasker_event`, `tasker_deadline_reset`, `tasker_setting`, `tasker_cleanup_log` |
| Payment Promises | `payment_promise`, `payment_promise_event` |
| Client Follow Up | `client_followup_tab`, `client_followup_note`, `client_followup_event` |

Design rules (non-negotiable):

* **No foreign keys to any main-database table** — client/material are plain
  text snapshots (optional integer ref hints, never FKs).
* The only FKs are *within* the tracking bind (children-first delete order is
  the `TRACKING_TABLES` tuple).
* Backups merge these tables into the single artifact; restore/import split
  them back out; wipes clear both stores (see
  [09_OPERATIONS_RUNBOOK](09_OPERATIONS_RUNBOOK.md)).

## 4. Integrity conventions

* `PRAGMA foreign_keys=ON` on every connection (engine listeners).
* Bill numbers: `SB-<NS>-<seq>` / `MB NO.<n>` with collision detection
  (`bill_counter`, `entry_seq` permanent numbering on 8 transaction tables).
* Booking cancellation retains `booking_item` (even at zero), reduces `qty`, and
  records removed quantity in `cancelled_qty`; active sale allocations remain linked
  when a booked return offsets them. New `entry.type='CANCEL'` notes carry
  `booking_item_id=<id>` for exact revert; no schema change.
* Wipe classification (`app/services/full_wipe.py`): **BUSINESS_TABLES**
  (wiped), **PRESERVED_TABLES** (identity/config/system history — survive),
  **TRACKING** (own store + embedded legacy copies, wiped). Unknown tables
  abort a full wipe protectively.

* `bill_counter.namespace` IS unique (`unique=True` in
  `models/sales.py` — CHG-0086). Databases created before that declaration
  carried only a plain index, which made the PostgreSQL allocator's
  `ON CONFLICT (namespace)` fail with SQLSTATE 42P10 and rolled back every
  save needing an auto bill number (business data intact: the failure
  precedes the document insert). The allocator
  (`billing.get_next_bill_no`) therefore no longer assumes the constraint:
  it inserts only when the namespace is absent, serializes per namespace
  with a transaction-scoped advisory lock, locks all rows for the namespace
  `FOR UPDATE`, reads legacy duplicates at their maximum `count`, and
  updates every row. Reviewed PostgreSQL migration
  `0002_bill_counter_namespace_unique_index` (approval-required) adds
  `uq_bill_counter_namespace` to older databases;
  `SUPABASE_BILL_COUNTER_FIX.sql` folds duplicates first for manual runs.
  Every entry section allocates through this one function (GRN `GRN`,
  booking `BK`, material return `RTN`, payment `CP`, supplier payment
  `SP`, GRN payment `GP`, dispatch entry `EN`, stock adjustment `SA`,
  cement conversion `CC`, direct sale `SL`); the legacy Accounts-module
  copy (`blueprints/accounts/extra.py`) now delegates to it too
  (CHG-0087) — no second counter implementation may be reintroduced.
  The same constraint-free pattern guards delivery-person auto-creation
  (`lookups.get_or_create_delivery_person`: per-normalized-name advisory
  lock; model-created databases lack the reviewed normalized unique
  index), and permanent `entry_seq` stamping now installs in the
  PostgreSQL factory as well as SQLite, serialized per table by advisory
  lock on PostgreSQL.
* `user.username` has **no unique constraint in the ORM models** (legacy
  duplicates must stay resolvable by the login route, which tries active
  rows first — CHG-0085). On **PostgreSQL** the reviewed migration
  `0001_user_username_unique_index` adds
  `ix_user_username_lower_trim_unique` on `lower(trim(username))`
  (approval-required, idempotent `IF NOT EXISTS`), so duplicates —
  including manual table-editor inserts — are rejected by the database.
  The startup check (once per process, PostgreSQL) also clears redundant
  `password_plain` where a usable `password_hash` exists and warns about
  plaintext-only legacy rows.

## 5. Schema lifecycle

1. `db.create_all()` per bind (models are authoritative).
2. **Tracking migration** (`app/services/tracking_db.py`): embedded legacy
   tracking tables in the main file move to `ams_tracking.db` (previous
   tracking file archived as `ams_tracking.archived-<ts>.db`).
3. `_ensure_model_columns()` — bind-aware ALTER for missing model columns.
4. `app/services/auto_migrate.py` — numbered SQL `app/migrations/0001–0018`.
5. Defaults backfills (admin user, open-cement category, bill counter,
   permission defaults, account classifications …).

## 6. Backup artifact layout (single-file contract)

| Artifact | Layout |
|---|---|
| Daily backup | one `ams_db_<ts>.db` = main **+ merged tracking tables** |
| Maintenance backup | `backup_<ts>/database.sqlite3` (merged) + `uploads/` + `manifest.json` (sha256 + table list) |
| `.amsdb` snapshot | one SQLite file incl. `__ams_full_db_meta__` + merged tracking tables |

Restore/import always **split** the tracking tables back to `ams_tracking.db`.

---

## Change log (append-only — never rewrite)

- 2026-12-10 · Document created from recursive app study (87+11 tables counted live) · arena/cad15de0-amsv6 · (initial)
- 2026-12-16 · Cancellation lot metadata and active allocation preservation documented · arena/b378969f-amsv6 — CHG-0010 · 04_DATABASE_DESIGN.md

The draft PostgreSQL schema now requires unique bill-counter namespaces. The current SQLite allocator tolerates legacy duplicates by using their maximum count; the HTTPS preparation importer collapses duplicates only when no foreign key refers to the table. PostgreSQL runtime is not enabled.

2026-12-17 · Bill-counter migration preparation · Arena agent · SDLC/04_DATABASE_DESIGN.md

The draft PostgreSQL schema includes a partial unique cash-flow idempotency index; the HTTPS importer rejects duplicate non-NULL keys at preflight. No live schema migration has run.

2026-12-17 · Prepare cash-flow and reconciliation PostgreSQL transaction safety · Arena agent · SDLC/04_DATABASE_DESIGN.md

The draft PostgreSQL schema defines a normalized unique delivery-person name index. Import preflight catches SQLite-normalized duplicates; PostgreSQL collation differences need separate validation.

2026-12-17 · Stage delivery upsert and SQLite maintenance guards · Arena agent · SDLC/04_DATABASE_DESIGN.md
2026-12-19 · Consolidate PostgreSQL tracking schema into public: one database one schema, verified copy with archive kept, reset/importer/preflight aligned, SQLite split unchanged · working branch · 03_ARCHITECTURE_DESIGN.md, 04_DATABASE_DESIGN.md
2026-12-19 · CSV round-trip migration (SQLite to CSV to Supabase) and per-request single-database/table verification: append stops on PK conflicts before writing, replace scoped to manifest tables, counts verified or rollback; mismatch blocks with names · CHG-0059 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Reload check fix for live Supabase: allow platform-managed schemas (auth, storage, realtime, vault, extensions, graphql, graphql_public, pgbouncer, net, cron, supabase_functions, supabase_migrations, pgsodium) and treat migration_history and __ams_full_db_meta__ as optional bookkeeping; missing or truly unknown tables still block with names · CHG-0060 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Online full reset recognizes the ams_tracking_consolidation marker table and preserves its row through the wipe (reset-safe: no re-copy of a restored archive); unknown tables still abort before any delete · CHG-0061 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · CSV to Supabase admin sidebar page wraps the tested CSV round trip (SQLite export, read-only Supabase check, phrase-confirmed append/replace import) with no CLI or library behaviour change · CHG-0062 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · CSV to Supabase Step 1 now uploads the SQLite file picked from the operator's device (private temp names, cleaned after export) alongside the server-path option, bounded by MAX_UPLOAD_MB · CHG-0063 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-22 · CHG-0085: login reliability — active-twin precedence, cross-instance activity-backed throttle, PG connect/statement timeouts + transient SQLSTATE retry, redundant password_plain purge, no known-default passwords, approval-required unique username index migration, heartbeat/static/due polls silenced in request log · CHG-0085 · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · Fix History and Daily Breakdown 500 (E-dda219, E-176ae4): payment rows whose date_posted arrives as text crashed on strftime; new coerce_datetime helper in app/services/time_money.py normalises text, datetime and date values used by /tracking and /inventory/daily_transactions; tests/test_history_payment_string_dates.py added · arena/fe9f78f9-ams-supabase · 07_TESTING_QA.md, 04_DATABASE_DESIGN.md, 10_CHANGELOG.md
2026-12-26 · Date and datetime columns that load as text are converted once on load by app/services/text_dates.py for every model, so no page crashes on strftime (GRN E-4ce89a, History and Daily Breakdown E-dda219 and E-176ae4); unreadable values become blank; tests/test_grn_text_dates.py added · arena/fe9f78f9-ams-supabase · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md
2026-12-26 · CHG-0086: fix PostgreSQL bill-number allocation (SQLSTATE 42P10) — allocator no longer assumes a unique constraint on bill_counter.namespace (insert-if-absent + per-namespace advisory lock + MAX over legacy duplicates), BillCounter.namespace unique=True, reviewed approval-required migration 0002_bill_counter_namespace_unique_index, SUPABASE_BILL_COUNTER_FIX.sql dedupe script; verified on disposable PostgreSQL (old SQL reproduces 42P10, new allocator + concurrent first-use + dedupe all pass) · CHG-0086 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · CHG-0087: every entry section on PostgreSQL — legacy Accounts allocator delegates to the central bill allocator (no divergent copy), delivery-person auto-create serialized by per-name advisory lock (model-created DBs lack the normalized unique index), entry_seq listeners now installed by the PostgreSQL factory and serialized per table; verified all namespaces + concurrent delivery/entry inserts on disposable PostgreSQL built from the models with the bill_counter unique index dropped · CHG-0087 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
