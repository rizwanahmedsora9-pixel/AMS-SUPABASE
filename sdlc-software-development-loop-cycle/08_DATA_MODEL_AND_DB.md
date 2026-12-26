---
title: Data Model and Database
doc_version: 1.0.10
last_updated: 2026-12-26
owner: UNVERIFIED
status: living
update_triggers: schema/migration/table/column/index/data-lifecycle change
---

# 08 · Data Model & Database

SQLite + SQLAlchemy (Flask-SQLAlchemy 3.1). **Two physical databases**; schema
version **v44**; naive timestamps in **Asia/Karachi** (`pk_model_now`, `models/__base.py`).
Measured 2026-12-10: **98 tables** = 87 main + 11 tracking.


> A read-only Supabase migration inventory is in `../docs/migration/SUPABASE_INVENTORY.md`. Runtime remains SQLite; migration is not complete.


> Preparation artifacts now include a snapshot-based, unvalidated PostgreSQL schema draft and `../docs/migration/SUPABASE_AUDIT.md` (static locations plus column and FK inventory). SQLite remains authoritative.


> The offline importer defers nullable self-FKs in a second pass and emits identity-reset SQL. This is not an atomic target migration; review the snapshot-specific sequence script before use.


> Direct PostgreSQL remains unsupported; boot, tracking, migrations and concurrency are blockers listed in `../docs/migration/POSTGRES_DEPLOYMENT_AUDIT.md`.


> Draft PostgreSQL schema adds a partial unique cash-flow idempotency index. Import preflight rejects duplicate non-NULL keys; existing PostgreSQL projects need an explicit migration.


> Draft PostgreSQL unique index normalizes delivery names with lower(trim(name)); SQLite preflight detects some but not necessarily all PostgreSQL collation conflicts.


> Documentation is grouped by purpose under `docs/`; root runtime and migration commands retain their existing paths. Historical records may refer to earlier locations.

## 1. Engine & files

| Bind | File (default) | Set by | Contents |
|------|----------------|--------|----------|
| default | `instance/ahmed_cement_v44_fresh.db` | `APP_DB_PATH` (`app/__init__.py:48–56`, `wsgi.py:11`) | business + system (87 tables) |
| `tracking` | `instance/ams_tracking.db` | `TRACKING_DB_PATH` (`app/__init__.py:78–82`) | Tasker, Payment Promises, Client Follow Up (11 tables) |

> **PostgreSQL (Supabase): one database, one schema.** The `tracking` bind
> shares the same URL with **no schema translation**, so all 11 tables live in
> `public`. A legacy `tracking` schema is consolidated into `public` on first
> request (`app/services/tracking_consolidation.py`): rows copied and
> count-verified inside one transaction, marker row written, archive schema
> kept untouched, structural mismatch fails closed. SQLite keeps the separate
> file.

- Journal: WAL by default; `DELETE` forced on PythonAnywhere (`wsgi.py:41–49`), overridable via `SQLITE_JOURNAL_MODE`.
- Every connection: `PRAGMA foreign_keys=ON`, `busy_timeout=15000` (`app/__init__.py:275–290`).
- Retired files never opened: `ahmed_cement.db`, `ahmed_cement_v44.db` (`app/__init__.py:50–54`).
- The provided `old data bases/AMS_FULL_20261216-080313.amsdb` snapshot is tracked; cancellation regression tests copy it to a temporary database and never modify the original.

## 2. ERD (core business flow)

```mermaid
erDiagram
    client ||--o{ booking : "places"
    booking ||--|{ booking_item : contains
    booking ||--o{ booking_allocation : "allocated to sales"
    direct_sale ||--|{ direct_sale_item : contains
    direct_sale }o--|| direct_sale_draft : "held/resumed from"
    direct_sale ||--o| invoice : "generates"
    booking_allocation }o--|| booking_item : references
    booking_allocation }o--|| direct_sale_item : references
    direct_sale_item }o--|| material : "product"
    direct_sale_item }o--o{ grn_allocation : "costed from"
    grn ||--|{ grn_item : contains
    grn ||--o{ grn_charge : "charges"
    grn_item ||--o{ grn_allocation : "consumed by sales"
    grn_item ||--o{ cement_conversion_layer : "cost layers"
    cement_conversion ||--o{ cement_conversion_layer : layers
    entry ||--o{ grn_allocation : "legacy stock rows"
    pending_bill }o--o| direct_sale : "receivable of"
    pending_bill }o--o| booking : "receivable of"
    payment }o--|| client : "received from"
    payment ||--o{ waive_off : "settled by discount"
    material_return ||--|{ material_return_item : contains
    material_return }o--o| direct_sale : "source sale (booked return)"
    supplier ||--o{ grn : "supplies"
    supplier ||--o{ supplier_payment : "paid"
    grn ||--o{ supplier_payment : "paid via grn_id"
    delivery_person ||--o{ delivery_person_payment : "paid"
    delivery_person ||--o{ sale_delivery_persons : "assigned"
    direct_sale ||--o{ sale_delivery_persons : "delivered by"
    account ||--o{ account_transaction : "moves money"
    cash_flow_entry }o--|| account : "on account"
    cash_flow_entry }o--o{ cash_flow_category : "categorized"
    account ||--o{ account_reconciliation : "reconciled"
```

Full column lists per table: extract live with
`python -c "from app import create_app; … db.metadata.tables"` (see ledger) or
[`../SDLC/04_DATABASE_DESIGN.md`](../SDLC/04_DATABASE_DESIGN.md) §2.

## 3. Tables by domain (main DB — 87)

| Domain | Tables (count) |
|--------|----------------|
| Identity/config (9) | `user`, `user_login_session`, `settings`, `terms_and_conditions`, `sidebar_category`, `sidebar_item`, `system_lock`, `root_recovery_code`, `schema_version` |
| Masters (10) | `client`, `client_category`, `supplier`, `material`, `material_category`, `service`, `delivery_person`, `account`, `account_category`, `staff_email` |
| Sales/booking (16) | `booking`, `booking_item`, `booking_allocation`, `booking_allocation_repair_archive`, `direct_sale`, `direct_sale_item`, `direct_sale_draft`, `invoice`, `pending_bill`, `payment`, `waive_off`, `material_return`, `material_return_item`, `bill_counter`, `sale_delivery_persons`, `delivery_rent` |
| Stock/purchasing (9) | `entry`, `stock_adjustment`, `grn`, `grn_item`, `grn_allocation`, `grn_charge`, `cement_conversion`, `cement_conversion_layer`, `delivery`, `delivery_item`* |
| Delivery (2) | `delivery_person_payment`, `sale_delivery_persons` (listed above) |
| Accounts/cash (19) | `account_transaction`, `account_reconciliation`, `loan_party`, `loan_movement`, `cash_flow_entry`, `cash_flow_entry_audit`, `cash_flow_category`, `cash_flow_subcategory`, `cash_flow_party`, `cash_flow_difference_adjustment`, `cash_flow_reconciliation_audit`, `cash_day_account_position`, `cash_day_difference`, `cash_day_lock`, `cash_day_shift_close`, `cash_day_shift_close_position`, `fbm_cash_drawer_entry`, `fbm_cash_drawer_category`, `recon_basket` |
| Rentals FBM (3) | `fbm_client`, `fbm_rental`, `fbm_rental_item` |
| Notifications (3) | `follow_up_contact`, `follow_up_reminder`, `staff_email`* |
| Import/migration (6) | `import_upload`, `import_job`, `import_history_entry`, `migration_run`, `migration_row`, `migration_mapping` |
| Logs/audit (5) | `audit_log`, `accounting_audit_log`, `future_account_audit_log`, `activity_event`, `activity_session` |
| Backup/ops (6) | `daily_db_backup_settings`, `daily_db_backup_history`, `root_backup_settings`, `root_backup_email_history`, `tenant_wipe_backup_history`, `delivery`* |

\* counts overlap slightly; authoritative list is the metadata dump (VERIFIED, 2026-12-10).

**Tracking DB — 11 tables** (`__bind_key__='tracking'`, `models/{tasker,followup,payment_promise}.py`):

| Module | Tables |
|--------|--------|
| Tasker (6) | `tasker_task`, `tasker_item`, `tasker_event`, `tasker_deadline_reset`, `tasker_setting`, `tasker_cleanup_log` |
| Payment Promises (2) | `payment_promise`, `payment_promise_event` |
| Client Follow Up (3) | `client_followup_tab`, `client_followup_note`, `client_followup_event` |

Registry pinned by `tests/test_tracking_db.py::test_registry_matches_models`
against `full_db_sync/tracking.py::TRACKING_TABLES`. **Design rule:** no cross-bind
FKs; tracking rows name-snapshot masters (e.g. `client_name` not `client_id`).

## 4. Key invariants & money handling

- **Minor units:** money columns paired `*_minor` (int paisa) alongside float — e.g.
  `cash_flow_entry.amount_minor`, `account.balance_minor` (`models/cash.py`).
  `INFERRED:` minor columns are the precision-safe source; float columns legacy.
- **Idempotency:** mutating money APIs carry `idempotency_key` + payload hash
  (`payment`, `direct_sale`, `supplier_payment`, `cement_conversion`).
- **Void, don't delete:** `is_void` + `voided_by/at/reason` on business rows;
  `void_rebuild.py` rewrites derived balances after voids.
- **Bill numbers:** `manual_bill_no` + `auto_bill_no` + `bill_counter(namespace,count)`
  (`models/sales.py:194`); `namespace` is unique in the model (CHG-0086) and
  backed by `uq_bill_counter_namespace` on PostgreSQL (migration 0002; older
  databases have only the plain index until it is approved, which the
  allocator tolerates: insert-if-absent + advisory lock + MAX over legacy
  duplicates). Uniqueness of issued bills enforced in billing service,
  collision page exists.
- **Optimistic concurrency:** `revision` columns (`cash_flow_entry`, `grn`, `account`).
- **Entry seq:** `entry_seq` on high-volume docs (`app/services/entry_seq.py`, migration 0016).
  Installed by both factories (CHG-0087 — the PostgreSQL factory previously
  missed it, leaving Supabase entries unnumbered); on PostgreSQL stamping is
  serialized per table by a transaction advisory lock. All bill-number
  allocation goes through the single `billing.get_next_bill_no` (the legacy
  Accounts-module copy delegates to it, CHG-0087).
- **Booking cancellation:** `booking_item.qty` is current quantity; `cancelled_qty` is cumulative
  removed quantity, not subtracted again. Zeroed lines stay present. New `entry.type='CANCEL'`
  notes carry `booking_item_id=<id>` for exact revert; active `booking_allocation` rows are
  preserved even when a booked return offsets their historical gross quantity. No schema change.

## 5. Migrations

- CHG-0086: `0002_bill_counter_namespace_unique_index` (approval-required,
  idempotent) adds `uq_bill_counter_namespace` on
  `bill_counter(namespace)` in PostgreSQL. Fixes SQLSTATE 42P10 on databases
  created from the pre-unique model; approve once via Settings → Online
  updates (run `SUPABASE_BILL_COUNTER_FIX.sql` first if duplicate counter
  rows block the index). The allocator works correctly before approval.
- CHG-0085: `0001_user_username_unique_index` (approval-required,
  idempotent) adds `ix_user_username_lower_trim_unique` on
  `lower(trim(username))` in PostgreSQL only. The ORM models intentionally
  keep no unique constraint so legacy duplicate rows on other deployments
  stay resolvable (login tries active rows first); PostgreSQL rejects new
  duplicates at the database level. The same startup check that gates
  table shape also purges redundant `password_plain` once per process.

- **Mechanism:** numbered SQL files `app/migrations/0001…0018_*.sql`, applied on every
  boot by `app/services/auto_migrate.py` (idempotent; duplicate-column statements are
  re-run tolerated — see boot log). Gated by `MIGRATIONS_ALLOW_DESTRUCTIVE` (default off).
- **Baseline:** `schema.py::_bootstrap_database` → `create_all` → tracking migration →
  `_ensure_model_columns` → defaults/admin → backfills → indexes.
- **Catalog:** see `app/migrations/README.md`; highlights: 0003–0005 GRN landed cost,
  0006 daily recon counters, 0011 client ledger QR token, 0013 indexes, 0014 stock
  adjustment lost ledger, 0015 loan party two-way, 0017 activity log, 0018 bag→open cement.
- v44 SQL bundle is optional and **not in the repo** (`app/__init__.py:447` comment) —
  `UNVERIFIED:` whether production ships one.
- **Reload verification (PostgreSQL, every request):**
  `app/services/startup_database_check.py` re-confirms the app uses exactly one
  database (both binds) and that `public` holds exactly the expected table set —
  missing or unknown tables and unexpected schemas pause app use with the names
  listed on the blocked page (fail-closed, read-only, nothing created or dropped).
  Allowed extras in `public`: `ams_tracking_consolidation` marker,
  `migration_history`, `__ams_full_db_meta__` and tables from applied additive
  migrations. Allowed schemas: `public`, `ams_migration`, legacy `tracking`
  (archive) and the Supabase-managed platform schemas (`auth`, `storage`,
  `realtime`, `vault`, `extensions`, `graphql`, `graphql_public`, `pgbouncer`,
  `net`, `cron`, `supabase_functions`, `supabase_migrations`, `pgsodium`).
- **CSV migration path:** `migrate_sqlite_to_supabase.py --csv-export/--csv-import`
  moves any SQLite database through per-table CSVs + checksummed manifest into
  `public` (compatibility check first; append stops on PK conflicts; replace scoped
  to the manifest tables; counts verified or rollback) — see §2.9 of technical design.

## 6. Data lifecycle

| Stage | Mechanism |
|-------|-----------|
| Create | route → service → model insert (audit row via `utils/audit.py` / `activity_capture.py`) |
| Update | `revision` bump + audit before/after JSON |
| Soft delete | `is_void` (business), `is_active` (masters) |
| Hard delete | only explicit wipe flows with registry classification (`full_wipe.py`: BUSINESS/PRESERVED/TRACKING); unknown table → abort |
| Retention | temp files 24 h (`TEMP_RETENTION_SECONDS=86400`), import artifacts (`IMPORT_ARTIFACT_RETENTION_SECONDS`), backup keep-count (`BACKUP_RETENTION=3`) |
| Backup | single-file `.amsdb`/`.amsenc`; tracking tables folded in at backup, split on restore (`app/services/tracking_db.py`, `full_db_sync/`) |
| Health | pre/post-bootstrap drop-ratio guard + `health_snapshot.json` (`app/services/health.py`) |

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Initial data-model doc from metadata dump (98 tables), migration list, lifecycle study | AI agent (Arena) | CHG-0001 |
| 2026-12-16 | Documented cancellation lot metadata and preserved active allocation history | AI agent (Arena) | CHG-0010 |
| 2026-12-17 | Added reload single-database/table verification and CSV migration path notes | AI agent (Arena) | CHG-0059 |

| 2026-12-17 | Supabase migration groundwork; SQLite remains active | AI agent (Arena) | CHG-0014 |

| 2026-12-17 | Supabase audit and offline migration preparation | AI agent (Arena) | CHG-0015 |

| 2026-12-17 | Two-pass importer and planned HTTPS transaction migration | AI agent (Arena) | CHG-0016 |

| 2026-12-17 | Direct PostgreSQL deployment audit and fail-closed guard | AI agent (Arena) | CHG-0018 |

| 2026-12-17 | Prepare cash-flow and reconciliation transaction safety | AI agent (Arena) | CHG-0025 |

| 2026-12-17 | Stage PostgreSQL driver upsert and selected maintenance guards | AI agent (Arena) | CHG-0027 |

| 2026-12-17 | Organize documentation by purpose | AI agent (Arena) | CHG-0036 |
