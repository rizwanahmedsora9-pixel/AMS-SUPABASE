---
title: Test Strategy and QA
doc_version: 1.0.41
last_updated: 2026-12-22
owner: UNVERIFIED
status: living
update_triggers: test/coverage/CI change
---

# 14 · Test Strategy & QA

Due-notification tests exercise text and timestamp columns on disposable PostgreSQL and SQLite, including future, paid and already-alerted reminders. Live Supabase verification is pending.

Settings audit timestamp tests cover datetime, ISO text, missing and malformed values and render an actual Settings response with a string timestamp.

Disposable PostgreSQL preflight tests verify missing tables and columns, primary keys, text limits, optional tracking and no source/target writes. They do not verify live Supabase or import execution.


> Migration preparation has offline tests in `tests/test_supabase_migration_prep.py`; real Supabase execution and financial reconciliation are not yet tested.


> Importer unit tests cover self-reference restoration across batch boundaries, failed updates and numeric/empty-value handling; no live Supabase or PostgreSQL integration test has been run.


> Reference monetary allocation tests and existing SQLite sale/FIFO tests passed; they do not validate PostgreSQL parity or concurrency. See `../docs/migration/SUPABASE_SALE_GRN_TRACE.md`.


> `tests/test_database_url_safety.py` checks fail-closed PostgreSQL configuration and that startup errors do not disclose tracebacks to clients.


> Offline tests cover private Storage helpers using a fake client; they do not test live Supabase, PostgreSQL, Vercel or route integration.


> Counter tests cover duplicate SQLite rows and PostgreSQL SQL construction offline. Real PostgreSQL concurrency, rollback, and dual-bind integration remain required.


> Offline tests verify PostgreSQL options, compiled tracking table SQL and fail-closed financial locking. No live PostgreSQL or transaction-pooler tests have run.


> Fake-connection tests verify advisory SQL and selected backup-route rejection. PostgreSQL concurrent writes, transaction-pooler behavior and lock release still need live integration tests.


> Offline tests cover selected PostgreSQL view guard wiring and failure propagation; no live PostgreSQL concurrency, cross-bind atomicity or comprehensive writer coverage is established.


> Selected offline tests validate more view guards; a combined account/cash-flow/booking run timed out without a final result. No live PostgreSQL or complete concurrency test has run.


> Offline transaction safety and selected SQLite regression tests passed. No live PostgreSQL concurrency or lock-release tests have been run.


> Offline tests cover override rejection, transaction marker validation, and savepoint rejection; live PostgreSQL and complete locking coverage remain untested.


> Offline tests cover driver upsert shape, duplicate preflight, and selected non-SQLite maintenance refusal. PostgreSQL integration and complete financial writer coverage remain untested.


> Selected SQLite booking, GRN, dispatch, reconciliation and accounting tests and offline lock checks passed; dedicated end-to-end loan tests and live PostgreSQL concurrency tests remain absent.


> Offline tests exercise shared photo upload routing and authenticated signed redirects; live Supabase Storage is not tested.


> Offline tests cover direct-import dry run and startup safety, not real PostgreSQL writes, sequence resets, Vercel builds or concurrency.


> Startup/storage tests use offline/fake services; they do not validate PostgreSQL connections, full schema, concurrent financial transactions, Storage or Vercel.


> Direct target-check CLI has offline tests; no live PostgreSQL test has been performed.


> Local disposable PostgreSQL 19: snapshot import after test-only widening of audit_log.details matched all 100 table row counts. Integration tests cover oversized input, rollback, self-FK and sequences. Supabase and financial reconciliation remain untested.


> The historical snapshot-based cancellation test now requires a privately supplied authorized AMS_BOOKING_REGRESSION_SNAPSHOT fixture; it skips if absent. Synthetic regression tests remain.


> After repository organization, targeted migration and booking suites passed; private snapshot and optional live PostgreSQL tests were skipped without their explicit fixtures.


> Documentation is grouped by purpose under `docs/`; root runtime and migration commands retain their existing paths. Historical records may refer to earlier locations.


> Targeted startup, migration, storage and booking tests passed following historical archive relocation. Legacy audit scripts are historical and their original paths are not guaranteed.


> Preview source and route tests run offline/SQLite; append/replace execution, live Supabase, restore safety and concurrency remain untested.

## 1. How to run

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest            # full suite
.venv/bin/python -m pytest tests/test_tasker.py -q   # one file
```

- `pytest.ini`: `testpaths=tests`, `pythonpath=.`, Deprecation/LegacyAPIWarning filtered.
- Fixtures use **throwaway temp DBs** (`TESTING=True` app factory); `instance/` untouched
  (`LOCAL_RUN.md`). Optional `tests/run_all.py` referenced in docs — **not present in this
  checkout** (`UNVERIFIED`: removed vs never imported).

## 2. Latest run (2026-12-10, this session)

| Metric | Value |
|--------|-------|
| Result | **269 passed, 2 failed, 7 skipped** (836 s) |
| Failures | `test_full_db_import_progress.py::test_json_upload_keeps_session_and_returns_report`, `test_full_db_snapshot_import.py::test_production_snapshot_upload` — both `FileNotFoundError` for fixture `OLD DATABASES …/AMS_FULL_20261116-044312.amsdb` (repo has only the 2026-12-09 snapshot) |
| Skips | 7 (likely optional deps / fixtures — see suite output) |

Focused cancellation run (2026-12-16): `tests/test_booking_cancellation.py` plus FIFO, booking-rate,
client-ledger and decision-ledger neighbors — **38 passed**. The snapshot test copies
`old data bases/AMS_FULL_20261216-080313.amsdb` to a throwaway DB before posting.
Full suite (same day): **298 passed, 4 skipped, 2 failed**; both failures are the pre-existing
missing `AMS_FULL_20261116-044312.amsdb` fixture in full-DB import tests, unrelated to cancellation.

- 2026-12-22 CHG-0085: `tests/test_login_reliability_chg0085.py` (twin
  precedence, cross-instance throttle, no default password, real-heartbeat
  log silence, PG transient SQLSTATEs, engine timeouts, plaintext purge,
  migration manifest) and a disposable-PostgreSQL CSV plaintext-strip case
  in `tests/test_csv_migration_import_postgres.py`. Full suite green
  (560 passed on the full run + the baselined PostgreSQL page-flow test
  re-run green; 14 skipped).

## 3. Test inventory (pyramid: mostly integration-style unit tests)

| Layer | Files | Covers |
|-------|-------|--------|
| Business logic | `test_booking_fifo`, `test_booking_rate_maintenance`, `test_cement_conversion`, `test_decision_ledger_*` (3), `test_sales_date_filter`, `test_transaction_chronology`, `test_account_payment_edit_time`, `test_delivery_person_totals`, `test_entries_register` | FIFO, costs, chronology, payment edit timestamp preservation (no drift / no `00:00` reset across client, supplier, driver, GRN, manual account tx, and client-ledger payment edits), ledgers |
| Ledgers | `test_client_ledger_booking_due`, `…_pending_amounts`, `…_row_order`, `test_client_record_visibility`, `test_client_material_analysis_print`, `test_booking_cancellation` | ordering, dues, visibility, Material Analysis print; return-aware cancellation (split lots, selected totals, revert, active-sale guard, voids, legacy dispatch and precision), including the provided 2026-12-16 snapshot copied to a temp DB |
| Tracking modules | `test_tasker`, `test_payment_promises`, `test_client_followup`, `test_tracking_db` | CRUD, alarms, **registry pin**; Payment Promises anonymous API responses stay JSON 401 while the board HTML redirects |
| Import/export | `test_full_db_import_dialog`, `…_progress`, `…_snapshot_import`, JS `tests/js/*` | full-DB round trip (2 red) |
| Notifications | `test_notifications_client_search`, JS `tests/js/notifications_client_combobox.js` | search box is the shared list-style client combobox (markup contract, active clients only, server-side `q` filter for name/code/bill/reason, anonymous redirect, jsdom typing → narrow / click → fill / clear → restore / ArrowDown+Enter pick) |
| Sale flow (e2e) | `test_direct_sale_booked_due_flow` | Sale page → client with an open booking → **Booked + Due (Mixed Transaction)** create (booking item auto-split + due items + partial payment) → edit-modal → edit: flash contract (success vs `danger`), BookingAllocation survives the edit at the new qty, ledger entries rewritten with no stale rows, amount/paid recomputed, `Material.total` rebuilt from entries |
| Sale flow (edit view) | `test_booking_status_exclude_sale` | full-consumption booking: API balance 0 without `exclude_sale_id`, restored (balance + lot remaining + FIFO rate) with it; edit modal carries `data-exclude-sale-id`, add form does not; no-op edit keeps the booking allocation at rate 0 |
| Edit sheet contract | `test_edit_manual_bill_field` (+ `tests/js/edit_manual_bill_toggle.js`) | Manual Bill No never locked: no `readonly`/`disabled`/`None` in markup for sales with and without a bill; jsdom runtime: type → tick, untick → clear, re-type works, draft restore re-syncs the toggle |
| Misc | `test_cash_flow_master_data`, `test_payment_promises_siren.js`, `test_urdu_receipt_print` | master data, siren, Urdu PDF |

JS tests: plain Node-style files under `tests/js/` + `test_payment_promises_siren.js`
(run mechanism `UNVERIFIED` — no npm scripts; likely invoked by e2e tooling or manually).

## 4. Coverage gaps (`INFERRED` from inventory)

- No coverage measurement configured (no `coverage` config) — `UNVERIFIED` %.
- Untested-by-name: accounts module, cash flow UI routes, GRN wizard end-to-end (e2e
  scripts in `tools/e2e_*.py` exist as manual probes), notifications, wipe flows,
  backups, security hooks (audit probes were one-off evidence, not regression tests).
- No CI to run tests automatically — suite must be run manually (`15_DEVOPS`).

## 5. Manual QA / release checklist (from repo practice)

1. Fresh-DB boot → login with default admin → change password.
2. Business scenario chain + integrity sweep + fault injection + security probes
   (v6 evidence: 86/86, 20/20, 7/7, 8/8 — `RELEASE_METADATA.json`).
3. `sha256sum -c MANIFEST_SHA256.txt` on the release zip (`BUILD_INFO.txt`).
4. `python tools/restore_drill.py <backup>` after backup changes.
5. UAT checklist (shop): counter sale prints receipt; QR scans; day-close balances match
   cash count; `UNVERIFIED:` formal sign-off record.

## 6. Test case catalog (representative, with IDs)

| TC | Test | Result 2026-12-10 |
|----|------|--------------------|
| TC-001 | tracking registry matches models | pass |
| TC-002 | client ledger row order | pass |
| TC-003 | booking FIFO allocation | pass |
| TC-004 | decision ledger time filter | pass |
| TC-005 | full-DB snapshot import (prod fixture) | **fail (missing fixture)** |
| TC-006 | Urdu receipt print | pass |
| TC-007 | sales date filter | pass |
| TC-008 | transaction chronology | pass |

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Test strategy + full suite run recorded (269/2/7) | AI agent (Arena) | CHG-0001 |
| 2026-12-11 | Material Analysis print tests added to inventory | AI agent (Arena) | CHG-0003 |
| 2026-12-11 | Urdu bill sheet + layout-bounds tests added | AI agent (Arena) | CHG-0004 |
| 2026-12-11 | Notifications combobox tests added (py + jsdom) | AI agent (Arena) | CHG-0005 |
| 2026-12-12 | Booked+due sale create→save→edit e2e test added; suite collects 291 tests / 26 files | AI agent (Arena) | CHG-0006 |
| 2026-12-12 | Edit-view booking-status exclusion test added (full-consumption no-op edit); suite collects 292 tests / 27 files | AI agent (Arena) | CHG-0007 |
| 2026-12-12 | Manual-bill lock tests added (markup contract + jsdom runtime); suite collects 294 tests / 28 files | AI agent (Arena) | CHG-0008 |
| 2026-12-14 | Payment Promises tests assert unauthenticated API routes return JSON 401, not login-page HTML | AI agent (Arena) | CHG-0009 |
| 2026-12-16 | Added return-aware cancellation tests and the supplied snapshot regression | AI agent (Arena) | CHG-0010 |
| 2026-12-16 | Added `test_account_payment_edit_time.py` (5 tests: helper edge cases, client/supplier `/data` + `datetime-local` + date-only + day-lock, driver/GRN/account tx/client-ledger payment edits) | AI agent (Arena) | CHG-0011 |
| 2026-12-16 | Replaced `/payments?party=all` cases in `test_transaction_chronology.py` with `test_payments_page_orders_by_entry_seq_desc` (Customer/Supplier ordered DESC across pages + `#` cell markup check; 11 passed) | AI agent (Arena) | CHG-0012 |
| 2026-12-16 | Expanded `test_transaction_chronology.py` (14 passed): batched `entry_seq` uniqueness (`KI-016`), all 6 `#`-list screens DESC + NULLs last, `/grn` vs `/edit_grn`, `colspan` checks, `client_movement_rows()` matching screen/tracking/daily; neighbor suites green (`client_ledger_row_order` 8, `account_payment_edit_time` 5, `entries_register`+`sales_date_filter`+`edit_manual_bill_field` 14 passed / 1 skipped, `full_db_snapshot_import` 7 passed / 1 pre-existing KI-001) | AI agent (Arena) | CHG-0013 |

| 2026-12-17 | Supabase audit and offline migration preparation | AI agent (Arena) | CHG-0015 |

| 2026-12-17 | Two-pass importer and planned HTTPS transaction migration | AI agent (Arena) | CHG-0016 |

| 2026-12-17 | Sale/GRN RPC parity trace and SQLite reference tests | AI agent (Arena) | CHG-0017 |

| 2026-12-17 | Direct PostgreSQL deployment audit and fail-closed guard | AI agent (Arena) | CHG-0018 |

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

| 2026-12-17 | Remove historical snapshot and audit reports | AI agent (Arena) | CHG-0034 |

| 2026-12-17 | Organize historical notes and clarify configuration | AI agent (Arena) | CHG-0035 |

| 2026-12-17 | Organize documentation by purpose | AI agent (Arena) | CHG-0036 |

| 2026-12-17 | Organize historical artifacts and metadata | AI agent (Arena) | CHG-0037 |

| 2026-12-17 | Add read-only SQLite backup preview | AI agent (Arena) | CHG-0038 |

Disposable PostgreSQL reset tests check full multi-user row preservation and rollback on unexpected user mutation.

User-creation regression tests cover absent Admin, case-insensitive duplicates, role, password, reserved root and unauthorized attempts.

Disposable PostgreSQL tests cover automatic DDL, rollback, RLS and grants, serialized concurrency, exact approvals, request gating, CSRF, history conflicts and reset preservation. Live Supabase behavior is not yet verified.
