# 06 · UX / UI Flows

> Last updated: 2026-12-16 · Doc version: 1.0.4

> **LIVING DOCUMENT** — see [README THE RULE](README.md).
> New page or user-visible flow → add it here (template count: 153 HTML).

## 1. Page map

| Area | Key pages (templates) |
|---|---|
| Entry | `login.html`, `index.html` dashboard, `layout.html` shell + sidebar |
| Masters | `clients.html`, client categories/modals, suppliers, materials, `delivery_persons.html`, terms |
| Sales | `bookings.html`, `direct_sales.html`, bill sheets (`_bill_sheet.html`), `bill_collision_resolution.html`, `bill_verify.html`, returns |
| Operations | `dispatching.html`, `deliveries.html`, `grn.html` + `grn_wizard.html`, `cement_conversion.html`, stock views |
| Money | `cash_flow.html`, `daily_reconciliation.html` (`_daily_recon_board.html`), `financial_tracker.html`, `financial_ledger.html`, `ledger.html` |
| Ledgers/reports | `client_ledger.html` (+print/public/QR variants), supplier ledger PDF, `decision_ledger.html`, `daily_transactions.html`, `transaction chronology`, P&L pages |
| Tracking boards | `tasker` board, payment promises board, `client_followup.html` (tabbed) |
| System | `settings.html` (users, wipe, backup), `daily_backup_settings.html`, logs (`activity_log.html`), `admin_dashboard.html`, `system report`, `import_export_new.html` + import review/progress |
| Public | QR bill view, `client_ledger_public.html` (read-only) |

## 2. Signature interaction patterns

* **Type-to-search combos** for client/material/supplier/delivery person.
  One shared implementation in `layout.html` (`showCombobox` / `filterCombobox` /
  `toggleCombobox` / `selectComboboxItem` + the fixed `.combobox-list` style):
  focus opens the list, typing filters it, click or ↑ ↓ + Enter picks a row
  (Escape/Tab closes). Pages opt in with an input-group + chevron toggle + a
  `[data-combo-code][data-combo-name]` list; `data-combo-list` /
  `data-combo-display` also switch on the delegated keyboard handling.
  Bind to these helpers — do not write a page-local autocomplete. Current users:
  Tracking (client, material), Client Ledger client search, Notifications search
  (active clients by code + name; bill-number / reason text still allowed).
* **Blocking alarms**: overdue Tasker/Promise/Follow-Up raise full-screen
  popups with a looping siren (WebAudio) that cannot be dismissed until the
  item is snoozed/resolved; alarm state is recomputed on read (no worker).
* **Typed confirmation** for destructive flows (`DELETE SELECTED`,
  `DELETE ALL DATA` on the wipe modal, with live preview of rows/tables).
* **Sidebar customization** (drag placement, persisted per user; private
  Follow Up entry only for the allowlisted user).
* **Bilingual documents**: English/Urdu bills & receipts with a language
  toggle on print layouts; Urdu name fields on masters.
* **Drafts**: unsaved direct sales persist as drafts (`direct_sale_draft`).
* **Status workflows with stamps**: bookings, GRN, Tasker stages show who +
  when; edit policies restrict retro changes (`EDIT_POLICY.md`).

## 3. User flows worth knowing

1. **Sale flow**: client → items (FIFO) → discounts → bill no (SB/MB) →
   print → optional return/waive → ledger reflects settlement.
2. **Booking flow**: booking with advance → allocation → convert/supply →
   pending bill cleared or cancelled (cancel plan computed). The Client Ledger cancel
   modal includes booked-return credits and reports only checked rows; revert restores
   the exact lot. A genuinely active, still-consumed sale remains blocked.
3. **GRN flow**: wizard → landed cost + charges → FIFO layers → optional
   payment → supplier ledger.
4. **Daily close**: count cash/bank → post differences → shift close →
   day lock → reconciliation board resets.
5. **Wipe flow**: settings → tick datasets (preview counts) → typed confirm →
   post-wipe bookkeeping + audit entry.
6. **Restore flow** (maintenance): choose backup → safety backup → restore →
   split tracking DB → uploads swapped (see 09).

## 4. Accessibility/robustness notes

* Forms are CSRF-tagged; failures flash with actionable text (wipe errors
  explain the blocking step without leaking SQL).
* Tables keep row order stable (client ledger ordering tests pin this).
* Empty states are labelled; the Open Cement category is system-managed.

---

## Change log (append-only — never rewrite)

- 2026-12-10 · Document created from recursive app study (153 templates counted) · arena/cad15de0-amsv6 · (initial)
2026-12-11 · Notifications search box is now a searchable list-style client combobox (shared layout.html combobox: type-to-suggest active clients by code/name, chevron list, click/↑↓/Enter pick; free bill/reason text still filters server-side via q); 4 tests added · arena/a6bbdcdb-amsv6 — CHG-0005 · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
2026-12-12 · Fix: Edit sheet Manual Bill No field is never locked again — the has-bill checkbox became derived state (typing ticks it, unticking clears the field) instead of a readOnly gate, the modal renders value with or '' so a null bill no longer shows the literal text None, and draft restore re-syncs the toggle; same None-render fix in the booking edit modal and payments forms; 2 new tests (markup contract + jsdom runtime) (suite 294 tests / 28 files) · arena/e88219e6-amsv6 · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
- 2026-12-16 · Cancel modal return credits and selection totals documented · arena/b378969f-amsv6 — CHG-0010 · 06_UX_UI_FLOWS.md
- 2026-12-16 · Accounts client/supplier payment modals switched to `datetime-local` ("Transaction Date & Time") so editing never resets the time to `00:00` · arena/7a7f08c8-amsv6 — CHG-0011 · 06_UX_UI_FLOWS.md
- 2026-12-16 · `/payments` Customer and Supplier tables now list entries by permanent `#` (`entry_seq`) descending (newest on top, NULLs last); removed stray duplicate `<td class="ps-4">` before `#` cell and corrected empty-state `colspan` (`8` customer / `7` supplier) · arena/7a7f08c8-amsv6 — CHG-0012 · 06_UX_UI_FLOWS.md
- 2026-12-16 · Option A chronology rollout: `/bookings`, `/pending_bills`, `/direct_sales`, `/grn` (incl. `/edit_grn` & `/export_grn`), and `/material_returns` now order by `entry_seq DESC, id DESC` (NULLs last); `client_movement_rows()` aligned to `ASC` + `id ASC` to match `/client_ledger/<id>`; fixed `colspan` (`pending_bills` 9, `material_returns` 9, `grn_wizard` 13) and added empty row to `bookings.html` (`10`) · arena/7a7f08c8-amsv6 — CHG-0013 · 06_UX_UI_FLOWS.md

SQLite to Online lets an administrator preview append or replace intent and optionally select a tracking backup. UI clearly marks both write operations unavailable.

2026-12-17 · Add read-only SQLite backup preview · Arena agent · 06_UX_UI_FLOWS.md
2026-12-18 · Rename SQLite backup preview to SQLite to Online · working branch · 01_PRD.md, 06_UX_UI_FLOWS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Clarify and hide unavailable online data-reset controls while retaining safety guard · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

Settings offers a full online reset with explicit confirmations: users and table structures remain; settings, history and recovery codes are cleared. Selective online reset is not available.
2026-12-18 · Add confirmed online full reset in one PostgreSQL transaction; selective reset remains unavailable · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Online full reset preserves user accounts and schema only; block unknown tables · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Enable confirmed full online reset in Settings · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Add read-only administrator preview for PostgreSQL migration manifests and history · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md

A pending approval pauses normal app use; an administrator signs in, reviews the SQL, confirms a backup and approves the exact next migration. Safe updates apply automatically.

2026-12-17 · Implement transactional PostgreSQL update gate and administrator approval · working branch · 02_SRS.md, 03_ARCHITECTURE_DESIGN.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Add partial read-only SQLite-to-online target schema check; import remains unavailable · working branch · 02_SRS.md, 06_UX_UI_FLOWS.md, 07_TESTING_QA.md, 09_OPERATIONS_RUNBOOK.md
2026-12-18 · Fix Settings audit timestamps returned as text · working branch · 06_UX_UI_FLOWS.md, 07_TESTING_QA.md
2026-12-19 · Sidebar anchors carry data-no-file-intercept so labels containing CSV/PDF/Excel keywords can no longer be hijacked into the Download/Export modal instead of navigating · CHG-0064 · 06_UX_UI_FLOWS.md
2026-12-19 · CSV to Supabase page is path-free: export remembered in session for check/import, server paths behind collapsed Advanced section, Download CSV set (.zip) attachment added; no-export states disable the steps · CHG-0065 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-19 · CSV to Supabase one-flow redesign: Choose-tables card lists every exported table with data volumes and checkboxes; selection materialises a filtered export folder (FK-parent closure) that check/import run against · CHG-0066 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-19 · CSV export checks source paths with is_file(): missing optional tracking file is skipped with a report note, missing main file raises a clear message instead of a raw WinError · CHG-0067 · 06_UX_UI_FLOWS.md
2026-12-19 · CSV to Supabase reduced to a single flow: one auto-parsing file picker, one table checklist, one Push to Supabase button (action=push gates on the typed phrase, builds the chosen subset, and relies on the library's built-in pre-write compatibility check) · CHG-0068 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-19 · Update gate classifies the failing check (connection/login/permissions/migrations) with redacted console logging · CHG-0069 · 05_API_ROUTES.md, 06_UX_UI_FLOWS.md
2026-12-20 · System submenu reduced to Settings only: Import & Export, SQLite to Online, CSV to Supabase, Legacy Data Migration and Logs & Activity delisted from the sidebar registry (routes stay) · CHG-0070 · 06_UX_UI_FLOWS.md
2026-12-26 · Daily Breakdown 500 fixed: rows sort by a tolerant date/time key so Entry.time saved as HH:MM (edit form) no longer raises ValueError and breaks the page for a date range; new tests/test_daily_breakdown_time_formats.py · arena/a85f50ac-ams-supabase · 07_TESTING_QA.md, 06_UX_UI_FLOWS.md
