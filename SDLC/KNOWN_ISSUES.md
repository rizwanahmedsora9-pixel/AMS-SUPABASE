# Known Issues (storage/logging investigation)

> Open issues from `DATABASE_STORAGE_AUDIT.md` (provisional IDs ST-01…ST-14).
> Nothing here has been fixed unless the "Status" column says so.
> Written 2026-12-17.

## Open issues

| ID | Severity | Summary | Status |
|---|---|---|---|
| ST-01 | High | Heartbeat POSTs appended generic `audit_log` rows (~1,440/visible tab-day) | **Fixed** (IMP-1) — Phase 5: full suite 448 passed |
| ST-02 | High | Page-view capture wrote permanent buckets by default | **Fixed** (IMP-2, default off) — Phase 5: full suite 448 passed |
| ST-03 | High | Tasker auto-clean can cascade-delete closed-task history from ordinary alarm polls when admin switch is on | **Mitigated** (IMP-3 owner flag; default inert) — Phase 5: tasker suite 40 passed incl. gate test; deployed switch state still unknown |
| ST-04 | High | Live table/index/TOAST sizes, row counts and growth **unknown** (no read-only DB access) | Open — run `tools/storage_report.py` against Supabase |
| ST-05 | High | Deployed triggers unknown; source cannot prove what runs in production | Open — query `information_schema.triggers` live |
| ST-06 | Medium | `activity_capture` page-view SQL used `username IS :u` (SQLite-only) | **Fixed** (null-safe comparison, IMP-5) — Phase 5: SQLite + disposable PostgreSQL tests passed |
| ST-07 | Medium | `presence` mirror/close used `?` placeholders + positional tuples and `visible = 0` | **Fixed** (named binds + Core boolean update, IMP-6) — Phase 5: SQLite + disposable PostgreSQL tests passed |
| ST-08 | Medium | Concurrent page-view select/insert could duplicate minute buckets | **Mitigated** (PostgreSQL advisory lock per natural key, IMP-5) — no DB uniqueness constraint added; Phase 5: PG upsert test passed |
| ST-09 | Medium | `activity_capture.purge` deletes business/security events older than 365 days | **Mitigated** (`purge-logs` now previews by default; deletion needs `--apply` + approval, IMP-7) — Phase 5: preview_purge tested on SQLite + PostgreSQL; `purge()` itself unchanged |
| ST-10 | Medium | Business activity rows duplicate some financial audit content (different purpose; accounting audit remains authoritative) | Open — documented, not removed |
| ST-11 | Medium | Tasker `tasker_cleanup_log` doubles as task-number high-water mark — not disposable even if cleanup stops | Open — keep |
| ST-12 | Low | Client-followup / payment-promise alarm handlers write only on state transitions (verified) — no per-poll write found | Closed (no action) |
| ST-13 | Low | Import/backup job logs are temporary (class E) — cleared with job temp files | Closed (no action) |
| ST-14 | Low | Log readers (`activity_queries`, Logs UI) depend on capture output — capture now default-off | Observed in Phase 5: Logs tabs render fine without views; `logs_selfcheck` 25/25 with capture explicitly enabled. Product decision on whether to re-enable capture in production |

## Environment issues affecting verification

- No production credentials or live Supabase connection in this environment;
  no measurements, no migrations, no data changes performed here.
- Full test suite intentionally deferred: user instructed all phases complete
  **before** testing (see `TEST_RESULTS.md`).
- Earlier exposed service secret (prior sessions) — rotation advised,
  unverified. Never reproduced here.

## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Make page-view and presence SQL PostgreSQL-portable with duplicate-bucket guard; purge-logs previews by default and requires --apply to delete · working branch · DATABASE_STORAGE_AUDIT.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Run full verification phase: 448 tests passed with 0 failures, PG-compat tests on disposable PostgreSQL, logs self-check 25/25; fixed test-side issues and added snapshot skip guards · working branch · TEST_RESULTS.md, KNOWN_ISSUES.md, STORAGE_OPTIMIZATION_PLAN.md, DEVELOPMENT_LOG.md
