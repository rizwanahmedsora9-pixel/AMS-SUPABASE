# DB growth report — why the deploy reached 23 MB of `*.db` files in days

Date: 2026-12-16.  Production: PythonAnywhere free tier (`DEPLOY_PA.md`),
SQLite `ahmed_cement_v44_fresh.db` in `instance/`, journal mode `DELETE`.

## TL;DR

The database itself was not storing business data too fast — **96% of every
row written was audit noise from the presence heartbeat** (one `audit_log` row
per visible browser tab per 60 seconds), and **no retention ever ran**.  On top
of that, every deploy/import leaves a **full copy of the database** in
`instance/`, and purged pages are never returned to the filesystem.  All four
are fixed in this change set (see "Fixes" below).

## How it was measured

A fresh database was booted through the real Flask request stack (every hook
and ORM listener active) and driven with one realistic shop-day workload for
three days — 2 visible tabs × 8 h (960 heartbeat POSTs/day), 200 page views,
40 business POSTs, 4 logins — then broken down per table with SQLite's
`dbstat`:

```
=== BEFORE the fix (3 simulated days) ===
main.db          1,343,488 B  ->  3,026,944 B      (+1.68 MB, ~300 KB/day steady-state)
audit_log        3,008 rows   <-  2,880 rows (95.7%) were
                                 http.post.system.activity_heartbeat
audit_log + 3 indexes = 860,160 B of the growth   (~286 B/row all-in;
                                 the table's primary key is a 36-char UUID)

=== AFTER the fix (identical workload) ===
main.db          1,347,584 B  ->  2,215,936 B      (day2->day3: +4 KB)
audit_log        128 rows     (business actions + logins only, zero heartbeats)
```

## Where 23 MB comes from on a real deploy

| # | Source | Growth | Why |
|---|--------|--------|-----|
| 1 | `audit_log` heartbeat rows | **~0.4–0.6 MB/day** at 2 open tabs | `app/hooks.py::_stamp_actor_on_crud` logged **every** mutating request — including the presence heartbeat POST that `layout.html` sends every 60 s per visible tab.  One tab alone writes 1,440 rows/day. |
| 2 | No retention ran | unbounded | `AMS_AUDIT_RETENTION_DAYS` defaulted to off; the purge CLI (`tools/maintenance.py purge-logs`) crashed with `NameError: os` before any command ran; nothing purged `user_login_session` at all. |
| 3 | Full-DB copies in the deploy folder | **+1 full DB per deploy/import** | `DEPLOY_PA.md` §6 tells the operator to take `instance/backup-$(date).db` before every rollback point; every full-DB import writes `instance/migration/pre_full_db_import_*.db`; the daily backup keeps `backups/db/ams_db_*.db`.  Each copy carries the whole database — a 5 MB DB and 3 deploys is 15+ MB of "db files" on top of the live one. |
| 4 | Freed pages never returned | file never shrinks | SQLite keeps purged pages in the file; without `VACUUM` a database that once held 20 MB of log rows still occupies 20 MB after they are deleted. |

A fresh v44 schema alone is ~1.3 MB (536 schema objects + seed rows), so
23 MB ≈ baseline + a few days of heartbeat noise + 2–4 full-DB copies.

## Fixes in this change set

1. **Heartbeat no longer writes `audit_log`** (`app/hooks.py`).  Pure telemetry
   endpoints are listed in `_TELEMETRY_EXEMPT_ENDPOINTS`; the heartbeat's real
   record is the `activity_session` upsert in `app/services/presence.py`.
   Business POSTs still write exactly one audit row each.
2. **Retention runs at boot, no cron needed** (`app/services/schema.py`):
   * `audit_log` — default **365 days** (`AMS_AUDIT_RETENTION_DAYS`; set `0`
     to keep everything forever, the old behaviour);
   * `activity_event` — view rows 30 days (`AMS_LOG_VIEW_RETENTION_DAYS`),
     other rows 365 days (`AMS_LOG_RETENTION_DAYS`);
   * `activity_session` and **`user_login_session`** ended rows — 90 days
     (`AMS_LOG_SESSION_RETENTION_DAYS`).
   A PythonAnywhere reload happens on every deploy, so this is applied often.
3. **`tools/maintenance.py` fixed and extended**:
   * `purge-logs` works again (it used to die on `NameError: os`) and also
     bounds `user_login_session`;
   * new `cleanup-db-copies [--keep N] [--apply]` — dry-run by default; keeps
     the newest N `instance/backup-*.db` and
     `instance/migration/pre_full_db_import_*.db`, never touches the live DB
     or `backups/db/` (which has its own retention);
   * new `vacuum` — reclaims purged pages (run in quiet hours).
4. **Regression tests** — `tests/test_db_growth_guard.py` pins all of the
   above (heartbeat writes zero audit rows, real POSTs still audited, boot
   retention prunes, copies cleanup keeps the newest, vacuum runs).

## Operating the fixed system

Nothing to configure for the growth fix — the next deploy applies it.  After
deploying, to reclaim the space the old rows already occupy (once, quiet
hours):

    python tools/maintenance.py purge-logs
    python tools/maintenance.py cleanup-db-copies            # dry run first
    python tools/maintenance.py cleanup-db-copies --apply    # then delete
    python tools/maintenance.py vacuum

Optional cron (not required any more, but keeps the file tight between
reloads):

    0 3 * * * cd ~/ams && venv/bin/python tools/maintenance.py purge-logs && venv/bin/python tools/maintenance.py vacuum

## What is NOT the problem

* The tracking database (`ams_tracking.db`, Tasker / Payment Promises /
  Client Follow Up) — separate file, empty growth in the measurement.
* Page views — already aggregated per (user, path, minute) and throttled to
  one write per 45 s per page (`activity_capture.log_page_view`).
* `user_login_session` heartbeats — one UPDATE per session per 5 min.
* The 15-second due-reminder poll — read-only GET.
