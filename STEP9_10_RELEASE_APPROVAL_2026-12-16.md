# Steps 9–10 — Regression vs Baseline + Release Approval Package (2026-12-16)

Branch: `arena/0e348d20-amsv6` (base `956cfcf0`).
**Backup of record (rule 5):** `old data bases/AMS_FULL_20261216-080313.amsdb`
— 25,075,712 B, MD5 `99dff95829946f48767934cd786b15aa`
(read-only verified: `quick_check` ok, 0 FK violations, 48,841 rows via
`full_db_sync verify`; re-hashed after every phase — **unchanged throughout**).

---

## Step 9 — Regression vs baseline (`DB_REMEDIATION_BASELINE_2026-12-16.md`)

Re-measured on the production snapshot (genuine `mode=ro` + `PRAGMA query_only=ON`):

| Metric (baseline) | Baseline | Now | Δ |
|---|---|---|---|
| `direct_sale` non-void count / Σ(amount) | 855 / 7,891,018.25 | 855 / 7,891,018.25 | **0** |
| `payment` non-void count / Σ(amount) | 205 / 16,410,124.42 | 205 / 16,410,124.42 | **0** |
| `audit_log` (of which heartbeat) | 19,724 (16,480) | 19,724 (16,480) | **0** |
| `activity_event` (of which view) | 16,307 (6,494) | 16,307 (6,494) | **0** |
| `bill_counter` rows | 1,416 | 1,416 | **0** |
| `accounting_audit_log` | 416 | 416 | **0** |
| total rows / pages | 48,849 / 6,122 | 48,849 / 6,122 | **0** |
| `PRAGMA quick_check` / FK | ok / 0 | ok / 0 | — |
| snapshot MD5 | `99dff958…` | `99dff958…` | **unchanged** |

No production data was modified at any point — every destructive experiment ran
on throwaway copies under `/tmp/dbremediation/`.

### Test results recorded (executed, never assumed)

| Run | Result |
|---|---|
| `tests/test_heartbeat_audit_exclusion.py` (ISSUE-001) | **5 passed** (14.62 s) |
| `tests/test_bill_counter_concurrency.py` (ISSUE-006) | **4 passed** |
| `tests/test_activity_coalesce.py` (ISSUE-007) | **4 passed** |
| Full suite after ISSUE-001 | 306 passed, 9 skipped, 2 failed — both proven pre-existing via `git stash` on unmodified code (missing external fixture `AMS_FULL_20261116-044312.amsdb`) |
| Full suite after ISSUE-002 | 306 passed, 9 skipped, 2 failed (same 2) |
| Full suite after ISSUE-003 | 306 passed, 9 skipped, 2 failed (same 2) |
| Full suite after ISSUE-006 | **310 passed**, 9 skipped, 2 failed (same 2) |
| Full suite after ISSUE-007 | 314 passed, 9 skipped, 2 failed (same 2, 13:39) |
| `tests/test_audit_retention_safety.py` (ISSUE-004) | **4 passed** |
| Full suite after ISSUE-004 (final) | **318 passed**, 9 skipped, 2 failed (same 2, 15:06) |

---

## Step 10 — Per-change release approval

### ISSUE-AMS-DB-001 — heartbeat excluded from audit hook · severity: High (growth)
- **Root cause:** `app/hooks.py::_stamp_actor_on_crud` wrote an `audit_log` row for every authenticated 2xx/3xx mutating request with no exclusion for the 60 s presence heartbeat → 16,480 rows = 83.6 % of `audit_log` ≈ 4.8 MB.
- **Files/changes:** `app/hooks.py` (+8 lines: early return for endpoint `system.activity_heartbeat` / path `/api/activity/heartbeat`, ISSUE comment) · `tests/test_heartbeat_audit_exclusion.py` (new, 5 tests).
- **DB changes:** none (code-only). **Backup:** snapshot MD5 above.
- **Tests:** 5/5 new; full suite 306/9/2 (2 pre-existing).
- **Before/after:** audit growth 16,480-heartbeat rows → 0 new heartbeat rows; business totals Δ0 (Step 9 table).
- **Rollback:** revert commit `47bd801`. Original app `956cfcf`.
- **Release record:** `FIXES-2026-12-16-heartbeat-audit-exclusion.md`.

### ISSUE-AMS-DB-002 — maintenance CLI `NameError: os` · severity: High (tooling dead)
- **Root cause:** `tools/maintenance.py` used `os.environ` at line 59 without `import os` → the whole CLI (`purge-logs`, `backup-daily`, `status`, …) crashed at parser build; corroborates "no purge ever ran" (freelist 0, day-one rows present).
- **Files/changes:** `tools/maintenance.py` (+`import os`).
- **DB changes:** none. **Tests:** CLI smoke (`--help` × all paths OK), real `purge-logs` on throwaway copy → defaults 365/30/90, **0 rows removed** (matches Step-4 S1); full suite 306/9/2.
- **Rollback:** revert commit `5a54502`.

### ISSUE-AMS-DB-003 — full_db_sync CLI `NameError: sp` · severity: High (tooling dead)
- **Root cause:** `full_db_sync/cli.py:179` `sp.add_argument` — no `sp` exists → every subcommand (export/verify/clean/import/backup) crashed before argparse ran.
- **Files/changes:** `full_db_sync/cli.py` (`sp` → `ex`, the export subparser that `_cmd_export` reads).
- **DB changes:** none. **Tests:** all 5 `--help` OK; real read-only `verify` of the snapshot (48,841 rows, 0 FK); real `export` → 25,075,712 B snapshot; full suite 306/9/2.
- **Rollback:** revert commit `a45b3aa`.

### ISSUE-AMS-DB-006 — bill_counter concurrency + row bloat · severity: Critical (bill-number correctness)
- **Reproduction (before fix):** accounts read-then-write allocator under 8×10 concurrency → **67/80 duplicate bill numbers** (`SB-SL-1973` issued 8×); atomic path unique but **+1 counter row per allocation** (no UNIQUE → `INSERT OR IGNORE` never ignored; every `UPDATE` rewrote all 972 SL rows). Production held 1,416 rows for 8 namespaces.
- **Files/changes:** `blueprints/accounts/extra.py` (shadow → delegation to atomic `app.services.billing.get_next_bill_no`) · `blueprints/accounts/helpers.py` (racy `_get_or_create_bill_counter`/`_max_existing_seq_for_namespace`/`_sync_bill_counter_with_db` removed) · `app/services/schema.py` (`_ensure_bill_counter_single_row()`: collapse to one row/namespace **keeping MAX(count)** + `CREATE UNIQUE INDEX uq_bill_counter_namespace`, idempotent, logged) · `tests/test_bill_counter_concurrency.py` (4 tests).
- **DB changes (at next production boot, automatic):** `bill_counter` 1,416 → 8 rows (counts preserved at max; **no issued bill number touched**); one new unique index. Business tables Δ0.
- **Validation on copy (production path):** quick_check ok; max issued bills unchanged; both race stresses → 0 duplicates, +0 rows/160 allocations. Tests 4/4; full suite 310/9/2.
- **Rollback:** revert commit `cc5422c` (collapsed rows/index remain — correct and harmless).

### ISSUE-AMS-DB-007 — duplicate activity_event rows per entity · severity: Medium (telemetry correctness/growth)
- **Reproduction (before fix):** one Material across 3 flushes in one request → **3 rows** (create + 2 intermediate-state updates); multi-entity control kept 1 row each. Report §G.7: 3 rows/3 µs for one PendingBill edit; 378 excess same-second update rows.
- **Files/changes:** `app/services/activity_capture.py` (`_stage_index()` per-request key `(kind, model, id(obj))`; `_merge_update_entry()` unions changed fields first-before/last-after, recomputes summary; index cleared on commit/rollback) · `tests/test_activity_coalesce.py` (4 tests: coalesce, field-union, **multi-entity preserved**, **cross-request repeats preserved**).
- **DB changes:** none (staging-layer only; future writes only). Same repro after fix: create + **1** update; Client intact. Tests 4/4; full suite 314/9/2.
- **Rollback:** revert commit `95c6800` (code-only).

### Open proposals (NOT implemented — need explicit sign-off)
| ID | What | Status |
|---|---|---|
| ISSUE-AMS-DB-004 | audit retention safety hardening: `_ensure_audit_log_retention` now deletes ONLY the hardcoded technical allow-list (`_AUDIT_TECHNICAL_ACTIONS`); business audit is unreachable through this path at any `AMS_AUDIT_RETENTION_DAYS` value; default stays 0 = disabled | **implemented** (safety hardening; see its own commit + `tests/test_audit_retention_safety.py` 4 passed) |
| ISSUE-AMS-DB-005 | execute the 37 proven-dead index drops (~1.61 MiB; 64/64 plans unchanged) + Class-B `schema.py` code change | proposal, awaiting approval — NOT executed (snapshot stays pristine as backup of record) |
| purge-logs scheduling | defaults 365/30/90 verified 0-row no-op today; manual run safe; cron **declined** under the "safest / zero data loss" ruling — no automated deletion | final decision: manual-only |

## Deployment checklist (when releasing this branch)
1. Create/verify backup → restore-test it (rule 5) — use `full_db_sync verify` (now working).
2. Deploy branch `arena/0e348d20-amsv6`; keep `956cfcf` + matching DB backup for rollback (rule 6).
3. First boot logs expected once: `bill_counter: collapsed 1408 duplicate counter row(s) …`.
4. Verify: `quick_check` ok; Step-9 totals unchanged; no new heartbeat `audit_log` rows; bill numbers strictly increasing; activity feed shows one row per save.
5. Do **not** deploy if any business total changes unexpectedly, a test fails, integrity fails, or backup restoration is undemonstrated (rule: stop conditions).

---
*Prepared under mandate: business-data preservation has absolute priority over
size reduction. Every claim above was executed and recorded; no production
deletion, VACUUM, REINDEX, or DROP INDEX occurred.*
