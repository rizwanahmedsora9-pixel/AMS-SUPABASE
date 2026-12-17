# Step 6 — Index Review with Query Plans (2026-12-16)

**Status: review complete — proposal only. NO index was dropped on production.
`DROP INDEX` experiments ran exclusively on a throwaway copy under `/tmp/dbremediation/`.**

Branch: `arena/0e348d20-amsv6` (base `956cfcf0`).
Production DB: `old data bases/AMS_FULL_20261216-080313.amsdb`, 25,075,712 B,
MD5 `99dff95829946f48767934cd786b15aa` — re-verified unchanged.

---

## 1. Inventory (measured on the read-only snapshot)

| Metric | Value |
|---|---|
| Index objects (dbstat join sqlite_master, type=index) | 484 |
| User indexes (explicit SQL) / implicit auto-indexes | 472 / 12 |
| **Total index bytes** | **11,894,784 B = 11.34 MiB ≈ 45 % of the 24 MiB file** |
| Indexes larger than 1 page | 104 |
| Indexes exactly 1 page (empty) | 380 (1.56 MiB) |

Largest index consumers:

| Index | Bytes |
|---|---:|
| audit_log.sqlite_autoindex_audit_log_1 (PK) | 987,136 |
| audit_log.ix_audit_log_timestamp | 774,144 |
| activity_event.ix_activity_event_user_time | 765,952 |
| activity_event.ix_activity_event_cat_time | 729,088 |
| activity_event.ix_activity_event_occurred_at | 643,072 |
| activity_event.ix_activity_event_sid | 512,000 |
| activity_event.ix_activity_event_session_sid | 512,000 |
| activity_event.ix_activity_event_ip | 397,312 |
| (activity_event indexes ≈ **5.9 MiB total** for a 7.15 MiB table) | |

Context: `activity_event` (7.15 MiB data) + `audit_log` (3.67 MiB data) are ~90 % of
the file; index bytes track row counts, so ISSUE-AMS-DB-001 (heartbeat exclusion)
already stops the largest future index growth.

## 2. Classification method

For every duplicate/redundant pair found by SQL normalization (same table, same
columns), three evidence sources were combined:

1. **EXPLAIN QUERY PLAN** — 64 representative queries covering list pages, lookups,
   filters and the real `purge()` SQL (`activity_capture.py:707`).
2. **Code map** — grep of every candidate index name across `app/`, `models/`,
   `tools/`, `full_db_sync/` (note: `uq_{table}_auto_bill_no` and similar
   f-string-built names are defined in `app/services/schema.py` ensure functions;
   `models/` has almost no `Index()` definitions — most indexes come from
   `app/migrations/*.sql`, which run once and are recorded in `migration_history`).
3. **dbstat sizes**.

Resulting classes:

- **Class A — orphan + plan-unused (37 indexes, ≈1.61 MiB):** not referenced by
  current code (or only by an already-applied one-time migration), covered by an
  equivalent index the planner actually uses. **Prime drop candidates.**
- **Class B — code-paired redundancy (~49 KB):** both sides of the pair are
  created by current code (e.g. `schema.py:1002` creates the plain
  `ix_*_auto_bill_no` while `_ensure_auto_bill_unique_indexes` creates the partial
  `uq_*_auto_bill_no`). Dropping in the DB alone is futile — next boot recreates
  them. Requires a code change first → **ISSUE-AMS-DB-005**.
- **Class C — keep:** planner-used indexes, unique constraints, covering
  composites, and single-column lookups that have plan evidence of their own.

## 3. Class A — per-index table (drop candidates)

| # | Index | Size (B) | Evidence |
|---|---|---:|---|
| 1 | activity_event.ix_activity_event_session_sid | 512,000 | exact dup of ix_…_sid (planner → ix_activity_event_sid, Q5); orphan |
| 2 | activity_event.ix_activity_event_username | 270,336 | prefix of ix_…_user_time (planner → user_time, P7/Q4); orphan |
| 3 | activity_event.ix_activity_event_category | 245,760 | prefix of ix_…_cat_time (planner → cat_time, P9/P1); only in applied migration 0017 |
| 4 | activity_event.ix_activity_event_entity_type | 237,568 | prefix of ix_…_entity (planner → entity, P10/Q7); orphan |
| 5 | activity_event.ix_activity_event_bucket_minute | 237,568 | exact dup of ix_…_bucket (planner → bucket, P5/P6); orphan |
| 6 | activity_session.ix_activity_session_last_heartbeat_at | 4,096 | dup of ix_…_beat (planner → beat, Q13); orphan |
| 7 | activity_session.ix_activity_session_ended_at | 4,096 | dup of ix_…_ended (planner → ended, P3/P4); orphan |
| 8 | activity_session.ix_activity_session_user_id | 4,096 | dup of ix_…_user (planner → user, Q11); orphan |
| 9–12 | delivery_person_payment.ix_…_(allocation_id/date_posted/delivery_person_id/payment_account_id) | 4×4,096 | exact dups of idx_dpp_* (planner → idx_dpp_*, Q23/P33/P34); orphans |
| 13 | account_transaction.ix_account_transaction_entry_seq | 12,288 | dup of idx_… (planner → idx_, Q22); orphan |
| 14 | account_transaction.ix_account_transaction_grn_id | 12,288 | dup of ix_atx_grn (planner → ix_atx_grn, Q21); orphan |
| 15 | account_transaction.ix_account_transaction_party_type | 12,288 | prefix of ix_atx_party (planner → ix_atx_party even for type-only, P11); orphan |
| 16 | account_transaction.ix_account_transaction_idempotency_key | 12,288 | plain dup of uq_… (planner → uq_, P12/P32); orphan |
| 17 | direct_sale.ix_direct_sale_entry_seq | 16,384 | dup of idx_… (planner → idx_, P14); orphan |
| 18 | pending_bill.ix_pending_bill_entry_seq | 12,288 | dup of idx_… (planner → idx_, Q29); orphan |
| 19–23 | booking/grn/payment/material_return/supplier_payment .ix_*_entry_seq | 5×4,096 | dup of idx_… (planner → idx_, P13/P15–P18); orphans |
| 24–26 | grn_charge.ix_…_(grn_id/recipient_party_id/recipient_type) | 3×4,096 | exact dups of ix_grn_charge_grn / _party / _recipient (planner → short names, P30/P31/R1); orphans |
| 27–30 | cement_conversion.ix_…_(reversal_entry/source_entry/dest_material/dest_entry) | 4×4,096 | dups of short-name pair (planner → short, P25–P27/R6); orphans |
| 31 | cement_conversion.ix_cement_conversion_idempotency | 4,096 | plain dup of UNIQUE ix_…_idempotency_key (planner → unique, Q30); only in applied migration 0018 |
| 32–36 | supplier_payment.ix_…_(recipient_party_id/recipient_type/payment_kind/grn_charge_id/grn_id) | 5×4,096 | dups of ix_sp_* (planner → ix_sp_*, P19/P20/R3–R5); orphans |
| 37 | stock_adjustment.ix_stock_adjustment_adjustment_date | 4,096 | dup of ix_stock_adjustment_date (planner → short, P29); orphan |
| | **Total (dbstat)** | **≈1,687,552 (1.61 MiB)** | |

**Class B (code change required first — ISSUE-AMS-DB-005, not executable as a
DB-only drop):** plain `ix_*_auto_bill_no` × 6 + `ix_grn_manual_bill_no`
(all created by `schema.py:1002` list; planner prefers them for lookups but the
partial `uq_*` uniques cover the same equality lookups) ≈ 49 KB; plus a semantic
review of `uq_account_tx_daydiff_key` (single-column unique duplicating
`uq_account_transaction_idempotency_key` — both code-defined, keep until reviewed).

**Explicitly kept (Class C highlights, each with plan evidence):** all
`idx_*_entry_seq` (migration 0016, planner-preferred), `idx_dpp_*` (schema.py),
`ix_atx_grn`/`ix_atx_party` (0003), `ix_activity_event_occurred_at`,
`ix_activity_event_cat_time`, `ix_activity_event_user_time`,
`ix_activity_event_entity`, `ix_activity_event_sid` (0017), all `ix_sp_*`,
`ix_stock_adjustment_date`, `ix_loan_movement_loan_party_id` **and**
`ix_loan_movement_party_date` (both used: P28 without ORDER BY vs Q26 with),
`ix_activity_event_entity_id/request_id/result/ip/action/module` (each chosen for
its own column, R7/R8/R9/P36–P38), all unique constraints, and the PK autoindexes.

## 4. Experiment (throwaway copy only — the mandate's "query plans before any drop")

On `/tmp/dbremediation/index_experiment.db` (MD5-identical copy of the snapshot):

1. Captured EXPLAIN QUERY PLAN for **64 representative queries** (includes the
   three real `purge()` DELETE statements).
2. Dropped all **37 Class-A indexes** — 37 succeeded, 0 failed.
3. Re-ran all 64 plans.

| Check | Result |
|---|---|
| Query plans changed | **0 of 64** |
| `PRAGMA quick_check` | ok → ok |
| Business totals (all tables rows, audit 19,724, activity 16,307, sessions 25, atx 567, direct_sale 963, entry 2,080) | **identical** |
| User indexes | 472 → 435 |
| Freelist pages | 41 → 412 (+371 pages ≈ 1.45 MiB freed into freelist) |
| File size | unchanged (25,075,712 B — `auto_vacuum=NONE`) |
| Production MD5 | unchanged |

Interpretation: the dropped indexes are provably dead weight — no representative
query changes its plan, no data changes, integrity intact. Bytes return to the
file only after a future, separately approved VACUUM (mandate rule 4/5).

## 5. Growth impact

- **Write amplification:** every `activity_event` insert maintains ~24 index
  entries; Class A removes 5 of them (≈1.47 MiB of index maintenance per full
  table rewrite). Every `audit_log`/`direct_sale`/etc. insert similarly loses
  1–4 dead entries.
- **Steady-state size:** after ISSUE-AMS-DB-001, audit/activity rows stop growing
  from heartbeats; removing dead indexes caps the per-row index overhead.
- No business query gets slower (plans unchanged); planner-used indexes are
  untouched.

## 6. Proposed execution path (requires separate approval — nothing done now)

- **ISSUE-AMS-DB-005 (proposed):** execute Class-A drops on production as a
  release: verified backup first (rule 5), `DROP INDEX` list exactly as §3,
  quick_check + plan spot-check + business-total comparison (§4 method), rollback
  = recreate indexes from saved `sqlite_master` SQL (captured at backup time).
  Class-B items first need the `schema.py:1002` code change with its own tests.
- **ISSUE-AMS-DB-004 (opened, deferred):** class-aware audit retention (Step-5
  Policy A) — stays default-off until reviewed.
- **ISSUE-AMS-DB-003: fixed** this session (commit `a45b3aa`).

## 7. Decisions recorded this session (user delegated: "leave it up to you")

1. **Purge scheduling:** no cron/automation added. `tools/maintenance.py
   purge-logs` with defaults (365/30/90) is verified safe (0 rows deleted on
   today's data) and may be run manually; automatic scheduling is deferred to the
   Step-10 deployment runbook and needs explicit sign-off then (page-view
   deletion in production = mandate rule 3).
2. **ISSUE-AMS-DB-003:** fixed (commit `a45b3aa`).
3. **ISSUE-AMS-DB-004:** recorded as opened, implementation deferred until after
   mandate Steps 6–10.

---
*Prepared under mandate: index review per-index with query plans BEFORE any drop;
business-data preservation has absolute priority over size reduction.*
