---
title: SDLC Loop Log (append-only)
doc_version: 1.0.55
last_updated: 2026-12-17
owner: UNVERIFIED
status: living
update_triggers: every change to the app
---

# SDLC Loop Log

Append-only, newest on top. Every change mapped to the phases it traversed.

`Date | Change ID | Title | Phase(s) traversed | Decision & rationale | Docs updated | Files changed | Outcome | By`

| Date | Change ID | Title | Phase(s) traversed | Decision & rationale | Docs updated | Files changed | Outcome | By |
|------|-----------|-------|--------------------|----------------------|--------------|---------------|---------|-----|
| 2026-12-16 | CHG-0013 | App-wide chronology standardization (Option A) + `KI-016` fix | Learn, Plan, Design, Build, Test | Per owner choice (Option A), standardize all 6 `#`-numbered entry lists (and GRN edit/export) to `entry_seq DESC, id DESC` (NULLs last), fix batched `entry_seq` collisions per flush (`KI-016`), align `client_movement_rows()` with `/client_ledger/<id>` (`ASC, id ASC`), fix mismatched `colspan`s / missing empty row, and add deterministic tie-breakers across Accounts/Tracking/Inventory/Ledgers while keeping ledgers and `/accounts/payments/*` oldest-first | SDLC/{06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; canonical 07_TECHNICAL_DESIGN, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, KNOWN_ISSUES_AND_TECH_DEBT, CHANGELOG, this log | app/services/entry_seq.py, app/blueprints/sales/{bookings,_bills_pending_bills,_direct_sales_direct_sales_page,returns}.py, app/blueprints/ops/{grn,_dispatch_tracking}.py, app/blueprints/misc/pending.py, app/services/ledgers.py, app/blueprints/ledgers/_client_financial_ledger.py, blueprints/inventory/daily.py, blueprints/accounts/{transactions,payments,kpis}.py, templates/{pending_bills,material_returns,grn_wizard,bookings}.html, tests/test_transaction_chronology.py | `test_transaction_chronology` 14 passed; `test_client_ledger_row_order` 8 passed; `test_account_payment_edit_time` 5 passed; `test_entries_register`+`sales_date_filter`+`edit_manual_bill_field` 14 passed/1 skipped; `test_full_db_snapshot_import` 7 passed/1 pre-existing KI-001 | AI agent (Arena) |
| 2026-12-16 | CHG-0012 | `/payments` `#` serial order out of series + broken `<td>`/`colspan` | Learn, Plan, Build, Test | Order Customer and Supplier `/payments` lists by `entry_seq DESC` (NULLs last, `id DESC` tie-break) so permanent `#` displays strictly newest-on-top; remove stray `<td class="ps-4">` and fix empty-state `colspan`s; leave other list screens on `date_posted.asc()`; log `app/services/entry_seq.py` batched-insert bug as `KI-016` instead of expanding scope | SDLC/{06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; canonical 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, KNOWN_ISSUES_AND_TECH_DEBT, CHANGELOG, this log | app/blueprints/sales/payments.py, templates/payments.html, tests/test_transaction_chronology.py | `tests/test_transaction_chronology.py`: 11 passed | AI agent (Arena) |
| 2026-12-16 | CHG-0011 | Account payment edit timestamp drift / `00:00` reset | Learn, Plan, Design, Build, Test | Preserve original creation time on edits via shared `resolve_edited_posted_datetime` (matching existing booking/direct-sale rules) while exposing `%Y-%m-%dT%H:%M` / `datetime-local` in the Accounts payment modals so edits neither lose time nor falsely trip `accounting_changed`/day-locks | SDLC/{05_API_ROUTES,06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md; canonical 07_TECHNICAL_DESIGN, 09_API_AND_INTERFACE_SPEC, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, KNOWN_ISSUES_AND_TECH_DEBT, CHANGELOG, this log | app/services/time_money.py, app/services/payments_crud.py, app/services/driver_payments.py, app/services/grn_payments.py, blueprints/accounts/payments.py, blueprints/accounts/transactions.py, app/blueprints/sales/_bills_edit_ledger_transaction.py, templates/accounts/_client_payment_form.html, templates/accounts/_supplier_payment_form.html, tests/test_account_payment_edit_time.py | `test_account_payment_edit_time.py` 5 passed; `test_transaction_chronology.py` 11 passed; `test_entries_register.py` + `test_sales_date_filter.py` 13 passed | AI agent (Arena) |
| 2026-12-16 | CHG-0010 | Client Ledger cancellation falsely blocked returned booked quantity | Learn, Plan, Design, Build, Test | Preserve active sale history and evaluate effective allocation consumption after booked returns; keep exact lot IDs for revert and selection-only totals. No schema/backfill; the broader exact return-provenance plan remains separate (ADR-0006) | SDLC/10_CHANGELOG plus affected SRS/routes/UX/data/testing docs; canonical BRD, catalog, SRS, design, data, API, UX, QA, traceability, known issues, decisions and ADR-0006 | app/services/booking_cancel_plan.py, app/blueprints/ledgers/booking_cancel.py, app/services/finance_clients.py, tests/test_booking_cancellation.py | Focused: 38 passed incl. supplied snapshot copy; full: 298 passed, 4 skipped, 2 pre-existing missing-fixture failures | AI agent (Arena) |
| 2026-12-14 | CHG-0009 | Payment Promises HTML response broke JSON board load | Learn, Plan, Build, Test | Treat API authentication as JSON at the tracker boundary and make the browser resilient to non-JSON errors; this avoids accidental login HTML parsing and communicates recoverable/session failures without leaving false zero counts or Loading placeholders | SDLC/10_CHANGELOG, 09_API_AND_INTERFACE_SPEC, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, KNOWN_ISSUES_AND_TECH_DEBT, CHANGELOG, this log | blueprints/payment_promises.py, static/payment_promises.js, templates/payment_promises.html, tests/test_payment_promises.py | `tests/test_payment_promises.py`: 4 passed | AI agent (Arena) |
| 2026-12-12 | CHG-0008 | Edit sheet Manual Bill No field locked after first save | Learn, Plan, Build, Test | Owner could not type a manual bill when editing a sale saved without one. Decision: the checkbox becomes **derived state, never a lock** (field always editable — typing ticks, unticking clears), fix the null-render at the template (`or ''`, which also removes the latent literal "None" the old init-clear was silently wiping), and re-sync on draft restore; server ignored `has_bill` all along so no backend change | SDLC/10_CHANGELOG, SDLC/06_UX_UI_FLOWS, SDLC/07_TESTING_QA, CHANGELOG, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, this log | templates/direct_sales.html, templates/_direct_sale_edit_modal.html, templates/_booking_edit_modal.html, templates/payments.html, tests/test_edit_manual_bill_field.py, tests/js/edit_manual_bill_toggle.js | shipped (2 new tests green incl. jsdom runtime; 123 neighbour tests green: tasker+chronology 50, cement 50, booking/sales 19, flow tests 4; suite collects 294 tests / 28 files) | AI agent (Arena) |
| 2026-12-12 | CHG-0007 | Edit sale blocked by false "Rate is required for the non-booked qty" | Learn, Plan, Build, Test | Production dialog showed rate demands on booked rows the edited sale itself had consumed. Decision: make the browser see exactly what the server computes — add `?exclude_sale_id=` to `/api/client_booking_status` with the edit handler's own-entry/own-allocation exclusion predicate and pass it from the edit modal via `data-exclude-sale-id`; never change the add flow's view. The co-reported "Manual Bill No is required" line matches server edit policy (no change needed — operator fills the field) | SDLC/10_CHANGELOG, SDLC/07_TESTING_QA, CHANGELOG, 09_API_AND_INTERFACE_SPEC, 14_TEST_STRATEGY_AND_QA, this log | app/blueprints/api.py, templates/direct_sales.html, templates/_direct_sale_edit_modal.html, tests/test_booking_status_exclude_sale.py | shipped (new test + 123 neighbour tests green: cement 50, tasker 39, booking-rate 2, sales/ledger 32, flow tests 2; suite collects 292 tests / 27 files) | AI agent (Arena) |
| 2026-12-12 | CHG-0006 | Verify booked+due sale create → save → edit has no errors | Plan, Build, Test, Learn | Operator asked to run the sale flow end to end (client with a booking → his booking item + due items → save → edit) and report any error. Decision: encode it as a permanent pytest integration test on the isolated-desk fixture rather than a one-off script, so the cycle stays guarded; seed stock via GRN + IN entries because `Material.total` is always rebuilt from Entry rows | SDLC/10_CHANGELOG, SDLC/07_TESTING_QA, CHANGELOG, 14_TEST_STRATEGY_AND_QA, this log | tests/test_direct_sale_booked_due_flow.py | shipped (1 test passed; neighboring suites 17 passed; suite collects 291 tests / 26 files; **no errors found** in create → save → edit — flash contract, booking-allocation survival, entry rewrite and stock rebuild all clean) | AI agent (Arena) |
| 2026-12-11 | CHG-0005 | Notifications search becomes a searchable client combobox | Learn, Build, Test | Operator reported the Notifications search box had no suggestions, unlike the rest of the app. Decision: bind the existing search input to the **shared** combobox already used by Tracking/Client Ledger (`layout.html` global JS) instead of writing a page-local widget — one behaviour, one look, keyboard support for free; the field keeps `name="q"`, so picking a client and typing a bill/reason term both still flow through the unchanged server-side filter | 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, CHANGELOG, this log | templates/notifications.html, tests/test_notifications_client_search.py, tests/js/notifications_client_combobox.js | shipped (4 new tests: markup contract, server-side filter, anonymous redirect, jsdom typing/click/keyboard run; suite 281 passed / 2 pre-existing env failures) | AI agent (Arena) |
| 2026-12-11 | CHG-0004 | Material Analysis print should look like the shop's Urdu bill | Plan, Design, Build, Test | Operator asked for the printed report to match the approved Urdu sale bill. Decision: reuse the one approved sheet engine (`urdu_receipt`) with a per-document column map instead of hand-drawing a second Urdu layout — one font stack, one geometry, one drawing path (PDF + browser print), and the bill itself stays byte-identical. English A4 sheet kept behind `?lang=en` | 04_FEATURE_CATALOG, 07_TECHNICAL_DESIGN, 09_API_AND_INTERFACE_SPEC, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, CHANGELOG, this log | app/services/urdu_material_analysis.py, app/services/urdu_receipt.py, app/blueprints/ledgers/_client_material_analysis_print.py, app/blueprints/ledgers/_client_financial_ledger.py, templates/client_ledger.html, tests/test_client_material_analysis_print.py | shipped (8 tests in the file, suite 277 passed / 2 pre-existing env failures) | AI agent (Arena) |
| 2026-12-11 | CHG-0003 | Client Ledger → Material Analysis → Print report printed a black-on-black page | Learn, Plan, Build, Test | Operator reported the print output; root cause found in the CSS cascade (`.table-dark` cell background vs forced black text). Decision: give the tab its own paper document (same builder, no second source of truth) and harden the in-page print CSS — a print button must never depend on the theme or on JS-driven tab state | 04_FEATURE_CATALOG, 09_API_AND_INTERFACE_SPEC, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, CHANGELOG, this log | app/blueprints/ledgers/_client_material_analysis_print.py, templates/client_material_analysis_print.html, templates/client_ledger.html, app/services/constants.py, tests/test_client_material_analysis_print.py | shipped (4 new tests, suite 273 passed / 2 pre-existing env failures) | AI agent (Arena) |
| 2026-12-10 | CHG-B05 | Tracking DB separation (Tasker/Promises/FollowUp → ams_tracking.db) | Build, Test, Release | Physical isolation so tracking data can never mix with business data; backups merge/restore split | (then SDLC/04, FIXES-2026-12-10) | app/services/tracking_db.py, models/*, tests/test_tracking_db.py | shipped | BACKFILLED |
| 2026-12-05 | CHG-B04 | Decision ledger time filter fix | Build, Test | operator needs period filtering | (then SDLC) | FIXES-2026-12-05-decision-ledger-time-filter.md | shipped | BACKFILLED |
| 2026-11-29 | CHG-B03 | Tasker plan-vs-actual + two-cards fixes | Build, Test | board correctness | (then SDLC) | FIXES-2026-11-29-*.md | shipped | BACKFILLED |
| 2026-11-21/22 | CHG-B02 | Cash-flow master-data & cement-conversion fixes | Build, Test | delete/edit flows must not 500 | (then SDLC) | FIXES-2026-11-21/22-*.md | shipped | BACKFILLED |
| 2026-11-19 | CHG-B01 | AMS v6 audit remediation release | Discover, Plan, Build, Test, Release | 6 audit findings; integrity detectors + /api permission floor | CHANGELOG_AMSV6.md (root), RELEASE_METADATA.json | multiple | shipped (86/86 chain) | BACKFILLED |
| 2026-12-10 | CHG-0002 | Verification gates + packaging | Test, Review | Doc system must prove itself before shipping | 00_PROGRESS_LEDGER, CHANGELOG | scripts/check_docs.sh, all docs | PASS | AI agent (Arena) |
| 2026-12-10 | CHG-0001 | Initial reverse-engineered documentation baseline | Plan, Design | Install living-doc rule first, then study code, then write docs from evidence | all (skeleton) | AGENTS.md, CLAUDE.md, sdlc-software-development-loop-cycle/** | in progress | AI agent (Arena) |

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Log created | AI agent (Arena) | CHG-0001 |
| 2026-12-11 | Material Analysis print sheet (bug fix) | AI agent (Arena) | CHG-0003 |
| 2026-12-11 | Material Analysis printed as the Urdu bill sheet | AI agent (Arena) | CHG-0004 |
| 2026-12-16 | Account payment edit timestamp drift / `00:00` reset fixed | AI agent (Arena) | CHG-0011 |
| 2026-12-16 | `/payments` ordered by `entry_seq DESC` and broken `<td>`/`colspan` fixed | AI agent (Arena) | CHG-0012 |
| 2026-12-16 | App-wide chronology standardization (Option A) and `KI-016` batched `entry_seq` fix | AI agent (Arena) | CHG-0013 |
| 2026-12-11 | Notifications search → shared client combobox | AI agent (Arena) | CHG-0005 |
| 2026-12-16 | Recorded Learn/Plan/Design/Build/Test for CHG-0010 | AI agent (Arena) | CHG-0010 |

| 2026-12-17 | Discovery and safe migration groundwork; defer cutover pending atomic conversion and verification | AI agent (Arena) | CHG-0014 |

| 2026-12-17 | Audit, draft schema and offline-tested importer; defer production cutover pending Supabase validation and atomic workflow design | AI agent (Arena) | CHG-0015 |

| 2026-12-17 | Two-pass importer and RPC inventory; no unverified financial RPCs | AI agent (Arena) | CHG-0016 |

| 2026-12-17 | Trace financial transaction invariants and establish SQLite reference tests; no PostgreSQL parity claimed | AI agent (Arena) | CHG-0017 |

| 2026-12-17 | Audit direct PostgreSQL hosting and fail closed to avoid split-brain deployment; no production readiness claimed | AI agent (Arena) | CHG-0018 |

| 2026-12-17 | Prepare private photo Storage helpers and identify bill-counter uniqueness blocker; deployment remains unsupported | AI agent (Arena) | CHG-0019 |

| 2026-12-17 | Design/Build/Test: prepare counter locking, retain runtime guard pending real database validation | AI agent (Arena) | CHG-0020 |

| 2026-12-17 | Design/Build/Test: prepare dual-bind config without enabling unsafe PostgreSQL writes | AI agent (Arena) | CHG-0021 |

| 2026-12-17 | Design/Build/Test: add cooperative PostgreSQL advisory lock and selected file-backup guards; keep runtime disabled | AI agent (Arena) | CHG-0022 |

| 2026-12-17 | Design/Build/Test: stage selected PostgreSQL financial guards; retain runtime guard pending full coverage and real DB tests | AI agent (Arena) | CHG-0023 |

| 2026-12-17 | Design/Build/Test: extend selected guards and identify mid-request commit hazards; retain PostgreSQL guard | AI agent (Arena) | CHG-0024 |

| 2026-12-17 | Design/Build/Test: avoid PostgreSQL mid-flow DDL/cleanup commit; retain guard pending complete port | AI agent (Arena) | CHG-0025 |

| 2026-12-17 | Design/Build/Test: prevent config bypass and stage selected service lock checks; retain PostgreSQL guard | AI agent (Arena) | CHG-0026 |

| 2026-12-17 | Design/Build/Test: stage driver upsert and selected maintenance guards, list uncovered writers; retain PostgreSQL guard | AI agent (Arena) | CHG-0027 |

| 2026-12-17 | Design/Build/Test: stage named financial guard coverage and heartbeat dialect check; retain runtime guard | AI agent (Arena) | CHG-0028 |

| 2026-12-17 | Build/Test: wire shared photo Storage; retain runtime guard pending complete PostgreSQL port | AI agent (Arena) | CHG-0029 |

| 2026-12-17 | Build/Test: stage direct importer and routing; retain guard pending complete bootstrap and live tests | AI agent (Arena) | CHG-0030 |

| 2026-12-17 | Build/Test: enable experimental PostgreSQL factory and delivery photo endpoint; live validation pending | AI agent (Arena) | CHG-0031 |

| 2026-12-17 | Build/Test: add read-only migration target preflight; live PostgreSQL validation pending | AI agent (Arena) | CHG-0032 |

| 2026-12-17 | Build/Test: guided preflight and local PostgreSQL snapshot rehearsal; Supabase and financial validation pending | AI agent (Arena) | CHG-0033 |

| 2026-12-17 | Cleanup/Test: remove historical snapshot and old reports; preserve optional regression fixture | AI agent (Arena) | CHG-0034 |

| 2026-12-17 | Cleanup/Test: group historical notes and clarify staging configuration without changing application paths | AI agent (Arena) | CHG-0035 |

| 2026-12-17 | Organize/Test: group documents by purpose; preserve runtime paths and historical records | AI agent (Arena) | CHG-0036 |

| 2026-12-17 | Organize/Test: group historical archives and release metadata while retaining entry points | AI agent (Arena) | CHG-0037 |

| 2026-12-17 | Build/Test: add admin-only source preview; keep destructive execution unavailable pending safe design and live tests | AI agent (Arena) | CHG-0038 |

| 2026-12-17 | Build/Test: require PostgreSQL configuration; prevent runtime SQLite fallback | AI agent (Arena) | CHG-0039 |

| 2026-12-17 | Design/Build/Test: rename the preview to SQLite to Online without changing its behavior or route | AI agent (Arena) | CHG-0040 |

| 2026-12-17 | Analyze/Build/Test: retain reset guard pending disposable PostgreSQL tests; clarify unavailable controls | AI agent (Arena) | CHG-0041 |

| 2026-12-17 | Build/Test: full online reset in one PostgreSQL transaction, selective reset deferred pending dependency-safe design | AI agent (Arena) | CHG-0042 |

| 2026-12-17 | Design/Build/Test: preserve user accounts and schemas only in online full reset; block unknown tables | AI agent (Arena) | CHG-0043 |

| 2026-12-17 | Build/Test: enable online full reset on request while retaining confirmation and transaction safeguards | AI agent (Arena) | CHG-0044 |

| 2026-12-17 | Monitor/Build/Test: expose safe reasons for blocked reset while retaining fail-closed behavior | AI agent (Arena) | CHG-0045 |

| 2026-12-17 | Diagnose/Build/Test: wait for transient tracking locks during reset; persistent contention remains fail-closed | AI agent (Arena) | CHG-0046 |

| 2026-12-17 | Build/Test: enforce full user-record preservation in online reset before commit | AI agent (Arena) | CHG-0047 |

| 2026-12-17 | Diagnose/Build/Test: permit safe creation of missing Admin account | AI agent (Arena) | CHG-0048 |

| 2026-12-17 | Design/Build/Test: add read-only online migration review; defer execution and approval until safe design is complete | AI agent (Arena) | CHG-0049 |

| 2026-12-17 | Design/Build/Test: transactional reviewed migrations with approval gate; live Supabase validation pending | AI agent (Arena) | CHG-0050 |

| 2026-12-17 | CHG-0051 | SQLite-to-Online schema preflight | Design, Build, Test | Check selected schema differences read-only; do not enable unsafe import | Technical design, UX, QA, issues | preflight service and preview | Disposable PostgreSQL tested; import remains unimplemented | AI agent (Arena) |

| 2026-12-17 | CHG-0052 | Settings audit timestamp | Build, Test | Handle datetime and ISO text without writes | Design, QA, issues | Settings route, template, tests | Local regression tests passed; live verification pending | AI agent (Arena) |

| 2026-12-17 | CHG-0053 | Due reminder PostgreSQL compatibility | Build, Test | Compare text-backed timestamps chronologically without schema changes | Design, QA, issues | API and tests | Disposable PostgreSQL and SQLite tested; live verification pending | AI agent (Arena) |

| 2026-12-17 | CHG-0054 | Storage investigation | Learn, Plan | Document provisional findings only; no app or database changes | SDLC database audit | documentation | Phase 1 incomplete; no live measurements | AI agent (Arena) |

| 2026-12-17 | CHG-0055 | Storage-safe logging slices | Plan, Build | Skip heartbeat audit rows, default-off page views, owner-gated Tasker auto-clean, read-only storage report; no data/schema changes | Policy, optimization plan, known issues | hooks, tasker, report tool, tests | Tests written but not run; live sizes still unknown | AI agent (Arena) |

| 2026-12-17 | CHG-0056 | Portability + purge preview | Build | Portable page-view/presence SQL, duplicate-bucket advisory lock, purge-logs preview default | Known issues, plan, test results | capture, presence, maintenance, tests | Tests written but not run; no data/schema changes | AI agent (Arena) |

| 2026-12-17 | CHG-0057 | Verification phase | Test | Full suite 448 passed/0 failed; PG-compat 3/3; self-check 25/25; test-side fixes + snapshot skip guards | Test results, known issues | tests, logs selfcheck | All local tests green; live Supabase still pending | AI agent (Arena) |

| 2026-12-17 | CHG-0058 | One database one schema (PostgreSQL) | Plan, Build, Test | Tracking bind renders in public; legacy tracking schema consolidated on first request with archive kept; reset/importer/preflight aligned | Architecture, database design, technical design, data model | postgres config, consolidation service, online reset, importer, tests | Full suite green; 7 new PG consolidation tests; SQLite unchanged | AI agent (Arena) |

| 2026-12-17 | CHG-0059 | CSV round-trip migration + reload single-database check | Plan, Build, Test | SQLite→CSV→Supabase pipeline with checksummed manifest and compatibility-first import (append stops on PK conflicts before writing, replace scoped to manifest tables, counts verified or rollback, sequences rebased); every request re-confirms one database and a matching public table set, listing offending names and pausing use until reviewed | Technical design, data model, migration steps, operations runbook | csv migration service, startup database check, postgres factory, importer CLI, 3 new test files | Full suite 484 passed/14 skipped/0 failed; 27 new tests; SQLite unchanged | AI agent (Arena) |

| 2026-12-17 | CHG-0060 | Allow Supabase platform schemas in reload check | Build, Test | Live Supabase run blocked on auth/realtime/storage/vault (platform-managed, app never writes there) and on migration_history + __ams_full_db_meta__ bookkeeping; allow the 13 Supabase platform schemas and treat both tables as optional bookkeeping — missing tables and truly unknown public tables/schemas still block with names | Technical design, data model | startup database check, tests | Full suite 485 passed/0 failed; regression test reproduces the exact reported layout | AI agent (Arena) |

| 2026-12-20 | CHG-0071 | Schema type repair tool + PG-portable Direct Sales date filter | Learn, Build, Test | Live 500s (text < timestamp on the promises alarm, str.strftime on Direct Sales) share one root cause: datetime/number columns stored as text; new tools/repair_schema_types.py diffs live public schema against the models and converts data columns per-column transactionally (dry run default, PKs manual-only, URL never printed); Direct Sales date filter wrapped in CAST(… AS TEXT) because substr(timestamp) does not exist on PostgreSQL | Operations runbook, migration guide, SDLC logs | repair tool + tests, direct_sales filter cast, migration guide section | Full suite 511 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-20 | CHG-0070 | System menu reduced to Settings only | Build, Test | Operator: remove Import & Export, SQLite to Online, CSV to Supabase, Legacy Data Migration and Logs & Activity from the System submenu — they will be written again; registry-driven menu cleans default layout, saved custom layouts (stale keys skipped) and Sidebar Settings options in one edit; routes/pages stay reachable (Settings backup card intact) | UX/UI flows, SDLC logs | sidebar registry five links removed, two registry tests flipped, new system-menu contract test | Full suite 504 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0069 | Update gate names the failing check without leaking credentials | Build, Test | Live blocked page showed only the generic "Check the connection, permissions and migration files." — the gate now classifies SQLSTATEs (busy, login rejected, database missing, too many connections, unreachable, permission, object exists, missing table) and DBAPI errors without a SQLSTATE become reachability failures; the console logs the exact error redacted (URL userinfo and password pairs masked to ***); the page points the operator to the console | API routes, UX/UI flows, SDLC logs | gate reason classifier + redacted logging, blocked-page console hint, new gate-reasons test file | Full suite 501 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0068 | CSV to Supabase reduced to one-box single flow with one Push button | Build, Test | Operator: single file-picker box that auto-parses and lists tables, tick the list, go straight to push; three step cards + intermediate select button removed; new action=push = phrase gate + subset build (FK closure) + library import which checks compatibility before writing, so check-before-write is automatic; check/import/select routes kept for tests and scripted callers | Migration guide, API routes, UX/UI flows, SDLC logs | template single-flow rewrite, route action=push, page tests (new markers, push happy path, phrase gate on push) | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0067 | CSV export tolerates a missing optional tracking file | Fix | Live error Export failed: [WinError 2] … ams_tracking.db — prefilled tracking path was resolved strictly and aborted the export on machines without that file; missing tracking is now skipped with a report note, missing main gets a clear message instead of a raw WinError | UX/UI flows, SDLC logs | csv page export source resolution, page tests (skip note + main-only manifest, clear main-missing error) | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0066 | CSV to Supabase gains a table chooser (pick file → list tables → choose → push) | Build, Test | Single-flow request: export is followed by a Choose-tables card listing every table with row/column counts and checkboxes; selection materialises an <export>-selected folder (manifest subset + copied CSVs) so the unchanged library runs on it, closed over FK parents because the importer refuses children without parents; check/import resolve explicit dir → selection → full export | Migration guide, API routes, UX/UI flows, SDLC logs | csv page action=select + selection helpers, template chooser card, page tests (subset manifest, selection-scoped check, empty refusal) | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0065 | CSV to Supabase page goes path-free with zip download | Build, Test | Operator rejected visible local folder paths: exports are now kept in the session so check/import run with no path fields (status line instead, disabled until Step 1), server paths and output folder moved to a collapsed Advanced section, and the export report gained a Download CSV set (.zip) attachment button | Migration guide, UX/UI flows, SDLC logs | csv page route (session + action=download), template (hidden csv_dir, status, advanced details), page tests (zip magic, session hand-off, no-export refusal) | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0064 | Sidebar links no longer hijacked by file-intent click handler | Fix | Live report: clicking CSV to Supabase opened the Download/Export progress modal instead of the page — layout.html treats link text matching download/excel/csv/pdf/template as a file action and routes it to runFileAction; both sidebar anchors now carry the supported data-no-file-intercept opt-out (sidebar entries are pages) | UX/UI flows, SDLC logs | layout.html sidebar anchors, page test asserting the attribute | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0063 | CSV to Supabase accepts device file uploads | Build, Test | Users want to pick the database file from their own storage instead of typing server paths; Step 1 gained browser file inputs (per-source file wins over path, private temp names deleted after export, MAX_UPLOAD_MB documented) with the same export/check/import pipeline and guards unchanged | Migration guide, SDLC logs | csv page route, template, page tests (upload success, junk refusal, empty-input error) | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0062 | CSV to Supabase sidebar page | Build, Test | The tested CSV round trip (export → dry-run check → confirmed import) existed only on the command line; administrators asked for it in the app, so a new admin/root sidebar entry wraps the same `csv_migration` library in a three-step page with typed confirmation (`IMPORT`/`REPLACE`) and no changes to CLI or library behaviour | Migration guide, SDLC logs | import_export csv page, sidebar link, template, page tests (incl. factory-PostgreSQL end-to-end with rollback proof) | Full suite 489 passed/0 failed; check_docs PASS | AI agent (Arena) |
| 2026-12-17 | CHG-0061 | Online reset recognizes consolidation marker | Build, Test | Live wipe blocked with Unrecognized tables (public: ams_tracking_consolidation); marker added to the known-table set and its row preserved through the wipe (reset-safe: restored archive can never re-copy), all other data and the legacy archive still clear in the same transaction; unknown tables still abort before any delete | SDLC logs | online reset, reset tests | Full suite 486 passed/0 failed; regression test reproduces the exact failure | AI agent (Arena) |
