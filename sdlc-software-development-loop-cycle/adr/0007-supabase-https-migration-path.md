---
title: ADR-0007 — Incremental Supabase HTTPS migration
doc_version: 1.0.0
last_updated: 2026-12-17
owner: UNVERIFIED
status: accepted
update_triggers: hosting, data transport, migration or transaction policy change
---

# ADR-0007: Incremental Supabase HTTPS migration

- **Date:** 2026-12-17
- **Status:** Accepted as a migration plan, not yet implemented. ADR-0001 remains
  the description of the current SQLite runtime until cutover.
- **Context:** PythonAnywhere free tier blocks direct PostgreSQL ports; the
  application has extensive stateful financial workflows and FIFO accounting.
- **Decision:** Prepare a staged migration using `supabase-py` over HTTPS and
  server-side atomic transaction RPCs for multi-table financial workflows. No
  bulk route rewrite; test each vertical slice against existing behavior. Plan
  private Supabase Storage for uploaded business photos, with authorization.
- **Consequences:** Partial HTTPS batches are not atomic. Existing SQLite routes,
  backups, session handling and attachments remain unchanged until specifically
  migrated and validated. An importer and preliminary schema alone are not a
  production cutover; application authorization, RPC grants, reconciliation,
  concurrency, disaster recovery and PythonAnywhere proxy behavior need testing.
- **Evidence:** `SUPABASE_RPC_INVENTORY.md`, `MIGRATION_STEPS.md`,
  `tests/test_supabase_migration_prep.py`.

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-17 | Recorded staged migration decision | AI agent (Arena) | CHG-0016 |
