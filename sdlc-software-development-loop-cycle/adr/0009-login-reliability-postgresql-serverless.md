---
title: ADR-0009 — Login reliability on PostgreSQL/serverless
doc_version: 1.0.0
last_updated: 2026-12-22
owner: UNVERIFIED
status: accepted
update_triggers: auth, throttle, PostgreSQL connection or user-schema change
---

# ADR-0009: Login reliability on PostgreSQL/serverless

- **Date:** 2026-12-22
- **Status:** Accepted. Implemented in CHG-0085.
- **Context:** The 2026-12-22 login review (code read + disposable
  PostgreSQL replica of the Supabase schema) found: a suspended duplicate
  username row could lock out its active twin; the login throttle lived
  only in process memory (reset by every Vercel cold start); PostgreSQL
  connections had no connect/statement timeout; transient PostgreSQL
  errors were not recognised as retryable (SQLite wording only), so
  `load_user` bounced users to `/login` on pooler blips; redundant
  `password_plain` values were never purged on PostgreSQL; new accounts
  could silently receive the known default password `User@12345`.
  Operator counts confirmed the live user table currently has no
  duplicates, NULL statuses or plaintext passwords, so these were latent
  reliability defects rather than a live outage.
- **Decision:**
  1. Login tries **active** duplicate rows before suspended ones (oldest
     first within each group); a suspended-only match still fails closed.
     Legacy duplicates remain tolerated in code (SQLite models unchanged).
  2. PostgreSQL gets a reviewed, approval-required migration
     (`0001_user_username_unique_index`, idempotent `IF NOT EXISTS`) adding
     a unique index on `lower(trim(username))`, preventing new duplicates
     at the database level on the deployed dialect only.
  3. The throttle keeps its in-process fast path and additionally reads
     the shared `activity_event` login rows, so the lock holds across
     instances/cold starts without new infrastructure; a recorded success
     resets the shared count; the DB check fails open to memory-only.
  4. PostgreSQL engine options carry bounded connections
     (`connect_timeout` 5 s, keepalives, statement timeout 120 s; both
     env-tunable) and `is_transient_db_error` is SQLSTATE-aware.
  5. Redundant `password_plain` (usable hash present) is purged once per
     process on PostgreSQL and stripped during CSV/direct imports;
     plaintext-only rows are preserved for first-sign-in upgrade. No
     known-default passwords: account creation/reset/ change requires an
     explicit password of at least 8 characters.
- **Consequences:** After deployment an administrator must approve
  migration 0001 once (business pages redirect to the review screen until
  then; login keeps working). The statement timeout can cancel legitimate
  statements longer than the configured limit — tune
  `AMS_PG_STATEMENT_TIMEOUT_MS` (0 disables). The throttle's DB read adds
  one small query per login attempt.
- **Evidence:** `tests/test_login_reliability_chg0085.py`,
  `tests/test_csv_migration_import_postgres.py` (plaintext-strip case),
  disposable-PostgreSQL replica run (approval, index rejection, purge,
  5 s fail-fast against an unreachable host), full suite green.

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-22 | Recorded login-reliability decisions | AI agent (Arena) | CHG-0085 |
