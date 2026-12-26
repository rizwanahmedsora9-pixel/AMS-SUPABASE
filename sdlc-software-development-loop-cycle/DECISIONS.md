---
title: Decisions (ADR Index)
doc_version: 1.0.4
last_updated: 2026-12-22
owner: UNVERIFIED
status: living
update_triggers: new ADR
---

# Decisions (ADR Index)

Architecture Decision Records live in [`adr/`](adr/). Never edit an old ADR — supersede it
with a new numbered ADR and note the supersession here.

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| [0000](adr/0000-template.md) | Template | n/a | 2026-12-10 |
| [0001](adr/0001-flask-sqlite-single-store.md) | Flask + SQLite monolith for single-store ERP | Accepted (backfilled) | INFERRED pre-2026 |
| [0002](adr/0002-two-database-tracking-isolation.md) | Separate tracking database (bind `tracking`) | Accepted (backfilled) | 2026-12-10 |
| [0003](adr/0003-no-ci-release-via-manifest-zip.md) | Release via manifest-verified zip (no CI) | Accepted (backfilled); BL-003 to improve | 2026-11 |
| [0004](adr/0004-module-loader-feature-packs.md) | Auto-discovered feature packs with MODULE_CONFIG | Accepted (backfilled) | INFERRED |
| [0005](adr/0005-wipe-table-classification.md) | Classified wipe registry (unknown tables abort) | Accepted (backfilled) | INFERRED |
| [0006](adr/0006-booking-cancellation-returned-allocation.md) | Preserve active sale allocations when cancelling returned booked quantity | Accepted | 2026-12-16 |

| [0007](adr/0007-supabase-https-migration-path.md) | Incremental Supabase HTTPS migration | Accepted plan, not implemented | 2026-12-17 |

| [0008](adr/0008-direct-postgresql-plan.md) | Direct PostgreSQL deployment plan | Accepted direction; supersedes ADR-0007, not implemented | 2026-12-17 |
| [0009](adr/0009-login-reliability-postgresql-serverless.md) | Login reliability on PostgreSQL/serverless | Accepted | 2026-12-22 |
| [0010](adr/0010-bill-counter-allocator-without-assumed-unique-constraint.md) | Bill-counter allocator must not assume the unique constraint exists | Accepted | 2026-12-26 |

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Index created | AI agent (Arena) | CHG-0001 |
| 2026-12-16 | Linked ADR-0006 for preservation of active sale allocations | AI agent (Arena) | CHG-0010 |

| 2026-12-17 | Linked ADR-0007 for staged HTTPS migration | AI agent (Arena) | CHG-0016 |

| 2026-12-17 | Linked ADR-0008 for direct PostgreSQL plan | AI agent (Arena) | CHG-0018 |

| 2026-12-22 | Linked ADR-0009 for login reliability decisions | AI agent (Arena) | CHG-0085 |
| 2026-12-26 | Linked ADR-0010: allocator works without the unique constraint; migration 0002 adds it | AI agent (Arena) | CHG-0086 |
| 2026-12-26 | ADR-0010 extended by CHG-0087: no divergent allocator copies; constraint-free pattern also covers delivery-person creation and entry_seq | AI agent (Arena) | CHG-0087 |
