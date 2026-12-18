# Logging Policy (AMS ERP)

> Status: **in force for new work** · Written 2026-12-17 · Investigation: `DATABASE_STORAGE_AUDIT.md`

## Purpose

Every write to the database must earn its storage. This policy defines what
may be logged, where, and for how long — so the app stays inside the 500 MB
Supabase budget without weakening financial, business or security history.

## Event classes (from the storage audit)

| Class | Meaning | May write permanent rows? | Retention |
|---|---|---|---|
| **A — Financial** | Accounting audits, cash movements, invoice/payment records | **Yes, always** | Permanent (business record) |
| **B — Business** | Client/material/invoice changes, tasker business events | **Yes** | Business need; purge only with owner approval |
| **C — Security** | Login success/failure, permission changes, dangerous actions | **Yes, always** | Long-lived; never auto-deleted for storage |
| **D — Telemetry** | Page views, heartbeats, presence, technical HTTP audit | **Only if explicitly enabled** | Short (≤30–90 days) and off by default |
| **E — Temporary** | Import/backup job logs, temp files | Session/job lifetime | Cleared after job completes |
| **F — Debug** | Trace/exploratory output | **Never** in production | Not written |

## Hard rules

1. **No heartbeat audit rows.** A successful presence beat
   (`POST /api/activity/heartbeat`) updates its own session row; it must never
   also append a generic `audit_log` row. *(Implemented — `app/hooks.py`.)*
2. **Page-view capture is opt-in.** Minute-bucket page views are written only
   when `AMS_CAPTURE_PAGE_VIEWS=1` (or `ACTIVITY_PAGE_VIEW_LOGGING=True`) is
   set. Default is off. *(Implemented — `app/hooks.py`.)*
3. **No per-check monitoring rows.** Database-size/growth monitoring runs
   read-only on demand (`tools/storage_report.py`) and stores snapshots in a
   local JSON file, never as permanent database events.
4. **Business and financial history is never removed for storage savings.**
   `activity_event` business rows and `accounting_audit` rows are distinct:
   the accounting audit is transactional and authoritative; activity rows are
   the human-readable trail. Neither is deleted by telemetry policies.
5. **No automatic historical deletion.** Age-based purges (including Tasker
   auto-clean) require a verified backup and explicit owner approval.
   Tasker auto-clean additionally requires the deployment flag
   `AMS_TASKER_AUTO_CLEAN=1`; without it the sweep is inert
   (`skipped: not_approved`) even if the admin switch is on. *(Implemented —
   `blueprints/tasker/_common.py`.)*
6. **Errors are never silently swallowed in new work.** Existing
   best-effort capture may catch exceptions, but it must log them at a level
   that is visible to operators — not fail requests and not fail silently.
7. **New logging must declare its class (A–F) in code comments or this
   document** before it is merged.

## Retention defaults (existing behavior, unchanged unless noted)

- `activity_event` business/security rows: 365 days (manual purge tools only).
- Page-view buckets: 30 days (only exist when capture is enabled).
- `activity_session`: closed sessions 90 days.
- `audit_log` (generic HTTP/business): kept; reviewed separately.

Purges run only through explicit admin/maintenance commands — never on a
request path, never automatically.

## Review

Any proposal that adds a new permanent write path must answer: class (A–F),
approximate rows/day, bytes/row, retention, and which reader depends on it.
Class D writes need a strong justification and must default off.

## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
