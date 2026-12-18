# Storage Optimization Plan (Phase 2 recommendations)

> Status: **recommendations + small implemented safety slices** · 2026-12-17
> Investigation: `DATABASE_STORAGE_AUDIT.md` · Policy: `LOGGING_POLICY.md`
>
> ⚠️ Live Supabase sizes, index/trigger inventory and real growth rates are
> **not yet measured** (no read-only database access in this environment).
> Every byte figure below that is not marked "measured" is unknown.

## Phase status

| Phase | Content | Status |
|---|---|---|
| 1 | Static investigation of all logging/write paths | **Done** (source-level; live DB checks pending) |
| 2 | Rank recommendations by savings/risk | **Done** (this document; savings unmeasured) |
| 3 | Implement small reversible safe slices | **Done (4 slices, this branch)** — see below |
| 4 | Monitoring without permanent events | **Done (read-only tool)** — run needs live DB |
| 5 | Full functional/financial testing | **Done 2026-12-17**: full suite 448 passed / 0 failed, tasker 40, PG-compat 3 (pgserver), logs self-check 25/25 — see `TEST_RESULTS.md` (live Supabase still pending) |

## Implemented in this branch (small, reversible)

| ID | Change | Files | Reversibility |
|---|---|---|---|
| IMP-1 | Successful heartbeat POSTs no longer write a generic `audit_log` row (session row already updated) | `app/hooks.py` | One condition removal |
| IMP-2 | Page-view capture default **off**; opt-in via `AMS_CAPTURE_PAGE_VIEWS=1` | `app/hooks.py` | Set env var to restore |
| IMP-3 | Tasker auto-clean requires owner flag `AMS_TASKER_AUTO_CLEAN=1` in addition to the admin switch; UI shows approval state | `blueprints/tasker/_common.py`, `blueprints/tasker/api.py`, `templates/tasker.html`, `static/tasker.js` | Remove env check |
| IMP-4 | Read-only storage report tool (PG sizes, top tables, biggest indexes, local JSON snapshots for growth diff; `SET TRANSACTION READ ONLY`) | `tools/storage_report.py` | Delete tool |
| IMP-5 | Page-view bucket SQL made PostgreSQL-portable (null-safe username match) + advisory lock against duplicate minute buckets | `app/services/activity_capture.py` | Revert two blocks |
| IMP-6 | Presence mirror/close made portable (named binds; Core boolean update instead of `?`/`visible = 0`) | `app/services/presence.py` | Revert two functions |
| IMP-7 | `purge-logs` previews by default (`would_remove` counts); deletion requires `--apply` | `tools/maintenance.py` | Remove the flag branch |
| IMP-8 | New `preview_purge()` read-only counter; logs self-check explicitly enables opt-in page views in its throwaway copy | `app/services/activity_capture.py`, `tools/logs_selfcheck.py` | Delete/undo |

No database rows, tables, columns or schemas were changed. No data deleted.

## Ranked recommendations (pending live measurement before executing)

### R1 — High value, low risk (implemented or ready)
1. **IMP-1/IMP-2**: remove per-minute/per-tab technical writes (heartbeat
   audit, page views) from the default path. Expected to eliminate the two
   largest *write-rate* contributors (≈1,440 heartbeat audits per visible
   tab-day before throttling, plus view buckets per path per user per 45 s).
   **Actual byte savings: unknown until measured.**
2. **IMP-3**: guarantee no automatic historical deletion of closed Tasker
   tasks while investigation/backup posture is unconfirmed.

### R2 — High value, needs live data first
3. **Measure** heap/index/TOAST sizes and 30-day growth with
   `tools/storage_report.py --save snapshot.json` against the real Supabase
   project, then re-rank. No cleanup of any kind before this step.
4. **Session touch audit**: `_touch_concurrent_login_session` runs on every
   request (throttled to 300 s per session) — verify actual write rate on
   PostgreSQL before changing anything.
5. **Duplicate activity rows**: confirm whether concurrent page-view
   select/insert can duplicate minute buckets on PostgreSQL (capture now
   off by default, so impact is conditional on re-enabling).

### R3 — Needs compatibility verification before any enablement
6. ~~PostgreSQL-incompatible capture SQL~~ — **fixed** (IMP-5/IMP-6): null-safe
   username match, named binds, portable boolean update. Still pending
   Phase 5 tests (including an isolated PostgreSQL run) before capture is
   recommended for re-enabling in production.
7. **Deployed triggers/indexes unknown**: read
   `information_schema.triggers` / `pg_indexes` during the live phase;
   source code cannot prove what is deployed.

### R4 — Explicitly rejected / out of scope
- Deleting business/financial/security history for storage savings.
- TRUNCATE/CASCADE shortcuts, dropping tables/columns, widening/removing
  constraints to save space.
- Storing monitoring results as permanent database events.
- Any cleanup without verified backup + explicit owner approval.

## Decision gate for any future cleanup

1. Live snapshot saved (`storage_report.py --save`) and attached to this plan.
2. Owner reviews exact row counts/bytes to be freed and approves in writing.
3. Verified backup taken and restore-checked.
4. Cleanup runs in one transaction with post-verification counts.
5. Entry appended to `DATABASE_CLEANUP_HISTORY.md`.

## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Make page-view and presence SQL PostgreSQL-portable with duplicate-bucket guard; purge-logs previews by default and requires --apply to delete · working branch · DATABASE_STORAGE_AUDIT.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Run full verification phase: 448 tests passed with 0 failures, PG-compat tests on disposable PostgreSQL, logs self-check 25/25; fixed test-side issues and added snapshot skip guards · working branch · TEST_RESULTS.md, KNOWN_ISSUES.md, STORAGE_OPTIMIZATION_PLAN.md, DEVELOPMENT_LOG.md
