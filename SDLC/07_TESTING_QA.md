# 07 · Testing & QA

> Last updated: 2026-12-16 · Doc version: 1.0.4

> **LIVING DOCUMENT** — see [README THE RULE](README.md).
> New behaviour → new/updated test in `tests/` AND a line here if the suite
> inventory changes.

## 1. Suite inventory (measured 2026-12-12)

* **pytest**: 28 files, **294 tests** collected (`pytest.ini`: `testpaths=tests`).
* **Node JS checks** (run directly with `node`): `tests/test_payment_promises_siren.js`,
  `tests/js/client_followup_save_tab.js`, `tests/js/full_db_import_dialog.js`
  (jsdom-dependent ones skip gracefully when jsdom is absent).

| Test file | Area |
|---|---|
| `test_booking_fifo.py`, `test_booking_rate_maintenance.py` | FIFO allocation, booking rates |
| `test_booking_cancellation.py` | return-aware cancellation/revert, selected totals, active-sale guard, legacy dispatch and precision; includes the provided 2026-12-16 snapshot copied to a temp DB |
| `test_booking_status_exclude_sale.py` | edit-time booking status excludes the edited sale (`?exclude_sale_id=`), no-op edit keeps allocation |
| `test_edit_manual_bill_field.py` | edit sheet Manual Bill No never locked (`readonly`/`None`-value contract + jsdom typing/untick/draft-sync behaviour) |
| `test_cash_flow_master_data.py` | cash-flow masters |
| `test_cement_conversion.py` | conversions + full-wipe classification |
| `test_client_followup.py` (+js) | Follow Up lifecycle, gate, tab isolation, alarms |
| `test_client_ledger_*.py` (3) | ledger amounts, order, booking dues |
| `test_client_record_visibility.py` | record visibility rules |
| `test_decision_ledger_*.py` (3) | categories, returns, time filters |
| `test_delivery_person_totals.py` | driver totals |
| `test_direct_sale_booked_due_flow.py` | sale page → client-with-booking → booked+due (Mixed Transaction) create → save → edit cycle |
| `test_entries_register.py` | entries register incl. promises |
| `test_full_db_import_dialog.py`, `test_full_db_import_progress.py`, `test_full_db_snapshot_import.py` | `.amsdb` snapshot flows |
| `test_payment_promises.py` (+js) | promise lifecycle + isolation |
| `test_sales_date_filter.py` | sales date filtering |
| `test_tasker.py` | Tasker lifecycle, deadlines, alarms, FK isolation |
| `test_tracking_db.py` | **tracking DB contract**: separation, migration+archive, backup/restore roundtrip, daily backup, snapshot roundtrip, wipes, XLSX list |
| `test_transaction_chronology.py` | chronology |
| `test_urdu_receipt_print.py` | Urdu receipt rendering |

## 2. How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt -r requirements-dev.txt
.venv/bin/python -m pytest tests/ -q            # full suite (~15–20 min)
.venv/bin/python -m pytest tests/test_tracking_db.py -q   # roundtrip contract
node tests/test_payment_promises_siren.js       # siren JS check
```

## 3. Conventions

* **Isolated `desk` fixture pattern**: each test builds its own app with
  `APP_DB_PATH`/`INSTANCE_PATH` in `tmp_path`, `TESTING=True`, workers off;
  logs in as a seeded admin (and clerk where needed).
* **Isolation tests are first-class**: several suites snapshot table counts
  before/after flows and assert nothing outside the module changed (the
  owner's hard requirement for tracking modules).
* **Roundtrip tests gate merges** (owner rule 2026-12-10): backup→wipe→restore
  and snapshot export→import must pass before merging data-path changes.

## 4. Known failures / gaps

* **2 pre-existing failures** need the missing fixture file
  `OLD DATABASES WHICH WE NEED TO MIGRATE SAFELY IN NEW SCHEMA/AMS_FULL_20261116-044312.amsdb`
  (`test_production_snapshot_upload`, `test_json_upload_keeps_session_and_returns_report`);
  they fail on the base commit as well. Fix = add the fixture or skip when absent.
* jsdom-dependent browser checks skip on machines without jsdom.
* 2026-12-16 full suite: 298 passed, 4 skipped, 2 failed only for the missing
  2026-11-16 import fixture above; focused cancellation/ledger neighbors: 38 passed.
* No load/performance suite yet (see roadmap).
* 2026-12-22 · CHG-0085: `tests/test_login_reliability_chg0085.py` (twin
  login precedence, cross-instance throttle via activity rows, no default
  password, real-heartbeat log silence, PG transient SQLSTATEs, engine
  timeouts, plaintext purge, manifest) + disposable-PostgreSQL CSV
  plaintext-strip test; full suite green (560 passed on the full run; the one
  PostgreSQL page-flow test baselined to the new migration and re-run green;
  14 skipped).

## 5. QA gates for a change

- [ ] affected suites pass locally (`pytest tests/…`)
- [ ] data-path changes: `test_tracking_db.py` roundtrips pass
- [ ] schema changes: wipe classification + `04_DATABASE_DESIGN.md` updated
- [ ] UI changes: template listed in `06_UX_UI_FLOWS.md` if new

---

## Change log (append-only — never rewrite)

- 2026-12-10 · Document created; 278 pytest tests / 23 files counted · arena/cad15de0-amsv6 · (initial)
2026-12-11 · Notifications search box is now a searchable list-style client combobox (shared layout.html combobox: type-to-suggest active clients by code/name, chevron list, click/↑↓/Enter pick; free bill/reason text still filters server-side via q); 4 tests added · arena/a6bbdcdb-amsv6 — CHG-0005 · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
2026-12-12 · New end-to-end test tests/test_direct_sale_booked_due_flow.py guards the Sale page -> client-with-booking -> booked+due (Mixed Transaction) sale create -> save -> edit cycle (flash contract, booking-allocation survival, entry rewrite, stock rebuild); suite now collects 291 tests in 26 files · arena/e88219e6-amsv6 · 07_TESTING_QA.md
2026-12-12 · Fix: edit sale sheet no longer blocks saving with a false 'Rate is required for the non-booked qty' on booked rows the sale itself already consumed — /api/client_booking_status gains ?exclude_sale_id= mirroring the edit handler's own-entry/own-allocation exclusion and the edit modal passes data-exclude-sale-id; new test tests/test_booking_status_exclude_sale.py (suite 292 tests / 27 files) · arena/e88219e6-amsv6 · 07_TESTING_QA.md
2026-12-12 · Fix: Edit sheet Manual Bill No field is never locked again — the has-bill checkbox became derived state (typing ticks it, unticking clears the field) instead of a readOnly gate, the modal renders value with or '' so a null bill no longer shows the literal text None, and draft restore re-syncs the toggle; same None-render fix in the booking edit modal and payments forms; 2 new tests (markup contract + jsdom runtime) (suite 294 tests / 28 files) · arena/e88219e6-amsv6 · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
- 2026-12-16 · Added cancellation regression suite and supplied snapshot copy test · arena/b378969f-amsv6 — CHG-0010 · 07_TESTING_QA.md
- 2026-12-16 · Added `tests/test_account_payment_edit_time.py` (5 tests covering client, supplier, driver, GRN, manual account tx, and client-ledger payment edit timestamp preservation) · arena/7a7f08c8-amsv6 — CHG-0011 · 07_TESTING_QA.md
- 2026-12-16 · Updated `tests/test_transaction_chronology.py` with `test_payments_page_orders_by_entry_seq_desc` (Customer and Supplier `/payments` ordered by `entry_seq DESC` across pages, clean `#` cell markup); fixture flushes per row so `entry_seq` increments 1..16 (11 passed) · arena/7a7f08c8-amsv6 — CHG-0012 · 07_TESTING_QA.md
- 2026-12-16 · Expanded `tests/test_transaction_chronology.py` (14 passed) to test batched-commit `entry_seq` uniqueness (`KI-016`), all 6 `#`-list screens ordered `entry_seq DESC` (NULLs last), `/grn` vs `/edit_grn`, `colspan`s, `/accounts/payments/*` staying `date_posted ASC`, and `client_movement_rows()` matching `/client_ledger`, `/tracking`, `/inventory/daily_transactions` · arena/7a7f08c8-amsv6 — CHG-0013 · 07_TESTING_QA.md

Offline counter tests exercise duplicate handling, SQLite allocation and PostgreSQL SQL shape; they do not establish real PostgreSQL transaction or concurrency behavior.

2026-12-17 · Bill-counter migration preparation · Arena agent · SDLC/07_TESTING_QA.md

Offline tests validate experimental PostgreSQL bind configuration and the financial write helper fail-closed guard; no PostgreSQL or pooler integration has been tested.

2026-12-17 · PostgreSQL bind preparation and financial lock guard · Arena agent · SDLC/07_TESTING_QA.md

Offline fake-connection tests exercise PostgreSQL advisory-lock SQL, error propagation and selected non-SQLite backup route guards. Live concurrency and all-writer coverage remain untested.

2026-12-17 · PostgreSQL advisory lock and selected backup guards · Arena agent · SDLC/07_TESTING_QA.md

Offline guard tests verify selected view decoration, PostgreSQL lock-before-body order, SQLite no-op and error propagation; live PostgreSQL and all-writer concurrency are not verified.

2026-12-17 · Stage selected financial write view guards · Arena agent · SDLC/07_TESTING_QA.md

Offline tests verify additional route guard wiring. A later combined account-payment/cash-flow/booking run exceeded its 180-second limit without a final result; real PostgreSQL concurrency is untested.

2026-12-17 · Extend financial view guards and audit transaction boundaries · Arena agent · SDLC/07_TESTING_QA.md

Offline tests cover PostgreSQL DDL avoidance, reconciliation cleanup transaction behavior, duplicate key preflight and SQLite BEGIN dialect checks; live PostgreSQL validation remains required.

2026-12-17 · Prepare cash-flow and reconciliation PostgreSQL transaction safety · Arena agent · SDLC/07_TESTING_QA.md

Offline tests cover non-SQLite config override rejection, staged service lock markers and savepoint rejection. No real PostgreSQL lock, pooler, concurrency or complete writer test has been run.

2026-12-17 · Fail closed for config overrides and selected financial services · Arena agent · SDLC/07_TESTING_QA.md

Offline tests cover the staged driver upsert SQL shape, duplicate preflight and non-SQLite integrity/reset guards. PostgreSQL schema and concurrency remain untested.

2026-12-17 · Stage delivery upsert and SQLite maintenance guards · Arena agent · SDLC/07_TESTING_QA.md

Selected SQLite booking, GRN, dispatch, reconciliation and accounting flows and offline advisory-lock checks passed. No dedicated end-to-end loan test or live PostgreSQL concurrency test was run.

2026-12-17 · Stage guards for remaining named financial views · Arena agent · SDLC/07_TESTING_QA.md

Offline tests exercise shared photo upload selection, failure behavior and signed redirect; no live Storage or deployment test was run.

2026-12-17 · Wire shared photo Storage preparation · Arena agent · SDLC/07_TESTING_QA.md

Offline startup and importer dry-run tests passed. Direct PostgreSQL import, sequence reset and Vercel deployment have not been tested against real services.

2026-12-17 · Prepare direct importer and Vercel routing · Arena agent · SDLC/07_TESTING_QA.md

Startup and storage unit tests validate PostgreSQL engine configuration without connecting and the delivery photo endpoint with fakes. No live PostgreSQL, Storage, concurrency or Vercel tests were performed.

2026-12-17 · Experimental PostgreSQL bootstrap and delivery photo upload · Arena agent · SDLC/07_TESTING_QA.md

The direct importer has a read-only --check-target preflight for missing schema elements, nonempty destinations and source text exceeding target column limits. It does not validate all types or financial results; no real PostgreSQL integration test was available.

2026-12-17 · Read-only migration preflight · Arena agent · SDLC/07_TESTING_QA.md

A disposable local PostgreSQL 19 test imported a bundled snapshot after explicitly widening only audit_log.details in the test target. All 100 source-table row counts matched. Small live integration tests cover overlength preflight, self-FK restoration, sequence allocation and insert rollback. No Supabase integration or financial-total validation was performed.

2026-12-17 · Guided staging migration and local PostgreSQL tests · Arena agent · SDLC/07_TESTING_QA.md

The historical booking cancellation regression no longer ships a private snapshot. Set `AMS_BOOKING_REGRESSION_SNAPSHOT` to a privately held authorized fixture to run it; otherwise pytest skips it explicitly. Synthetic booking tests remain.

2026-12-17 · Remove historical snapshot and audit reports · Arena agent · 07_TESTING_QA.md

Repository organization keeps code and entrypoint paths unchanged; targeted migration and booking suites passed after moving historical fix notes.

2026-12-17 · Organize historical fix notes and clarify configuration · Arena agent · SDLC/07_TESTING_QA.md

Repository documentation paths were reorganized without moving executable entry points. Validate startup, migration and storage suites after path changes.

2026-12-17 · Organize documentation by operational purpose · Arena agent · 07_TESTING_QA.md

After grouping historical artifacts, targeted startup, storage, migration and booking tests passed. The logs self-check excludes archives, backups and virtual environments from its temporary copy.

2026-12-17 · Organize historical artifacts and release metadata · Arena agent · SDLC/07_TESTING_QA.md

Focused tests cover SQLite validation, row counts, optional tracking, admin access and the preview-only UI. They do not validate PostgreSQL append or replace.

2026-12-17 · Add read-only SQLite backup preview · Arena agent · 07_TESTING_QA.md
2026-12-18 · Require PostgreSQL DATABASE_URL at runtime; load local .env without SQLite fallback · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Startup safety tests cover missing, blank and invalid database URLs and test-only SQLite isolation.
2026-12-18 · Clarify and hide unavailable online data-reset controls while retaining safety guard · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Local disposable PostgreSQL tests cover rollback, preserved users, cleared settings, unrecognized tables and conflicting writers; full Supabase staging and selective reset remain unverified.
2026-12-18 · Add confirmed online full reset in one PostgreSQL transaction; selective reset remains unavailable · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Online full reset preserves user accounts and schema only; block unknown tables · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Enable confirmed full online reset in Settings · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Report safe actionable reasons when online reset is blocked · working branch · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Reset diagnostics tests cover safe errors, redaction, missing tracking tables and rollback without commit.
2026-12-18 · Wait briefly for transient PostgreSQL reset locks while retaining rollback on timeout · working branch · 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Disposable PostgreSQL tests cover both transient lock release and timeout rollback.
2026-12-18 · Verify complete user records remain unchanged before committing online reset · working branch · 03_ARCHITECTURE_DESIGN.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Disposable PostgreSQL tests cover multiple full user records and rollback when a user is unexpectedly changed during reset.
2026-12-18 · Allow an existing administrator to create a missing Admin account safely · working branch · 02_SRS.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md

User-creation tests cover missing Admin creation, forced administrator role, explicit password, duplicate names and non-admin rejection.
2026-12-18 · Add read-only administrator preview for PostgreSQL migration manifests and history · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Disposable PostgreSQL tests exercise automatic updates, RLS/grants, transactional rollback, concurrent execution, approval, request gating, CSRF and reset-history preservation. Live Supabase testing is still needed.

2026-12-17 · Implement transactional PostgreSQL update gate and administrator approval · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Add partial read-only SQLite-to-online target schema check; import remains unavailable · working branch · 02_SRS.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Fix Settings audit timestamps returned as text · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
2026-12-18 · Support text-backed PostgreSQL due reminder timestamps · working branch · 05_API_ROUTES.md, 07_TESTING_QA.md
2026-12-22 · CHG-0085: login reliability — active-twin precedence, cross-instance activity-backed throttle, PG connect/statement timeouts + transient SQLSTATE retry, redundant password_plain purge, no known-default passwords, approval-required unique username index migration, heartbeat/static/due polls silenced in request log · CHG-0085 · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · Password changes now end existing browser sign-ins: the session stores a keyed HMAC of the password hash at login and the user loader rejects sessions whose fingerprint no longer matches (admin edit, self-service change, root recovery, tenant reset); remember-me cookie is cleared with it; own change keeps the current browser signed in; new tests/test_password_change_ends_sessions.py · arena/a85f50ac-ams-supabase · 08_SECURITY_ACCESS.md, 07_TESTING_QA.md
2026-12-26 · Daily Breakdown 500 fixed: rows sort by a tolerant date/time key so Entry.time saved as HH:MM (edit form) no longer raises ValueError and breaks the page for a date range; new tests/test_daily_breakdown_time_formats.py · arena/a85f50ac-ams-supabase · 07_TESTING_QA.md, 06_UX_UI_FLOWS.md
2026-12-26 · Regression tests pin History and Search (/tracking) rendering for a yesterday date range with every filter, for HH:MM and HH:MM:SS entry times; no runtime change because the page could not be reproduced as failing, reference E-211a0e still open · arena/a85f50ac-ams-supabase · 07_TESTING_QA.md
2026-12-26 · Fix History and Daily Breakdown 500 (E-dda219, E-176ae4): payment rows whose date_posted arrives as text crashed on strftime; new coerce_datetime helper in app/services/time_money.py normalises text, datetime and date values used by /tracking and /inventory/daily_transactions; tests/test_history_payment_string_dates.py added · arena/fe9f78f9-ams-supabase · 07_TESTING_QA.md, 04_DATABASE_DESIGN.md, 10_CHANGELOG.md
2026-12-26 · Date and datetime columns that load as text are converted once on load by app/services/text_dates.py for every model, so no page crashes on strftime (GRN E-4ce89a, History and Daily Breakdown E-dda219 and E-176ae4); unreadable values become blank; tests/test_grn_text_dates.py added · arena/fe9f78f9-ams-supabase · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md
