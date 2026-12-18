# Database Cleanup History

> **No database cleanup has been performed in this investigation.**
> This file exists so every future cleanup has one append-only home.
> Written 2026-12-17.

## Ground rules (from the master prompt)

- No table/column drops, no business-record deletion for storage savings, no
  TRUNCATE/CASCADE shortcuts.
- Every cleanup requires: live snapshot → written owner approval → verified
  backup → single transaction → post-verification counts → entry here.
- Financial, security and important business history is never cleaned for
  storage.

## Log (append-only)

| Date | Scope | Rows/bytes freed | Backup ref | Approved by | Verified | Notes |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | No cleanup executed as of 2026-12-17. |

## Related safety change (not a cleanup)

- 2026-12-17 · Tasker automatic age-sweep now requires the deployment flag
  `AMS_TASKER_AUTO_CLEAN=1` in addition to the admin switch; without it the
  sweep returns `skipped: not_approved` and deletes nothing. This *prevents*
  automatic historical deletion — it does not delete anything itself.
  (IMP-3, this branch.)

## Pending decisions

- Whether Tasker auto-clean should remain available at all (owner decision,
  after checking the deployed `tracking.tasker_setting` row).
- Any retention tuning for `activity_event` — requires live size data first.

## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
