# Test Results (storage/logging work)

> Testing phase executed 2026-12-17 (user instruction: finish all phases,
> then test). Live Supabase verification remains a separate, pending step.
> No test is claimed as passed unless it appears in the results table below.

## Executed results (2026-12-17, testing phase)

Environment: fresh `.venv` (requirements.txt + pytest + pgserver), SQLite
test fixtures and disposable local PostgreSQL via pgserver. No live Supabase.

Static checks also re-run at finalization: `py_compile` on all changed Python
files, `git diff --check`, `check_docs.sh` (32 docs, 9 ADRs, 6 templates) —
all pass.

| Run | Result |
|---|---|
| **Full suite** `pytest tests/ -q` | **448 passed, 14 skipped, 4 subtests passed, 0 failed** (16m25s) |
| New: `tests/test_logging_storage_policy.py` + `tests/test_storage_phase2_compat.py` | 7 passed (2 initial failures fixed: raw-SQL read of unmapped mirror columns, ISO-string vs datetime compare) |
| `tests/test_tasker.py` after owner-gate change | 40 passed (2 tests updated to set `AMS_TASKER_AUTO_CLEAN=1`; new test proves sweep is inert without it) |
| New: `tests/test_postgres_presence_pageview_compat.py` (disposable pgserver) | 3 passed — page-view bucket upsert (null username + named user, advisory-lock path), presence mirror + close, preview_purge all verified on real PostgreSQL |
| `tools/logs_selfcheck.py` (isolated throwaway copy) | **25/25 checks passed**; real database not touched |

### Failures found and fixed during testing

1. `test_mirror_updates_login_session_with_named_binds` — test read
   `activity_state` through the ORM, but migration-0017 columns are raw-SQL
   only; rewritten to a direct SELECT (production code was correct).
2. Same test compared SQLite's stored ISO string with a `datetime`; normalized
   before comparing.
3. Two Tasker auto-clean tests failed after IMP-3 (they now need the owner
   flag). Updated them to set `AMS_TASKER_AUTO_CLEAN=1` and added
   `test_auto_clean_inert_without_owner_approval_flag` covering the gate.
4. `tools/logs_selfcheck.py` could not boot (pre-existing: normal boots
   require `DATABASE_URL` since the SQLite fallback was removed). Fixed to
   create an explicit TESTING app with a temp database — matches its
   documented "never touches the real database" contract.
5. Two legacy import tests referenced the removed tracked snapshot
   (pre-existing, owner removed the file). Added `skipif` guards with a clear
   reason instead of restoring the sensitive snapshot:
   `test_production_snapshot_upload`, `test_json_upload_keeps_session_and_returns_report`.

### Not run

- `tests/test_payment_promises_siren.js` and `tests/js/*.js` — Node.js is
  unavailable in this environment (pytest does not collect them).
- Live Supabase verification (PRs #13–#15, this branch) — needs the user's
  deployment; still pending.
- Live size/growth measurement (`tools/storage_report.py` against the real
  project) — needs read-only database access.


## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Make page-view and presence SQL PostgreSQL-portable with duplicate-bucket guard; purge-logs previews by default and requires --apply to delete · working branch · DATABASE_STORAGE_AUDIT.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Run full verification phase: 448 tests passed with 0 failures, PG-compat tests on disposable PostgreSQL, logs self-check 25/25; fixed test-side issues and added snapshot skip guards · working branch · TEST_RESULTS.md, KNOWN_ISSUES.md, STORAGE_OPTIMIZATION_PLAN.md, DEVELOPMENT_LOG.md
