# 10 · Master Change Log (APPEND-ONLY)

> Last updated: 2026-12-16 · Doc version: 1.0.3

> **LIVING DOCUMENT — APPEND ONLY.** Every change to the app adds one entry
> at the **bottom** of the active section. Never edit or delete old entries.
> Format: `YYYY-MM-DD · <what changed, one line> · <PR/commit/author> · <SDLC files touched>`
>
> Older history before 2026-12-10 is reconstructed from `RELEASE_METADATA.json`,
> `CHANGELOG_AMSV6.md`, `RELEASE_NOTES_*` and `FIXES-*.md`.

## v6.0 era (reconstructed baseline)

- 2026-11-18 · v5.2-era release notes and deployment docs produced · RELEASE_NOTES_2026-11-18 · (historical)
- 2026-11-19 · AMS v6.0 released (schema v44): integrity audit for deleted receivables/orphan receipts, /api deny-by-default floor, version/manifest metadata, invalid posting dates refused, cash-basis expense policy documented · RELEASE_METADATA.json · (historical)
- 2026-11-21 · Cash-flow master data fixes · FIXES-2026-11-21 · (historical)
- 2026-11-22 · Cash-flow delete-data error fixed; cash-flow runtime actions; cement-conversion linked destination + source-link filter · FIXES-2026-11-22-* · (historical)
- 2026-11-22 · Tasker implemented as isolated delivery tracking board (plan→as-built) · TASKER_PLAN.md · (historical)
- 2026-11-23 · Tasker: alarm siren, auto-refresh, cleanup + auto-clean, double-create fix, siren sound · FIXES-2026-11-23-tasker-* · (historical)
- 2026-11-29 · Tasker plan-vs-actual + two-cards-open-in-sale fix · FIXES-2026-11-29-tasker-* · (historical)
- 2026-12-05 · Decision-ledger time filter · FIXES-2026-12-05 · (historical)
- 2026-12-08 · Documentation pack 00–31 + appendices produced (PRD/SRS/design/runbooks) · deliverables/AMS_Documentation_Pack_2026-12-08.zip · (historical)

## Active log

- 2026-12-10 · Tracking modules (Tasker, Payment Promises, Client Follow Up) moved to a separate `ams_tracking.db` (SQLAlchemy bind `tracking`); boot migration archives/moves legacy embedded tables; backups merge + restore splits the tables; full & selective wipes clear both stores; 11 roundtrip contract tests added · PR #42 (3220a938) · FIXES-2026-12-10-tracking-database-separation.md
- 2026-12-10 · SDLC living-documentation folder created from a recursive app study (666 routes, 98 tables, 97 services, 153 templates, 278 tests counted); the append-on-change rule added (`AGENTS.md`) · arena/cad15de0-amsv6 · SDLC/* (initial)
2026-12-10 · Branch history rebuild housekeeping: tracking-DB separation work (PR #42, 1dcfdc6) re-committed onto rebuilt branch with identical content (22df516); extracted PRD copy added to deliverables/ · 22df516 · 10_CHANGELOG.md

- 2026-12-11 · Client Ledger → Material Analysis → **Print report** now opens a dedicated printable sheet (`/ledger/<id>/material-analysis/print?report=category|material`, template `client_material_analysis_print.html`) instead of printing the dark ledger page (`.table-dark` cell background behind black text = black-on-black sheet); in-page print CSS flattened to paper, page-break rules fixed (long reports no longer clipped, headers repeat); analysis pane server-rendered active for `?tab=analysis`; permission map + 4 tests · arena/fcff6752-amsv6 · sdlc-software-development-loop-cycle/{CHANGELOG,SDLC_LOOP_LOG,04_FEATURE_CATALOG,09_API_AND_INTERFACE_SPEC,10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA}.md

- 2026-12-11 · Client Ledger → Material Analysis → Print report now prints the **approved Urdu bill sheet** (letterhead, QR, navy rules, time/date strip, party panels, navy table header, zebra rows, summary bar, signature rule) via new `app/services/urdu_material_analysis.py` on the shared `urdu_receipt` engine (per-document column map — the bill's own output is byte-identical); `?lang=ur` default, `?lang=en` keeps the plain A4 report, `?format=html` forces the browser print page; material rows carry the catalogue's saved `name_ur` · arena/fcff6752-amsv6 · sdlc-software-development-loop-cycle/{CHANGELOG,SDLC_LOOP_LOG,04_FEATURE_CATALOG,07_TECHNICAL_DESIGN,09_API_AND_INTERFACE_SPEC,10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA}.md
2026-12-11 · Notifications search box is now a searchable list-style client combobox (shared layout.html combobox: type-to-suggest active clients by code/name, chevron list, click/↑↓/Enter pick; free bill/reason text still filters server-side via q); 4 tests added · arena/a6bbdcdb-amsv6 — CHG-0005 · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
2026-12-12 · New end-to-end test tests/test_direct_sale_booked_due_flow.py guards the Sale page -> client-with-booking -> booked+due (Mixed Transaction) sale create -> save -> edit cycle (flash contract, booking-allocation survival, entry rewrite, stock rebuild); suite now collects 291 tests in 26 files · arena/e88219e6-amsv6 · 07_TESTING_QA.md
2026-12-12 · Fix: edit sale sheet no longer blocks saving with a false 'Rate is required for the non-booked qty' on booked rows the sale itself already consumed — /api/client_booking_status gains ?exclude_sale_id= mirroring the edit handler's own-entry/own-allocation exclusion and the edit modal passes data-exclude-sale-id; new test tests/test_booking_status_exclude_sale.py (suite 292 tests / 27 files) · arena/e88219e6-amsv6 · 07_TESTING_QA.md
2026-12-12 · Fix: Edit sheet Manual Bill No field is never locked again — the has-bill checkbox became derived state (typing ticks it, unticking clears the field) instead of a readOnly gate, the modal renders value with or '' so a null bill no longer shows the literal text None, and draft restore re-syncs the toggle; same None-render fix in the booking edit modal and payments forms; 2 new tests (markup contract + jsdom runtime) (suite 294 tests / 28 files) · arena/e88219e6-amsv6 · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
- 2026-12-14 · Payment Promises board load fix: APIs return JSON 401 for unauthenticated requests; UI handles non-JSON responses and exits Loading state · arena/0859baa0-amsv6 · sdlc-software-development-loop-cycle/{09_API_AND_INTERFACE_SPEC,10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA,KNOWN_ISSUES_AND_TECH_DEBT,CHANGELOG,SDLC_LOOP_LOG}.md
- 2026-12-16 · Client Ledger cancellation now nets booked returns without deleting active sale allocations; selected totals and exact-lot revert fixed; supplied Mirza snapshot verified on a temp copy (13.5 steel / Rs 3,078) · arena/b378969f-amsv6 — CHG-0010 · SDLC/{02_SRS,04_DATABASE_DESIGN,05_API_ROUTES,06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; sdlc-software-development-loop-cycle/{02_BRD_AND_BUSINESS_RULES,04_FEATURE_CATALOG,05_SRS_FUNCTIONAL_AND_NFR,07_TECHNICAL_DESIGN,08_DATA_MODEL_AND_DB,09_API_AND_INTERFACE_SPEC,10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA,REQUIREMENTS_TRACEABILITY,KNOWN_ISSUES_AND_TECH_DEBT,DECISIONS,CHANGELOG,SDLC_LOOP_LOG}.md; adr/0006-booking-cancellation-returned-allocation.md
- 2026-12-16 · Fix: editing account payment transactions no longer drifts or resets timestamps to `00:00` — added `resolve_edited_posted_datetime` (preserves clock time on date-only input and preserves seconds/microseconds on unchanged `datetime-local`), wired across `payments_crud`, `driver_payments`, `grn_payments`, `edit_account_transaction`, and Client Ledger `Payment` edits; Accounts payment `/data` endpoints and modals now use `%Y-%m-%dT%H:%M` / `datetime-local`; added `tests/test_account_payment_edit_time.py` (5 passed) · arena/7a7f08c8-amsv6 — CHG-0011 · SDLC/{05_API_ROUTES,06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; sdlc-software-development-loop-cycle/{07_TECHNICAL_DESIGN,09_API_AND_INTERFACE_SPEC,10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA,KNOWN_ISSUES_AND_TECH_DEBT,CHANGELOG,SDLC_LOOP_LOG}.md
- 2026-12-16 · Fix: `/payments` Customer and Supplier lists now order by `entry_seq DESC` (NULLs last, tie-break `id DESC`) so serial numbers appear strictly in series with newest on top instead of shuffling by `date_posted ASC`; removed stray duplicate `<td class="ps-4">` before `#` cell and fixed empty-state `colspan` (`8`/`7`) in `templates/payments.html`; logged pre-existing batched-insert `entry_seq` bug as `KI-016` · arena/7a7f08c8-amsv6 — CHG-0012 · SDLC/{06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; sdlc-software-development-loop-cycle/{10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA,KNOWN_ISSUES_AND_TECH_DEBT,CHANGELOG,SDLC_LOOP_LOG}.md
- 2026-12-16 · Fix: Option A app-wide chronology alignment — fixed `entry_seq` batched-insert duplicate bug (`KI-016` resolved via per-flush high-water cache in `session.info`); switched `/bookings`, `/pending_bills`, `/direct_sales`, `/grn` (+ `/edit_grn`, `/export_grn`), and `/material_returns` to `entry_seq DESC, id DESC` (NULLs last); aligned `client_movement_rows()` to `ASC` + `id ASC` to match `/client_ledger/<id>`; fixed `colspan`s (`pending_bills` 9, `material_returns` 9, `grn_wizard` 13) + `bookings.html` empty row (`10`); added deterministic tie-breakers on `/accounts/transfers`, `/accounts/receipts`, `/accounts/expenditures`, `/accounts/api/kpi/*`, `/tracking`, `/inventory/daily_transactions` (plus `pk_now()` fallback), `_client_financial_ledger.py`, and `ledgers.py` · arena/7a7f08c8-amsv6 — CHG-0013 · SDLC/{06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; sdlc-software-development-loop-cycle/{07_TECHNICAL_DESIGN,10_UI_UX_DESIGN_SYSTEM,14_TEST_STRATEGY_AND_QA,KNOWN_ISSUES_AND_TECH_DEBT,CHANGELOG,SDLC_LOOP_LOG}.md

2026-12-17 · Supabase migration inventory and optional HTTPS client; SQLite runtime unchanged · Arena agent · sdlc-software-development-loop-cycle/{08_DATA_MODEL_AND_DB,11_TECH_STACK_AND_DEPENDENCIES,12_CONFIG_ENV_AND_SECRETS_MAP,15_DEVOPS_CICD_DEPLOYMENT,CHANGELOG,SDLC_LOOP_LOG}.md

2026-12-17 · Supabase snapshot audit, schema draft, HTTPS health check and opt-in importer; no runtime cutover · Arena agent · sdlc-software-development-loop-cycle/{08_DATA_MODEL_AND_DB,14_TEST_STRATEGY_AND_QA,15_DEVOPS_CICD_DEPLOYMENT,CHANGELOG,SDLC_LOOP_LOG}.md

2026-12-17 · Two-pass importer, sequence reset SQL and preliminary atomic RPC inventory; SQLite runtime unchanged · Arena agent · sdlc-software-development-loop-cycle/{06_SYSTEM_ARCHITECTURE,08_DATA_MODEL_AND_DB,14_TEST_STRATEGY_AND_QA,15_DEVOPS_CICD_DEPLOYMENT,DECISIONS,CHANGELOG,SDLC_LOOP_LOG}.md, adr/0007-supabase-https-migration-path.md

2026-12-17 · Direct sale and GRN transaction dependency trace and SQLite pricing reference vectors; no financial RPCs implemented · Arena agent · sdlc-software-development-loop-cycle/{07_TECHNICAL_DESIGN,14_TEST_STRATEGY_AND_QA,CHANGELOG,SDLC_LOOP_LOG}.md

2026-12-17 · Direct PostgreSQL deployment audit, fail-closed DATABASE_URL and startup error disclosure fix; runtime remains SQLite · Arena agent · sdlc-software-development-loop-cycle/{06_SYSTEM_ARCHITECTURE,08_DATA_MODEL_AND_DB,11_TECH_STACK_AND_DEPENDENCIES,12_CONFIG_ENV_AND_SECRETS_MAP,13_SECURITY_AND_PRIVACY,14_TEST_STRATEGY_AND_QA,15_DEVOPS_CICD_DEPLOYMENT,DECISIONS,CHANGELOG,SDLC_LOOP_LOG}.md; adr/0008-direct-postgresql-plan.md

2026-12-17 · Private photo Storage helpers (not wired) and PostgreSQL bill-counter concurrency audit · Arena agent · sdlc-software-development-loop-cycle/{07_TECHNICAL_DESIGN,13_SECURITY_AND_PRIVACY,14_TEST_STRATEGY_AND_QA,15_DEVOPS_CICD_DEPLOYMENT,CHANGELOG,SDLC_LOOP_LOG}.md

2026-12-17 · Prepare PostgreSQL bill-counter uniqueness and lock; retain unsupported-runtime guard · Arena agent · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md

2026-12-17 · Prepare PostgreSQL dual-bind options and reject unsafe non-SQLite financial locking · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md

2026-12-17 · Add PostgreSQL advisory lock path and selected SQLite backup route guards · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Stage PostgreSQL financial advisory lock on selected views · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md

2026-12-17 · Extend staged financial view guards and audit mid-request commits · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md

2026-12-17 · Prepare cash-flow index and reconciliation transaction safety · Arena agent · 03_ARCHITECTURE_DESIGN.md, 04_DATABASE_DESIGN.md, 07_TESTING_QA.md

2026-12-17 · Block database config guard bypass and stage financial service lock enforcement · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md

2026-12-17 · Stage delivery-person PostgreSQL upsert and selected maintenance guards · Arena agent · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Stage financial view/service guards and SQLite heartbeat dialect check · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Wire shared photo Storage and authenticated signed redirect; deployment remains disabled · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md

2026-12-17 · Prepare experimental direct PostgreSQL importer and Vercel routing · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Enable experimental PostgreSQL bootstrap and delivery photo upload · Arena agent · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Read-only migration preflight · Arena agent · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Guided staging migration and local PostgreSQL tests · Arena agent · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Remove historical snapshot and audit reports · Arena agent · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Organize historical fix notes and clarify configuration · Arena agent · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Organize documentation by operational purpose · Arena agent · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Organize historical artifacts and release metadata · Arena agent · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Add read-only SQLite backup preview · Arena agent · 01_PRD.md, 02_SRS.md, 05_API_ROUTES.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Require PostgreSQL DATABASE_URL at runtime; load local .env without SQLite fallback · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Rename SQLite backup preview to SQLite to Online · working branch · 01_PRD.md, 06_UX_UI_FLOWS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Clarify and hide unavailable online data-reset controls while retaining safety guard · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Add confirmed online full reset in one PostgreSQL transaction; selective reset remains unavailable · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Online full reset preserves user accounts and schema only; block unknown tables · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Enable confirmed full online reset in Settings · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Report safe actionable reasons when online reset is blocked · working branch · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Wait briefly for transient PostgreSQL reset locks while retaining rollback on timeout · working branch · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Verify complete user records remain unchanged before committing online reset · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Allow an existing administrator to create a missing Admin account safely · working branch · 02_SRS.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md
2026-12-18 · Add read-only administrator preview for PostgreSQL migration manifests and history · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

2026-12-17 · Implement transactional PostgreSQL update gate and administrator approval · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Add partial read-only SQLite-to-online target schema check; import remains unavailable · working branch · 02_SRS.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Fix Settings audit timestamps returned as text · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
2026-12-18 · Support text-backed PostgreSQL due reminder timestamps · working branch · 05_API_ROUTES.md, 07_TESTING_QA.md
2026-12-18 · Begin read-only storage and logging investigation · working branch · DATABASE_STORAGE_AUDIT.md
2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Make page-view and presence SQL PostgreSQL-portable with duplicate-bucket guard; purge-logs previews by default and requires --apply to delete · working branch · DATABASE_STORAGE_AUDIT.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Run full verification phase: 448 tests passed with 0 failures, PG-compat tests on disposable PostgreSQL, logs self-check 25/25; fixed test-side issues and added snapshot skip guards · working branch · TEST_RESULTS.md, KNOWN_ISSUES.md, STORAGE_OPTIMIZATION_PLAN.md, DEVELOPMENT_LOG.md
2026-12-19 · Consolidate PostgreSQL tracking schema into public: one database one schema, verified copy with archive kept, reset/importer/preflight aligned, SQLite split unchanged · working branch · 03_ARCHITECTURE_DESIGN.md, 04_DATABASE_DESIGN.md
2026-12-19 · CSV round-trip migration (SQLite to CSV to Supabase) and per-request single-database/table verification: append stops on PK conflicts before writing, replace scoped to manifest tables, counts verified or rollback; mismatch blocks with names · CHG-0059 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Reload check fix for live Supabase: allow platform-managed schemas (auth, storage, realtime, vault, extensions, graphql, graphql_public, pgbouncer, net, cron, supabase_functions, supabase_migrations, pgsodium) and treat migration_history and __ams_full_db_meta__ as optional bookkeeping; missing or truly unknown tables still block with names · CHG-0060 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Online full reset recognizes the ams_tracking_consolidation marker table and preserves its row through the wipe (reset-safe: no re-copy of a restored archive); unknown tables still abort before any delete · CHG-0061 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · CSV to Supabase admin sidebar page wraps the tested CSV round trip (SQLite export, read-only Supabase check, phrase-confirmed append/replace import) with no CLI or library behaviour change · CHG-0062 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · CSV to Supabase Step 1 now uploads the SQLite file picked from the operator's device (private temp names, cleaned after export) alongside the server-path option, bounded by MAX_UPLOAD_MB · CHG-0063 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-19 · Sidebar anchors carry data-no-file-intercept so labels containing CSV/PDF/Excel keywords can no longer be hijacked into the Download/Export modal instead of navigating · CHG-0064 · 06_UX_UI_FLOWS.md
2026-12-19 · CSV to Supabase page is path-free: export remembered in session for check/import, server paths behind collapsed Advanced section, Download CSV set (.zip) attachment added; no-export states disable the steps · CHG-0065 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-19 · CSV to Supabase one-flow redesign: Choose-tables card lists every exported table with data volumes and checkboxes; selection materialises a filtered export folder (FK-parent closure) that check/import run against · CHG-0066 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-19 · CSV export checks source paths with is_file(): missing optional tracking file is skipped with a report note, missing main file raises a clear message instead of a raw WinError · CHG-0067 · 06_UX_UI_FLOWS.md
2026-12-19 · CSV to Supabase reduced to a single flow: one auto-parsing file picker, one table checklist, one Push to Supabase button (action=push gates on the typed phrase, builds the chosen subset, and relies on the library's built-in pre-write compatibility check) · CHG-0068 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-19 · Update gate classifies the failing check (connection/login/permissions/migrations) with redacted console logging · CHG-0069 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-20 · System submenu reduced to Settings only: Import & Export, SQLite to Online, CSV to Supabase, Legacy Data Migration and Logs & Activity delisted from the sidebar registry (routes stay) · CHG-0070 · 06_UX_UI_FLOWS.md
2026-12-20 · Schema type repair tool (text columns -> model types, per-column transactions, dry-run default) and PG-portable Direct Sales date filter (CAST to text before substr) · CHG-0071 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · repair_schema_types.py standalone run fixed: restore repository root on sys.path (python tools/… put tools/ on the path, not the root) · CHG-0072 · 09_OPERATIONS_RUNBOOK.md
2026-12-20 · repair_schema_types.py streams per-column progress live (flushed) instead of one silent batch on large scans · CHG-0073 · 09_OPERATIONS_RUNBOOK.md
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
2026-12-26 · Password changes now end existing browser sign-ins: the session stores a keyed HMAC of the password hash at login and the user loader rejects sessions whose fingerprint no longer matches (admin edit, self-service change, root recovery, tenant reset); remember-me cookie is cleared with it; own change keeps the current browser signed in; new tests/test_password_change_ends_sessions.py · arena/a85f50ac-ams-supabase · 08_SECURITY_ACCESS.md, 07_TESTING_QA.md
2026-12-26 · Daily Breakdown 500 fixed: rows sort by a tolerant date/time key so Entry.time saved as HH:MM (edit form) no longer raises ValueError and breaks the page for a date range; new tests/test_daily_breakdown_time_formats.py · arena/a85f50ac-ams-supabase · 07_TESTING_QA.md, 06_UX_UI_FLOWS.md
2026-12-26 · Regression tests pin History and Search (/tracking) rendering for a yesterday date range with every filter, for HH:MM and HH:MM:SS entry times; no runtime change because the page could not be reproduced as failing, reference E-211a0e still open · arena/a85f50ac-ams-supabase · 07_TESTING_QA.md
2026-12-26 · Fix History and Daily Breakdown 500 (E-dda219, E-176ae4): payment rows whose date_posted arrives as text crashed on strftime; new coerce_datetime helper in app/services/time_money.py normalises text, datetime and date values used by /tracking and /inventory/daily_transactions; tests/test_history_payment_string_dates.py added · arena/fe9f78f9-ams-supabase · 07_TESTING_QA.md, 04_DATABASE_DESIGN.md, 10_CHANGELOG.md
2026-12-26 · Date and datetime columns that load as text are converted once on load by app/services/text_dates.py for every model, so no page crashes on strftime (GRN E-4ce89a, History and Daily Breakdown E-dda219 and E-176ae4); unreadable values become blank; tests/test_grn_text_dates.py added · arena/fe9f78f9-ams-supabase · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md
2026-12-26 · CHG-0086: fix PostgreSQL bill-number allocation (SQLSTATE 42P10) — allocator no longer assumes a unique constraint on bill_counter.namespace (insert-if-absent + per-namespace advisory lock + MAX over legacy duplicates), BillCounter.namespace unique=True, reviewed approval-required migration 0002_bill_counter_namespace_unique_index, SUPABASE_BILL_COUNTER_FIX.sql dedupe script; verified on disposable PostgreSQL (old SQL reproduces 42P10, new allocator + concurrent first-use + dedupe all pass) · CHG-0086 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · CHG-0087: every entry section on PostgreSQL — legacy Accounts allocator delegates to the central bill allocator (no divergent copy), delivery-person auto-create serialized by per-name advisory lock (model-created DBs lack the normalized unique index), entry_seq listeners now installed by the PostgreSQL factory and serialized per table; verified all namespaces + concurrent delivery/entry inserts on disposable PostgreSQL built from the models with the bill_counter unique index dropped · CHG-0087 · 04_DATABASE_DESIGN.md, 09_OPERATIONS_RUNBOOK.md
