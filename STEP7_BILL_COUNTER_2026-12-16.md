# Step 7 — `bill_counter` Concurrency Fix (2026-12-16)

**Status: reproduced → fixed → validated (ISSUE-AMS-DB-006, commit in this branch).
All experiments ran on throwaway copies; production snapshot MD5
`99dff95829946f48767934cd786b15aa` re-verified unchanged.**

Branch: `arena/0e348d20-amsv6` (base `956cfcf0`).

---

## 1. Reproduction (before any fix — mandate order)

Two defects were measured on an MD5-identical copy of the production snapshot,
8 threads × 10 allocations, forced scheduling windows
(`sys.setswitchinterval(1e-6)` + a stall inside pure string formatting to
widen the read→write gap exactly where a preemption would land):

| Path | Result |
|---|---|
| **Racy**: `blueprints.accounts.extra.get_next_bill_no` (read-then-write) | **67 of 80 allocations were duplicates** — `SB-SL-1973` issued 8×, `SB-SL-1974` 8×, … only 13 unique numbers |
| **Atomic**: `app.services.billing.get_next_bill_no` (write-lock-first) | 80/80 unique ✓ **but +80 counter rows for 80 allocations** |

### Root causes

1. **The accounts package carried its own allocator.** `blueprints/accounts/extra.py`
   redefined `get_next_bill_no` with the historical pattern
   (`_get_or_create_bill_counter` → `_sync_bill_counter_with_db` → format →
   `counter.count = current + 1`): the counter is **read before SQLite's write
   lock is taken**, so concurrent requests all read the same `current`.
   `utils/pkg_wire.py::wire_package` then copies that definition into every
   accounts submodule. It scanned only the `Payment` table regardless of
   namespace and had no conflict loop.
2. **No unique constraint on `bill_counter.namespace`.** Table SQL is
   `PRIMARY KEY(id)` + a *non-unique* index. Consequences:
   - the atomic allocator's `INSERT OR IGNORE` **never ignores** → +1 row per
     allocation forever (production: 1,416 rows for 8 namespaces —
     `SL`×972 ≈ one per sale, `CP`×225, `BK`×182);
   - every allocation's `UPDATE … WHERE namespace = ?` rewrote **all** rows of
     that namespace → O(n²) write growth (972 row rewrites per sale at today's volume);
   - the racy query-then-insert path historically created most of the duplicates.

## 2. The fix (one issue, one commit)

| File | Change |
|---|---|
| `blueprints/accounts/extra.py` | racy `get_next_bill_no` replaced by a documented **delegation** to `app.services.billing.get_next_bill_no` (name preserved for the package wire; behaviour atomic) |
| `blueprints/accounts/helpers.py` | removed the racy stack: `_get_or_create_bill_counter`, `_max_existing_seq_for_namespace`, `_sync_bill_counter_with_db` (no other references) |
| `app/services/schema.py` | new `_ensure_bill_counter_single_row()` called from `_bootstrap_database` right after `_ensure_bill_counter_namespace_defaults`: collapses to one row per namespace **keeping MAX(count)** (a counter only moves forward → no issued bill number can ever be reissued), then `CREATE UNIQUE INDEX IF NOT EXISTS uq_bill_counter_namespace` — making `INSERT OR IGNORE` real and each `UPDATE` single-row. Idempotent; loud log on failure (no silent swallow). |
| `tests/test_bill_counter_concurrency.py` | 4 new tests (below) |

**No existing bill number is touched** — only redundant *counter* rows (a
technical table that `full_wipe` itself resets to 1000) are collapsed, always
keeping the maximum count per namespace. Bill-number safety is triple-layered:
counter floors at `max_used + 1`, the `find_bill_conflict` loop, and the
partial unique indexes `uq_*_auto_bill_no` (schema.py `_ensure_auto_bill_unique_indexes`).

## 3. Validation (throwaway copy, production boot path `TESTING=False`)

| Check | Before | After |
|---|---|---|
| `bill_counter` rows | 1,416 (SL×972, CP×225, BK×182, …) | **8** (1 per namespace) |
| max count per namespace | SL 1972, CP 1225, BK 1182, … | **identical** (max kept) |
| `uq_bill_counter_namespace` | absent | present |
| `PRAGMA quick_check` | ok | ok |
| max issued `auto_bill_no` per bill table | — | **unchanged** |
| audit 19,724 / direct_sale 963 / payment 218 / entry 2,080 / atx 567 | identical | identical |
| rows_total | 48,849 | 47,436 = −1,408 deduped counters −5 `tasker_cleanup_log` rows moved by the designed tracking split (present in `ams_tracking.db`) |
| REPRO-1 (accounts path, same 8×10 stress) | 67 duplicates | **0 duplicates** |
| REPRO-2 (atomic path, same stress) | +80 counter rows | **+0 rows for 160 allocations**, 0 duplicates |
| Production MD5 | `99dff958…` | unchanged |

## 4. Tests executed (recorded results)

`python -m pytest tests/test_bill_counter_concurrency.py -q` → **4 passed**:

1. `test_accounts_shadow_delegates_to_atomic_allocator` — delegation source pinned; racy stack absent.
2. `test_concurrent_allocation_unique_and_single_counter_row` — 4 threads × 5: all unique, exactly 1 counter row.
3. `test_ensure_dedupes_keeping_max_count_and_is_idempotent` — dup rows collapse to MAX(count), other namespaces untouched, unique index exists, second run no-op.
4. `test_allocator_never_reissues_an_existing_bill` — stale counter 1000 + issued `SB-SL-1500` → next is `SB-SL-1501`; existing bill untouched.

Full suite: see commit message (expected: same 2 pre-existing fixture-file
failures proven on unmodified code in ISSUE-AMS-DB-001).

## 5. Rollback

Revert the commit: restores the accounts-local allocator (not recommended —
it is the reproduced race) and drops the ensure call; the unique index and
collapsed counter rows remain (harmless and correct — counts were preserved at
their maximum). Original app = `956cfcf`; backup =
`old data bases/AMS_FULL_20261216-080313.amsdb` (MD5 `99dff958…`, read-only
verified quick_check ok / 0 FK / 48,841 rows by full_db_sync verify).

## 6. Deployment note

On the next production boot the ensure function runs automatically
(`_bootstrap_database`, production path only) and will log
`bill_counter: collapsed 1408 duplicate counter row(s) …` once. No cron, no
manual step. Backup before deploying per mandate rule 5 (the snapshot above).

---
*Mandate step 7: concurrency-safe fix after reproduction; never reuse or
change existing bill numbers.*
