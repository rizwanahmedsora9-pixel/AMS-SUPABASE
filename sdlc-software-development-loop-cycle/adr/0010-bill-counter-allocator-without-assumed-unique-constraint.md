---
title: ADR-0010 — Bill-counter allocator must not assume the unique constraint exists
doc_version: 1.0.0
last_updated: 2026-12-26
owner: UNVERIFIED
status: accepted
update_triggers: bill_counter schema, get_next_bill_no, postgres migration set change
---

# ADR-0010: Bill-counter allocator must not assume the unique constraint exists

- **Date:** 2026-12-26
- **Status:** Accepted. Implemented in CHG-0086.
- **Context:** Saving a sale on the live Supabase deployment failed with
  `psycopg2.errors.InvalidColumnReference` (SQLSTATE 42P10): the PostgreSQL
  allocator ran `INSERT ... ON CONFLICT (namespace) DO NOTHING`, which
  requires a unique index/constraint on `namespace`. The reviewed schema
  (`supabase_schema.sql`) declares `uq_bill_counter_namespace`, but the live
  table was created from the SQLAlchemy model, where `namespace` was only
  `index=True`. PostgreSQL rejects the statement at plan time even when the
  counter row already exists, so every save needing an auto bill number
  rolled back (before the document insert — hence all data intact). The
  migration audit had already flagged exactly this gap: the model lacked
  the constraint the draft schema assumed.
- **Decision:**
  1. The allocator (`billing.get_next_bill_no`, PostgreSQL branch) must work
     with **or without** the unique constraint: insert the counter row only
     when absent (`WHERE NOT EXISTS`, target-less `ON CONFLICT DO NOTHING`
     as the indexed-case race guard), preceded by a per-namespace
     transaction-scoped advisory lock so simultaneous first use cannot
     create duplicate rows or read the same count.
  2. Legacy duplicate rows for a namespace are tolerated in code — lock all
     of them `FOR UPDATE`, allocate from `MAX(count)`, update all rows —
     mirroring the SQLite branch, instead of failing or picking an
     arbitrary row.
  3. The model declares `BillCounter.namespace` `unique=True` so new
     databases are correct by construction, and reviewed approval-required
     migration `0002_bill_counter_namespace_unique_index` adds
     `uq_bill_counter_namespace` to existing PostgreSQL databases through
     the normal Settings → Online updates approval. Code must never again
     hard-require a schema object that `create_all`-era databases may lack.
- **Consequences:** Deploying the code alone restores saving everywhere;
  approving 0002 (or running `SUPABASE_BILL_COUNTER_FIX.sql`, which folds
  duplicates keeping MIN(id) + MAX(count) first) makes the guarantee
  database-enforced. Advisory-lock serialization is per namespace and held
  to the caller's commit, matching the existing row-lock design. Verified
  on a disposable PostgreSQL with and without the index, sequentially,
  with duplicates, and under concurrent first use.
- **Supersedes:** the implicit assumption (2026-12-17 counter-allocation
  slice) that PostgreSQL deployments would carry
  `uq_bill_counter_namespace` from the draft schema.

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-26 | Recorded bill-counter allocator decisions | AI agent (Arena) | CHG-0086 |
| 2026-12-26 | CHG-0087: legacy Accounts allocator delegates to the central allocator; same constraint-free advisory-lock pattern applied to delivery-person auto-create and entry_seq stamping (now installed by the PostgreSQL factory) | AI agent (Arena) | CHG-0087 |
