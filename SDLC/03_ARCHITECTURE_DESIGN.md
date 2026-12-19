# 03 · Architecture & Design

> **LIVING DOCUMENT** — see [README THE RULE](README.md).
> Recount module sizes whenever the layout changes.

## 1. Shape

Flask application factory (`app:create_app`) + Flask-SQLAlchemy 3 + SQLite,
with a hybrid blueprint layout:

```
amsv6/
├── main.py / wsgi.py          entry points (dev / WSGI)
├── app/
│   ├── __init__.py            create_app: config, binds, bootstrap, workers
│   ├── hooks.py               CSRF, busy-retry, activity hooks
│   ├── migrations/            NNNN_*.sql auto-migrations (0001–0018)
│   ├── blueprints/            framework-side blueprint groups
│   │   ├── auth.py, core.py, api.py, migration.py
│   │   ├── masters/ sales/ ledgers/ reports/ ops/ misc/ system/
│   └── services/              97 domain service modules (the engine room)
├── blueprints/                feature modules (auto-discovered)
│   ├── tasker/ client_followup/ payment_promises/
│   ├── accounts/ inventory/ import_export/ data_lab.py
│   ├── admin.py, module_template.py (disabled template)
├── models/                    SQLAlchemy models (per-file, 2 binds)
├── utils/                     audit, reconciliation, module_loader, urdu …
├── full_db_sync/              pure-stdlib snapshot engine + tracking helpers
├── templates/  static/        153 Jinja templates, JS/CSS assets
├── tools/                     CLI: maintenance, restore_drill, data_status …
└── tests/                     pytest suite (see 07_TESTING_QA)
```

## 2. Layers and request flow

```
browser ─► Flask route (blueprint / core handlers)
             │  hooks: CSRF → login throttle → busy-retry wrapper
             ▼
          app/services/*  (domain logic: billing, accounting, FIFO, wipes …)
             ▼
          models (SQLAlchemy) ── bind None ──► ahmed_cement_v44_fresh.db
                     └────── bind 'tracking' ► ams_tracking.db
```

* **Module loader** (`utils/module_loader.py`) auto-registers every enabled
  module in `blueprints/` (`module_template` is the disabled example).
* **Services, not fat routes**: legacy ERP core was split into
  `app/services/*` (billing, ledgers, accounting, full_wipe, maintenance …).
* **`models/__base.py`** holds `db`, PK-timestamp helpers and bill-number
  normalisation used across models.
* **Background workers** (opt-in `AMS_ENABLE_BACKGROUND_WORKERS=1`): hourly
  backup worker, auto-reconcile worker, daily backup scheduler; all stand
  down during wipes (`state.WIPE_IN_PROGRESS`).

## 3. Key cross-cutting mechanisms

| Concern | Where | Notes |
|---|---|---|
| AuthN/AuthZ | `app/services/permissions.py`, `app/hooks.py` | roles + `can_*` flags; `/api` deny-by-default |
| CSRF | `app/hooks.py` | per-session token, form/header |
| Errors | `app/services/errors.py` | reference code + bounded log + retry |
| Busy/locks | `app/services/db_busy.py`, `locks.py` | retry budget, write-lock budget |
| Audit | `utils/audit.py`, `activity_capture.py` | audit_log + activity tables |
| Health | `app/services/health.py` | pre/post-bootstrap guard, snapshot baseline |
| Schema boot | `app/services/schema.py` | create_all, tracking migration, column ensure, defaults |
| Auto-migrate | `app/services/auto_migrate.py` | numbered SQL files, idempotent |
| Backup | `app/services/maintenance.py`, `daily_backup.py` | see 09_OPERATIONS_RUNBOOK |
| Wipe | `app/services/full_wipe.py`, `wipe.py` | classified tables, atomic reset |
| Snapshots | `full_db_sync/engine.py` (+`tracking.py`) | stdlib, portable, CLI+UI |
| Bilingual docs | `app/services/bilingual.py`, `bill_urdu.py`, `urdu_*` | receipts/ledgers |

## 4. Data isolation by design

* Tracking modules (Tasker, Payment Promises, Client Follow Up) use the
  SQLAlchemy bind **`tracking`** → `ams_tracking.db` on SQLite. On
  PostgreSQL the same bind renders into the **single `public` schema** (one
  database, one schema; a legacy `tracking` schema is consolidated on first
  request by `app/services/tracking_consolidation.py`). No cross-bind
  foreign keys; name snapshots instead of FKs to masters (see
  [04_DATABASE_DESIGN](04_DATABASE_DESIGN.md)).
* Public QR pages read via signed URLs with a narrow, explicit surface.

## 5. Boot sequence (`create_app`)

1. Resolve paths/env (instance dir, `APP_DB_PATH`, journal mode).
2. `ensure_instance_runtime` + `ensure_tracking_runtime` (files/pragma).
3. Config: SQLAlchemy URI + binds, backup/upload dirs, cookie policy.
4. `db.init_app` → error handling → FK pragma listeners (every engine).
5. Login manager, module loading, blueprint registration.
6. Bootstrap: v44 SQL bundle (optional) → `_bootstrap_database`
   (create_all → **tracking migration** → column ensure → defaults/admin →
   accounting backfills → indexes) → health check → warm caches.

## 6. Design decisions on record

* One SQLite file per store (main + tracking) instead of shared tables —
  physical isolation so tracking data can never mix with business data
  (FIXES-2026-12-10).
* Backup artifacts stay **single files** (tracking tables folded in at
  backup time, split out on restore) — no format change for emails/tools.
* Deletes in domain code are explicit and classified (see full_wipe
  registries) — unknown tables abort a full wipe rather than being dropped.

---

## Change log (append-only — never rewrite)

- 2026-12-10 · Document created from recursive app study · arena/cad15de0-amsv6 · (initial)

PostgreSQL dual-bind configuration is connected to the application factory (`app/postgres_factory.py`); since 2026-12-17 it performs no schema translation (single `public` schema; legacy `tracking` schema consolidated on first request). Separate binds do not share an atomic transaction.

2026-12-17 · PostgreSQL bind preparation and financial lock guard · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

The financial helper now supports PostgreSQL transaction-scoped advisory locking, currently called by direct-sale creation on PostgreSQL. Other writers still need compatible locking before PostgreSQL may be enabled.

2026-12-17 · PostgreSQL advisory lock and selected backup guards · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

A PostgreSQL-only decorator acquires the cooperative financial advisory lock before selected booking, sale edit/void, return, payment, GRN POST, dispatch and cement-conversion view bodies. This is not complete write-path coverage; the PostgreSQL runtime remains disabled.

2026-12-17 · Stage selected financial write view guards · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

Additional account, reconciliation, payment and inventory views acquire the cooperative PostgreSQL advisory lock at entry. Coverage is partial; internal services and transaction boundaries still need audit.

2026-12-17 · Extend financial view guards and audit transaction boundaries · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

On PostgreSQL, cash-flow index setup performs no runtime DDL, and reconciliation cleanup before balance reads stays in the caller transaction. Advisory lock coverage and PostgreSQL bootstrap remain incomplete.

2026-12-17 · Prepare cash-flow and reconciliation PostgreSQL transaction safety · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

The factory rejects non-SQLite test-config bind overrides before filesystem setup. Selected PostgreSQL financial service entries require a marker tied to the current outer transaction after advisory-lock acquisition; this does not cover all writers.

2026-12-17 · Fail closed for config overrides and selected financial services · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

Selected booking cancellation, GRN edit, reconciliation, loan and dispatch views acquire the staged PostgreSQL advisory lock; related services check the active transaction marker. Complete writer and transaction-boundary coverage is not established.

2026-12-17 · Stage guards for remaining named financial views · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

The shared photo saver uses private Supabase Storage when SUPABASE_URL is configured. The authenticated upload endpoint signs referenced object keys and refuses local files in that mode. Delivery-specific upload handling and PostgreSQL runtime remain incomplete.

2026-12-17 · Wire shared photo Storage preparation · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

An experimental direct PostgreSQL importer supports separate frozen primary and tracking SQLite sources, empty reviewed destination tables, batched inserts and a second self-reference pass. PostgreSQL runtime remains disabled.

2026-12-17 · Prepare direct importer and Vercel routing · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md

DATABASE_URL now selects an experimental PostgreSQL factory with separate primary/tracking engines and no SQLite file bootstrap. Database schema and data must already exist; full feature and locking correctness are unverified.

2026-12-17 · Experimental PostgreSQL bootstrap and delivery photo upload · Arena agent · SDLC/03_ARCHITECTURE_DESIGN.md
2026-12-18 · Require PostgreSQL DATABASE_URL at runtime; load local .env without SQLite fallback · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Runtime uses the PostgreSQL factory and refuses missing `DATABASE_URL`; isolated programmatic tests can explicitly use SQLite.
2026-12-18 · Verify complete user records remain unchanged before committing online reset · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Online full reset locks users and compares complete user rows to a transaction-local PostgreSQL snapshot before allowing commit; a mismatch aborts the reset.
2026-12-18 · Add read-only administrator preview for PostgreSQL migration manifests and history · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

The PostgreSQL request gate checks a checksummed ordered migration manifest, serializes pending updates with a transaction advisory lock, and records transactional history in ams_migration.history. The initial empty history does not prove an existing schema matches.

2026-12-17 · Implement transactional PostgreSQL update gate and administrator approval · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Consolidate PostgreSQL tracking schema into public: one database one schema, verified copy with archive kept, reset/importer/preflight aligned, SQLite split unchanged · working branch · 03_ARCHITECTURE_DESIGN.md, 04_DATABASE_DESIGN.md
