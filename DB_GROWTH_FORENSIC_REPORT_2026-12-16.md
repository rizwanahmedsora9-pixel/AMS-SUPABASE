# ERP Database Growth — Read-Only Forensic Investigation Report

**Report date:** 2026-12-16 · **Investigation type:** strictly read-only root-cause analysis
**Object of analysis:** `old data bases/AMS_FULL_20261216-080313.amsdb` — 25,075,712 B (23.91 MiB / 25.08 MB), MD5 `99dff95829946f48767934cd786b15aa`
**Application:** AMS v6 ERP (Flask + SQLAlchemy + SQLite), repository `rizwanahmedsora9-pixel/amsv6`, branch `arena/0e348d20-amsv6`

**Evidence labels used throughout:** `[MEASURED]` = directly executed and observed · `[CALCULATED]` = arithmetic on measured values · `[ESTIMATED]` = modelled/proportional allocation · `[HYPOTHESIS]` = suspected, not yet proven.

---

## Safety compliance statement

All operations in this investigation were read-only:

1. The database file was **copied byte-identically** (MD5-verified) to `/tmp/dbforensics/snapshot.db` — **outside** all application directories — and all intensive analysis ran against that static copy.
2. Every connection used genuine read-only access: `sqlite3.connect("file:...?mode=ro", uri=True)` **plus** `PRAGMA query_only=ON`.
3. **No** `VACUUM`, `REINDEX`, migration, repair, `PRAGMA` that writes, or any `INSERT/UPDATE/DELETE` was executed. `freelist_count`, `dbstat`, `quick_check`, `foreign_key_check` are all read-only.
4. **No** file was written into `old data bases/` or any application directory except this report (the required deliverable). Diagnostic scripts live in `/tmp/dbforensics/`.
5. **No** Python source, configuration, or application data was modified. **No** packages were installed. The ERP application is **not running** in this sandbox (`ps` shows no Python/Flask/Gunicorn process; no `instance/` directory exists here), so nothing could be interrupted.
6. Sensitive data: no passwords, tokens, customer names, or financial amounts are reproduced in this report. Sample values shown are structural (lengths, counts, action names).

---

# A. Executive Summary

| Item | Value | Evidence |
|---|---|---|
| Current size | **25,075,712 B = 23.91 MiB ≈ 25.08 MB** | `[MEASURED]` file stat |
| Engine | **SQLite format 3** (production runtime: Python 3.13.18 / SQLite 3.46.1 per `DB_CONDITION_REPORT.md`; inspected here with Python 3.13 sqlite3 3.40.1, read-only) | `[MEASURED]` file header `SQLite format 3\0` |
| Page geometry | page_size 4096 × page_count 6122 = 25,075,712 B (exact; zero slack) | `[MEASURED]` |
| Freelist / reclaimable pages | **0** (0 B) | `[MEASURED]` `PRAGMA freelist_count` |
| Auxiliary files (WAL/SHM/journal) | **None exist** next to the analyzed file; file header says `journal_mode=delete` | `[MEASURED]` filesystem + `PRAGMA journal_mode` |
| Objects | **100 tables, 484 indexes, 0 views, 0 triggers, 0 BLOB columns** | `[MEASURED]` `sqlite_master` |
| Integrity | `quick_check = ok`, `foreign_key_check = 0 violations` | `[MEASURED]` |
| Data age | First row 2026-11-10, last row 2026-12-16 → **all 25 MB accumulated in ~36 days** | `[MEASURED]` min/max timestamps |

**Main growth contributors (exact, `dbstat`, sums to file size with zero remainder):**

| # | Contributor | Bytes | % of file | Status |
|---|---|---|---|---|
| 1 | `activity_event` (rows + its 18 indexes) | 13,602,816 | **54.25 %** | CONFIRMED |
| 2 | `audit_log` (rows + its 3 indexes) | 5,763,072 | **22.98 %** | CONFIRMED |
| 3 | All other tables + indexes (business data + empty-table shell) | 5,472,256 | 21.82 % | CONFIRMED |
| 4 | `sqlite_schema` (schema catalog) | 143,360 | 0.57 % | CONFIRMED |
| — | *of which telemetry subtotal (`activity_event`+`audit_log`+`activity_session`+`user_login_session` + indexes)* | *19,460,096* | ***77.61 %*** | |
| — | *of which meaningful business data* | *≈4,194,304* | *≈16.73 %* | |

**Verdict: the growth is NOT normal business growth.** Roughly **77.6 %** of the database is application *telemetry* (activity/audit logs), and of that telemetry the largest single component is **unnecessary**: 16,480 of 19,724 `audit_log` rows (83.6 %) are **presence-heartbeat rows** written once per browser tab per minute. Only ≈16.7 % of the file is actual ERP business data (sales, entries, bookings, clients, …). On top of that, index overhead is **47.4 % of the entire file**, including 37 exact-duplicate index pairs and an index on a 100 %-NULL column.

**Most important findings:**

1. **`http.post.system.activity_heartbeat` audit rows = 16,480 rows ≈ 4,815,221 B (19.2 % of the whole DB)** — an audit log entry for every presence heartbeat POST (`app/hooks.py:273 _stamp_actor_on_crud` has no exclusion for `/api/activity/heartbeat`). `[MEASURED]` + code path CONFIRMED.
2. **Page-view rows in `activity_event` = 6,494 rows ≈ 5,417,102 B (21.6 %)** — one row per (user, path, minute); measured `hits>1` on only 233 rows, i.e. the bucketing almost never actually aggregates. `[MEASURED]`
3. **Field-level CRUD diff capture** (18-index `activity_event` table with before/after/changed JSON) = 9,813 rows ≈ 8,185,714 B (32.6 %), of which 3,005,006 B is JSON payload. `[MEASURED]`
4. **Redundant indexes ≈ 1,835,008 B (7.3 %)**: 37 exact-duplicate pairs (929,792 B), 3 prefix-redundant single-column indexes on `activity_event` (753,664 B), one index on an all-NULL column (`ix_activity_event_request_id`, 151,552 B). `[MEASURED]`
5. **Retention is effectively OFF**: `activity_capture.purge()` exists but is only invoked manually (`tools/maintenance.py purge-logs`); `audit_log` boot-prune (`schema.py:851 _ensure_audit_log_retention`) is opt-in via `AMS_AUDIT_RETENTION_DAYS`, **default 0 = keep everything** — corroborated by freelist = 0 and every row since day one still present. `[MEASURED]` + code CONFIRMED.
6. **Confirmed data defect:** `bill_counter` holds **1,416 rows for 8 namespaces — 1,408 exact duplicates** (`INSERT OR IGNORE` at `app/services/billing.py:270` never ignores because `namespace` has no UNIQUE constraint, `models/sales.py:194`). Every bill-number allocation appends a row and the counter `UPDATE ... WHERE namespace` then rewrites all 972 duplicates. Storage impact small (~37 KB) but it is a real defect with write-amplification cost. `[MEASURED]` + code CONFIRMED.
7. **Suspected:** one logical save writes several `activity_event` rows — measured 3 rows within 3 µs for one PendingBill edit, and 378 excess same-second update rows (multiple `db.session.flush()` calls per request, e.g. `bookings.py:61,240,424`). `[MEASURED]` observation, mechanism `[HYPOTHESIS]` pending code-path confirmation.

---

# B. Database Storage Report

## B.1 Auxiliary / physical files

| File | Size (B) | Notes |
|---|---|---|
| `old data bases/AMS_FULL_20261216-080313.amsdb` | 25,075,712 | Main DB **and** the object analyzed (full backup snapshot, see B.2) |
| `*.amsdb-wal` / `*.amsdb-shm` / `*.amsdb-journal` | — | **Do not exist** `[MEASURED]` |
| Live runtime DB `instance/ahmed_cement_v44_fresh.db` (+ WAL/SHM) | — | **Not present in this workspace** (see Limitations I.1) |
| Tracking DB `instance/ams_tracking.db` | — | Not present; its 11 tables are merged into the snapshot (they appear here: `tasker_*`, `payment_promise*`, `client_followup*`, all ≤5 rows total) |
| **Total physical storage of DB-related files inspected** | **25,075,712** | |

**About the analyzed file `[MEASURED]`:** it is a *full-DB backup snapshot* produced by `full_db_sync.engine.export_snapshot()` (`full_db_sync/engine.py:305`), which uses the **SQLite online backup API** (`src.backup(dst)`) — a consistent point-in-time copy — and stamps it `AMS_FULL_<timestamp>.amsdb`. Its `journal_mode` header is `delete` because the destination file is created fresh; this is a property of the artifact, not proof of the live file's mode.

## B.2 Page-level accounting (`dbstat`, exact reconciliation)

| Component | Bytes | % |
|---|---|---|
| All 100 tables (row storage + overflow) | 13,037,568 | 51.99 % |
| All 484 indexes | 11,894,784 | **47.44 %** |
| `sqlite_schema` catalog (35 pages) | 143,360 | 0.57 % |
| Freelist (free/reclaimable pages) | 0 | 0.00 % |
| **Sum** | **25,075,712** | **100 % = file size** |

- Logical allocation == physical disk consumption here: `page_count × page_size = file size` exactly, freelist 0 → **no reclaimable space inside the file**, and no double counting (each page is attributed to exactly one object by `dbstat`).
- WAL/journal overhead in this artifact: **0 B** (no sidecar files).
- "Unused space within pages" (fragmentation inside pages) is not separately reported by `dbstat`; row-level payload vs allocated pages can be derived per table but page-level slivers are typically a few percent — not separately measurable without a custom page parser (Limitation I.6).

## B.3 Top 20 tables by total storage (table + owned indexes) `[MEASURED]`

| # | Table | Rows | Table B | Index B | **Total B** | % of file | Avg B/row (total) |
|---|---|---|---|---|---|---|---|
| 1 | `activity_event` | 16,307 | 7,147,520 | 6,455,296 | **13,602,816** | 54.25 % | 834.2 |
| 2 | `audit_log` | 19,724 | 3,670,016 | 2,093,056 | **5,763,072** | 22.98 % | 292.2 |
| 3 | `entry` | 2,080 | 495,616 | 462,848 | **958,464** | 3.82 % | 460.8 |
| 4 | `direct_sale` | 963 | 249,856 | 405,504 | 655,360 | 2.61 % | 680.5 |
| 5 | `account_transaction` | 567 | 122,880 | 262,144 | 385,024 | 1.54 % | 679.1 |
| 6 | `accounting_audit_log` | 416 | 258,048 | 106,496 | 364,544 | 1.45 % | 876.3 |
| 7 | `pending_bill` | 538 | 106,496 | 167,936 | 274,432 | 1.09 % | 510.1 |
| 8 | `payment` | 218 | 57,344 | 102,400 | 159,744 | 0.64 % | 732.8 |
| 9 | `sale_delivery_persons` | 1,030 | 57,344 | 86,016 | 143,360 | 0.57 % | 139.2 |
| 10 | `booking_allocation_repair_archive` | 103 | 110,592 | 20,480 | 131,072 | 0.52 % | 1,272.5 |
| 11 | `direct_sale_item` | 1,966 | 81,920 | 45,056 | 126,976 | 0.51 % | 64.6 |
| 12 | `supplier_payment` | 8 | 4,096 | 118,784 | 122,880 | 0.49 % | 15,360 |
| 13 | `client` | 210 | 65,536 | 53,248 | 118,784 | 0.47 % | 565.6 |
| 14 | `delivery_rent` | 487 | 40,960 | 73,728 | 114,688 | 0.46 % | 235.5 |
| 15 | `cash_flow_entry` | 42 | 16,384 | 69,632 | 86,016 | 0.34 % | 2,048.0 |
| 16 | `booking_allocation` | 1,124 | 32,768 | 49,152 | 81,920 | 0.33 % | 72.9 |
| 17 | `cement_conversion` | **0** | 4,096 | 69,632 | 73,728 | 0.29 % | — (empty table, 16 indexes) |
| 18 | `delivery_person_payment` | 43 | 12,288 | 61,440 | 73,728 | 0.29 % | 1,714.7 |
| 19 | `booking` | 182 | 20,480 | 49,152 | 69,632 | 0.28 % | 382.6 |
| 20 | `grn_charge` | 2 | 4,096 | 61,440 | 65,536 | 0.26 % | 32,768.0 (15 indexes for 2 rows) |

*(The remaining 80 tables — including `bill_counter` 45,056 B (0.18 %), `activity_session` 49,152 B (0.20 %), `user_login_session` 45,056 B (0.18 %) — are listed exhaustively in **Appendix 1**; every one of the 484 indexes with exact byte sizes is in **Appendix 2**.)*

**Category rollup `[MEASURED]`:**

| Category | Table B | Index B | Total B | % | Rows |
|---|---|---|---|---|---|
| **Telemetry** (`activity_event`, `activity_session`, `audit_log`, `user_login_session`) | 10,846,208 | 8,613,888 | **19,460,096** | **77.61 %** | 36,092 |
| All other tables (business + empty shell) | 2,191,360 | 3,280,896 | 5,472,256 | 21.82 % | 12,314 |
| — *of which empty/near-empty shell (non-telemetry tables with ≤10 rows)* | 262,144 | 1,015,808 | *1,277,952* | *5.10 %* | — |
| — *of which meaningful business data* | 1,929,216 | 2,265,088 | *≈4,194,304* | *≈16.73 %* | — |
| `sqlite_schema` | 143,360 | — | 143,360 | 0.57 % | — |

---

# C. Largest Tables and Columns (top 3)

All byte figures use `length(CAST(col AS BLOB))` — **true byte length**, not character count (UTF-8). `[MEASURED]`

## C.1 `activity_event` — 16,307 rows, 13,602,816 B total (54.25 %)

**Column DDL (complete):** 25 columns (see `sqlite_master`, reproduced in investigation). Key payload columns:

| Column | Type | Non-null | Total bytes | Avg B | Max B | Note |
|---|---|---|---|---|---|---|
| `after_json` | TEXT | 9,756 | **2,285,496** | 234.3 | 1,196 | field-level diff "after" snapshot |
| `changed_json` | TEXT | 5,047 | 508,021 | 100.7 | 493 | changed-field list |
| `before_json` | TEXT | 5,070 | 211,489 | 41.7 | 534 | field-level diff "before" snapshot |
| `summary` | VARCHAR(500) | 16,307 | 696,173 | 42.7 | 209 | human text |
| `entity_label` | VARCHAR(200) | 16,307 | 259,013 | 15.9 | 85 | |
| `path` | VARCHAR(300) | 16,307 | 254,267 | 15.6 | 41 | |
| `ip` | VARCHAR(80) | 16,307 | 210,234 | 12.9 | 15 | |
| `session_sid` | VARCHAR(40) | 9,800 | 313,600 | 32.0 | 32 | |
| `action` | VARCHAR(120) | 16,307 | 173,549 | 10.6 | 25 | |
| `request_id` | VARCHAR(40) | **0** | 0 | — | — | **100 % NULL, yet indexed (151,552 B)** |
| `status_code` | INTEGER | **0** | — | — | — | 100 % NULL (dead column) |
| `hits` | INTEGER | 16,307 | — | — | — | 16,074 rows =1; 217 =2; 16 ≥3 |
| `bucket_minute` | VARCHAR(12) | 6,494 | 77,928 | 12.0 | 12 | set only on view rows |

- **JSON payload total (before+after+changed): 3,005,006 B** `[MEASURED]` — largest single value 1,196 B; largest `summary` 209 B.
- **No HTML, no base64, no `data:` URIs, no BLOB columns anywhere in the table** (`LIKE '%base64%'`, `LIKE '%data:%'`, `LIKE '%<%'` → 0 rows) `[MEASURED]`.
- Largest records: 5 rows examined — two `error` rows carrying 1,196 B `after_json` (traceback tail, from `services/errors.py:377 log_event`), three `update:GRN` rows at ~960 B payload. **No unusually large (KB-plus) records exist**; growth is *row count × many modest rows*, not fat rows.
- **Indexes: 18** totaling **6,455,296 B** (47.5 % of this table's footprint). Redundancy details in F.2.
- Composition: `view` 6,494 (39.8 %) · `create` 4,707 · `update` 5,046 · `login` 34 · `delete` 24 · `error` 2.

## C.2 `audit_log` — 19,724 rows, 5,763,072 B total (22.98 %)

| Column | Type | Non-null | Total bytes | Avg B | Max B |
|---|---|---|---|---|---|
| `id` | **VARCHAR(36)** (UUID PK) | 19,724 | 710,064 | 36.0 | 36 |
| `details` | VARCHAR(1000) | 19,724 | 1,245,710 | 63.2 | 1,010 |
| `action` | VARCHAR(200) | 19,724 | 674,048 | 34.2 | 46 |
| `username` | VARCHAR(80) | 19,583 | 139,456 | 7.1 | 17 |
| `timestamp` | DATETIME | 19,724 | (stored in record) | | |

- Indexes: `sqlite_autoindex_audit_log_1` (UUID PK) **987,136 B** + `ix_audit_log_timestamp` 774,144 + `ix_audit_log_username` 331,776 = 2,093,056 B.
- **83.6 % of rows are heartbeats:** 16,480 rows with `action='http.post.system.activity_heartbeat'`, `details` = 61 B, **only 7 distinct `details` values**, all of the form `by=<user> role=<role> | path=/api/activity/heartbeat status=200`. Time range 2026-11-19 → 2026-12-16 `[MEASURED]`.
- Top genuine business actions: `http.post.sales.add_direct_sale` 1,022, `http.post.accounts.add_transaction` 282, `http.post.masters.add_client` 218, `account.transaction.receive` 189, … (business rows = 3,244 total).
- **No HTML/base64/binary content**; `details` max 1,010 B.

## C.3 `entry` — 2,080 rows, 958,464 B total (3.82 %)

26 columns, all scalar (no TEXT/BLOB payloads). Largest byte consumers: `client` 51,079 B total (avg 24.6), `client_category` 29,715, `transaction_type` 27,500, `date`/`bill_no`/`source_bill_no` ~20–21 KB each, `note` 2,157 B total (avg 1.0 — almost never used). 11 indexes = 462,848 B, of which `ix_entry_invoice_id` indexes an **all-NULL column** (24,576 B). 2,080 rows ≈ 461 B/row total. This table is **normal business data** (2,080 ledger rows over 31 days ≈ 67/day, consistent with 1,953 `create:Entry` activity events).

**No table stores PDFs, images, logos, invoice/receipt templates, API responses, or serialized Python objects** — confirmed schema-wide: zero BLOB columns, zero base64/`data:` hits, max single value in the whole DB = 1,196 B.

---

# D. Python Code Audit — write paths

*(No code was modified; line numbers from the current branch.)*

## D.1 Confirmed high-volume writers

| # | Source file / function | What it writes | Table | Measured volume | Status |
|---|---|---|---|---|---|
| 1 | **`app/hooks.py:273` `_stamp_actor_on_crud`** → **`utils/audit.py:10` `audit_log()`** | One `audit_log` row for **every** POST/PUT/PATCH/DELETE returning 2xx/3xx (exclusions only: `/static`, `/import_export/jobs/`, login/logout) | `audit_log` | **16,480 heartbeat rows (83.6 % of table)** +3,244 business rows; ≈4,815,221 B from heartbeats alone | **CONFIRMED root cause** |
| 2 | **`app/blueprints/system/logs.py:365` `activity_heartbeat`** fed by **`templates/layout.html:2513–2575`** (`HEARTBEAT_MS = 60000`, line 2540; extra beats on `visibilitychange` and URL change) | The POST that trigger #1 audits | `audit_log` | 1 beat/min/tab + navigation beats | CONFIRMED (by design for presence; auditing it is the defect) |
| 3 | **`app/hooks.py:217` `_capture_page_view`** → **`app/services/activity_capture.py:612` `log_page_view`** / **`:655` `_upsert_bucket`** | One `activity_event` row per (user, path, minute-bucket), 45 s per-path throttle | `activity_event` | **6,494 view rows (39.8 %)** ≈5,417,102 B; `hits>1` on only 233 rows → **5,842 excess repeat rows** | **CONFIRMED root cause** |
| 4 | **`app/services/activity_capture.py:743` `install_listeners`** (`before_flush` `:251`, `after_flush_postexec` `:394`, `_write_rows` `:462`) over 19 audited models (`:70 _audited_specs`) | Field-level diff row (`before_json`/`after_json`/`changed_json`) per flushed change | `activity_event` | **9,813 rows** (4,707 create / 5,046 update / 24 delete / 34 login / 2 error) ≈8,185,714 B incl. 3,005,006 B JSON | CONFIRMED (feature working as designed; volume is the issue) |
| 5 | **`app/services/billing.py:254` `get_next_bill_no`** — `INSERT OR IGNORE INTO bill_counter` (`:270`) + `UPDATE bill_counter SET count ... WHERE namespace` (`:288`) | Appends a new row on **every** bill-number allocation because **`models/sales.py:194` `BillCounter.namespace` has `index=True` but no `unique=True`** → `OR IGNORE` never ignores | `bill_counter` | **1,416 rows for 8 namespaces; 1,408 exact duplicates** (SL×972, CP×225, BK×182, RTN×18, GRN×10, SP×6, GP×2, GEN×1; min=count=max per namespace proves all copies are kept in sync by the namespace-wide UPDATE) | **CONFIRMED DEFECT** (storage ≈37 KB excess, but the UPDATE rewrites up to 972 rows per save → write amplification on the live DB) |
| 6 | **`app/services/presence.py:63` `record_heartbeat`** (upsert) + **`utils/sessions.py:103` `touch_login_session`** (UPDATE) | Presence / login-session rows | `activity_session`, `user_login_session` | 25 and 36 rows — **upserts only, no growth** `[MEASURED]` | Not a growth cause (working correctly) |

## D.2 Secondary / minor writers

| Source | Table | Measured volume | Status |
|---|---|---|---|
| `app/services/errors.py:377 log_event` (500/transient-error handler, stores last-4000-chars of traceback in `after_json`) | `activity_event` | **2 rows** (`category='error'`, max 1,196 B) | Negligible today; would spike on an error outage |
| `app/blueprints/auth.py` `log_event` (login/logout), `app/hooks.py:308` (logout) | `activity_event` | 34 login + logout rows | Legitimate |
| 66 explicit `audit_log(...)` call sites across `app/` (e.g. `reports/cash.py`, `system/tenants.py`, `services/edit_policy.py`, `services/void_rebuild.py`) | `audit_log` | part of the 3,244 business rows | Legitimate |
| `full_db_sync` import/export, `schema.py` boot migrations | various | `migration_history` 18 rows; `__ams_full_db_meta__` 8 rows (transport-only) | Legitimate, tiny |

## D.3 Write-path problems identified

1. **Audit row per presence heartbeat** — `hooks.py:273` has no exclusion for `/api/activity/heartbeat` even though `log_page_view` explicitly excludes paths ending in `/heartbeat` (`activity_capture.py:627`). **16,480 rows / ≈4.82 MB of pure churn.** CONFIRMED.
2. **Page-view rows that never aggregate** — the 45 s throttle + minute bucket should collapse reloads, but measured `hits>1` on only 233/6,494 rows; 5,842 rows are repeats of the same (day, path, summary). CONFIRMED (behavior), cause of weak aggregation `[HYPOTHESIS]`: throttle is per-path in the *flask session* (multiple tabs/users reset it) and buckets roll over each minute.
3. **Multiple `activity_event` rows per single save** — measured: one PendingBill edit produced 3 rows within 3 µs (amount cascading 389,360 → 89,360 → 83,741 as intermediate states), 378 excess same-second update rows overall, 205 of them PendingBill; save paths call `db.session.flush()` several times (`bookings.py:61,240,424`; `_direct_sales_add_direct_sale.py:747,776,868`), and the `before_flush` listener stages a diff **per flush**. `[MEASURED]` observation; mechanism `[HYPOTHESIS]`.
4. **Repeated near-identical updates** — 166 groups of identical `(entity, changed_json)` repeat updates for PendingBill; `update:Material` = 1,438 events for 50 materials (top material 293 edits, summaries show manual `total` field edits); `update:Account` = 505, of which 453 for account #1 — these pair with 503 `create:AccountTransaction` events (balance recompute, legitimate). Material/entry edit bursts: 1,066 update pairs within 60 s. **No exact-duplicate full rows** exist in `activity_event` (0). Mixed: part normal operation, part repeated-save churn — SUSPECTED, not fully separable.
5. **Retention never runs** — `activity_capture.py:707 purge()` (views >30 d, events >365 d) is only called manually (`tools/maintenance.py purge-logs`, `tools/logs_selfcheck.py:143`); the embedded scheduler (`app/services/maintenance.py:506 _worker`) runs **only** temp-cleanup + backup-if-due. `schema.py:851 _ensure_audit_log_retention` prunes `audit_log` **only if `AMS_AUDIT_RETENTION_DAYS` > 0, default 0 = disabled** (comment at `schema.py:856` even states *"The table grows once per mutating HTTP request"*). CONFIRMED by code + by data (no row ever deleted, freelist 0).
6. **No request-payload/API-response/base64 logging into the DB** — searched: none found. Request bodies are not stored (only `path`, and heartbeat `details` are 61 B). CONFIRMED clean.
7. **Page-refresh writes** — every HTML GET of an authenticated page can create an `activity_event` view row (throttled 45 s/path), and every heartbeat POST creates an `audit_log` row. CONFIRMED.

---

# E. Growth Timeline

**Method:** daily `count(*)` on `activity_event.occurred_at` and `audit_log.timestamp` `[MEASURED]`; per-day bytes `[ESTIMATED]` = rows × measured average row cost incl. indexes (activity 834.2 B, audit 292.2 B). Model error vs actual telemetry total: **0.49 %** (est. 19,365,888 vs actual 19,460,096) — the model is sound.

**Coverage:** `audit_log` 2026-11-10 → 2026-12-16 (34 active days), `activity_event` 2026-11-19 → 2026-12-16 (27 days). The DB contains **no rows older than 2026-11-10** → the entire 25 MB was created in **36 days** ("a few weeks" as stated).

## E.1 Daily record creation and byte growth

| Date | activity_event | audit_log | Est. bytes that day | Cumulative est. bytes |
|---|---|---|---|---|
| 11-10 | 0 | 102 | 29,803 | 29,803 |
| 11-13 | 0 | 24 | 7,012 | 36,815 |
| 11-14 | 0 | 180 | 52,593 | 89,409 |
| 11-15 | 0 | 137 | 40,029 | 129,438 |
| 11-16 | 0 | 152 | 44,412 | 173,851 |
| 11-17 | 0 | 123 | 35,939 | 209,789 |
| 11-18 | 0 | 5 | 1,461 | 211,250 |
| **11-19** (activity capture goes live) | 334 | 453 | 410,973 | 622,223 |
| 11-20 | 597 | 987 | 786,387 | 1,408,610 |
| 11-21 | 683 | 947 | 846,438 | 2,255,049 |
| 11-22 | 401 | 691 | 536,403 | 2,791,451 |
| 11-23 … 11-26 (quiet) | 8 / 9 / 1 / 0 | 22 / 54 / 4 / 0 | ~15,000/day | 2,829,841 |
| 11-27 | 226 | 39 | 199,918 | 3,029,759 |
| **11-28** (spike) | 1,134 | 1,403 | 1,355,886 | 4,385,645 |
| 11-29 | 621 | 610 | 696,253 | 5,081,898 |
| 11-30 | 202 | 177 | 220,219 | 5,302,117 |
| 12-01 | 953 | 985 | 1,082,767 | 6,384,885 |
| 12-02 | 634 | 1,020 | 826,893 | 7,211,778 |
| 12-03 | 579 | 787 | 712,935 | 7,924,713 |
| 12-04 | 103 | 147 | 128,871 | 8,053,584 |
| 12-05 | 16 | 45 | 26,495 | 8,080,079 |
| 12-06 | 8 | 152 | 51,086 | 8,131,164 |
| 12-07 | 381 | 712 | 525,855 | 8,657,020 |
| 12-08 | 884 | 964 | 1,019,074 | 9,676,093 |
| 12-09 | 912 | 892 | 1,021,393 | 10,697,486 |
| **12-10** (biggest spike) | **1,778** | **2,068** | **2,087,395** | 12,784,881 |
| 12-11 | 1,073 | 960 | 1,175,563 | 13,960,445 |
| 12-12 | 1,255 | 1,204 | 1,398,675 | 15,359,120 |
| 12-13 | 614 | 557 | 674,928 | 16,034,048 |
| 12-14 | 1,027 | 1,164 | 1,196,797 | 17,230,845 |
| **12-15** (spike) | 1,671 | 1,577 | 1,854,676 | 19,085,521 |
| 12-16 (until 13:02) | 203 | 380 | 280,367 | 19,365,888 |

## E.2 Weekly rollup `[MEASURED]`

| Week (ISO-style, `%Y-%W`) | activity_event | audit_log |
|---|---|---|
| 2026-45 (Nov 10–15) | — | 443 |
| 2026-46 (Nov 16–22) | 2,015 | 3,358 |
| 2026-47 (Nov 23–29) | 1,999 | 2,132 |
| 2026-48 (Nov 30–Dec 6) | 2,495 | 3,313 |
| **2026-49 (Dec 7–13)** | **6,897** | **7,357** |
| 2026-50 (Dec 14–16, partial) | 2,901 | 3,121 |

## E.3 Anomalies and their causes

- **11-19:** step change — `activity_event` capture starts (first row 12:41:24); before that only `audit_log` grew (~150–450/day).
- **11-28, 12-10, 12-12, 12-15 spikes:** high-usage workdays. Breakdown of 12-10: 1,825 heartbeat audit rows + 745 view rows + 227 `create:Entry` + 147 `update:Material` … — i.e. **spikes are usage-proportional telemetry, not data imports or a runaway job** `[MEASURED]`.
- **11-23 → 11-26 trough:** near-zero activity (no work/no app usage) — confirms rows are request-driven, not clock-driven (no background job writes on idle days).
- **No evidence of scheduled/automatic record creation** on idle days → background-job growth hypothesis REJECTED for this DB.
- **Growth rates:** full period **696,548 B/day** (file ÷ 36 d); last 14 days **868,151 B/day**; last 7 full days **1,344,204 B/day** `[CALCULATED]`.

## E.4 Historical size measurements vs reconstruction

- **Directly measured historical points:** (a) fresh empty v44 bootstrap DB = **2,220,032 B** on 2026-11-18 (`DB_CONDITION_REPORT.md`, *different, freshly created file* — used only as schema-shell reference); (b) this snapshot = **25,075,712 B** on 2026-12-16. **No intermediate size measurements exist** (no `health_snapshot.json`, no backup history rows — `daily_db_backup_history` is empty in this artifact).
- Therefore the **growth curve in E.1 is reconstructed from row timestamps**, not from historical file sizes — clearly an estimate of byte arrival, while row counts themselves are measured facts. `[ESTIMATED]`

---

# F. Structural and Maintenance Findings

## F.1 Engine / physical state `[MEASURED]`

| Property | Value | Implication |
|---|---|---|
| `page_size` / `page_count` | 4096 / 6122 | file fully packed: 6122×4096 = file size exactly |
| `freelist_count` | **0** | **0 B reclaimable inside the file**; no deleted-row residue |
| `journal_mode` (artifact) | `delete` | no WAL in this file; live mode unknown (I.2) |
| `auto_vacuum` | 0 (NONE) | freelist pages (if ever created) would never auto-return to OS |
| `encoding` / `user_version` / `secure_delete` | UTF-8 / 0 / 1 | — |
| Sidecar files | none | **WAL accumulation: 0 B**; journal overhead: 0 B in artifact |
| Integrity / FK | ok / 0 violations | healthy file |

**Conclusion for Area 6:** the 25 MB is **100 % allocated data + indexes**; there is *no* freelist bloat, *no* WAL bloat, *no* journal residue in the analyzed artifact. The size represents rows that were actually written and never purged — not reclaimable slack. (Live-DB WAL could not be inspected — I.1.)

## F.2 Indexes (484 total, 11,894,784 B = 47.44 % of file)

- **Index-to-table ratio:** 484 indexes / 100 tables (the 2026-11-18 fresh baseline had 427/86 — schema keeps accreting indexes).
- **`activity_event` alone carries 18 indexes = 6,455,296 B** — nearly half of its own footprint.
- **37 exact-duplicate index pairs (same table, identical column list) = 929,792 B droppable**, e.g.:
  - `ix_activity_event_bucket` ⇄ `ix_activity_event_bucket_minute` (both `(bucket_minute)`, 237,568 B each);
  - `ix_activity_event_sid` ⇄ `ix_activity_event_session_sid` (both `(session_sid)`, **512,000 B each**);
  - 4 pairs on `activity_session`, 6 pairs on `cement_conversion`, 6 on `supplier_payment`, 3 on `grn_charge`, plus `idx_*_entry_seq` ⇄ `ix_*_entry_seq` on 7 tables, `ix_atx_grn` ⇄ `ix_account_transaction_grn_id`, etc. (full list from the analysis: 929,792 B total).
- **Prefix-redundant singles on `activity_event` = 753,664 B:** `ix_activity_event_category` ⊂ `ix_activity_event_cat_time`, `ix_activity_event_username` ⊂ `ix_activity_event_user_time`, `ix_activity_event_entity_type` ⊂ `ix_activity_event_entity`.
- **Index on an all-NULL column:** `ix_activity_event_request_id` = **151,552 B** while `request_id` is NULL in **16,307/16,307** rows (the value is never populated — `g.ams_request_id` is only ever *read* in `activity_capture.py:117`). Also `ix_entry_invoice_id` (24,576 B, `entry.invoice_id` all NULL) and `ix_terms_and_conditions_created_at` (all NULL).
- **Total potentially redundant index bytes: 1,835,008 B (7.32 %)** — of which 1,671,168 B sits inside `activity_event`/`activity_session` (overlapping causes 1–3 in G) and 163,840 B inside business tables.
- **Tables where indexes outweigh records** (examples): `supplier_payment` 118,784 B index vs 4,096 B table for **8 rows (29×)**; `cement_conversion` 69,632 B index for **0 rows (17×)**; `stock_adjustment` 45,056 B for 0 rows; `account` 53,248 B for 7 rows (13×); `grn` 45,056 B for 10 rows (11×); `cash_flow_entry` 69,632 B for 42 rows (4.2×). This is structural overhead of a heavily indexed, mostly-empty schema (5.10 % of the file) rather than active bloat.
- **Unique constraints / FKs:** 12 `sqlite_autoindex` (UNIQUE/PK), 1 FK (`entry.invoice_id` → `invoice`), 0 triggers, 0 views. `foreign_key_check` = 0 violations.
- Index *usefulness* was not workload-verified (no live query log) — no drop is recommended without `EXPLAIN QUERY PLAN` verification (I.4).

## F.3 Duplicates and repeated business entries

- **Exact duplicate rows in `activity_event`: 0** (full-column comparison) `[MEASURED]`.
- **`bill_counter`: 1,408 exact duplicate rows of 1,416** — the only table with true row duplication (D.1 #5).
- **Repeated content groups:** 1,720 groups / **8,677 excess rows** share (day, action, path, summary) in `activity_event` (mostly view reloads + repeated edits); 166 identical `(entity, changed_json)` repeat-update groups on PendingBill.
- No evidence of duplicated customers/products/invoices: `client` 210 rows, `direct_sale` 963 with unique `auto_bill_no` (`uq_direct_sale_auto_bill_no`), `invoice` 375 — all consistent with business volume.
- **Unnecessary historical records:** everything telemetry-related older than retention windows would qualify — but retention has never run (F.1/D.3 #5), so **0 rows are deletable by policy today**.

## F.4 Retention / archival state

| Mechanism | Exists? | Runs? | Effect so far |
|---|---|---|---|
| `activity_capture.purge()` (views 30 d / events 365 d / sessions 90 d) | yes (`activity_capture.py:707`) | **manual only** (`tools/maintenance.py purge-logs`; also `tools/logs_selfcheck.py:143`) — embedded scheduler does **not** call it (`maintenance.py:506 _worker` = temp-cleanup + backup only) | 0 rows purged |
| `schema.py:851 _ensure_audit_log_retention` (`AMS_AUDIT_RETENTION_DAYS`) | yes, runs at boot | **default 0 = disabled** | 0 rows purged |
| Backup retention (`BACKUP_RETENTION=3`) | yes | n/a (file-level, outside this DB) | n/a |
| Archive tables | `booking_allocation_repair_archive` (103 rows) etc. | n/a | healthy |

---

# G. Root-Cause Ranking (confirmed causes by storage contribution)

Primary attribution is **mutually exclusive** and sums to 100 % of the file. Sub-rows show the split; note explicitly where a structural finding *overlaps* (its bytes already counted inside a primary cause).

| Rank | Root cause | Affected table(s) / index(es) | Source code | Records | Bytes | % of file | Status | Evidence |
|---|---|---|---|---|---|---|---|---|
| **1** | **CRUD field-diff activity capture** (before/after/changed JSON per flushed change, 18 indexes on the table) | `activity_event` (non-view rows) + proportional indexes | `app/services/activity_capture.py:743 install_listeners`, `:251 _stage`, `:462 _write_rows`; 19 models in `:70` | 9,813 | **8,185,714** (incl. 3,005,006 JSON payload) | **32.65 %** | CONFIRMED | `dbstat` + row composition + payload sums |
| **2** | **Page-view telemetry rows** (one per user/path/minute; aggregation rarely fires) | `activity_event` view rows + proportional indexes | `app/hooks.py:217 _capture_page_view` → `activity_capture.py:612/655` | 6,494 | **5,417,102** | **21.60 %** | CONFIRMED | `hits>1` only 233 rows; 5,842 excess repeats |
| **3** | **Audit row per presence heartbeat POST** (no endpoint exclusion) | `audit_log` heartbeat rows + proportional indexes | `app/hooks.py:273 _stamp_actor_on_crud` (audit call `:316`) ← `logs.py:365` ← `layout.html:2540` (60 s) | 16,480 | **4,815,221** | **19.20 %** | CONFIRMED | action counts; only 7 distinct details; 61 B each |
| **4** | **Legitimate business data** (entries, sales, bookings, payments, clients, items, ledgers …) | 90+ tables + their indexes | all business blueprints/services | 12,314 (non-telemetry rows) | **5,472,256** *(incl. shell & minor items below)* | **21.82 %** | CONFIRMED | row counts consistent with activity events (`create:Entry` 1,953 ↔ `entry` 2,080 …) |
| 4a | — *of which empty/near-empty schema shell (≤10-row tables + their indexes)* | 60+ mostly-empty tables | schema bootstrap / migrations | — | *1,277,952* | *5.10 %* | CONFIRMED (structural) | 0-row tables like `cement_conversion` still hold 69,632 B of indexes |
| 4b | — *of which `bill_counter` duplicate rows (defect, see 7)* | `bill_counter` | `billing.py:254 get_next_bill_no` + `models/sales.py:194` (no UNIQUE) | 1,408 excess rows | *≈36,864 excess* | *0.15 %* | **CONFIRMED DEFECT** | 8 distinct namespaces vs 1,416 rows |
| **5** | **Schema catalog** | `sqlite_schema` | 100 tables / 484 indexes DDL | — | **143,360** | **0.57 %** | CONFIRMED | `dbstat` |
| **6** | **Other telemetry** (`activity_session` upserts + `user_login_session` touches + indexes) | 2 tables | `presence.py:63`, `sessions.py:103` | 61 | **94,208** | **0.38 %** | CONFIRMED (healthy — upserts, no growth) | row counts 25 / 36 |
| — | *Overlap: redundant indexes inside causes 1–3* | `activity_event` (2 exact-dup pairs + 3 prefix singles + all-NULL `request_id` idx), `activity_session` (4 pairs) | duplicate DDL in migrations/models | 10 indexes | *1,671,168 of the 1,835,008 total* | *6.66 %* | CONFIRMED | column-list comparison |
| — | *Overlap: redundant indexes inside business tables (cause 4)* | `pending_bill`, `direct_sale`, `account_transaction`, `supplier_payment`, … | duplicate DDL (`idx_*` ⇄ `ix_*`) | 27 pairs+ | *163,840* | *0.65 %* | CONFIRMED | column-list comparison |
| — | **Reclaimable space (freelist) / WAL / journal** | — | — | 0 | **0** | **0 %** | CONFIRMED absent | `freelist_count=0`, no sidecars |

**Classification requested by Area 8:**

1. **Legitimate business data:** ≈4,194,304 B ≈ **16.73 %**
2. **Unnecessary application data** (heartbeats + views + redundant telemetry): ≈10,232,323 B ≈ **40.8 %** (`4,815,221 + 5,417,102`)
3. **Duplicate records:** `bill_counter` ≈36,864 B (0.15 %) — plus 8,677 "repeat-content" telemetry rows (already inside #1/#2)
4. **Oversized payloads:** 3,005,006 B of JSON diffs (inside #1) — moderate, not pathological (max value 1,196 B)
5. **Index overhead:** 11,894,784 B total (**47.44 %**), of which ≈1,835,008 B provably redundant (7.32 %)
6. **Reclaimable database space:** 0 B (freelist)
7. **WAL & journal overhead:** 0 B in the artifact (live WAL unmeasured — I.1)

**Growth forecast `[ESTIMATED]` — cautious, based only on measured rates:**

- Measured rates: full period **0.70 MB/day**; last 14 days **0.87 MB/day**; last 7 days **1.34 MB/day** (telemetry-only model, ±0.5 %).
- **If nothing changes:** ≈ **+6–9 MB per week** → ≈ **37–44 MB by 2026-12-30** and ≈ **50–62 MB by 2027-01-13**, assuming usage continues at the Dec 7–15 level. If usage drops to the November average, ≈ +0.7 MB/day → ≈ 45 MB by mid-January.
- **Assumptions:** steady usage; no retention enabled; no schema change; no import/restore events. **Not extrapolated beyond 4 weeks** — beyond that the dominant variable (human usage intensity, which varies 100× between busy and idle days) makes any number speculative.
- **Structural note:** causes 1–3 are linear in usage (rows/day), so growth will not plateau on its own; only retention or writer changes bend the curve.

---

# G.1 Projected per-day growth AFTER the proposed fixes

**Method `[ESTIMATED]`:** current daily growth is decomposed into its measured components (rows/day × measured cost/row incl. indexes, from the last 7 and last 14 days), then the components that each fix removes are subtracted. Business-table growth (row inflow × per-row cost, last 14 days) is added back because it is legitimate and unaffected by the fixes. View rows are modelled at **net 0/day** after the 30-day purge reaches steady state (inflow = outflow; freed pages are reused by the freelist, `auto_vacuum=NONE`). Redundant-index removal lowers `activity_event` from 834.2 → **732.7 B/row** of ongoing growth.

**Measured components of today's growth:**

| Component | Typical (last 14 d) | Busy week (last 7 d) | Removed by |
|---|---:|---:|---|
| Heartbeat audit rows | 723/day × 292.2 B = **211,290 B/day** | 1,040/day = **303,888 B/day** | H.1 (stop auditing) |
| Page-view activity rows | 288/day × 834.2 B = **240,167 B/day** | 466/day = **388,537 B/day** | H.3 (30-day purge → net 0) |
| CRUD-diff activity rows | 462/day × 834.2 B = **385,734 B/day** | 724/day = **603,961 B/day** | H.4 shrinks to ×732.7 B; otherwise kept |
| Business audit rows | 106/day × 292.2 B = **30,999 B/day** | 163/day = **47,629 B/day** | kept (legit; capped by H.2) |
| **Telemetry subtotal** | **868,151 B/day** | **1,344,204 B/day** | |
| Business ERP tables (14 measured table inflows) | **≈112,660 B/day** | ≈175,000 B/day (scales with usage) | kept (legit) |
| `bill_counter` appends | ≈1,200 B/day | ≈1,800 B/day | H.5 (defect fix) |

**Projected net growth per day after all fixes (H.1–H.5):**

| Basis | Before (measured) | **After fixes** | Reduction |
|---|---:|---:|---:|
| Typical usage (14-day basis) | 980,811 B/day ≈ **0.98 MB/day** | 338,800 + 30,999 + 112,660 ≈ **482,459 B/day ≈ 0.47 MB/day (≈470 KB/day)** | **−51 %** |
| Busy week (7-day basis) | 1,519,204 B/day ≈ **1.52 MB/day** | 530,768 + 47,658 + 175,000 ≈ **753,426 B/day ≈ 0.75 MB/day** | **−50 %** |
| Full-period average (36-day basis) | 696,548 B/day ≈ **0.70 MB/day** | ≈ **0.36–0.40 MB/day** | ≈ −45 % |

**Post-fix composition (typical day, ≈470 KB):** CRUD-diff capture ≈339 KB (71 %) · legitimate business data ≈110 KB (23 %) · business audit rows ≈31 KB (6 %) · heartbeats 0 · page views 0 net · bill_counter 0.

**Incremental effect of each fix (typical basis):**

| Applied fixes | Projected growth |
|---|---:|
| none (today) | ≈0.98 MB/day |
| H.1 only (stop heartbeat audit) | ≈0.77 MB/day |
| H.1 + H.3 (heartbeat + view purge) | ≈0.53 MB/day |
| **H.1 + H.3 + H.4 (＋ index cleanup)** | **≈0.47 MB/day** |
| optional H.8 (tighter view throttle / JSON cap) on top | ≈0.35–0.40 MB/day |

**One-time effects (not per-day):** H.4 removes ≈1.67 MB of redundant indexes immediately; H.5 removes ≈37 KB of duplicate rows; H.2 (e.g. `AMS_AUDIT_RETENTION_DAYS=90`) additionally **caps** `audit_log` at ≈90 days ≈ 2.8 MB steady-state instead of unbounded; H.3 caps stored page views at ≈30 days ≈ 7.2 MB steady-state instead of unbounded.

**Resulting forecast from 25.08 MB:** ≈ **+14 MB/month → ≈39 MB by 2027-01-15** at typical usage (≈+22 MB/month → ≈47 MB on a sustained busy-week pace), versus ≈+26–40 MB/month → ≈51–65 MB with no fixes. Weekly growth drops from the measured 6–9 MB/week to **≈3.3 MB/week** (typical). Residual growth is dominated by the CRUD-diff activity capture — the only large component left; H.8 can trim it further if ~0.47 MB/day is still too much.

---

# H. Recommended Solutions (safest first — NOT implemented; awaiting your authorization)

> Every item below is a *proposal*. None was executed. All would require your explicit go-ahead; items marked **[backup]** should be preceded by a fresh full-DB backup; items marked **[migration]** change schema and must go through the app's migration path.

### H.1 Stop auditing presence heartbeats *(highest impact, lowest risk)*
- **What:** in `app/hooks.py:_stamp_actor_on_crud` (audit call at `:316`), add `/api/activity/heartbeat` to the existing path-exclusion list (the code already excludes `/static` and `/import_export/jobs/`), or exclude any endpoint ending in `/heartbeat` — mirroring the exclusion `log_page_view` already has (`activity_capture.py:627`).
- **Why:** removes **16,480 rows ≈ 4.82 MB (19.2 % of DB)** of rows with only 7 distinct contents; presence truth already lives in `activity_session`/`user_login_session` (upserted separately by `presence.py:63`), so nothing functional is lost.
- **Affects:** `audit_log`, `app/hooks.py`. **Side effects:** the Logs→Audit tab no longer shows heartbeat POSTs (desired); online-users tab unaffected. **Data-loss risk:** none (stops future rows only). **Migration:** no. **Backup:** advisable but not required (code-only change). **Verify:** after deploy, `SELECT count(*) FROM audit_log WHERE action LIKE '%heartbeat'` stays frozen while `activity_session.beat_count` keeps rising.

### H.2 Enable/opt-in audit retention (or purge old audit rows once, with consent)
- **What:** set `AMS_AUDIT_RETENTION_DAYS` (e.g. `90`) — the boot-time prune in `schema.py:851 _ensure_audit_log_retention` already implements it safely; optionally extend the same pattern to heartbeat-free rows only.
- **Why:** `audit_log` grows ~580 rows/day with no bound; retention is the designed safety valve but defaults to *off*.
- **Affects:** `audit_log`. **Side effects:** audit rows older than N days disappear (compliance consideration — confirm your policy first). **Data-loss risk:** YES for old rows → **[backup]** mandatory; run only with explicit authorization. **Migration:** no. **Verify:** `freelist_count` becomes >0 after a prune (space is *not* returned to the OS until a future VACUUM — see H.6).

### H.3 Schedule the existing activity purge
- **What:** add a cron entry for `python tools/maintenance.py purge-logs --views-days 30` (defaults already correct) — the embedded scheduler deliberately does not do this.
- **Why:** view rows older than 30 d (5,417,102 B today, 21.6 %) are policy-expired but never deleted.
- **Affects:** `activity_event` (category='view'), `activity_session`. **Side effects:** historical page-view detail beyond 30 d lost (accepted by the policy already coded). **Data-loss risk:** bounded & by design → **[backup]** once before first run. **Migration:** no. **Verify:** oldest `view` row ≤ 30 d after run.

### H.4 Remove provably redundant indexes **[migration] [backup]**
- **What:** (a) drop one of each of the **37 exact-duplicate pairs** (929,792 B) — start with the two `activity_event` pairs (`ix_activity_event_bucket`, `ix_activity_event_sid` — 749,568 B); (b) drop `ix_activity_event_request_id` (all-NULL, 151,552 B); (c) evaluate the 3 prefix singles (753,664 B) with `EXPLAIN QUERY PLAN` against real queries before touching them.
- **Why:** index bytes = 47.4 % of the file; duplicates are byte-identical in key columns, so at most one of each pair can ever be chosen by the planner.
- **Affects:** `activity_event`, `activity_session`, and 27 business-table pairs. **Side effects:** if any query hinted/forced an index name, it would error — check code for `index=` hints first; planner choice otherwise unchanged (the surviving twin is identical). **Data-loss risk:** none (indexes are rebuildable). **Migration:** yes (DDL) — ship as a migration file like existing `app/migrations/NNNN_*.sql`. **Verify:** `PRAGMA quick_check`, app smoke test, `dbstat` byte drop ≈ the table above.

### H.5 Fix the `bill_counter` duplicate defect **[migration] [backup]**
- **What:** add `UNIQUE` on `bill_counter.namespace` **after** de-duplicating existing rows (keep one row per namespace — all copies hold identical `count`, proven by min=max per namespace), and/or change `billing.py:270` to a真 upsert. Also make `models/sales.py:194` declare `unique=True`.
- **Why:** today **every bill-number allocation appends a row** (1,416 rows for 8 namespaces) and `billing.py:288` then rewrites *all* duplicates on every save — a confirmed correctness defect and a write-amplification drag (972 row-updates per sales save).
- **Affects:** `bill_counter` only (bill-number *values* are unaffected — sequences are computed from MAX + counter). **Side effects:** `INSERT OR IGNORE` finally behaves as intended; concurrent allocators serialize as designed. **Data-loss risk:** deleting 1,408 exact-duplicate rows — safe *because* they are provably identical, but still **[backup]** first. **Migration:** yes. **Verify:** `SELECT namespace, count(*) FROM bill_counter GROUP BY namespace` → 8 rows; issue several bills; row count stays 8; bill numbers remain unique/monotonic.

### H.6 Reclaim space — only after causes 1–3 are fixed, and only with explicit authorization
- **What:** a one-time `VACUUM` (or restore-from-clean-export via `full_db_sync`) **after** stopping the writers and purging expired rows.
- **Why:** freelist is 0 today, so a VACUUM *now* would reclaim nothing; it only becomes useful after purges (H.2/H.3) free pages — and `auto_vacuum=NONE` means freed pages otherwise stay inside the file forever.
- **Data-loss risk:** none if run on a verified backup; **[backup]** mandatory; **never** run against a DB the app is writing to concurrently (run in a maintenance window). **Migration:** no. **Verify:** file size ≈ used pages × 4096; `freelist_count = 0`.

### H.7 Investigate the multi-flush activity rows *(suspected defect)*
- **What:** trace one PendingBill save that produced 3 rows in 3 µs (entity 62, 2026-11-20 14:40:14) through `bookings.py`/`_direct_sales_add_direct_sale.py` flush points; consider staging diffs per *request* instead of per *flush* in `activity_capture._stage`.
- **Why:** 378 excess same-second rows measured; scales with save complexity. **Risk:** low (telemetry only), but must not suppress legitimate multi-entity saves. **Verify:** one save → one row per changed entity in a test DB.

### H.8 Optional tuning (only if telemetry volume is still too high after H.1–H.3)
- Raise the page-view throttle (`activity_capture.py:637`, currently 45 s) and/or exclude high-churn list pages; consider capping `after_json` size (current max 1,196 B is already modest). **Side effects:** less granular activity history. **No migration.**

**Expected cumulative effect if H.1 + H.3 + H.4 are applied to today's data:** ≈ 4.82 MB (future heartbeats) + ≈ 5.42 MB (expired views) + ≈ 1.67 MB (redundant indexes) ≈ **11.9 MB gross — realistically ≈10.6–11.9 MB, i.e. ≈42–47 % of the current file** (a small overlap exists because the redundant-index bytes are counted inside the proportional row shares). The daily growth rate would drop from the measured ~0.9–1.3 MB/day to roughly the CRUD-diff share (~0.5–0.8 MB/day at current usage).

---

# I. Investigation Limitations

1. **The live database file was not available.** No `instance/` directory exists in this workspace; the analyzed object is the git-tracked full backup snapshot `old data bases/AMS_FULL_20261216-080313.amsdb` (created by `full_db_sync` via the SQLite backup API — a consistent copy). Therefore: live `-wal`/`-shm` size, live `journal_mode`, long-running transactions, concurrent write activity, and the *live* file's exact byte size **could not be measured**. Any live WAL could add up to `wal_autocheckpoint`-bounded bytes beyond 25.08 MB.
2. **`journal_mode=delete` observed is a property of the backup artifact** (fresh destination file), not necessarily the live DB (config default is WAL on non-PythonAnywhere hosts per `DB_CONDITION_REPORT.md` §3).
3. **No historical size snapshots exist** (`daily_db_backup_history` empty; no `health_snapshot.json`; only one `.amsdb` present). The only prior size measurement in the repo is the *fresh-bootstrap* baseline 2,220,032 B (2026-11-18, a different empty file). Consequently the growth curve in §E is **reconstructed from row timestamps**, and byte-per-day figures are estimates (model error 0.49 % vs actual telemetry totals).
4. **Per-row byte attribution for heartbeat/view rows is proportional** (rows × measured average row cost including indexes), not a page-level per-row trace — SQLite does not expose per-row storage. Totals per table/index are exact (`dbstat`); splits inside a table are `[ESTIMATED]`.
5. **Index usefulness was not workload-verified** (no live `EXPLAIN QUERY PLAN` corpus / query log). Duplicate pairs are provably equivalent by column list, but prefix-redundant singles (H.4c) need planner verification before any drop. No index-dropping was performed or definitively recommended without that step.
6. **Intra-page free space (record slivers) not separately measured** — would require a custom b-tree page parser; `dbstat` reports whole-page allocation only.
7. **Deployment-side scheduling is unknowable from the repo alone** (a host cron could call `purge-logs`). However the *data itself* proves no purge has ever run on this database (freelist 0, oldest rows from day one still present).
8. **Which request produced the triple PendingBill activity rows was not traced to a single function** — the multi-flush mechanism is evidenced (3 rows/3 µs + `flush()` call sites) but the exact mutating code path is `[HYPOTHESIS]`.
9. **Row-count checks are full scans** — safe here only because they ran against a static copy in `/tmp`; on the live DB the same queries should be avoided or run in a maintenance window (this investigation did none against any live file).
10. **Sensitive data:** no record contents beyond lengths, counts, action names and timestamps were extracted; customer/financial values are not reproduced.

---


## Appendix 1 — Complete table inventory (100 tables) `[MEASURED]`

| Table | Rows | Table B | Index B | Total B | % of file |
|---|---:|---:|---:|---:|---:|
| `__ams_full_db_meta__` | 8 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `account` | 7 | 4,096 | 53,248 | 57,344 | 0.23 % |
| `account_category` | 5 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `account_reconciliation` | 0 | 4,096 | 32,768 | 36,864 | 0.15 % |
| `account_transaction` | 567 | 122,880 | 262,144 | 385,024 | 1.54 % |
| `accounting_audit_log` | 416 | 258,048 | 106,496 | 364,544 | 1.45 % |
| `activity_event` | 16,307 | 7,147,520 | 6,455,296 | 13,602,816 | 54.25 % |
| `activity_session` | 25 | 12,288 | 36,864 | 49,152 | 0.20 % |
| `audit_log` | 19,724 | 3,670,016 | 2,093,056 | 5,763,072 | 22.98 % |
| `bill_counter` | 1,416 | 24,576 | 20,480 | 45,056 | 0.18 % |
| `booking` | 182 | 20,480 | 49,152 | 69,632 | 0.28 % |
| `booking_allocation` | 1,124 | 32,768 | 49,152 | 81,920 | 0.33 % |
| `booking_allocation_repair_archive` | 103 | 110,592 | 20,480 | 131,072 | 0.52 % |
| `booking_item` | 441 | 20,480 | 4,096 | 24,576 | 0.10 % |
| `cash_day_account_position` | 0 | 4,096 | 16,384 | 20,480 | 0.08 % |
| `cash_day_difference` | 1 | 4,096 | 40,960 | 45,056 | 0.18 % |
| `cash_day_lock` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `cash_day_shift_close` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `cash_day_shift_close_position` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `cash_flow_category` | 12 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `cash_flow_difference_adjustment` | 0 | 4,096 | 16,384 | 20,480 | 0.08 % |
| `cash_flow_entry` | 42 | 16,384 | 69,632 | 86,016 | 0.34 % |
| `cash_flow_entry_audit` | 58 | 32,768 | 12,288 | 45,056 | 0.18 % |
| `cash_flow_party` | 29 | 4,096 | 20,480 | 24,576 | 0.10 % |
| `cash_flow_reconciliation_audit` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `cash_flow_subcategory` | 37 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `cement_conversion` | 0 | 4,096 | 69,632 | 73,728 | 0.29 % |
| `cement_conversion_layer` | 0 | 4,096 | 28,672 | 32,768 | 0.13 % |
| `client` | 210 | 65,536 | 53,248 | 118,784 | 0.47 % |
| `client_category` | 3 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `client_followup_event` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `client_followup_note` | 0 | 4,096 | 24,576 | 28,672 | 0.11 % |
| `client_followup_tab` | 0 | 4,096 | 16,384 | 20,480 | 0.08 % |
| `daily_db_backup_history` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `daily_db_backup_settings` | 0 | 4,096 | 0 | 4,096 | 0.02 % |
| `delivery` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `delivery_item` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `delivery_person` | 11 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `delivery_person_payment` | 43 | 12,288 | 61,440 | 73,728 | 0.29 % |
| `delivery_rent` | 487 | 40,960 | 73,728 | 114,688 | 0.46 % |
| `direct_sale` | 963 | 249,856 | 405,504 | 655,360 | 2.61 % |
| `direct_sale_draft` | 1 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `direct_sale_item` | 1,966 | 81,920 | 45,056 | 126,976 | 0.51 % |
| `entry` | 2,080 | 495,616 | 462,848 | 958,464 | 3.82 % |
| `fbm_cash_drawer_category` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `fbm_cash_drawer_entry` | 0 | 4,096 | 20,480 | 24,576 | 0.10 % |
| `fbm_client` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `fbm_rental` | 0 | 4,096 | 24,576 | 28,672 | 0.11 % |
| `fbm_rental_item` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `follow_up_contact` | 5 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `follow_up_reminder` | 9 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `future_account_audit_log` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `grn` | 10 | 4,096 | 45,056 | 49,152 | 0.20 % |
| `grn_allocation` | 59 | 4,096 | 16,384 | 20,480 | 0.08 % |
| `grn_charge` | 2 | 4,096 | 61,440 | 65,536 | 0.26 % |
| `grn_item` | 11 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `import_history_entry` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `import_job` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `import_upload` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `invoice` | 375 | 49,152 | 0 | 49,152 | 0.20 % |
| `loan_movement` | 24 | 4,096 | 32,768 | 36,864 | 0.15 % |
| `loan_party` | 4 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `material` | 50 | 12,288 | 12,288 | 24,576 | 0.10 % |
| `material_category` | 14 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `material_return` | 18 | 4,096 | 45,056 | 49,152 | 0.20 % |
| `material_return_item` | 24 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `migration_history` | 18 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `migration_mapping` | 0 | 4,096 | 16,384 | 20,480 | 0.08 % |
| `migration_row` | 0 | 4,096 | 16,384 | 20,480 | 0.08 % |
| `migration_run` | 0 | 4,096 | 20,480 | 24,576 | 0.10 % |
| `payment` | 218 | 57,344 | 102,400 | 159,744 | 0.64 % |
| `payment_promise` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `payment_promise_event` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `pending_bill` | 538 | 106,496 | 167,936 | 274,432 | 1.09 % |
| `recon_basket` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `root_backup_email_history` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `root_backup_settings` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `root_recovery_code` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `sale_delivery_persons` | 1,030 | 57,344 | 86,016 | 143,360 | 0.57 % |
| `schema_version` | 1 | 4,096 | 0 | 4,096 | 0.02 % |
| `service` | 7 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `settings` | 1 | 4,096 | 0 | 4,096 | 0.02 % |
| `sidebar_category` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `sidebar_item` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `staff_email` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `stock_adjustment` | 0 | 4,096 | 45,056 | 49,152 | 0.20 % |
| `supplier` | 10 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `supplier_payment` | 8 | 4,096 | 118,784 | 122,880 | 0.49 % |
| `system_lock` | 0 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `tasker_cleanup_log` | 5 | 4,096 | 12,288 | 16,384 | 0.07 % |
| `tasker_deadline_reset` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `tasker_event` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `tasker_item` | 0 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `tasker_setting` | 0 | 4,096 | 0 | 4,096 | 0.02 % |
| `tasker_task` | 0 | 4,096 | 20,480 | 24,576 | 0.10 % |
| `tenant_wipe_backup_history` | 0 | 4,096 | 8,192 | 12,288 | 0.05 % |
| `terms_and_conditions` | 10 | 4,096 | 4,096 | 8,192 | 0.03 % |
| `user` | 7 | 4,096 | 0 | 4,096 | 0.02 % |
| `user_login_session` | 36 | 16,384 | 28,672 | 45,056 | 0.18 % |
| `waive_off` | 87 | 16,384 | 24,576 | 40,960 | 0.16 % |
| **TOTAL (tables)** | | **13,037,568** | **11,894,784** | **24,932,352** | **99.43 %** |
| `sqlite_schema` (catalog) | — | 143,360 | — | 143,360 | 0.57 % |
| **FILE TOTAL** | | | | **25,075,712** | **100.00 %** |

## Appendix 2 — Complete index inventory (484 indexes) `[MEASURED]`

| # | Index | Table | Bytes | % of file |
|---:|---|---|---:|---:|
| 1 | `sqlite_autoindex_audit_log_1` | `audit_log` | 987,136 | 3.937 % |
| 2 | `ix_audit_log_timestamp` | `audit_log` | 774,144 | 3.087 % |
| 3 | `ix_activity_event_user_time` | `activity_event` | 765,952 | 3.055 % |
| 4 | `ix_activity_event_cat_time` | `activity_event` | 729,088 | 2.908 % |
| 5 | `ix_activity_event_occurred_at` | `activity_event` | 643,072 | 2.565 % |
| 6 | `ix_activity_event_session_sid` | `activity_event` | 512,000 | 2.042 % |
| 7 | `ix_activity_event_sid` | `activity_event` | 512,000 | 2.042 % |
| 8 | `ix_activity_event_ip` | `activity_event` | 397,312 | 1.584 % |
| 9 | `ix_activity_event_action` | `activity_event` | 352,256 | 1.405 % |
| 10 | `ix_audit_log_username` | `audit_log` | 331,776 | 1.323 % |
| 11 | `ix_activity_event_result` | `activity_event` | 286,720 | 1.143 % |
| 12 | `ix_activity_event_module` | `activity_event` | 274,432 | 1.094 % |
| 13 | `ix_activity_event_entity` | `activity_event` | 274,432 | 1.094 % |
| 14 | `ix_activity_event_username` | `activity_event` | 270,336 | 1.078 % |
| 15 | `ix_activity_event_category` | `activity_event` | 245,760 | 0.980 % |
| 16 | `ix_activity_event_bucket_minute` | `activity_event` | 237,568 | 0.947 % |
| 17 | `ix_activity_event_entity_type` | `activity_event` | 237,568 | 0.947 % |
| 18 | `ix_activity_event_bucket` | `activity_event` | 237,568 | 0.947 % |
| 19 | `ix_activity_event_entity_id` | `activity_event` | 172,032 | 0.686 % |
| 20 | `ix_activity_event_user_id` | `activity_event` | 155,648 | 0.621 % |
| 21 | `ix_activity_event_request_id` | `activity_event` | 151,552 | 0.604 % |
| 22 | `ix_entry_created_at` | `entry` | 86,016 | 0.343 % |
| 23 | `ix_direct_sale_idempotency_payload_hash` | `direct_sale` | 81,920 | 0.327 % |
| 24 | `ix_entry_transaction_type` | `entry` | 53,248 | 0.212 % |
| 25 | `ix_entry_source_table` | `entry` | 49,152 | 0.196 % |
| 26 | `ix_direct_sale_idempotency_key` | `direct_sale` | 49,152 | 0.196 % |
| 27 | `uq_direct_sale_idempotency_key` | `direct_sale` | 49,152 | 0.196 % |
| 28 | `ix_entry_source_bill_no` | `entry` | 45,056 | 0.180 % |
| 29 | `ix_entry_bill_no` | `entry` | 45,056 | 0.180 % |
| 30 | `ix_entry_material` | `entry` | 45,056 | 0.180 % |
| 31 | `ix_direct_sale_date_posted` | `direct_sale` | 40,960 | 0.163 % |
| 32 | `ix_sale_delivery_persons_created_at` | `sale_delivery_persons` | 40,960 | 0.163 % |
| 33 | `ix_direct_sale_client_name_norm` | `direct_sale` | 36,864 | 0.147 % |
| 34 | `ix_entry_source_module` | `entry` | 32,768 | 0.131 % |
| 35 | `sqlite_autoindex_accounting_audit_log_1` | `accounting_audit_log` | 28,672 | 0.114 % |
| 36 | `ix_entry_source_id` | `entry` | 28,672 | 0.114 % |
| 37 | `ix_entry_type` | `entry` | 28,672 | 0.114 % |
| 38 | `ix_direct_sale_client_code` | `direct_sale` | 24,576 | 0.098 % |
| 39 | `ix_account_transaction_created_at` | `account_transaction` | 24,576 | 0.098 % |
| 40 | `ix_account_transaction_date_posted` | `account_transaction` | 24,576 | 0.098 % |
| 41 | `ix_delivery_rent_date_posted` | `delivery_rent` | 24,576 | 0.098 % |
| 42 | `uq_direct_sale_auto_bill_no` | `direct_sale` | 24,576 | 0.098 % |
| 43 | `ix_direct_sale_auto_bill_no` | `direct_sale` | 24,576 | 0.098 % |
| 44 | `ix_entry_auto_bill_no` | `entry` | 24,576 | 0.098 % |
| 45 | `ix_pending_bill_client_name_norm` | `pending_bill` | 24,576 | 0.098 % |
| 46 | `ix_direct_sale_item_sale_id` | `direct_sale_item` | 24,576 | 0.098 % |
| 47 | `ix_entry_invoice_id` | `entry` | 24,576 | 0.098 % |
| 48 | `ix_accounting_audit_log_created_at` | `accounting_audit_log` | 20,480 | 0.082 % |
| 49 | `ix_bill_counter_namespace` | `bill_counter` | 20,480 | 0.082 % |
| 50 | `ix_direct_sale_item_grn_item_id` | `direct_sale_item` | 20,480 | 0.082 % |
| 51 | `uq_client_ledger_qr_token_hash` | `client` | 20,480 | 0.082 % |
| 52 | `ix_pending_bill_transaction_type` | `pending_bill` | 16,384 | 0.065 % |
| 53 | `ix_pending_bill_source_table` | `pending_bill` | 16,384 | 0.065 % |
| 54 | `ix_pending_bill_source_bill_no` | `pending_bill` | 16,384 | 0.065 % |
| 55 | `ix_direct_sale_entry_seq` | `direct_sale` | 16,384 | 0.065 % |
| 56 | `ix_account_transaction_source_type` | `account_transaction` | 16,384 | 0.065 % |
| 57 | `ix_account_transaction_transaction_type` | `account_transaction` | 16,384 | 0.065 % |
| 58 | `ix_delivery_rent_bill_no` | `delivery_rent` | 16,384 | 0.065 % |
| 59 | `ix_delivery_rent_delivery_person_name` | `delivery_rent` | 16,384 | 0.065 % |
| 60 | `ix_sale_delivery_persons_delivery_person_id` | `sale_delivery_persons` | 16,384 | 0.065 % |
| 61 | `ix_sale_delivery_persons_sale_id` | `sale_delivery_persons` | 16,384 | 0.065 % |
| 62 | `ix_booking_allocation_sale_id` | `booking_allocation` | 16,384 | 0.065 % |
| 63 | `ix_booking_allocation_booking_item_id` | `booking_allocation` | 16,384 | 0.065 % |
| 64 | `ix_booking_allocation_sale_item_id` | `booking_allocation` | 16,384 | 0.065 % |
| 65 | `ix_pending_bill_bill_no` | `pending_bill` | 16,384 | 0.065 % |
| 66 | `ix_pending_bill_client_code` | `pending_bill` | 16,384 | 0.065 % |
| 67 | `ix_direct_sale_invoice_id` | `direct_sale` | 16,384 | 0.065 % |
| 68 | `idx_direct_sale_entry_seq` | `direct_sale` | 16,384 | 0.065 % |
| 69 | `ix_accounting_audit_log_action` | `accounting_audit_log` | 12,288 | 0.049 % |
| 70 | `ix_accounting_audit_log_module` | `accounting_audit_log` | 12,288 | 0.049 % |
| 71 | `ix_accounting_audit_log_username` | `accounting_audit_log` | 12,288 | 0.049 % |
| 72 | `ix_accounting_audit_log_entity_type` | `accounting_audit_log` | 12,288 | 0.049 % |
| 73 | `ix_client_created_at` | `client` | 12,288 | 0.049 % |
| 74 | `ix_client_opening_balance_date` | `client` | 12,288 | 0.049 % |
| 75 | `ix_pending_bill_source_id` | `pending_bill` | 12,288 | 0.049 % |
| 76 | `ix_pending_bill_bill_kind` | `pending_bill` | 12,288 | 0.049 % |
| 77 | `ix_pending_bill_entry_seq` | `pending_bill` | 12,288 | 0.049 % |
| 78 | `ix_pending_bill_source_module` | `pending_bill` | 12,288 | 0.049 % |
| 79 | `ix_booking_allocation_repair_archive_repair_run_id` | `booking_allocation_repair_archive` | 12,288 | 0.049 % |
| 80 | `ix_booking_date_posted` | `booking` | 12,288 | 0.049 % |
| 81 | `ix_payment_created_at` | `payment` | 12,288 | 0.049 % |
| 82 | `ix_payment_date_posted` | `payment` | 12,288 | 0.049 % |
| 83 | `ix_payment_updated_at` | `payment` | 12,288 | 0.049 % |
| 84 | `ix_account_transaction_grn_id` | `account_transaction` | 12,288 | 0.049 % |
| 85 | `ix_account_transaction_party_type` | `account_transaction` | 12,288 | 0.049 % |
| 86 | `ix_account_transaction_entry_seq` | `account_transaction` | 12,288 | 0.049 % |
| 87 | `ix_account_transaction_source_id` | `account_transaction` | 12,288 | 0.049 % |
| 88 | `ix_account_transaction_party_name` | `account_transaction` | 12,288 | 0.049 % |
| 89 | `ix_account_transaction_is_void` | `account_transaction` | 12,288 | 0.049 % |
| 90 | `ix_account_transaction_party_id` | `account_transaction` | 12,288 | 0.049 % |
| 91 | `ix_account_transaction_to_account_id` | `account_transaction` | 12,288 | 0.049 % |
| 92 | `ix_account_transaction_idempotency_key` | `account_transaction` | 12,288 | 0.049 % |
| 93 | `ix_account_transaction_reconciliation_id` | `account_transaction` | 12,288 | 0.049 % |
| 94 | `ix_account_transaction_from_account_id` | `account_transaction` | 12,288 | 0.049 % |
| 95 | `ix_delivery_rent_sale_id` | `delivery_rent` | 12,288 | 0.049 % |
| 96 | `ix_sale_delivery_persons_is_void` | `sale_delivery_persons` | 12,288 | 0.049 % |
| 97 | `ix_direct_sale_manual_bill_no` | `direct_sale` | 12,288 | 0.049 % |
| 98 | `ix_booking_client_name_norm` | `booking` | 12,288 | 0.049 % |
| 99 | `ix_payment_client_name_norm` | `payment` | 12,288 | 0.049 % |
| 100 | `ix_direct_sale_payment_account_id` | `direct_sale` | 12,288 | 0.049 % |
| 101 | `ix_atx_grn` | `account_transaction` | 12,288 | 0.049 % |
| 102 | `ix_atx_party` | `account_transaction` | 12,288 | 0.049 % |
| 103 | `idx_pending_bill_entry_seq` | `pending_bill` | 12,288 | 0.049 % |
| 104 | `idx_account_transaction_entry_seq` | `account_transaction` | 12,288 | 0.049 % |
| 105 | `ix_user_login_session_ip` | `user_login_session` | 4,096 | 0.016 % |
| 106 | `ix_user_login_session_sid` | `user_login_session` | 4,096 | 0.016 % |
| 107 | `ix_user_login_session_username` | `user_login_session` | 4,096 | 0.016 % |
| 108 | `ix_user_login_session_ended_at` | `user_login_session` | 4,096 | 0.016 % |
| 109 | `ix_user_login_session_user_id` | `user_login_session` | 4,096 | 0.016 % |
| 110 | `ix_user_login_session_created_at` | `user_login_session` | 4,096 | 0.016 % |
| 111 | `ix_user_login_session_last_seen_at` | `user_login_session` | 4,096 | 0.016 % |
| 112 | `ix_accounting_audit_log_entity_id` | `accounting_audit_log` | 4,096 | 0.016 % |
| 113 | `ix_accounting_audit_log_user_id` | `accounting_audit_log` | 4,096 | 0.016 % |
| 114 | `ix_terms_and_conditions_created_at` | `terms_and_conditions` | 4,096 | 0.016 % |
| 115 | `ix_root_recovery_code_username` | `root_recovery_code` | 4,096 | 0.016 % |
| 116 | `ix_root_recovery_code_used_at` | `root_recovery_code` | 4,096 | 0.016 % |
| 117 | `ix_root_recovery_code_created_at` | `root_recovery_code` | 4,096 | 0.016 % |
| 118 | `ix_future_account_audit_log_created_at` | `future_account_audit_log` | 4,096 | 0.016 % |
| 119 | `ix_system_lock_status` | `system_lock` | 4,096 | 0.016 % |
| 120 | `ix_system_lock_acquired_at` | `system_lock` | 4,096 | 0.016 % |
| 121 | `ix_system_lock_name` | `system_lock` | 4,096 | 0.016 % |
| 122 | `ix_activity_session_user_id` | `activity_session` | 4,096 | 0.016 % |
| 123 | `ix_activity_session_last_heartbeat_at` | `activity_session` | 4,096 | 0.016 % |
| 124 | `ix_activity_session_username` | `activity_session` | 4,096 | 0.016 % |
| 125 | `ix_activity_session_activity_sid` | `activity_session` | 4,096 | 0.016 % |
| 126 | `ix_activity_session_ended_at` | `activity_session` | 4,096 | 0.016 % |
| 127 | `sqlite_autoindex_client_category_1` | `client_category` | 4,096 | 0.016 % |
| 128 | `ix_client_category_created_at` | `client_category` | 4,096 | 0.016 % |
| 129 | `ix_supplier_opening_balance_date` | `supplier` | 4,096 | 0.016 % |
| 130 | `ix_supplier_created_at` | `supplier` | 4,096 | 0.016 % |
| 131 | `sqlite_autoindex_delivery_person_1` | `delivery_person` | 4,096 | 0.016 % |
| 132 | `ix_delivery_person_created_at` | `delivery_person` | 4,096 | 0.016 % |
| 133 | `ix_delivery_person_opening_balance_date` | `delivery_person` | 4,096 | 0.016 % |
| 134 | `ix_service_created_at` | `service` | 4,096 | 0.016 % |
| 135 | `ix_material_category_created_at` | `material_category` | 4,096 | 0.016 % |
| 136 | `ix_delivery_date_posted` | `delivery` | 4,096 | 0.016 % |
| 137 | `ix_booking_allocation_repair_archive_archived_at` | `booking_allocation_repair_archive` | 4,096 | 0.016 % |
| 138 | `ix_booking_allocation_repair_archive_original_allocation_id` | `booking_allocation_repair_archive` | 4,096 | 0.016 % |
| 139 | `ix_direct_sale_draft_created_at` | `direct_sale_draft` | 4,096 | 0.016 % |
| 140 | `ix_direct_sale_draft_updated_at` | `direct_sale_draft` | 4,096 | 0.016 % |
| 141 | `ix_fbm_cash_drawer_entry_source` | `fbm_cash_drawer_entry` | 4,096 | 0.016 % |
| 142 | `ix_fbm_cash_drawer_entry_method` | `fbm_cash_drawer_entry` | 4,096 | 0.016 % |
| 143 | `ix_fbm_cash_drawer_entry_is_void` | `fbm_cash_drawer_entry` | 4,096 | 0.016 % |
| 144 | `ix_fbm_cash_drawer_entry_date_posted` | `fbm_cash_drawer_entry` | 4,096 | 0.016 % |
| 145 | `ix_fbm_cash_drawer_entry_entry_type` | `fbm_cash_drawer_entry` | 4,096 | 0.016 % |
| 146 | `ix_fbm_cash_drawer_category_is_active` | `fbm_cash_drawer_category` | 4,096 | 0.016 % |
| 147 | `ix_fbm_cash_drawer_category_created_at` | `fbm_cash_drawer_category` | 4,096 | 0.016 % |
| 148 | `ix_fbm_cash_drawer_category_name` | `fbm_cash_drawer_category` | 4,096 | 0.016 % |
| 149 | `ix_loan_party_created_at` | `loan_party` | 4,096 | 0.016 % |
| 150 | `ix_loan_party_name` | `loan_party` | 4,096 | 0.016 % |
| 151 | `ix_loan_party_is_active` | `loan_party` | 4,096 | 0.016 % |
| 152 | `ix_account_category_name` | `account_category` | 4,096 | 0.016 % |
| 153 | `ix_account_category_created_at` | `account_category` | 4,096 | 0.016 % |
| 154 | `sqlite_autoindex_cash_flow_difference_adjustment_1` | `cash_flow_difference_adjustment` | 4,096 | 0.016 % |
| 155 | `ix_cash_flow_difference_adjustment_created_at` | `cash_flow_difference_adjustment` | 4,096 | 0.016 % |
| 156 | `ix_cash_flow_difference_adjustment_updated_at` | `cash_flow_difference_adjustment` | 4,096 | 0.016 % |
| 157 | `ix_cash_flow_difference_adjustment_adjustment_date` | `cash_flow_difference_adjustment` | 4,096 | 0.016 % |
| 158 | `ix_cash_flow_category_name` | `cash_flow_category` | 4,096 | 0.016 % |
| 159 | `ix_cash_flow_category_direction` | `cash_flow_category` | 4,096 | 0.016 % |
| 160 | `ix_cash_flow_category_is_active` | `cash_flow_category` | 4,096 | 0.016 % |
| 161 | `ix_cash_flow_party_is_payee_active` | `cash_flow_party` | 4,096 | 0.016 % |
| 162 | `ix_cash_flow_party_party_type` | `cash_flow_party` | 4,096 | 0.016 % |
| 163 | `ix_cash_flow_party_party_role` | `cash_flow_party` | 4,096 | 0.016 % |
| 164 | `ix_cash_flow_party_name` | `cash_flow_party` | 4,096 | 0.016 % |
| 165 | `ix_cash_flow_party_is_active` | `cash_flow_party` | 4,096 | 0.016 % |
| 166 | `sqlite_autoindex_cash_day_lock_1` | `cash_day_lock` | 4,096 | 0.016 % |
| 167 | `ix_cash_day_lock_lock_date` | `cash_day_lock` | 4,096 | 0.016 % |
| 168 | `ix_cash_day_shift_close_closed_at` | `cash_day_shift_close` | 4,096 | 0.016 % |
| 169 | `ix_cash_day_shift_close_close_date` | `cash_day_shift_close` | 4,096 | 0.016 % |
| 170 | `sqlite_autoindex_cash_day_account_position_1` | `cash_day_account_position` | 4,096 | 0.016 % |
| 171 | `ix_cash_day_account_position_account_id` | `cash_day_account_position` | 4,096 | 0.016 % |
| 172 | `ix_cash_day_account_position_is_locked` | `cash_day_account_position` | 4,096 | 0.016 % |
| 173 | `ix_cash_day_account_position_position_date` | `cash_day_account_position` | 4,096 | 0.016 % |
| 174 | `ix_cash_day_difference_recorded_at` | `cash_day_difference` | 4,096 | 0.016 % |
| 175 | `ix_cash_day_difference_resolution_in_tx_id` | `cash_day_difference` | 4,096 | 0.016 % |
| 176 | `ix_cash_day_difference_account_id` | `cash_day_difference` | 4,096 | 0.016 % |
| 177 | `ix_cash_day_difference_posted_out_tx_id` | `cash_day_difference` | 4,096 | 0.016 % |
| 178 | `ix_cash_day_difference_status` | `cash_day_difference` | 4,096 | 0.016 % |
| 179 | `ix_cash_day_difference_resolution_out_tx_id` | `cash_day_difference` | 4,096 | 0.016 % |
| 180 | `ix_cash_day_difference_position_date` | `cash_day_difference` | 4,096 | 0.016 % |
| 181 | `ix_cash_day_difference_posted_status` | `cash_day_difference` | 4,096 | 0.016 % |
| 182 | `ix_cash_day_difference_kind` | `cash_day_difference` | 4,096 | 0.016 % |
| 183 | `ix_cash_day_difference_posted_in_tx_id` | `cash_day_difference` | 4,096 | 0.016 % |
| 184 | `ix_tenant_wipe_backup_history_wipe_status` | `tenant_wipe_backup_history` | 4,096 | 0.016 % |
| 185 | `ix_tenant_wipe_backup_history_created_at` | `tenant_wipe_backup_history` | 4,096 | 0.016 % |
| 186 | `ix_root_backup_settings_updated_at` | `root_backup_settings` | 4,096 | 0.016 % |
| 187 | `ix_root_backup_email_history_created_at` | `root_backup_email_history` | 4,096 | 0.016 % |
| 188 | `ix_root_backup_email_history_trigger_type` | `root_backup_email_history` | 4,096 | 0.016 % |
| 189 | `ix_root_backup_email_history_status` | `root_backup_email_history` | 4,096 | 0.016 % |
| 190 | `ix_daily_db_backup_history_finished_at` | `daily_db_backup_history` | 4,096 | 0.016 % |
| 191 | `ix_daily_db_backup_history_trigger_type` | `daily_db_backup_history` | 4,096 | 0.016 % |
| 192 | `ix_daily_db_backup_history_status` | `daily_db_backup_history` | 4,096 | 0.016 % |
| 193 | `sqlite_autoindex_staff_email_1` | `staff_email` | 4,096 | 0.016 % |
| 194 | `ix_staff_email_created_at` | `staff_email` | 4,096 | 0.016 % |
| 195 | `ix_recon_basket_created_at` | `recon_basket` | 4,096 | 0.016 % |
| 196 | `ix_fbm_rental_item_created_at` | `fbm_rental_item` | 4,096 | 0.016 % |
| 197 | `ix_fbm_client_created_at` | `fbm_client` | 4,096 | 0.016 % |
| 198 | `ix_migration_run_run_key` | `migration_run` | 4,096 | 0.016 % |
| 199 | `ix_migration_run_source_hash` | `migration_run` | 4,096 | 0.016 % |
| 200 | `ix_migration_run_created_at` | `migration_run` | 4,096 | 0.016 % |
| 201 | `ix_migration_run_template_type` | `migration_run` | 4,096 | 0.016 % |
| 202 | `ix_migration_run_status` | `migration_run` | 4,096 | 0.016 % |
| 203 | `ix_sidebar_category_key` | `sidebar_category` | 4,096 | 0.016 % |
| 204 | `ix_sidebar_category_sort_order` | `sidebar_category` | 4,096 | 0.016 % |
| 205 | `ix_sidebar_item_key` | `sidebar_item` | 4,096 | 0.016 % |
| 206 | `ix_sidebar_item_category_key` | `sidebar_item` | 4,096 | 0.016 % |
| 207 | `ix_sidebar_item_sort_order` | `sidebar_item` | 4,096 | 0.016 % |
| 208 | `ix_material_source_material_id` | `material` | 4,096 | 0.016 % |
| 209 | `ix_material_created_at` | `material` | 4,096 | 0.016 % |
| 210 | `ix_material_category_id` | `material` | 4,096 | 0.016 % |
| 211 | `ix_account_linked_entity_type` | `account` | 4,096 | 0.016 % |
| 212 | `ix_account_class_subcategory` | `account` | 4,096 | 0.016 % |
| 213 | `ix_account_class_account_type` | `account` | 4,096 | 0.016 % |
| 214 | `ix_account_created_at` | `account` | 4,096 | 0.016 % |
| 215 | `ix_account_channel` | `account` | 4,096 | 0.016 % |
| 216 | `ix_account_class_category` | `account` | 4,096 | 0.016 % |
| 217 | `ix_account_account_status` | `account` | 4,096 | 0.016 % |
| 218 | `ix_account_linked_supplier_id` | `account` | 4,096 | 0.016 % |
| 219 | `ix_account_is_active` | `account` | 4,096 | 0.016 % |
| 220 | `ix_account_linked_client_id` | `account` | 4,096 | 0.016 % |
| 221 | `ix_account_opening_balance_date` | `account` | 4,096 | 0.016 % |
| 222 | `ix_account_source_category` | `account` | 4,096 | 0.016 % |
| 223 | `ix_account_updated_at` | `account` | 4,096 | 0.016 % |
| 224 | `ix_cash_flow_subcategory_name` | `cash_flow_subcategory` | 4,096 | 0.016 % |
| 225 | `ix_cash_flow_subcategory_is_active` | `cash_flow_subcategory` | 4,096 | 0.016 % |
| 226 | `ix_cash_flow_subcategory_category_id` | `cash_flow_subcategory` | 4,096 | 0.016 % |
| 227 | `ix_cash_flow_reconciliation_audit_reconciliation_id` | `cash_flow_reconciliation_audit` | 4,096 | 0.016 % |
| 228 | `ix_cash_flow_reconciliation_audit_changed_at` | `cash_flow_reconciliation_audit` | 4,096 | 0.016 % |
| 229 | `ix_cash_flow_reconciliation_audit_adjustment_date` | `cash_flow_reconciliation_audit` | 4,096 | 0.016 % |
| 230 | `ix_cash_day_shift_close_position_shift_close_id` | `cash_day_shift_close_position` | 4,096 | 0.016 % |
| 231 | `ix_cash_day_shift_close_position_account_id` | `cash_day_shift_close_position` | 4,096 | 0.016 % |
| 232 | `ix_follow_up_reminder_created_at` | `follow_up_reminder` | 4,096 | 0.016 % |
| 233 | `ix_import_upload_status` | `import_upload` | 4,096 | 0.016 % |
| 234 | `ix_import_upload_upload_id` | `import_upload` | 4,096 | 0.016 % |
| 235 | `ix_migration_row_legacy_reference` | `migration_row` | 4,096 | 0.016 % |
| 236 | `ix_migration_row_status` | `migration_row` | 4,096 | 0.016 % |
| 237 | `ix_migration_row_run_id` | `migration_row` | 4,096 | 0.016 % |
| 238 | `ix_migration_row_row_hash` | `migration_row` | 4,096 | 0.016 % |
| 239 | `sqlite_autoindex_migration_mapping_1` | `migration_mapping` | 4,096 | 0.016 % |
| 240 | `ix_migration_mapping_run_id` | `migration_mapping` | 4,096 | 0.016 % |
| 241 | `ix_migration_mapping_template_type` | `migration_mapping` | 4,096 | 0.016 % |
| 242 | `ix_migration_mapping_legacy_reference` | `migration_mapping` | 4,096 | 0.016 % |
| 243 | `ix_grn_entry_seq` | `grn` | 4,096 | 0.016 % |
| 244 | `ix_grn_is_cancelled` | `grn` | 4,096 | 0.016 % |
| 245 | `ix_grn_date_posted` | `grn` | 4,096 | 0.016 % |
| 246 | `ix_grn_costing_mode` | `grn` | 4,096 | 0.016 % |
| 247 | `ix_stock_adjustment_entry_id` | `stock_adjustment` | 4,096 | 0.016 % |
| 248 | `ix_stock_adjustment_direction` | `stock_adjustment` | 4,096 | 0.016 % |
| 249 | `ix_stock_adjustment_adjustment_date` | `stock_adjustment` | 4,096 | 0.016 % |
| 250 | `ix_stock_adjustment_conversion_reference` | `stock_adjustment` | 4,096 | 0.016 % |
| 251 | `ix_stock_adjustment_material` | `stock_adjustment` | 4,096 | 0.016 % |
| 252 | `ix_stock_adjustment_is_void` | `stock_adjustment` | 4,096 | 0.016 % |
| 253 | `ix_stock_adjustment_reference` | `stock_adjustment` | 4,096 | 0.016 % |
| 254 | `ix_stock_adjustment_reason` | `stock_adjustment` | 4,096 | 0.016 % |
| 255 | `ix_stock_adjustment_date_posted` | `stock_adjustment` | 4,096 | 0.016 % |
| 256 | `ix_stock_adjustment_created_at` | `stock_adjustment` | 4,096 | 0.016 % |
| 257 | `ix_cement_conversion_created_at` | `cement_conversion` | 4,096 | 0.016 % |
| 258 | `ix_cement_conversion_reference` | `cement_conversion` | 4,096 | 0.016 % |
| 259 | `ix_cement_conversion_date_posted` | `cement_conversion` | 4,096 | 0.016 % |
| 260 | `ix_cement_conversion_idempotency_key` | `cement_conversion` | 4,096 | 0.016 % |
| 261 | `ix_cement_conversion_reversal_entry_id` | `cement_conversion` | 4,096 | 0.016 % |
| 262 | `ix_cement_conversion_conversion_date` | `cement_conversion` | 4,096 | 0.016 % |
| 263 | `ix_cement_conversion_source_entry_id` | `cement_conversion` | 4,096 | 0.016 % |
| 264 | `ix_cement_conversion_dest_entry_id` | `cement_conversion` | 4,096 | 0.016 % |
| 265 | `ix_cement_conversion_dest_material_id` | `cement_conversion` | 4,096 | 0.016 % |
| 266 | `ix_cement_conversion_status` | `cement_conversion` | 4,096 | 0.016 % |
| 267 | `ix_cement_conversion_source_material_id` | `cement_conversion` | 4,096 | 0.016 % |
| 268 | `ix_booking_entry_seq` | `booking` | 4,096 | 0.016 % |
| 269 | `ix_payment_idempotency_key` | `payment` | 4,096 | 0.016 % |
| 270 | `ix_payment_entry_seq` | `payment` | 4,096 | 0.016 % |
| 271 | `ix_payment_payment_type` | `payment` | 4,096 | 0.016 % |
| 272 | `ix_payment_idempotency_payload_hash` | `payment` | 4,096 | 0.016 % |
| 273 | `ix_payment_source_id` | `payment` | 4,096 | 0.016 % |
| 274 | `ix_payment_client_id` | `payment` | 4,096 | 0.016 % |
| 275 | `ix_payment_is_void` | `payment` | 4,096 | 0.016 % |
| 276 | `ix_payment_source_type` | `payment` | 4,096 | 0.016 % |
| 277 | `ix_account_reconciliation_reconciliation_date` | `account_reconciliation` | 4,096 | 0.016 % |
| 278 | `ix_account_reconciliation_previous_reconciliation_id` | `account_reconciliation` | 4,096 | 0.016 % |
| 279 | `ix_account_reconciliation_status` | `account_reconciliation` | 4,096 | 0.016 % |
| 280 | `ix_account_reconciliation_adjustment_transaction_id` | `account_reconciliation` | 4,096 | 0.016 % |
| 281 | `ix_account_reconciliation_updated_at` | `account_reconciliation` | 4,096 | 0.016 % |
| 282 | `ix_account_reconciliation_account_id` | `account_reconciliation` | 4,096 | 0.016 % |
| 283 | `ix_account_reconciliation_difference_type` | `account_reconciliation` | 4,096 | 0.016 % |
| 284 | `ix_account_reconciliation_created_at` | `account_reconciliation` | 4,096 | 0.016 % |
| 285 | `ix_follow_up_contact_created_at` | `follow_up_contact` | 4,096 | 0.016 % |
| 286 | `ix_fbm_rental_return_datetime` | `fbm_rental` | 4,096 | 0.016 % |
| 287 | `ix_fbm_rental_start_datetime` | `fbm_rental` | 4,096 | 0.016 % |
| 288 | `ix_fbm_rental_created_at` | `fbm_rental` | 4,096 | 0.016 % |
| 289 | `sqlite_autoindex_import_job_1` | `import_job` | 4,096 | 0.016 % |
| 290 | `ix_import_job_status` | `import_job` | 4,096 | 0.016 % |
| 291 | `ix_grn_charge_is_void` | `grn_charge` | 4,096 | 0.016 % |
| 292 | `ix_grn_charge_grn_id` | `grn_charge` | 4,096 | 0.016 % |
| 293 | `ix_grn_charge_recipient_name` | `grn_charge` | 4,096 | 0.016 % |
| 294 | `ix_grn_charge_recipient_party_id` | `grn_charge` | 4,096 | 0.016 % |
| 295 | `ix_grn_charge_created_at` | `grn_charge` | 4,096 | 0.016 % |
| 296 | `ix_grn_charge_cost_treatment` | `grn_charge` | 4,096 | 0.016 % |
| 297 | `ix_grn_charge_grn_active` | `grn_charge` | 4,096 | 0.016 % |
| 298 | `ix_grn_charge_recipient_type` | `grn_charge` | 4,096 | 0.016 % |
| 299 | `ix_grn_charge_is_legacy_mirror` | `grn_charge` | 4,096 | 0.016 % |
| 300 | `ix_grn_charge_charge_type` | `grn_charge` | 4,096 | 0.016 % |
| 301 | `ix_grn_charge_declared_status` | `grn_charge` | 4,096 | 0.016 % |
| 302 | `ix_grn_item_is_locked` | `grn_item` | 4,096 | 0.016 % |
| 303 | `ix_grn_item_is_void` | `grn_item` | 4,096 | 0.016 % |
| 304 | `ix_waive_off_is_void` | `waive_off` | 4,096 | 0.016 % |
| 305 | `ix_waive_off_client_name` | `waive_off` | 4,096 | 0.016 % |
| 306 | `ix_waive_off_client_code` | `waive_off` | 4,096 | 0.016 % |
| 307 | `ix_waive_off_date_posted` | `waive_off` | 4,096 | 0.016 % |
| 308 | `ix_waive_off_payment_id` | `waive_off` | 4,096 | 0.016 % |
| 309 | `ix_waive_off_bill_no` | `waive_off` | 4,096 | 0.016 % |
| 310 | `ix_material_return_date_posted` | `material_return` | 4,096 | 0.016 % |
| 311 | `ix_material_return_source_bill_no` | `material_return` | 4,096 | 0.016 % |
| 312 | `ix_material_return_entry_seq` | `material_return` | 4,096 | 0.016 % |
| 313 | `ix_material_return_voided_with_sale` | `material_return` | 4,096 | 0.016 % |
| 314 | `ix_material_return_source_sale_id` | `material_return` | 4,096 | 0.016 % |
| 315 | `ix_material_return_payment_id` | `material_return` | 4,096 | 0.016 % |
| 316 | `ix_material_return_is_void` | `material_return` | 4,096 | 0.016 % |
| 317 | `ix_delivery_rent_is_void` | `delivery_rent` | 4,096 | 0.016 % |
| 318 | `ix_import_history_entry_import_job_id` | `import_history_entry` | 4,096 | 0.016 % |
| 319 | `ix_import_history_entry_recorded_at` | `import_history_entry` | 4,096 | 0.016 % |
| 320 | `ix_supplier_payment_idempotency_key` | `supplier_payment` | 4,096 | 0.016 % |
| 321 | `ix_supplier_payment_recipient_type` | `supplier_payment` | 4,096 | 0.016 % |
| 322 | `ix_supplier_payment_payment_type` | `supplier_payment` | 4,096 | 0.016 % |
| 323 | `ix_supplier_payment_idempotency_payload_hash` | `supplier_payment` | 4,096 | 0.016 % |
| 324 | `ix_supplier_payment_recipient_party_id` | `supplier_payment` | 4,096 | 0.016 % |
| 325 | `ix_supplier_payment_source_type` | `supplier_payment` | 4,096 | 0.016 % |
| 326 | `ix_supplier_payment_created_at` | `supplier_payment` | 4,096 | 0.016 % |
| 327 | `ix_supplier_payment_recipient_name` | `supplier_payment` | 4,096 | 0.016 % |
| 328 | `ix_supplier_payment_source_id` | `supplier_payment` | 4,096 | 0.016 % |
| 329 | `ix_supplier_payment_updated_at` | `supplier_payment` | 4,096 | 0.016 % |
| 330 | `ix_supplier_payment_supplier_id` | `supplier_payment` | 4,096 | 0.016 % |
| 331 | `ix_supplier_payment_payment_kind` | `supplier_payment` | 4,096 | 0.016 % |
| 332 | `ix_supplier_payment_date_posted` | `supplier_payment` | 4,096 | 0.016 % |
| 333 | `ix_supplier_payment_grn_id` | `supplier_payment` | 4,096 | 0.016 % |
| 334 | `ix_supplier_payment_entry_seq` | `supplier_payment` | 4,096 | 0.016 % |
| 335 | `ix_supplier_payment_cash_posted` | `supplier_payment` | 4,096 | 0.016 % |
| 336 | `ix_supplier_payment_is_void` | `supplier_payment` | 4,096 | 0.016 % |
| 337 | `ix_supplier_payment_grn_charge_id` | `supplier_payment` | 4,096 | 0.016 % |
| 338 | `ix_supplier_payment_reference` | `supplier_payment` | 4,096 | 0.016 % |
| 339 | `ix_cement_conversion_layer_is_void` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 340 | `ix_cement_conversion_layer_grn_item_id` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 341 | `ix_cement_conversion_layer_conversion_id` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 342 | `ix_cement_conversion_layer_grn_id` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 343 | `ix_material_return_item_material_return_id` | `material_return_item` | 4,096 | 0.016 % |
| 344 | `ix_loan_movement_cash_account_id` | `loan_movement` | 4,096 | 0.016 % |
| 345 | `ix_loan_movement_movement_type` | `loan_movement` | 4,096 | 0.016 % |
| 346 | `ix_loan_movement_created_at` | `loan_movement` | 4,096 | 0.016 % |
| 347 | `ix_loan_movement_loan_party_id` | `loan_movement` | 4,096 | 0.016 % |
| 348 | `ix_loan_movement_idempotency_key` | `loan_movement` | 4,096 | 0.016 % |
| 349 | `ix_loan_movement_date_posted` | `loan_movement` | 4,096 | 0.016 % |
| 350 | `ix_loan_movement_account_tx_id` | `loan_movement` | 4,096 | 0.016 % |
| 351 | `ix_cash_flow_entry_party_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 352 | `ix_cash_flow_entry_subcategory_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 353 | `ix_cash_flow_entry_destination_account_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 354 | `ix_cash_flow_entry_category_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 355 | `ix_cash_flow_entry_created_by` | `cash_flow_entry` | 4,096 | 0.016 % |
| 356 | `ix_cash_flow_entry_account_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 357 | `ix_cash_flow_entry_note` | `cash_flow_entry` | 4,096 | 0.016 % |
| 358 | `ix_cash_flow_entry_is_void` | `cash_flow_entry` | 4,096 | 0.016 % |
| 359 | `ix_cash_flow_entry_source_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 360 | `ix_cash_flow_entry_date_posted` | `cash_flow_entry` | 4,096 | 0.016 % |
| 361 | `ix_cash_flow_entry_direction` | `cash_flow_entry` | 4,096 | 0.016 % |
| 362 | `ix_cash_flow_entry_party_type` | `cash_flow_entry` | 4,096 | 0.016 % |
| 363 | `ix_cash_flow_entry_source_type` | `cash_flow_entry` | 4,096 | 0.016 % |
| 364 | `ix_cash_flow_entry_reference` | `cash_flow_entry` | 4,096 | 0.016 % |
| 365 | `ix_cash_flow_entry_idempotency_key` | `cash_flow_entry` | 4,096 | 0.016 % |
| 366 | `ix_cash_flow_entry_party_name` | `cash_flow_entry` | 4,096 | 0.016 % |
| 367 | `ix_delivery_person_payment_delivery_person_id` | `delivery_person_payment` | 4,096 | 0.016 % |
| 368 | `ix_delivery_person_payment_sale_id` | `delivery_person_payment` | 4,096 | 0.016 % |
| 369 | `ix_delivery_person_payment_date_posted` | `delivery_person_payment` | 4,096 | 0.016 % |
| 370 | `ix_delivery_person_payment_updated_at` | `delivery_person_payment` | 4,096 | 0.016 % |
| 371 | `ix_delivery_person_payment_reference` | `delivery_person_payment` | 4,096 | 0.016 % |
| 372 | `ix_delivery_person_payment_created_at` | `delivery_person_payment` | 4,096 | 0.016 % |
| 373 | `ix_delivery_person_payment_payment_account_id` | `delivery_person_payment` | 4,096 | 0.016 % |
| 374 | `ix_delivery_person_payment_allocation_id` | `delivery_person_payment` | 4,096 | 0.016 % |
| 375 | `ix_delivery_person_payment_is_void` | `delivery_person_payment` | 4,096 | 0.016 % |
| 376 | `ix_delivery_person_payment_idempotency_key` | `delivery_person_payment` | 4,096 | 0.016 % |
| 377 | `ix_grn_allocation_sale_id` | `grn_allocation` | 4,096 | 0.016 % |
| 378 | `ix_grn_allocation_is_void` | `grn_allocation` | 4,096 | 0.016 % |
| 379 | `ix_grn_allocation_grn_item_id` | `grn_allocation` | 4,096 | 0.016 % |
| 380 | `ix_grn_allocation_sale_item_id` | `grn_allocation` | 4,096 | 0.016 % |
| 381 | `ix_cash_flow_entry_audit_changed_at` | `cash_flow_entry_audit` | 4,096 | 0.016 % |
| 382 | `ix_cash_flow_entry_audit_entry_id` | `cash_flow_entry_audit` | 4,096 | 0.016 % |
| 383 | `ix_cash_flow_entry_audit_action` | `cash_flow_entry_audit` | 4,096 | 0.016 % |
| 384 | `uq_account_transaction_idempotency_key` | `account_transaction` | 4,096 | 0.016 % |
| 385 | `idx_dpp_person` | `delivery_person_payment` | 4,096 | 0.016 % |
| 386 | `idx_dpp_alloc` | `delivery_person_payment` | 4,096 | 0.016 % |
| 387 | `idx_dpp_date` | `delivery_person_payment` | 4,096 | 0.016 % |
| 388 | `uq_delivery_person_payment_idempotency_key` | `delivery_person_payment` | 4,096 | 0.016 % |
| 389 | `idx_dpp_account` | `delivery_person_payment` | 4,096 | 0.016 % |
| 390 | `uq_booking_auto_bill_no` | `booking` | 4,096 | 0.016 % |
| 391 | `uq_payment_auto_bill_no` | `payment` | 4,096 | 0.016 % |
| 392 | `uq_supplier_payment_auto_bill_no` | `supplier_payment` | 4,096 | 0.016 % |
| 393 | `uq_material_return_auto_bill_no` | `material_return` | 4,096 | 0.016 % |
| 394 | `uq_grn_auto_bill_no` | `grn` | 4,096 | 0.016 % |
| 395 | `uq_client_code` | `client` | 4,096 | 0.016 % |
| 396 | `ix_grn_auto_bill_no` | `grn` | 4,096 | 0.016 % |
| 397 | `ix_grn_manual_bill_no` | `grn` | 4,096 | 0.016 % |
| 398 | `ix_booking_manual_bill_no` | `booking` | 4,096 | 0.016 % |
| 399 | `ix_booking_auto_bill_no` | `booking` | 4,096 | 0.016 % |
| 400 | `ix_payment_manual_bill_no` | `payment` | 4,096 | 0.016 % |
| 401 | `ix_payment_auto_bill_no` | `payment` | 4,096 | 0.016 % |
| 402 | `ix_supplier_payment_manual_bill_no` | `supplier_payment` | 4,096 | 0.016 % |
| 403 | `ix_supplier_payment_auto_bill_no` | `supplier_payment` | 4,096 | 0.016 % |
| 404 | `ix_material_return_manual_bill_no` | `material_return` | 4,096 | 0.016 % |
| 405 | `ix_material_return_auto_bill_no` | `material_return` | 4,096 | 0.016 % |
| 406 | `uq_grn_manual_bill_no` | `grn` | 4,096 | 0.016 % |
| 407 | `ix_booking_receive_in_account_id` | `booking` | 4,096 | 0.016 % |
| 408 | `ix_booking_item_booking_id` | `booking_item` | 4,096 | 0.016 % |
| 409 | `ix_cash_flow_entry_account_tx_id` | `cash_flow_entry` | 4,096 | 0.016 % |
| 410 | `ix_client_transferred_to_id` | `client` | 4,096 | 0.016 % |
| 411 | `ix_delivery_item_delivery_id` | `delivery_item` | 4,096 | 0.016 % |
| 412 | `ix_fbm_rental_client_id` | `fbm_rental` | 4,096 | 0.016 % |
| 413 | `ix_fbm_rental_item_id` | `fbm_rental` | 4,096 | 0.016 % |
| 414 | `ix_fbm_rental_payment_account_id` | `fbm_rental` | 4,096 | 0.016 % |
| 415 | `ix_follow_up_contact_pending_bill_id` | `follow_up_contact` | 4,096 | 0.016 % |
| 416 | `ix_follow_up_contact_reminder_id` | `follow_up_contact` | 4,096 | 0.016 % |
| 417 | `ix_follow_up_reminder_pending_bill_id` | `follow_up_reminder` | 4,096 | 0.016 % |
| 418 | `ix_grn_payment_account_id` | `grn` | 4,096 | 0.016 % |
| 419 | `ix_grn_supplier_id` | `grn` | 4,096 | 0.016 % |
| 420 | `ix_grn_item_grn_id` | `grn_item` | 4,096 | 0.016 % |
| 421 | `ix_import_job_initiated_by` | `import_job` | 4,096 | 0.016 % |
| 422 | `ix_import_upload_uploaded_by` | `import_upload` | 4,096 | 0.016 % |
| 423 | `ix_payment_payment_account_id` | `payment` | 4,096 | 0.016 % |
| 424 | `ix_supplier_transferred_to_id` | `supplier` | 4,096 | 0.016 % |
| 425 | `ix_supplier_payment_payment_account_id` | `supplier_payment` | 4,096 | 0.016 % |
| 426 | `ix_stock_adjustment_date` | `stock_adjustment` | 4,096 | 0.016 % |
| 427 | `uq_account_tx_daydiff_key` | `account_transaction` | 4,096 | 0.016 % |
| 428 | `sqlite_autoindex_migration_history_1` | `migration_history` | 4,096 | 0.016 % |
| 429 | `ix_grn_charge_grn` | `grn_charge` | 4,096 | 0.016 % |
| 430 | `ix_grn_charge_party` | `grn_charge` | 4,096 | 0.016 % |
| 431 | `ix_grn_charge_recipient` | `grn_charge` | 4,096 | 0.016 % |
| 432 | `uq_grn_charge_legacy` | `grn_charge` | 4,096 | 0.016 % |
| 433 | `ix_sp_grn` | `supplier_payment` | 4,096 | 0.016 % |
| 434 | `ix_sp_grn_charge` | `supplier_payment` | 4,096 | 0.016 % |
| 435 | `ix_sp_recipient_type` | `supplier_payment` | 4,096 | 0.016 % |
| 436 | `ix_sp_recipient_party` | `supplier_payment` | 4,096 | 0.016 % |
| 437 | `ix_sp_payment_kind` | `supplier_payment` | 4,096 | 0.016 % |
| 438 | `ix_loan_movement_party_date` | `loan_movement` | 4,096 | 0.016 % |
| 439 | `idx_booking_entry_seq` | `booking` | 4,096 | 0.016 % |
| 440 | `idx_payment_entry_seq` | `payment` | 4,096 | 0.016 % |
| 441 | `idx_supplier_payment_entry_seq` | `supplier_payment` | 4,096 | 0.016 % |
| 442 | `idx_material_return_entry_seq` | `material_return` | 4,096 | 0.016 % |
| 443 | `idx_grn_entry_seq` | `grn` | 4,096 | 0.016 % |
| 444 | `ix_activity_session_sid` | `activity_session` | 4,096 | 0.016 % |
| 445 | `ix_activity_session_user` | `activity_session` | 4,096 | 0.016 % |
| 446 | `ix_activity_session_beat` | `activity_session` | 4,096 | 0.016 % |
| 447 | `ix_activity_session_ended` | `activity_session` | 4,096 | 0.016 % |
| 448 | `ix_cement_conversion_source_material` | `cement_conversion` | 4,096 | 0.016 % |
| 449 | `ix_cement_conversion_dest_material` | `cement_conversion` | 4,096 | 0.016 % |
| 450 | `ix_cement_conversion_source_entry` | `cement_conversion` | 4,096 | 0.016 % |
| 451 | `ix_cement_conversion_dest_entry` | `cement_conversion` | 4,096 | 0.016 % |
| 452 | `ix_cement_conversion_reversal_entry` | `cement_conversion` | 4,096 | 0.016 % |
| 453 | `ix_cement_conversion_idempotency` | `cement_conversion` | 4,096 | 0.016 % |
| 454 | `ix_cement_conversion_layer_conversion` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 455 | `ix_cement_conversion_layer_grn_item` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 456 | `ix_cement_conversion_layer_grn` | `cement_conversion_layer` | 4,096 | 0.016 % |
| 457 | `ix_tasker_item_task_id` | `tasker_item` | 4,096 | 0.016 % |
| 458 | `ix_tasker_event_at` | `tasker_event` | 4,096 | 0.016 % |
| 459 | `ix_tasker_event_task_id` | `tasker_event` | 4,096 | 0.016 % |
| 460 | `ix_tasker_deadline_reset_task_id` | `tasker_deadline_reset` | 4,096 | 0.016 % |
| 461 | `ix_tasker_cleanup_log_task_id` | `tasker_cleanup_log` | 4,096 | 0.016 % |
| 462 | `ix_tasker_cleanup_log_task_no` | `tasker_cleanup_log` | 4,096 | 0.016 % |
| 463 | `ix_tasker_cleanup_log_deleted_at` | `tasker_cleanup_log` | 4,096 | 0.016 % |
| 464 | `ix_tasker_task_status` | `tasker_task` | 4,096 | 0.016 % |
| 465 | `ix_tasker_task_delivery_deadline_at` | `tasker_task` | 4,096 | 0.016 % |
| 466 | `ix_tasker_task_note_deadline_at` | `tasker_task` | 4,096 | 0.016 % |
| 467 | `ix_tasker_task_task_no` | `tasker_task` | 4,096 | 0.016 % |
| 468 | `ix_tasker_task_created_at` | `tasker_task` | 4,096 | 0.016 % |
| 469 | `ix_payment_promise_event_promise_id` | `payment_promise_event` | 4,096 | 0.016 % |
| 470 | `ix_payment_promise_due_at` | `payment_promise` | 4,096 | 0.016 % |
| 471 | `ix_payment_promise_status` | `payment_promise` | 4,096 | 0.016 % |
| 472 | `ix_client_followup_event_note_id` | `client_followup_event` | 4,096 | 0.016 % |
| 473 | `ix_client_followup_event_at` | `client_followup_event` | 4,096 | 0.016 % |
| 474 | `ix_client_followup_note_status` | `client_followup_note` | 4,096 | 0.016 % |
| 475 | `ix_client_followup_note_tab_id` | `client_followup_note` | 4,096 | 0.016 % |
| 476 | `ix_client_followup_note_note_no` | `client_followup_note` | 4,096 | 0.016 % |
| 477 | `ix_client_followup_note_created_at` | `client_followup_note` | 4,096 | 0.016 % |
| 478 | `ix_client_followup_note_follow_up_at` | `client_followup_note` | 4,096 | 0.016 % |
| 479 | `ix_client_followup_note_missed_at` | `client_followup_note` | 4,096 | 0.016 % |
| 480 | `ix_client_followup_tab_sort_order` | `client_followup_tab` | 4,096 | 0.016 % |
| 481 | `ix_client_followup_tab_slug` | `client_followup_tab` | 4,096 | 0.016 % |
| 482 | `ix_client_followup_tab_created_at` | `client_followup_tab` | 4,096 | 0.016 % |
| 483 | `ix_client_followup_tab_name_key` | `client_followup_tab` | 4,096 | 0.016 % |
| 484 | `sqlite_autoindex___ams_full_db_meta___1` | `__ams_full_db_meta__` | 4,096 | 0.016 % |
| | **TOTAL INDEXES** | | **11,894,784** | **47.44 %** |

## Appendix 3 — Diagnostic methods (reproducible, all read-only)

```bash
# 1. byte-identical working copy outside the app
cp "old data bases/AMS_FULL_20261216-080313.amsdb" /tmp/dbforensics/snapshot.db
md5sum /tmp/dbforensics/snapshot.db   # 99dff95829946f48767934cd786b15aa

# 2. engine / pragmas (read-only)
python3 - <<'PY'
import sqlite3
con = sqlite3.connect("file:/tmp/dbforensics/snapshot.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=ON")
for p in ("page_size","page_count","freelist_count","journal_mode","auto_vacuum",
          "encoding","user_version","schema_version","secure_delete"):
    print(p, con.execute(f"PRAGMA {p}").fetchone()[0])
print("quick_check", con.execute("PRAGMA quick_check").fetchone()[0])
print("fk violations", len(con.execute("PRAGMA foreign_key_check").fetchall()))
PY

# 3. exact per-object allocation (sums to file size)
SELECT name, SUM(pgsize), COUNT(*) FROM dbstat GROUP BY name;

# 4. object inventory
SELECT type, count(*) FROM sqlite_master GROUP BY type;

# 5. row counts per table
SELECT 'count(*) FROM "<table>"' -- executed for all 100 tables

# 6. byte-length column stats (bytes, not characters)
SELECT count(c), sum(length(CAST(c AS BLOB))), avg(length(CAST(c AS BLOB))),
       max(length(CAST(c AS BLOB))) FROM <table>;   -- for every text column of top-3 tables

# 7. timeline
SELECT substr(occurred_at,1,10), count(*) FROM activity_event GROUP BY 1 ORDER BY 1;
SELECT substr(timestamp,1,10),      count(*) FROM audit_log        GROUP BY 1 ORDER BY 1;

# 8. composition
SELECT action, count(*) FROM audit_log GROUP BY 1 ORDER BY 2 DESC;
SELECT category, count(*), sum(hits)   FROM activity_event GROUP BY 1 ORDER BY 2 DESC;

# 9. duplicate-index detection: parsed column lists of all 484 index DDLs
#    compared for equality (37 exact pairs) and prefix relations (7 found);

# 10. duplicate-row detection: full-column GROUP BY over activity_event (0 exact dups);
#     namespace/count GROUP BY over bill_counter (1,408 excess dups)
```

*Scripts used are preserved read-only under `/tmp/dbforensics/` (outside the application tree): `pragma_report.py`, `schema_report.py`, `per_table_total.py`, `column_stats.py`, `timeline.py`, `heartbeat_view_cost.py`, `index_analysis.py`, `redundant_bytes.py`, `spikes.py`, `final_decomposition.py`, `defect_checks.py`, `misc_checks.py`.*

---

*End of report. No fixes were implemented; no database, code, configuration, or data was modified. Awaiting explicit authorization before any change described in section H.*
