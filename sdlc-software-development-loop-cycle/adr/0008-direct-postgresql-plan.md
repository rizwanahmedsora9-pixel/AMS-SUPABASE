---
title: ADR-0008 — Direct PostgreSQL deployment plan
doc_version: 1.0.0
last_updated: 2026-12-17
owner: UNVERIFIED
status: accepted
update_triggers: database access or hosting strategy change
---

# ADR-0008: Direct PostgreSQL deployment plan

- **Date:** 2026-12-17
- **Status:** Accepted direction, not implemented; supersedes ADR-0007's
  HTTPS-only migration direction. Current deployed runtime remains SQLite.
- **Context:** The user requested Vercel and Render hosting and retention of
  existing Flask-SQLAlchemy business logic via direct PostgreSQL connectivity.
- **Decision:** Plan direct SQLAlchemy PostgreSQL connections and Supabase Storage,
  subject to compatible schemas, explicit migrations and integration tests.
  PostgreSQL writes must preserve or strengthen existing atomicity and locking.
- **Consequences:** This cannot run on PythonAnywhere's free-tier PostgreSQL port
  restrictions. SQLite-specific startup, tracking, backup and file paths require
  migration. `DATABASE_URL` intentionally fails closed until these are safe.
- **Evidence:** `POSTGRES_DEPLOYMENT_AUDIT.md`, `tests/test_database_url_safety.py`.

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-17 | Recorded requested direct PostgreSQL deployment direction | AI agent (Arena) | CHG-0018 |
