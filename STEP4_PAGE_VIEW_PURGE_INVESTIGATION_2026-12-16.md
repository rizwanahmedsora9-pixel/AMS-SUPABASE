# STEP 4 — Page-View Retention Investigation (purge command), 2026-12-16

**Phase:** Step 4 of *AMS v6 — Business Data Preservation and Database Growth Remediation*
**Scope:** inspect the existing purge command, run it **on a restored copy only**, prove
exactly which records it affects, prove it cannot delete CRUD activity or business audit
records when used at its defaults. **No production scheduling, no production deletion.**
**Status:** INVESTIGATION COMPLETE — **awaiting review before Step 5**

---

## 1. The purge command — exact code path

Entry point: `tools/maintenance.py` → subcommand `purge-logs` →
`app.services.activity_capture.purge(retention_days_events, retention_days_views, retention_days_sessions)`
with defaults **365 / 30 / 90 days** (env overrides `AMS_LOG_RETENTION_DAYS`,
`AMS_LOG_VIEW_RETENTION_DAYS`, `AMS_LOG_SESSION_RETENTION_DAYS`).

`purge()` (`app/services/activity_capture.py:707`) executes **exactly three DELETE
statements and nothing else**:

```sql
-- ① page views older than views-days (default 30)
DELETE FROM activity_event WHERE category = 'view'  AND occurred_at < :now - views_days;
-- ② non-view activity (create/update/delete/login/error) older than events-days (default 365)
DELETE FROM activity_event WHERE category <> 'view' AND occurred_at < :now - events_days;
-- ③ ended presence sessions older than sessions-days (default 90)
DELETE FROM activity_session WHERE ended_at IS NOT NULL AND ended_at < :now - sessions_days;
```

**No statement references `audit_log`, `accounting_audit_log`, `cash_flow_entry_audit`,
or any business table** — the function is structurally incapable of deleting business
audit records or business data. Cutoffs use the app clock `pk_model_now()`
(**UTC+5** — measured: `datetime.now()`=18:11 UTC vs `pk_model_now()`=23:11 same day).

Other caller: `tools/logs_selfcheck.py:143` (self-check, also defaults). The embedded
scheduler (`app/services/maintenance.py:_worker`) does **not** call purge — nothing runs
it automatically anywhere in the codebase.

### Pre-existing defect discovered (NOT fixed in this step)

**ISSUE-AMS-DB-002 (proposed, severity HIGH operationally):** `tools/maintenance.py`
never imports `os`, but line 59 reads `os.environ` while building the argument parser —
the **entire maintenance CLI crashes before doing anything**:

```
$ .venv/bin/python tools/maintenance.py purge-logs --help
NameError: name 'os' is not defined   (tools/maintenance.py:59)
```

Consequence: `purge-logs`, `backup-daily`, `backup-if-due`, `status`, … have **never
successfully run from this CLI on this branch** — independent corroboration of the
forensic finding that no purge has ever executed on the production database
(freelist 0; every row since day one still present). Proposed fix: one line,
`import os`. **Not applied — one issue at a time; awaiting your approval to open
ISSUE-AMS-DB-002.** (Same class as the previously reported `full_db_sync` CLI
`NameError` at `cli.py:179`.)

Because the CLI is broken, the experiment invokes **the exact function the CLI would
invoke, with the CLI's exact defaults** — functionally identical to `purge-logs`.

## 2. Experiment setup (restored copy only)

| Item | Value |
|---|---|
| Source | `old data bases/AMS_FULL_20261216-080313.amsdb`, MD5 `99dff95829946f48767934cd786b15aa` |
| Restored copy | `/tmp/dbremediation/purge_experiment.db` — MD5-verified identical before the run |
| App boot | booted against the copy only (`APP_DB_PATH` → copy, `INSTANCE_PATH` → `/tmp/dbremediation/purge_workdir`) |
| Invariants checked after **every** stage | row counts of all 44 business tables, all 4 audit tables, `bill_counter`, `user_login_session`; 14 business totals (sales, payments, returns, supplier payments, expenses, entry qty, stock, client/supplier opening, account balances, bookings, pending bills, invoices, GRN); `quick_check`; `foreign_key_check` |
| Production file | MD5 re-verified **unchanged** after the whole experiment |

Boot side-effects observed on the copy (designed behavior, zero data loss): the one-shot
tracking migration moved the 11 embedded tracking tables' rows (5 rows,
`tasker_cleanup_log`) into `/tmp/dbremediation/ams_tracking.db` and archived the prior
file (`ams_tracking.archived-20261216-180903.db`) — verified present. All other table
counts on the post-boot copy are **identical to the original snapshot**. Boot freed 41
pages (idempotent migration DDL churn).

## 3. Staged runs — exact deletion scope

| Stage | Parameters | Rows removed (returned by `purge()`) | Deleted category proof | Expected (read-only precount, app clock) |
|---|---|---|---|---|
| **S1 — CLI defaults** | events=365, views=30, sessions=90 | `{'activity_event': 0, 'activity_session': 0}` | nothing deleted | view<30d = 0, nonview<365d = 0 → **a default run today is a complete no-op** (data is ≤28 days old) |
| **S2 — views=7d (test-only)** | events=365, **views=7**, sessions=90 | `{'activity_event': **3,399**}` | view −3,399, **non-view 0** | view<7d(app clock) = **3,399 — exact match** |
| **S3 — views=0d (max view scope)** | events=365, **views=0**, sessions=90 | `{'activity_event': **3,095**}` | view −3,095, **non-view 0** | all 3,095 remaining views — exact match; S2+S3 = 6,494 = **100 % of view rows, 0 non-view** |
| **S4 — events=7d (DANGER demo)** | **events=7**, views=0, sessions=90 | `{'activity_event': **5,287**}` | **non-view −5,287**, view 0 | nonview<7d(app clock) = **5,287 — exact match** |

**Interpretation:**

1. **At its defaults the purge can only ever delete expired page views** (30 d) — on
   today's data it deletes *nothing at all* (S1).
2. The views clause is exactly and only `category='view'` (S2/S3): **6,494 view rows in
   scope, 0 CRUD rows, 0 audit rows.**
3. **`--events-days` is the dangerous knob** (S4): lowering it would delete CRUD
   activity rows (5,287 non-view rows older than 7 days existed). It must remain at the
   365-day default unless separately approved — and even then only after Step 5 defines
   which activity rows are business-relevant.
4. `sessions` clause: 0 rows in every stage (`activity_session.ended_at` is NULL in all
   25 rows — sessions are never closed in this snapshot).

## 4. Proof that business data and business audit records survive

After **every** stage, and again after all four stages combined (FINAL vs Stage-0):

| Metric | Stage-0 | Final (after S1–S4) | Match |
|---|---:|---:|:--:|
| `audit_log` rows | 19,724 | 19,724 | **YES** |
| `audit_log` heartbeat rows | 16,480 | 16,480 | **YES** |
| `accounting_audit_log` rows | 416 | 416 | **YES** |
| `direct_sale` rows / Σamount (non-void) | 963 / 7,891,018.25 | 963 / 7,891,018.25 | **YES** |
| `entry` rows / Σqty (non-void) | 2,080 / 110,138.0 | 2,080 / 110,138.0 | **YES** |
| `payment` Σamount (non-void) | 16,410,124.42 | 16,410,124.42 | **YES** |
| `booking` Σamount (non-void) | 63,315,679.76 | 63,315,679.76 | **YES** |
| `pending_bill` Σamount | 41,163,014.79 | 41,163,014.79 | **YES** |
| `invoice` Σtotal | 7,372,156.55 | 7,372,156.55 | **YES** |
| `material` Σstock total | −67,779.5 | −67,779.5 | **YES** |
| `client` Σopening_balance | −29,784,433.04 | −29,784,433.04 | **YES** |
| `supplier` Σopening_balance | 13,455,504.0 | 13,455,504.0 | **YES** |
| `account` Σbalance | 30,540,053.40 | 30,540,053.40 | **YES** |
| `cash_flow_entry` Σout (non-void) | 52,120.0 | 52,120.0 | **YES** |
| `material_return` Σamount | 98,764.52 | 98,764.52 | **YES** |
| `supplier_payment` Σamount | 1,184,010.0 | 1,184,010.0 | **YES** |
| `bill_counter` / `client` / `supplier` / `material` / `payment` / `booking` / `invoice` counts | (baseline) | identical | **YES** |
| `PRAGMA quick_check` / `foreign_key_check` after every stage | — | ok / 0 violations | **YES** |

**Conclusion:** with the default parameters the purge affects **only expired page-view
telemetry**; it cannot delete CRUD activity (365-day floor) or business audit records
(no SQL references them — structurally impossible), and business totals are bit-for-bit
unchanged even under the deliberately aggressive test stages.

## 5. Physical-space behavior (relevant to later phases)

| After | freelist pages | file size |
|---|---:|---:|
| boot | 41 | 25,075,712 B |
| S1 (0 deleted) | 41 | 25,075,712 B |
| S2 (−3,399 views) | 252 | 25,075,712 B |
| S3 (−3,095 views) | 485 | 25,075,712 B |
| S4 (−5,287 CRUD) | 2,005 | 25,075,712 B |

`auto_vacuum=NONE`: deletions return pages to the **freelist inside the file** — the
file does not shrink, and new writes reuse those pages (so purge still *stops* future
growth contribution). Returning space to the OS would require a `VACUUM`, which is
explicitly out of scope and would need separate approval (Phase H.6 of the forensic
report).

## 6. Safety rules honored

- Production database: **never opened for write**; MD5 `99dff958…b15aa` unchanged
  before and after.
- All purge runs: restored copy in `/tmp` only, app booted with `APP_DB_PATH` → copy.
- **Nothing scheduled**: no cron entry, no scheduler change, no config change, no code
  change in this step. `AMS_LOG_*` retention env vars untouched (still defaults).
- No `VACUUM`/`REINDEX`/`DROP INDEX`/migration executed anywhere.
- Every deletion count was predicted by an independent read-only precount **using the
  app's own clock** before the purge ran — and matched exactly (S2: 3,399 = 3,399;
  S4: 5,287 = 5,287).

## 7. Recommendation for your review (decision required)

1. **Do not schedule anything yet** — as instructed. When you are ready, the *only*
   candidate to schedule is `purge-logs` at its **defaults (365/30/90)**, which today
   deletes nothing and, once views age past 30 days, will delete only expired page-view
   telemetry (proof in §3). Keep `--events-days` at 365 unless Step 5 approves a
   different policy for non-view activity.
2. Approve **ISSUE-AMS-DB-002** (`import os` in `tools/maintenance.py`, one line) so the
   maintenance CLI — including your daily backup cron — can actually run. Until then any
   cron calling `tools/maintenance.py` has been failing silently.
3. Optionally approve adding a test pinning `purge()`'s scope (view-only at defaults,
   `audit_log` untouched) so the guarantee cannot regress.

## 8. Evidence artifacts

- `/tmp/dbremediation/purge_experiment.db` — the exercised copy (post-experiment state)
- `/tmp/dbremediation/purge_results.json` — machine-readable stage results + full
  before/after snapshots
- `/tmp/dbremediation/purge_experiment.py` — the exact experiment driver (read-only
  snapshots + staged `purge()` calls)
- Production snapshot `old data bases/AMS_FULL_20261216-080313.amsdb` — MD5 unchanged

---

**Phase gate:** Step 4 complete. **Step 5 (audit-retention policy) not started**;
retention remains disabled (`AMS_AUDIT_RETENTION_DAYS` unset = 0 = keep everything);
no production deletion scheduled. Awaiting your review.
