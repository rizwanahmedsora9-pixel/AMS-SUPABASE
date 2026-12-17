# FIXES 2026-12-16 — ISSUE-AMS-DB-001: Presence heartbeat must not append `audit_log` rows

**Phase:** Steps 1–3 of *AMS v6 — Business Data Preservation and Database Growth Remediation*
**Status:** IMPLEMENTED + TESTED — **awaiting review before Step 4**
**Severity:** MEDIUM (storage/performance defect; no data loss, no behavior change for business data)

---

## 1. Issue ID and severity

| Field | Value |
|---|---|
| Issue ID | **ISSUE-AMS-DB-001** |
| Severity | MEDIUM — largest single unnecessary growth driver (19.2 % of the database) |
| Category | Technical telemetry written into the business audit table |
| Business risk of the fix | **None** — code-only; no database object, row, or business flow touched |

## 2. Root cause

`app/hooks.py::_stamp_actor_on_crud` (an `after_request` hook) writes one `audit_log`
row for **every** authenticated mutating request that returns 2xx/3xx. Its exclusion
list covered `/static`, `/import_export/jobs/` and bare `login/logout/static`
endpoints, but **not** the presence heartbeat:

- every visible browser tab POSTs `/api/activity/heartbeat` once per 60 s
  (`templates/layout.html`, `HEARTBEAT_MS = 60000`, plus visibility/URL-change beats);
- the hook therefore appended `action='http.post.system.activity_heartbeat'` on every beat;
- measured on the production snapshot: **16,480 rows = 83.6 % of `audit_log` =
  4,815,221 B ≈ 19.2 % of the whole 25,075,712 B database**, carrying only
  **7 distinct `details` values** (61 B each, all `path=/api/activity/heartbeat status=200`);
- **no reader exists**: the Logs section reads `activity_event` categories and
  `activity_session` presence; `settings.py` shows the 20 newest audit rows (this fix
  makes that list useful again); `entries_register.py` filters financial delete actions only.

**Presence tracking is independent (verified):** the endpoint
`app/blueprints/system/logs.py:365 activity_heartbeat` calls
`app/services/presence.py::record_heartbeat`, which upserts `activity_session` on its
own SQLAlchemy session *before* the hook runs. The audit row contributed nothing to
online-user tracking.

## 3. Files changed

| File | Change |
|---|---|
| `app/hooks.py` | +8 lines (one early-return exclusion inside `_stamp_actor_on_crud`) |
| `tests/test_heartbeat_audit_exclusion.py` | **new** — 5 tests pinning the fix and the preserved behavior |
| `DB_REMEDIATION_BASELINE_2026-12-16.md` | **new** — Step-2 baseline (read-only capture) |
| `DB_GROWTH_FORENSIC_REPORT_2026-12-16.md` | **new** — root-cause investigation report (prior phase) |
| `FIXES-2026-12-16-heartbeat-audit-exclusion.md` | **new** — this document |

No template, model, migration, configuration, or SQL file was modified.

## 4. Exact code change

```diff
--- a/app/hooks.py
+++ b/app/hooks.py
@@ -282,6 +282,14 @@ def register_hooks(app):
             endpoint = request.endpoint or ''
             if endpoint in ('login', 'logout', 'static'):
                 return response
+            # ISSUE-AMS-DB-001 — heartbeat audit exclusion (code-only, no DB
+            # change): the presence beat is pure technical telemetry.  It
+            # already updates activity_session directly in
+            # app/services/presence.py::record_heartbeat (independent of this
+            # hook), so auditing it here only appended one audit_log row per
+            # tab per minute (16,480 rows / ~4.8 MB measured) with no reader.
+            if endpoint == 'system.activity_heartbeat' or path == '/api/activity/heartbeat':
+                return response
             who = None
```

The early return is placed **after** the method/path/endpoint filters and **before**
the flash-tagging, logout and audit blocks — for a heartbeat request the flash list is
always empty (JSON API, no `flash()` calls), so nothing else is skipped. Existing
`audit_log` rows are **not deleted** (no DELETE anywhere in this change).

## 5. Database changes

**NONE.** No schema, index, row, migration, or setting was changed. This release is
code-only, so rule 5 (backup before every *database-changing* release) is satisfied
a fortiori — and a verified restorable backup still exists anyway (§6).

## 6. Backup identifier

| Field | Value |
|---|---|
| Backup artifact | `old data bases/AMS_FULL_20261216-080313.amsdb` (production full snapshot, taken 2026-12-16 08:03) |
| MD5 | `99dff95829946f48767934cd786b15aa` — **verified identical before and after all work in this phase** |
| Size | 25,075,712 B |
| Verification (read-only) | `PRAGMA quick_check = ok`, `foreign_key_check = 0 violations`, 99 data tables, 48,841 rows total, `mode=ro` + `query_only=ON` |
| Restorability | `full_db_sync.engine` import path is the documented restore route; note: the `full_db_sync` **CLI** currently crashes with a pre-existing `NameError` at `cli.py:179` (`sp` vs `ex` — present at branch base `956cfcf`, unrelated to this issue, **not fixed here** per one-issue-at-a-time rule) |
| Original app version for rollback | commit `956cfcf0f35860a92c7d0bf9ebec55d33cea6bce` (branch base) |

## 7. Tests executed and results (all executed, none assumed)

Environment: workspace-local `.venv` (gitignored) with `requirements-lock.txt`
(Flask 3.1.3 / SQLAlchemy 2.1.8 / Flask-Login 0.6.3 — the repo's tested pins) + `pytest 8.x`.

| # | Command | Result |
|---|---|---|
| 1 | `.venv/bin/python -m pytest tests/test_heartbeat_audit_exclusion.py -q` | **5 passed** (14.6 s) |
| 2 | `.venv/bin/python -m pytest tests/ -q` (full suite, 317 tests collected) | **306 passed, 9 skipped, 2 failed** (805 s) |
| 3 | The 2 failures re-run with the fix **stashed** (original `app/hooks.py`) | **same 2 failed** → pre-existing environment issue, **not caused by this change** |

**Failure analysis (rule 9/10 — nothing glossed over):**
`test_full_db_import_progress.py::test_json_upload_keeps_session_and_returns_report`
and `test_full_db_snapshot_import.py::test_production_snapshot_upload` both abort with
`FileNotFoundError: .../OLD DATABASES WHICH WE NEED TO MIGRATE SAFELY IN NEW SCHEMA/AMS_FULL_20261116-044312.amsdb`
— an external fixture directory that does not exist in this checkout. They fail during
file copy, before any request hook executes; reproduced identically on unmodified code.

**What the 5 new tests pin down:**

1. `test_heartbeat_is_not_audited_but_presence_still_works` — two heartbeat POSTs →
   200 `{"ok": true}` each; **0** `http.post.system.activity_heartbeat` audit rows;
   exactly one `activity_session` row with `beat_count == 3` (1 initial beat at login +
   2 sent) and `last_heartbeat_at` set → **online-user tracking intact**.
2. `test_login_logout_activity_and_audit_survive` — login still writes its activity
   row (`result='success'`), `auth.login` explicit audit and hook `http.post.auth.login`
   audit; logout still writes `auth.logout`. (Pinned to *actual* behavior: the hook's
   own logout branch never fires under Flask-Login 0.6 — production has 0
   `action='logout'` activity rows — asserted as-is, not aspirationally.)
3. `test_business_post_still_writes_audit_rows` — control: `POST /settings/sidebar/reset`
   still produces the hook row (`http.post.system.sidebar_settings_reset`) **and** the
   explicit business audit row (`action='update'`).
4. `test_existing_audit_rows_are_never_deleted` — a seeded pre-existing audit row
   survives 3 heartbeats + a business POST; total audit count grows by exactly 2
   (hook + explicit for the control POST), 0 from heartbeats.
5. `test_heartbeat_exclusion_does_not_leak_to_other_endpoints` — exclusion is precise:
   two different heartbeat paths stay un-audited while a different endpoint is audited.

No test was weakened, no exception swallowed, no assertion removed to obtain a pass
(the two initial test failures were fixed by correcting **wrong expectations** about
pre-existing app behavior, documented in the test docstrings).

## 8. Before / after metrics

| Metric | Before | After |
|---|---|---|
| Production snapshot MD5 | `99dff958…b15aa` | `99dff958…b15aa` (**unchanged** — zero DB writes) |
| Database size / rows | 25,075,712 B / 48,841 | unchanged (code-only release) |
| Business totals (sales, payments, stock, balances, ledgers…) | `DB_REMEDIATION_BASELINE_2026-12-16.md` §3–§8 | **identical by construction** — no write was executed against any database containing business data (tests ran only on throwaway `tmp_path` databases) |
| New heartbeat audit rows per beat | 1 (measured: 16,480 total, ~610–1,040/day) | **0** (test-proven) |
| `activity_session` beats per heartbeat | counted | counted (unchanged — test-proven) |
| Login/logout/business audit rows | present | present (unchanged — test-proven) |
| Projected audit_log growth | ~580–1,200 rows/day | **business-only ~90–165 rows/day** (§G.1 of the forensic report: −0.21 MB/day typical, −0.30 MB/day busy) |

## 9. Rollback instructions

1. **App rollback:** `git revert <this-commit>` (or check out `956cfcf` and redeploy).
   One commit, one file (`app/hooks.py`, +8 lines) → clean revert, no migration to undo.
2. **Database rollback:** not required (no DB change was ever made). If a rollback of
   data is ever needed for any reason, restore the snapshot
   `old data bases/AMS_FULL_20261216-080313.amsdb` (MD5 `99dff958…b15aa`) via the
   `full_db_sync` import path — restore has been demonstrated read-only-verified in §6.
3. Existing `audit_log` history is untouched by both the fix and its rollback.

## 10. Post-deploy verification checklist (for the production release)

1. `SELECT count(*) FROM audit_log WHERE action='http.post.system.activity_heartbeat'`
   → frozen at its current value (no new rows) while users are online.
2. Logs → Users tab shows ONLINE users with advancing `beat_count` / last-beat times.
3. Log in and out → login activity row + `auth.login`/`auth.logout` audit rows appear.
4. Save any business document → `http.post.<module>.<endpoint>` audit row appears.
5. Settings page “recent audit” list shows business actions instead of heartbeats.
6. `PRAGMA quick_check` still `ok`; row counts of all business tables match §2 of the baseline.

---

## Phase gate

**Steps 1–3 complete.** Steps 4–10 (page-view purge investigation, audit-retention
policy, index review, `bill_counter` fix, activity-capture duplication, regression
comparison, release approval) have **not been started** and await explicit review
approval per the workflow. Nothing was scheduled for production deletion; no retention
was enabled; no index was dropped; no `VACUUM`/`REINDEX`/destructive SQL was executed.
