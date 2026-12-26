---
title: Known Issues and Tech Debt
doc_version: 1.0.35
last_updated: 2026-12-22
owner: UNVERIFIED
status: living
update_triggers: bug/debt found or resolved
---

> CHG-0085 (2026-12-22) resolved from the login review: suspended-twin
> lockout (active twins tried first), serverless throttle reset (shared
> activity login rows), unbounded PostgreSQL connects (5 s connect /
> 120 s statement timeouts, env-tunable), PostgreSQL transient errors
> not retried in `load_user` (SQLSTATE-aware), redundant
> `password_plain` on PostgreSQL (startup purge + import strip),
> known-default `User@12345` for new accounts (explicit ≥8 required),
> duplicate usernames on PostgreSQL (approved migration 0001). The
> "heartbeat still in logs" report traced to per-minute request-log
> lines (successful polls now silenced) plus pre-fix historical rows
> that are never auto-deleted. Still pending operator action: approve
> migration 0001 in Settings → Online updates after deployment.

> PostgreSQL due-reminder polling failed with a text-backed reminder timestamp. The poll now casts valid date text for comparison; malformed values still require review and live Supabase verification remains pending.

> Settings previously failed when an audit timestamp was returned as text. It now displays ISO strings and datetime objects; live Supabase verification is pending.

> SQLite-to-Online import is not implemented. The new target comparison is partial, does not check ID conflicts or all types/constraints, and is not approval to import. Replace mode should import backup user accounts when implemented.


> A reported online reset failed immediately on a tracking table lock. The reset now waits briefly for transient locks; the fix still needs verification against the user’s Supabase project and persistent contention will block it.

> Online updates use an empty reviewed manifest; arbitrary schema drift detection and automatic baselining are not implemented. Live Supabase permissions and migration behavior remain unverified. Existing app versions and external writers must be stopped before an update.

> The previous unconditional Admin-name block prevented creation when the account was absent; corrected with existing-admin authorization and an explicit password. PostgreSQL live verification remains pending.

> A user reported missing accounts after online reset; the live cause remains unverified. Reset now checks all user rows against a transaction-local snapshot before commit.

> PostgreSQL selective reset is not implemented. Full reset is enabled, uses a single transaction and has local disposable PostgreSQL tests, clearing settings, system history and recovery codes as well as business data; actual Supabase schema, permissions, backup/restore and production concurrency remain unverified. Unknown tables prevent reset.

> Slice 2 remains incomplete: financial row locks, startup and local file-route guards, SQLite SQL ports and live dual-bind validation remain blockers.


> The advisory lock only serializes cooperating writers; most financial paths and other SQLite file maintenance routes remain unported. PostgreSQL remains disabled.


> Selected financial views now acquire the cooperative advisory lock; many other financial entry points, startup, maintenance and SQL ports remain blockers to enabling PostgreSQL.


> PostgreSQL startup remains disabled. Mid-flow commits and rollbacks can release advisory locks, and internal/background financial writers, startup and SQLite maintenance paths remain incomplete.


> PostgreSQL financial write coverage, other mid-request commits, startup/tracking, maintenance and SQL ports remain incomplete; the runtime URL guard remains active.


> PostgreSQL bootstrap, remaining financial writer coverage, maintenance guards and SQL ports remain incomplete; advisory marker checks are staged only.


> Financial writers lacking complete guard coverage include booking cancellation, GRN edit/recosting, daily reconciliation, loan movements, dispatch edits, internal rebuild/accounting services and repair/import tools. See docs/migration/POSTGRES_DEPLOYMENT_AUDIT.md.


> Several previously identified financial views and services are now staged with PostgreSQL guards. Other writers, transaction boundaries, startup and maintenance paths still need a complete audit.


> PostgreSQL bootstrap, direct importer, Vercel routing, delivery-specific upload and granular attachment authorization remain unfinished.


> Direct importer and Vercel routing are experimental. PostgreSQL bootstrap, duplicate-driver migration, delivery upload integration and live testing remain incomplete.


> PostgreSQL startup is enabled experimentally but schema parity, data migration, permissions, cross-bind atomicity, complete lock coverage and live integration remain unverified.


> A staging import failed because a source text value exceeded a PostgreSQL varchar limit. The preflight reports length conflicts without revealing values; no automatic truncation or schema widening is performed.


> Bundled source has an audit_log.details value exceeding the draft PostgreSQL varchar(1000). Only the isolated test target was widened. Actual staging requires owner-reviewed schema/data decision; no automatic truncation or widening. Financial totals, full schema parity and Supabase runtime remain unverified.


> The removed historical snapshot remains in existing Git history; assess exposure and any required coordinated credential and data remediation.


> Documentation is grouped by purpose under `docs/`; root runtime and migration commands retain their existing paths. Historical records may refer to earlier locations.


> Requested PostgreSQL append and full replace are NOT implemented. Source preview does not detect target conflicts or prove import compatibility. Safe recovery, concurrency, sequences and large-upload hosting remain unresolved.

# Known Issues & Tech Debt

Append-only. When resolved, move the row to §Resolved (keep the ID; never delete).

## Open

| ID | Sev | Issue | Evidence | Suggested fix |
|----|-----|-------|----------|---------------|
| KI-001 | MED | 2 tests fail: missing fixture `OLD DATABASES …/AMS_FULL_20261116-044312.amsdb` (the provided 2026-12-16 snapshot is a different fixture) | suite runs 2026-12-10 and 2026-12-16 | restore fixture or re-point tests (BL-002) |
| KI-002 | MED | Booking FIFO exact-rate display not wired; status API picks latest rate w/o deterministic tie-break | `BOOKING_FIFO…PLAN.md` §2 | ship plan phases |
| KI-003 | LOW | `app/services/wipe.py:364` TODO — further ledger consistency fixes | code comment | extend wipe rebuild registry |
| KI-004 | MED | God-modules: `profit_loss.py` 3850 l, `cash.py` blueprint 1969 l, `_client_financial_ledger.py` 1480 l, `constants.py` 635 l | `wc -l` | incremental extraction (refactor safely, P3) |
| KI-005 | MED | `user.password_plain` column retained; redundant values now purged on PostgreSQL startup and stripped at import (CHG-0085), plaintext-only rows kept for first-sign-in upgrade | `models/core.py:57`, `schema.py:878`, `startup_database_check.py` | backfill purge + drop column |
| KI-006 | LOW | `tests/run_all.py` + `tests/README.md` referenced by `LOCAL_RUN.md` but absent | file listing | restore or fix docs |
| KI-007 | LOW | `tools/urlmap.py` hardcodes `/home/user/AMS` sys.path | `tools/_urlmap.py:2` | make path-relative |
| KI-008 | LOW | 7 skipped tests — reasons not documented in suite output | run log | annotate skip markers |
| KI-009 | MED | No CI; suite must be run by hand | no `.github/` | BL-003 |
| KI-010 | LOW | `module_template` example pack ships enabled=False but still in tree (confusing) | `module_template.py` | move to `docs/examples/` |
| KI-011 | MED | Root has 40+ working docs (FIXES/PLAN/AUDIT) with no index; discovery burden | repo listing | index in 21_ROADMAP or root README |
| KI-012 | LOW | Google OAuth columns unused | `models/core.py:119–124` | confirm intent (Open Q2) |

## Resolved (keep IDs; append resolution note)

| ID | Issue | Resolved |
|----|-------|----------|
| KI-013 | Payment Promises board surfaced HTML login/server responses as JSON parse errors and stayed at Loading | 2026-12-14 — API now returns JSON 401 for unauthenticated calls; frontend safely handles non-JSON responses and replaces stale Loading indicators; CHG-0009 |
| KI-014 | Client Ledger cancellation falsely blocked returned booked quantity because it checked gross active sale allocations | 2026-12-16 — plan now nets booked returns while preserving active sale links; cancellation/revert use exact lot IDs and selection totals; real Mirza snapshot regression added; CHG-0010 |
| KI-015 | Editing account payment transactions reset past transaction timestamps to `00:00:00` (and rewrote today's to `pk_now()`), falsely flipping `accounting_changed` and drifting timestamps from creation time | 2026-12-16 — added `resolve_edited_posted_datetime` across `payments_crud`, `driver_payments`, `grn_payments`, `transactions.edit_account_transaction`, and Client Ledger `Payment` edits; upgraded Accounts payment `/data` endpoints and shared forms to `%Y-%m-%dT%H:%M` / `datetime-local`; regression tests in `tests/test_account_payment_edit_time.py`; CHG-0011 |
| KI-016 | `app/services/entry_seq.py` `before_insert` listener queried `MAX(COALESCE(entry_seq, 0))` before batched SQLAlchemy inserts flushed, stamping duplicate `entry_seq` values on multi-row commits | 2026-12-16 — added per-flush `session.info['_entry_seq_high']` high-water cache (also handling explicit `entry_seq` values and clearing on `before_flush`, `after_flush_postexec`, `after_commit`, `after_rollback`, `after_soft_rollback`); verified by `test_entry_seq_batched_commit_assigns_unique_series` across 7 models; CHG-0013 |

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | 12 issues recorded from study + suite run | AI agent (Arena) | CHG-0001 |
| 2026-12-14 | KI-013 resolved: Payment Promises handles API auth/non-JSON failures without parse errors or stuck loading cards | AI agent (Arena) | CHG-0009 |
| 2026-12-16 | KI-014 resolved: false active-allocation cancellation block | AI agent (Arena) | CHG-0010 |
| 2026-12-16 | KI-015 resolved: account payment edit timestamp drift / `00:00` reset | AI agent (Arena) | CHG-0011 |
| 2026-12-16 | KI-016 logged: `app/services/entry_seq.py` stamps duplicate `entry_seq` on batched multi-row inserts in one commit | AI agent (Arena) | CHG-0012 |
| 2026-12-16 | KI-016 resolved: per-flush `session.info` high-water cache prevents duplicate `entry_seq` in batched inserts | AI agent (Arena) | CHG-0013 |

Bill-counter locking SQL is prepared but not validated on PostgreSQL; alternate paths, bootstrap, cross-bind transactions and financial concurrency remain blockers.

**Update 2026-12-26 (CHG-0086): the bill-counter allocator itself is now validated on a disposable PostgreSQL** — the live failure (SQLSTATE 42P10, `ON CONFLICT (namespace)` against a model-created table with no unique constraint) was reproduced verbatim and fixed: insert-if-absent + per-namespace advisory lock + MAX over legacy duplicates, sequential/concurrent/first-use allocation verified with and without the unique index; model now declares `unique=True` and reviewed migration 0002 adds it to existing databases. The remaining blockers above (bootstrap, cross-bind transactions, broader financial concurrency) are unchanged. **Update 2026-12-26 (CHG-0087):** the alternate legacy accounts allocator path is also resolved — `blueprints/accounts/extra.py`/`helpers.py` now delegate to the central allocator (verified: all entry-section namespaces allocate on a model-built PostgreSQL with the unique index dropped; delivery-person auto-create and entry_seq stamping are advisory-lock serialized, and entry_seq now installs in the PostgreSQL factory).

| 2026-12-17 | Prepare bill-counter locking; retain PostgreSQL guard | AI agent (Arena) | CHG-0020 |

| 2026-12-17 | Prepare dual-bind config and fail-closed financial lock guard | AI agent (Arena) | CHG-0021 |

| 2026-12-17 | PostgreSQL advisory lock and selected backup route guards | AI agent (Arena) | CHG-0022 |

| 2026-12-17 | Stage PostgreSQL financial lock on selected views | AI agent (Arena) | CHG-0023 |

| 2026-12-17 | Extend staged view locks and audit transaction boundaries | AI agent (Arena) | CHG-0024 |

| 2026-12-17 | Prepare cash-flow and reconciliation transaction safety | AI agent (Arena) | CHG-0025 |

| 2026-12-17 | Block config guard bypass and stage service lock checks | AI agent (Arena) | CHG-0026 |

| 2026-12-17 | Stage PostgreSQL driver upsert and selected maintenance guards | AI agent (Arena) | CHG-0027 |

| 2026-12-17 | Stage named financial guards and SQLite heartbeat check | AI agent (Arena) | CHG-0028 |

| 2026-12-17 | Wire shared photo Storage and signed redirect | AI agent (Arena) | CHG-0029 |

| 2026-12-17 | Prepare experimental direct importer and Vercel routing | AI agent (Arena) | CHG-0030 |

| 2026-12-17 | Enable experimental PostgreSQL bootstrap and delivery photo endpoint | AI agent (Arena) | CHG-0031 |

| 2026-12-17 | Add read-only target preflight | AI agent (Arena) | CHG-0032 |

| 2026-12-17 | Guided staging migration and local PostgreSQL testing | AI agent (Arena) | CHG-0033 |

| 2026-12-17 | Remove historical snapshot and audit reports | AI agent (Arena) | CHG-0034 |

| 2026-12-17 | Organize documentation by purpose | AI agent (Arena) | CHG-0036 |

| 2026-12-17 | Add read-only SQLite backup preview | AI agent (Arena) | CHG-0038 |
