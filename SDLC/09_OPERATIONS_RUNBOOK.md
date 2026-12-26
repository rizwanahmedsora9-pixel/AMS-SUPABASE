# 09 · Operations Runbook

> **LIVING DOCUMENT** — see [README THE RULE](README.md).
> New env var / backup surface / recovery step → update here.

## 1. Run modes

* Dev: `python main.py` (see `LOCAL_RUN.md`).
* Prod: WSGI (`wsgi.py`) — e.g. PythonAnywhere; set `AMS_HTTPS=1` behind TLS.
* Background work is **off by default** in web workers:
  `AMS_ENABLE_BACKGROUND_WORKERS=1` turns on hourly/daily backups and
  auto-reconcile.

## 2. Data files

| File | Purpose |
|---|---|
| `instance/ahmed_cement_v44_fresh.db` | main database |
| `instance/ams_tracking.db` | tracking modules (Tasker/Promises/Follow Up) |
| `instance/ams_tracking.archived-<ts>.db` | archive created when a migration replaces a populated tracking file |
| `instance/secret_key`, `instance/logs/`, `instance/storage/` | secrets, logs, temp |
| `backups/db/` (`BACKUP_DIR`) | maintenance backups (`backup_<ts>/`) |
| `backups/db/` daily files | `ams_db_<ts>.db` (email/download) |

## 3. Backup surfaces (all carry the tracking data inside)

| Surface | Trigger | Artifact |
|---|---|---|
| Daily DB backup | scheduler / Settings → run-now / download | single `ams_db_<ts>.db` (merged tracking tables), optional email + `AMSENC1` encryption |
| Maintenance backup | hourly worker / tools | `backup_<ts>/{database.sqlite3 (merged), uploads/, manifest.json}` |
| Root hourly zip | root backup settings | zip of a maintenance backup |
| `.amsdb` snapshot | Import/Export page or `python -m full_db_sync export` | one portable SQLite file (merged) |

Retention: `BACKUP_RETENTION` (maintenance), `keep_days` (daily),
`keep_history_count` (root zip).

## 4. Restore procedures

1. **Maintenance backup → live** (`tools/maintenance.py restore <dir> --confirm`,
   or app maintenance UI): validates manifest+hashes → pre-restore safety
   backup → restores DB+uploads → **splits tracking tables back into
   `ams_tracking.db`** → rollback path also re-splits from the safety backup.
2. **`.amsdb` snapshot → live** (Import/Export → Full DB import): automatic
   pre-import backup of main **and** tracking files → clean_replace (or
   append) → tracking rows land in `ams_tracking.db`, main file stays free of
   tracking tables.
3. **Old single-file backup copied over the main DB by hand**: next boot
   auto-migrates the embedded tracking tables into `ams_tracking.db`
   (archiving a populated tracking file first). No manual step needed.
4. **Encrypted daily backup**: decrypt with `tools/restore_drill.py` + the
   out-of-band passphrase; the drill verifies the restored view.

## 5. Wipes (data reset)

* Settings → Data Wipe: tick datasets (live preview), type `DELETE SELECTED`
  (or `DELETE ALL DATA` with hard-delete override). Full wipe clears business
  tables **and the tracking database** in one transaction; identity, config
  and system history survive (`PRESERVED_TABLES`).
* Selective "Tasker · Payment Promises · Client Follow Up" target wipes only
  the tracking store.
* Accounts-domain wipe (admin page) resets financial domains only.
* `python -m full_db_sync clean --db … --confirm` clears a database file
  including its tracking store.

## 6. Health & monitoring

* `instance/health_snapshot.json` — boot-time baseline; row-count drops warn
  (`DB_HEALTH_DROP_*`).
* Logs in `instance/logs/` (`AMS_LOG_MAX_BYTES`, `AMS_LOG_BACKUP_COUNT`).
* `/system_report`, `/activity_log`, `/api/audit/financial-integrity` for
  in-app diagnostics; `tools/data_status.py` counts every table.
* Busy contention: retry budget `AMS_BUSY_RETRY_BUDGET_SECONDS`; wipe runs
  set `state.WIPE_IN_PROGRESS` so workers stand down.

## 7. Key environment variables (full list in code: `os.environ.get(...)`)

| Var | Default | Meaning |
|---|---|---|
| `APP_DB_PATH` | `instance/ahmed_cement_v44_fresh.db` | main DB file |
| `TRACKING_DB_PATH` | `<main dir>/ams_tracking.db` | tracking DB file |
| `AMS_SCHEMA_VERSION` | `v44` | schema generation |
| `BACKUP_DIR` | `backups/db` | backup root |
| `AMS_ENABLE_BACKGROUND_WORKERS` | off | backup/reconcile workers |
| `AMS_DAILY_BACKUP_SCHEDULER` | on | daily backup scheduler |
| `AMS_BACKUP_ENCRYPTION_ENABLED` / `_PASSWORD` | off | AMSENC1 email encryption |
| `AMS_BACKUP_SMTP_PASSWORD` | — | SMTP secret (env only) |
| `AMS_HTTPS` | off | secure cookies |
| `PUBLIC_BASE_URL` | — | QR link origin behind proxies |
| `FULL_DB_SYNC_ENABLED` | on | snapshot import/export UI |
| `MAX_UPLOAD_MB` | 64 | upload cap |
| `MIN_FREE_DISK_BYTES` | 100 MB | backup disk floor |
| `DEFAULT_ADMIN_USER` / `_PASSWORD` | Admin | first-run bootstrap only |
| `SQLITE_JOURNAL_MODE` | auto WAL/DELETE | override journal mode |

## 8. Incident quick refs

* **"database is locked"** → `TROUBLESHOOT_500.md`, `PATCH-DB-LOCKED-FIX.md`;
  wait out busy budget; avoid manual file copies while workers run.
* **500 on boot** → `TROUBLESHOOT_500.md`; check `AMS_BOOTSTRAP_ERROR` and logs.
* **Tracking rows "missing"** → check `ams_tracking.db` exists beside the main
  DB; look for `ams_tracking.archived-*.db`; boot logs mention migrations.

---

## Change log (append-only — never rewrite)

- 2026-12-10 · Document created; tracking-database procedures included · arena/cad15de0-amsv6 · (initial)

Full SQLite file snapshot export/import and daily backup save/run/download refuse non-SQLite engines; other maintenance routes still require review. PostgreSQL runtime remains disabled.

2026-12-17 · PostgreSQL advisory lock and selected backup guards · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

SQLite post-import integrity verification and selected-data reset fail closed for non-SQLite engines; this does not establish full maintenance coverage.

2026-12-17 · Stage delivery upsert and SQLite maintenance guards · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

SQLite session heartbeat refuses non-SQLite engines before opening a local database file; other maintenance paths still require review.

2026-12-17 · Stage guards for remaining named financial views · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

vercel.json provides candidate Flask/static routing, but the app still rejects DATABASE_URL. Do not deploy as a working PostgreSQL application; direct import is experimental and requires a disposable empty target.

2026-12-17 · Prepare direct importer and Vercel routing · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

DATABASE_URL is no longer rejected. Use a disposable staging project only: schema, tracking namespace, RLS, import compatibility and concurrent writers have not been validated. SECRET_KEY is required; Vercel uses NullPool.

2026-12-22 · CHG-0085 login reliability (operations notes)

* PostgreSQL connections are time-bounded: `AMS_PG_CONNECT_TIMEOUT_SECONDS`
  (default 5) and `AMS_PG_STATEMENT_TIMEOUT_MS` (default 120000, 0 disables)
  in `app/services/postgres_config.py`. An unreachable Supabase now fails
  fast (~5 s to the clean 503 page) instead of hanging to the platform
  timeout. Keep `DATABASE_URL` on the Supabase **pooler** (port 6543).
* After deploying CHG-0085, an administrator must approve migration
  `0001_user_username_unique_index` once (Settings → Online updates →
  confirm backup + type `APPLY UPDATE`). Until then business pages redirect
  admins to the review screen; login keeps working. It fails safely (no
  changes) if duplicate usernames still exist — merge them first.
* CHG-0086 (bill numbers on PostgreSQL): if saving a sale fails with
  "there is no unique or exclusion constraint matching the ON CONFLICT
  specification" (SQLSTATE 42P10), the live `bill_counter` table lacks the
  unique index on `namespace` — all business data is intact, only the
  counter insert is rejected. Deploying CHG-0086 alone restores saving
  (the allocator no longer needs the constraint). Then approve migration
  `0002_bill_counter_namespace_unique_index` once in Settings → Online
  updates for the permanent database-level fix. If that approval fails,
  duplicate counter rows exist: run `SUPABASE_BILL_COUNTER_FIX.sql` in the
  Supabase SQL editor (keeps lowest id + MAX(count) per namespace, then
  adds the same index) and approve again.
* CHG-0087 (all entry sections): GRN, booking, material return, accounts
  expenses/payments, cash flow, dispatch, stock and cement entries all
  allocate bill/entry numbers through the single allocator fixed in
  CHG-0086 — including the Accounts module, whose legacy allocator copy
  now delegates to it. If any entry section still shows the 42P10
  ON CONFLICT error, the running deployment predates CHG-0086/0087 (this
  branch must be merged/deployed); there is no per-section setting.
  Permanent `entry_seq` numbers are also now stamped on PostgreSQL
  (they were SQLite-factory-only), so lists keep their numbering on
  Supabase.
* The presence heartbeat still POSTs every 60 s per visible tab, but it
  writes **no** log rows (one `activity_session` row per session only) and
  successful polls no longer appear in the Server/request log. Heartbeat
  lines seen in Logs are either that request log (now silenced) or rows
  written before the CHG-0084-era fixes — old rows are never auto-deleted.
  Optional cleanup of pre-fix generic audit rows, in the Supabase SQL
  editor (preview first):
  `SELECT count(*) FROM audit_log WHERE action LIKE '%activity_heartbeat%';`
  then the same with `DELETE`.

2026-12-17 · Experimental PostgreSQL bootstrap and delivery photo upload · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

Use --direct --tracking-database PATH --check-target with DATABASE_URL to identify target schema and text-length problems before any experimental staging import. The check does not write or repair data; investigate findings without truncating or weakening constraints blindly.

2026-12-17 · Read-only migration preflight · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

The staging migration assistant loads .env, checks back/ backups and the destination, and asks for explicit IMPORT confirmation before writing. It never widens columns or truncates data. The direct execute CLI now performs the same preflight. Stop all writers, restrict staging access and preserve backups; errors require review.

2026-12-17 · Guided staging migration and local PostgreSQL tests · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

Old repository snapshot and historical reports were removed; do not store real backups in Git. Existing Git history may still contain the removed snapshot. Keep backups securely outside the repository.

2026-12-17 · Remove historical snapshot and audit reports · Arena agent · 09_OPERATIONS_RUNBOOK.md

Dated FIXES-2026 notes now live in docs/history/. The root README is a navigation index and .env.example shows blank PostgreSQL, application-secret and Supabase settings. Do not commit local backups or credentials.

2026-12-17 · Organize historical fix notes and clarify configuration · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

Operational guides now live in `docs/operations/`; PostgreSQL/Supabase preparation and caveats are in `docs/migration/`. Root runtime entry points, SQL files and CLI commands are unchanged. See `docs/README.md` for the navigation map.

2026-12-17 · Organize documentation by operational purpose · Arena agent · 09_OPERATIONS_RUNBOOK.md

Historical release metadata is grouped under `docs/history/releases/`, old audit evidence under `archives/audits/`, and old release packages under `archives/releases/`. Migration guidance is at `docs/migration/MIGRATION_STEPS.md`. Historical scripts and manifests may refer to previous locations and require review before use.

2026-12-17 · Organize historical artifacts and release metadata · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

The SQLite to Online page is preview-only. It is not a restore or append facility. Destination checks, secure maintenance mode, rollback, concurrency, schema parity and actual PostgreSQL imports remain unimplemented.

2026-12-17 · Add read-only SQLite backup preview · Arena agent · 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Require PostgreSQL DATABASE_URL at runtime; load local .env without SQLite fallback · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Normal runtime requires PostgreSQL `DATABASE_URL`; `python main.py` loads the project-root `.env` without overriding environment variables. Missing configuration fails instead of opening SQLite. Keep existing backups. PostgreSQL remains staging-only pending validation.
2026-12-18 · Rename SQLite backup preview to SQLite to Online · working branch · 01_PRD.md, 06_UX_UI_FLOWS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Clarify and hide unavailable online data-reset controls while retaining safety guard · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Online PostgreSQL has an experimental full reset enabled in Settings, preserving user accounts and table structures but clearing settings, audit history and recovery codes. Uploaded files and backups remain. Unrecognized tables block the reset. Selective reset remains blocked. Take and verify a restorable backup and stop all other writers first. The reset uses one transaction across public and tracking, without CASCADE or resetting sequences; unexpected tables, triggers or dependencies block it. Settings may need to be configured again; migration history is also erased. Check the database before retrying if the commit outcome is unknown.
2026-12-18 · Add confirmed online full reset in one PostgreSQL transaction; selective reset remains unavailable · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Online full reset preserves user accounts and schema only; block unknown tables · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Enable confirmed full online reset in Settings · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Report safe actionable reasons when online reset is blocked · working branch · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Online reset preflight failures now report missing tracking tables, unknown tables, lock contention, permissions or dependency categories without displaying connection strings. A reported block does not establish the cause until its specific message is seen.
2026-12-18 · Wait briefly for transient PostgreSQL reset locks while retaining rollback on timeout · working branch · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Online full reset waits up to 8 seconds for each contested PostgreSQL lock; persistent contention or deadlock still aborts. Tasker polling may contend; stop other users and imports before retrying.
2026-12-18 · Verify complete user records remain unchanged before committing online reset · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Full online reset preserves all user account rows and checks their full contents before commit; a mismatch stops the reset. Login sessions, settings and history are separate and are cleared.
2026-12-18 · Add read-only administrator preview for PostgreSQL migration manifests and history · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

The first request initializes protected migration history and applies reviewed safe additions. For approval-required updates, stop other writers, verify a restorable backup, sign in as admin and review the displayed SQL. A failed check blocks normal use; inspect permissions, connections, migration files and server logs. History schema creation requires CREATE SCHEMA privilege. Existing schema is not baselined or compared: the empty manifest does not prove compatibility, and future migrations must explicitly account for the deployed schema. Restart old app instances before updating.

2026-12-17 · Implement transactional PostgreSQL update gate and administrator approval · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

To ship a reviewed update, add `NNNN_name.sql` under `app/postgres_migrations/` and append an ordered manifest entry with `id`, `description`, `risk` (`additive` or `approval_required`), `filename`, and the lowercase SHA-256 `checksum` of the exact SQL file bytes. Never edit already applied migrations or reorder history. Automatic SQL is restricted to new tables with simple columns/keys and nullable columns without defaults; unsupported DDL fails closed. This is a deliberately limited versioned-DDL mechanism, not a general-purpose migration or data transformation engine.
2026-12-18 · Add partial read-only SQLite-to-online target schema check; import remains unavailable · working branch · 02_SRS.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · CSV migration path and reload single-database check · Arena agent · SDLC/09_OPERATIONS_RUNBOOK.md

Any SQLite AMS database can be moved to Supabase through CSV: export with `python migrate_sqlite_to_supabase.py MAIN --tracking-database TRACKING --csv-export DIR` (validates the source first, no network), dry-run `--csv-import DIR` with DATABASE_URL for a read-only compatibility report, then `--execute --confirm-nonproduction` to write (`--mode replace` truncates only the manifest tables first). The import is one transaction: checksums verified, append stops and reports primary-key conflicts before writing, counts must match or rollback, sequences rebased. On every request the app re-confirms it runs on exactly one database with a matching `public` table set; a mismatch pauses normal use and lists the offending names on the blocked page — fix the database and reload; no restart needed.
2026-12-19 · CSV round-trip migration (SQLite to CSV to Supabase) and per-request single-database/table verification: append stops on PK conflicts before writing, replace scoped to manifest tables, counts verified or rollback; mismatch blocks with names · CHG-0059 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Reload check fix for live Supabase: allow platform-managed schemas (auth, storage, realtime, vault, extensions, graphql, graphql_public, pgbouncer, net, cron, supabase_functions, supabase_migrations, pgsodium) and treat migration_history and __ams_full_db_meta__ as optional bookkeeping; missing or truly unknown tables still block with names · CHG-0060 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Online full reset recognizes the ams_tracking_consolidation marker table and preserves its row through the wipe (reset-safe: no re-copy of a restored archive); unknown tables still abort before any delete · CHG-0061 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · CSV to Supabase admin sidebar page wraps the tested CSV round trip (SQLite export, read-only Supabase check, phrase-confirmed append/replace import) with no CLI or library behaviour change · CHG-0062 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · CSV to Supabase Step 1 now uploads the SQLite file picked from the operator's device (private temp names, cleaned after export) alongside the server-path option, bounded by MAX_UPLOAD_MB · CHG-0063 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-20 · Schema type repair tool (text columns -> model types, per-column transactions, dry-run default) and PG-portable Direct Sales date filter (CAST to text before substr) · CHG-0071 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · repair_schema_types.py standalone run fixed: restore repository root on sys.path (python tools/… put tools/ on the path, not the root) · CHG-0072 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · repair_schema_types.py streams per-column progress live (flushed) instead of one silent batch on large scans · CHG-0073 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · repair_schema_types.py survives live sessions: SET LOCAL 600s/120s per column transaction (session statement_timeout no longer cancels ALTERs), lock contention fails fast with "lock timeout" detail, dropped connections retry once, main() warns when other sessions are connected · CHG-0074 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · Repair converter survives live sessions: per-column SET LOCAL statement/lock timeouts, lock-timeout failure mode with redacted detail, one retry on connection loss, main() warns when other sessions are connected to the database · CHG-0074 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · Startup check auto-creates missing tables: one-transaction create_all(checkfirst) from ORM metadata, secured like migration tables (RLS, anon/authenticated revoked), re-verify and run normally; unknown tables/extra schemas/two databases still block for review; duplicate-table race re-checks · CHG-0075 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · Auto-create of missing tables covers every bind: _create_missing_tables gathers from the model registry grouped by each table's own MetaData (FSA 3.1 keeps one metadata per bind key — the tracking family was silently skipped), batches created per metadata in one transaction with FK order kept, secured like before · CHG-0076 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · .vercelignore added: docs, tests, tools, caches and .env stay out of the Vercel function bundle (nothing excluded is imported by wsgi.py at runtime); local Windows deployment unaffected · CHG-0077 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · wsgi.py defines app/application at module top level: Vercel's static entrypoint scan could not see names nested inside try/except (PYTHON_ENTRYPOINT_NOT_FOUND); startup wrapped in _build_application(), safe-500 fallback unchanged · CHG-0078 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · wsgi fallback logs the redacted startup failure (exception type + message + traceback) so 'check the server logs' is actionable; browser keeps the generic one-line 500 · CHG-0079 · 09_OPERATIONS_RUNBOOK.md
2026-12-21 · constants.py import-time legacy instance dir creation falls back to tempfile on read-only bundles: Vercel /var/task is read-only (Errno 30) and crashed every cold start before env validation; local behavior unchanged · CHG-0080 · 09_OPERATIONS_RUNBOOK.md
2026-12-21 · auth.py logout is now guarded + fully clears the session while preserving the remember-cookie deletion marker; login clears prior session state and honours the remember_me checkbox; literal null/none stored credentials can never authenticate; login.html checkbox defaults checked · CHG-0081 · 09_OPERATIONS_RUNBOOK.md
2026-12-21 · cash.py _dr_build_context acquires the PostgreSQL financial advisory lock before account_positions_for_date: GET /cash_flow is post_only so the view edge never locked, yet the embedded reconciliation board purges stale residue through a fail-closed guarded service (live 500 E-6886bf); call-site acquisition per the guard contract, no-op on SQLite, GET path verified commit-free · CHG-0082 · 09_OPERATIONS_RUNBOOK.md
2026-12-21 · Decision Ledger now batches client snapshot queries (~12 queries for the whole roster instead of 10+ per client) and alarm/due background polls run every 30 s (heartbeat unchanged at 60 s) - CHG-0083 · CHG-0083 · 09_OPERATIONS_RUNBOOK.md
2026-12-22 · CHG-0084: login/identity bleed closed (presence row closes on logout, login verifies password across duplicate username rows, no-remember login clears stale remember cookie) + detect-only users-table warning · CHG-0084 · 09_OPERATIONS_RUNBOOK.md
2026-12-22 · CHG-0085: login reliability — active-twin precedence, cross-instance activity-backed throttle, PG connect/statement timeouts + transient SQLSTATE retry, redundant password_plain purge, no known-default passwords, approval-required unique username index migration, heartbeat/static/due polls silenced in request log · CHG-0085 · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · CHG-0086: fix PostgreSQL bill-number allocation (SQLSTATE 42P10) — allocator no longer assumes a unique constraint on bill_counter.namespace (insert-if-absent + per-namespace advisory lock + MAX over legacy duplicates), BillCounter.namespace unique=True, reviewed approval-required migration 0002_bill_counter_namespace_unique_index, SUPABASE_BILL_COUNTER_FIX.sql dedupe script; verified on disposable PostgreSQL (old SQL reproduces 42P10, new allocator + concurrent first-use + dedupe all pass) · CHG-0086 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · CHG-0087: every entry section on PostgreSQL — legacy Accounts allocator delegates to the central bill allocator (no divergent copy), delivery-person auto-create serialized by per-name advisory lock (model-created DBs lack the normalized unique index), entry_seq listeners now installed by the PostgreSQL factory and serialized per table; verified all namespaces + concurrent delivery/entry inserts on disposable PostgreSQL built from the models with the bill_counter unique index dropped · CHG-0087 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
