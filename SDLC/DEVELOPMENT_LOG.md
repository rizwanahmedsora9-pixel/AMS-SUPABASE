# Development Log (storage optimization effort)

> Append-only narrative log for the database-storage task. Dates are UTC.

## 2026-12-17 — Phase 1 investigation

- Explored the repository (873 files) for all logging/write paths: hooks,
  activity capture, presence/sessions, audit utils, Tasker, heartbeats,
  triggers, polling, maintenance tools.
- Produced `DATABASE_STORAGE_AUDIT.md` with provisional issue IDs
  ST-01–ST-14, a 140-site static helper-call index, classifications A–F and
  a ranked recommendation list.
- **No live database access** — all findings are source-level; sizes, growth,
  deployed triggers and real savings are marked unknown.
- No application code or data changed in this step.

## 2026-12-17 — Phase 2/3 (recommendations + safe slices)

User instructed: complete all phases first; testing comes afterwards.

Implemented four small reversible slices (details in
`STORAGE_OPTIMIZATION_PLAN.md`):

1. **IMP-1** — `app/hooks.py`: successful `POST /api/activity/heartbeat`
   no longer writes a generic `audit_log` row (the presence session row is
   already updated by the route).
2. **IMP-2** — `app/hooks.py`: page-view capture is now **off by default**;
   opt in with `AMS_CAPTURE_PAGE_VIEWS=1`.
3. **IMP-3** — Tasker auto-clean now requires owner flag
   `AMS_TASKER_AUTO_CLEAN=1` in addition to the admin switch
   (`blueprints/tasker/_common.py`), with approval state surfaced in the
   Tasker settings UI (`api.py`, template, JS).
4. **IMP-4** — new read-only `tools/storage_report.py` (PG sizes/top tables/
   largest indexes, local JSON snapshots and growth diff; server-side
   `SET TRANSACTION READ ONLY`; no rows ever written).

Added `tests/test_logging_storage_policy.py` (written, **not executed** —
testing deferred per user instruction).

Wrote/updated: `LOGGING_POLICY.md`, `STORAGE_OPTIMIZATION_PLAN.md`,
`KNOWN_ISSUES.md`, `DATABASE_CLEANUP_HISTORY.md`, `TEST_RESULTS.md`,
this log, `DATABASE_STORAGE_AUDIT.md`, `10_CHANGELOG.md` and the
loop-cycle changelog/ledger.

**No database schema or data changes. No cleanup. No production connection.**

## 2026-12-17 — continued implementation ("implement all")

Second implementation slice, still no schema/data changes and no live DB:

1. **IMP-5** — `app/services/activity_capture.py`: page-view bucket SQL is now
   PostgreSQL-portable (null-safe `username` comparison replaces SQLite-only
   `username IS :u`) and takes `pg_advisory_xact_lock(hashtext(...))` per
   (minute, user, path) natural key on PostgreSQL so concurrent tabs cannot
   create duplicate minute buckets.
2. **IMP-6** — `app/services/presence.py`: `_mirror_to_login_session` rewritten
   with named binds (the old `?` form never compiled on psycopg2 and was
   swallowed at debug); `close_presence` now uses a SQLAlchemy Core update with
   a real boolean (`visible = False` instead of `visible = 0`, which breaks
   against a PG boolean column).
3. **IMP-7** — `tools/maintenance.py purge-logs` now **previews by default**
   (`would_remove` counts, zero deletes) and only deletes with explicit
   `--apply` (owner approval + verified backup first).
4. **IMP-8** — new read-only `preview_purge()` in activity capture;
   `tools/logs_selfcheck.py` explicitly sets `AMS_CAPTURE_PAGE_VIEWS=1` inside
   its throwaway copy so the self-check still exercises view capture.

New tests written (NOT executed — testing phase pending):
`tests/test_storage_phase2_compat.py` (close/mirror/upsert/preview).

Docs updated: env map (new `AMS_CAPTURE_PAGE_VIEWS`, `AMS_TASKER_AUTO_CLEAN`,
retention vars), LOGS_REDESIGN retention section, known issues, plan,
test results, changelogs.

## 2026-12-17 — Phase 5 testing + finalization

- Installed a fresh `.venv` (requirements + pytest + pgserver).
- Full suite: **448 passed, 14 skipped, 4 subtests, 0 failed** (16m25s).
- New focused suites: logging policy 4/4, storage compat 3/3, tasker 40/40
  (incl. new owner-gate test), disposable-PostgreSQL compat 3/3.
- `tools/logs_selfcheck.py`: 25/25 in its isolated copy (also fixed it to
  boot an explicit TESTING temp DB since normal boots need DATABASE_URL).
- Fixed during testing: two test-side issues (unmapped migration columns,
  ISO-string compare), tasker tests updated for the owner gate, and `skipif`
  guards on the two legacy tests that reference the removed snapshot file
  (snapshot NOT restored).
- Node.js unavailable → JS tests not run (noted in TEST_RESULTS).
- Docs, changelogs (CHG-0057) and static checks updated; work committed and
  opened as a PR.

## Next

- Live read-only measurement with `tools/storage_report.py` when access is
  available; then re-rank recommendations with real numbers.
- Live Supabase verification of this branch (and PRs #13–#15) on deployment.
- Owner decision on deployed Tasker auto-clean switch state and whether
  auto-clean stays available at all (requires `AMS_TASKER_AUTO_CLEAN=1`).

## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Make page-view and presence SQL PostgreSQL-portable with duplicate-bucket guard; purge-logs previews by default and requires --apply to delete · working branch · DATABASE_STORAGE_AUDIT.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Run full verification phase: 448 tests passed with 0 failures, PG-compat tests on disposable PostgreSQL, logs self-check 25/25; fixed test-side issues and added snapshot skip guards · working branch · TEST_RESULTS.md, KNOWN_ISSUES.md, STORAGE_OPTIMIZATION_PLAN.md, DEVELOPMENT_LOG.md
