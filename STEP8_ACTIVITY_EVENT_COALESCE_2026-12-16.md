# Step 8 — Duplicate `activity_event` Rows Coalesced (2026-12-16)

**Status: reproduced → fixed → validated (ISSUE-AMS-DB-007).
Production snapshot MD5 `99dff95829946f48767934cd786b15aa` unchanged; no
production data deleted or modified.**

Branch: `arena/0e348d20-amsv6` (base `956cfcf0`).

---

## 1. The defect (mandate: fix duplicates WITHOUT suppressing multi-entity changes)

`app/services/activity_capture.py` stages one `activity_event` row per flushed
change in a **`before_flush` listener** — i.e. **per flush**. Save paths call
`db.session.flush()` several times inside one request (`bookings.py:61,240,424`,
`_direct_sales_add_direct_sale.py:747,776,868`), so **the same entity is staged
once per flush with each intermediate state**.

### Reproduction (throwaway copy, pre-fix code)

One Material edited across 3 flushes in a single request + a second entity in
the same flush:

```
#16308 create:Material  Material id=51  Added Material "RACE-1"
#16309 update:Material  Material id=51  Edited Material "RACE-1" (1 field: name)   <- flush 2
#16310 update:Material  Material id=51  Edited Material "RACE-1" (1 field: name)   <- flush 3  DUPLICATE
#16311 create:Client    Client   id=211 Added Client "Other Client"                <- multi-entity control (1 row, kept)
```

Corroborated by the forensic report (§G.7): one PendingBill edit produced 3
rows within 3 µs (amount cascading 389,360 → 89,360 → 83,741 = intermediate
states); 378 excess same-second update rows; 0 exact-full-row duplicates (the
rows differ only in carrying intermediate states of one logical save).

`request_id` cannot group these — it is NULL in 16,307/16,307 rows (never
populated), so the fix works at the staging layer instead.

## 2. The fix (one issue, one commit)

In `app/services/activity_capture.py`:

- **`_stage_index()`** — a per-request map on `g` keyed by
  `(kind, model class, id(obj))`. Key includes the entity *instance*, so:
  - the same entity re-flushed → same key → coalesced;
  - different entities in one save (multi-entity change) → different keys →
    **each keeps its own row**;
  - `create` vs `update` are different kinds → a create row is never swallowed
    by a later update;
  - the index lives exactly as long as the request buffer (cleared on
    `after_commit` and `after_rollback`), so repeats across separate requests
    (user saves twice) are **not** suppressed.
- **`_merge_update_entry()`** — folds the newer entry into the staged one:
  changed-field lists are **unioned** (first-seen `before`, last-seen `after`
  per field — a field touched only in an earlier flush is not lost),
  `before_json` keeps first-seen values, `after_json` takes last-seen values,
  final-state scalars (result/amount/label) come from the newest flush, and the
  summary is recomputed from the merged field list.

No rows are dropped for any other reason; no production data was deleted.

## 3. Validation

| Check | Before | After |
|---|---|---|
| Same repro (Material 3 flushes + Client) | create + **2** updates + Client | create + **1** update + Client |
| `test_same_entity_multi_flush_coalesced_to_one_update` | fails pre-fix (3 rows) | **pass** |
| `test_merged_update_keeps_every_changed_field` | name+total split across flushes | 1 row containing **both** fields |
| `test_multi_entity_flush_keeps_one_row_per_entity` | 1 + 1 | **1 + 1 preserved** |
| `test_repeats_across_requests_are_not_suppressed` | 2 requests → 2 update rows | **unchanged** |
| New tests executed | — | `pytest tests/test_activity_coalesce.py -q` → **4 passed** |
| Full suite | 306 passed baseline | see commit message (same 2 pre-existing fixture failures) |
| Production MD5 | `99dff958…` | unchanged |

## 4. Rollback

Revert the commit — restores per-flush duplicate staging (the reproduced
behaviour). No schema change, no data migration; rollback is code-only.

## 5. Growth impact

Removes the "intermediate-state" rows from future writes (measured class:
378 excess same-second update rows in 27 days ≈ 3% of CRUD rows; the pattern
scales with multi-flush save paths). Combined with Step 6 (index cleanup) and
Step 7 (bill_counter), each remaining row is also cheaper to store.

---
*Mandate step 8: duplicate activity events fixed without suppressing
multi-entity changes.*
