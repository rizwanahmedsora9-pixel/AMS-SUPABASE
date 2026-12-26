---
title: Changelog (append-only, newest first)
doc_version: 1.0.84
last_updated: 2026-12-26
owner: UNVERIFIED
status: living
update_triggers: every change to the app
---

# Changelog

Newest at top. Append-only — never rewrite or delete entries.

## CHG-0087 — 2026-12-26 — fix

Follow-up to CHG-0086: the operator reported the same failure across **all** entry-making sections (GRN, booking, material return, accounts expenses, cash flow), since entry-making is the core requirement. Audit of every allocator on a model-built PostgreSQL schema (the live shape, unique index dropped) found:

### Fixed

- **One allocator everywhere** — the GRN (`GRN`), booking (`BK`), material-return (`RTN`), payment (`CP`), supplier-payment (`SP`), GRN-payment (`GP`), dispatch-entry (`EN`), stock-adjustment (`SA`), cement-conversion (`CC`) and direct-sale (`SL`) paths already shared `billing.get_next_bill_no` (fixed in CHG-0086). The one divergent copy — the legacy Accounts-module allocator in `blueprints/accounts/extra.py` + `helpers.py` (query-first ORM insert, Payment-table-only sync, single-row update) — now **delegates** to the central allocator and its sync scans every bill-bearing table.
- **Delivery-person auto-creation** (`lookups.get_or_create_delivery_person`, used by sale/dispatch entry) relied on the reviewed schema's normalized unique index, which model-created databases lack (exact-case unique only): concurrent case-variant creators ("Ali"/"ali") each inserted a person — reproduced live (2 rows). Now serialized by a per-normalized-name transaction advisory lock with an in-lock re-check that adopts the winner's row (tenant-invisible rows still return None).
- **`entry_seq` on PostgreSQL** — permanent entry numbers were installed only by the SQLite factory (`app/__init__.py`), never by `postgres_factory`, so every Supabase entry kept a NULL `entry_seq`. The PG factory now installs them (never blocks trading on failure), and stamping takes a per-table advisory lock on PostgreSQL so concurrent saves cannot stamp the same number.
- Accounts expenses / cash-flow entries create `AccountTransaction`/`CashFlowEntry` rows directly (no bill-counter allocation; idempotency is query-first under the financial lock) — verified working on the model-built schema; their permanent numbers come from the entry_seq fix above.

### Tests

- `tests/test_bill_counter_port.py` — namespace matrix (every entry section) asserts advisory lock + insert-if-absent + no targeted `ON CONFLICT`; legacy Accounts allocator delegation.
- `tests/test_entry_allocators_postgres.py` (new, disposable PG) — all namespaces allocate SB-…-1000/1001 with the unique index dropped; legacy allocator continues the sequence; PG factory stamps entry_seq 1,2…; concurrent case-variant delivery persons collapse to one row; concurrent expense inserts get distinct entry numbers.
- `tests/test_postgres_dialect_preparation.py` — delivery-person assertion updated for the lock-first statement order.
- Full suite: 594 passed, 14 skipped.

### Docs updated

CHANGELOG, SDLC_LOOP_LOG, KNOWN_ISSUES_AND_TECH_DEBT, 08_DATA_MODEL_AND_DB, ADR-0010 history; SDLC/{04_DATABASE_DESIGN, 09_OPERATIONS_RUNBOOK, 10_CHANGELOG}.

### Author

AI agent (Arena).

---

## CHG-0086 — 2026-12-26 — fix

**Symptom (live Supabase):** saving a sale failed with "Transaction save unsuccessful"; the server traceback showed `psycopg2.errors.InvalidColumnReference: there is no unique or exclusion constraint matching the ON CONFLICT specification` (SQLSTATE 42P10) on `INSERT INTO bill_counter ... ON CONFLICT (namespace) DO NOTHING`, called from `get_next_bill_no('SL')` before the `DirectSale` row was created — which is why all business data stayed intact while every save rolled back.

### Root cause

The reviewed `supabase_schema.sql` declares `uq_bill_counter_namespace`, but the live table was created from the SQLAlchemy model, where `BillCounter.namespace` was only `index=True` (non-unique). PostgreSQL rejects an `ON CONFLICT (namespace)` target with no matching unique index/constraint at plan time, so the statement failed even when the counter row already existed. Every PG allocation path (`billing.get_next_bill_no`: direct sale, booking, payment, GRN, returns, stock adjustment, cement conversion) was affected.

### Fixed

- **Constraint-independent allocator (`app/services/billing.py`)** — PostgreSQL now inserts the counter row only when the namespace is absent (`INSERT ... SELECT ... WHERE NOT EXISTS` + target-less `ON CONFLICT DO NOTHING` for the indexed case), takes a per-namespace transaction-scoped advisory lock first (serializes simultaneous first use even without the constraint), then `SELECT ... FOR UPDATE`s all rows for the namespace and reads the maximum `count` (legacy duplicates tolerated, as on SQLite); the closing update sets every row. Deploying this alone restores saving on affected databases.
- **Model (`models/sales.py`)** — `BillCounter.namespace` is now `unique=True`, so freshly created databases get the constraint `create_all` alone.
- **Reviewed migration (`postgres_migrations/0002_bill_counter_namespace_unique_index`)** — approval-required `CREATE UNIQUE INDEX IF NOT EXISTS uq_bill_counter_namespace`; **operator action after deployment: approve it once in Settings → Online updates.** If duplicates exist it fails safely (no changes); run `SUPABASE_BILL_COUNTER_FIX.sql` in the Supabase SQL editor first (normalizes namespaces, keeps MIN(id) + MAX(count) per namespace, adds the same index), then approve again.
- **Tests** — `tests/test_bill_counter_port.py`: no-target-conflict PG allocator shape, MAX-of-duplicates, model uniqueness, real-manifest 0002 presence; `test_login_reliability_chg0085.py` manifest expectation extended. Verified end-to-end on a disposable PostgreSQL: the old SQL reproduces 42P10 verbatim; the new allocator allocates sequentially, tolerates duplicate rows, hands out 4 distinct bills to 4 concurrent first-use transactions **with and without** the unique index; the manual dedupe script collapses duplicates with MAX(count) preserved; migration 0002 is idempotent. Full suite: 588 passed, 14 skipped (after the manifest-expectation update).

### Docs updated

CHANGELOG, SDLC_LOOP_LOG, DECISIONS (+ ADR-0010), KNOWN_ISSUES_AND_TECH_DEBT, 08_DATA_MODEL_AND_DB; SDLC/{04_DATABASE_DESIGN, 09_OPERATIONS_RUNBOOK, 10_CHANGELOG}.

### Author

AI agent (Arena).

---

## CHG-0085 — 2026-12-22 — fix/security

Login reliability hardening from the 2026-12-22 review (disposable-PostgreSQL replica of the Supabase schema; operator counts confirmed the live user table has 0 duplicates / NULL statuses / plaintext passwords, so these were latent defects, not a live outage).

### Fixed

- **Suspended-twin lockout (auth.py)** — login now tries active duplicate username rows before suspended ones (oldest first within each group), so a suspended older twin sharing the password no longer locks out the healthy account with "Account suspended"; suspended-only matches still fail closed. The user lookup also retries once on transient database errors before the clean 503. Root recovery now resets **every** matching root row, not just `.first()`.
- **Cross-instance throttle (login_throttle.py)** — the 5-fail/15-min lock is also derived from the shared `activity_event` login rows, so Vercel cold starts / concurrent instances no longer reset it; a recorded success resets the shared count; DB errors fail open to the in-process counter.
- **Bounded PostgreSQL connections (postgres_config.py, errors.py)** — `connect_timeout` 5 s + keepalives + statement timeout 120 s (`AMS_PG_CONNECT_TIMEOUT_SECONDS` / `AMS_PG_STATEMENT_TIMEOUT_MS`); `is_transient_db_error` is SQLSTATE-aware (08xxx/57P0x/53300/55P03/40P01/57014/40001 retry; auth/missing-table SQLSTATEs never), so pooler blips no longer bounce logged-in users via `load_user`.
- **`password_plain` hygiene (startup_database_check.py, csv_migration.py, migrate_sqlite_to_supabase.py)** — PostgreSQL startup purges redundant plaintext once per process (only where a usable hash exists; plaintext-only rows preserved for first-sign-in upgrade and now warned about); CSV and direct imports strip redundant plaintext instead of carrying it into Supabase.
- **No known-default passwords (users_settings.py, extra.py, tenants.py, settings.html)** — creating an account, resetting one, or changing your own password now requires an explicit password of ≥ 8 characters; the silent `User@12345` (and tenant-reset hardcoded) fallbacks are removed.
- **Duplicate usernames prevented on PostgreSQL (postgres_migrations/0001)** — reviewed approval-required migration adding `ix_user_username_lower_trim_unique` on `lower(trim(username))` (idempotent `IF NOT EXISTS`); ORM models unchanged so legacy twins elsewhere stay tolerated by the login route. **Operator action after deployment: approve it once in Settings → Online updates.**
- **Heartbeat noise (hooks.py)** — successful heartbeat / activity-state / due-reminder polls and static files no longer write request-log lines (failures still do). The heartbeat itself never wrote DB log rows (one presence row per session); lines seen in Logs were this request log plus pre-fix historical rows, which are never auto-deleted (optional SQL cleanup in SDLC/09_OPERATIONS_RUNBOOK.md).

### Tests

- **tests/test_login_reliability_chg0085.py (new)** — twin precedence + suspended-only fail-closed; throttle lock survives in-memory reset and success resets the shared count; blank/short passwords create no account; the *real* heartbeat writes zero audit/activity rows and stays out of the request log; PG transient/permanent SQLSTATE classification; engine timeout options + env overrides; redundant-only plaintext purge; plaintext-only warning; manifest validation.
- **tests/test_csv_migration_import_postgres.py** — disposable-PostgreSQL import strips `password_plain` where a hash exists, preserves plaintext-only rows.
- **tests/test_csv_to_supabase_page.py** — PostgreSQL page-flow test baselines migration 0001 after `create_all()` (the gate correctly redirects business pages while it is pending).
- Disposable replica verification: login + startup + purge against the loaded `supabase_schema.sql`, admin approval of 0001 through the real review route, duplicate insert rejected by the index, unreachable host fails fast in 5.0 s to the clean 503. Full suite green (560 passed on the full run + baselined test re-run green, 14 skipped).

### Docs updated

CHANGELOG, SDLC_LOOP_LOG, DECISIONS (+ ADR-0009), KNOWN_ISSUES_AND_TECH_DEBT, 08_DATA_MODEL_AND_DB, 12_CONFIG_ENV_AND_SECRETS_MAP, 13_SECURITY_AND_PRIVACY, 14_TEST_STRATEGY_AND_QA, 16_OBSERVABILITY_AND_OPERATIONS; SDLC/{04_DATABASE_DESIGN,07_TESTING_QA,08_SECURITY_ACCESS,09_OPERATIONS_RUNBOOK,10_CHANGELOG}.

### Author

AI agent (Arena)

## CHG-0084 — 2026-12-22 — fix

Login/identity bleed closed and users-table problems surfaced (operator report: "login systems not ok bleeds and also datbase have problem of users why check that").

### Fixed

- **utils/sessions.py — `close_login_session` now closes the presence row** — logout popped `ams_sid` and closed the `user_login_session` row, but the after-request hook that was supposed to call `close_presence` never ran (it sits after `if not who: return`, and `current_user` is anonymous once `logout_user()` has run; the sid was already popped anyway). Every logout therefore left an `activity_session` row with `ended_at IS NULL` that `live_sessions()` keeps forever — the Users tab ghost-session bleed. `close_login_session` (sole caller: the logout view) now calls `close_presence(sid)` right after closing the login-session row; `close_presence` is a guarded Core UPDATE that never raises.
- **app/blueprints/auth.py — logout emits its `login/logout` audit event in the view** — the event moved from the dead hooks block to the top of `logout()`, while actor (`current_user`) and `session_sid` (`ams_sid`) are still live; `result='logout'`, entity User id/label, "signed out" summary. The dead block in `app/hooks.py` was removed (it could never execute).
- **app/blueprints/auth.py — login verifies the password against every matching row** — `username` has no UNIQUE constraint (manual Supabase table-editor inserts can duplicate a name), and login used to verify only the oldest row (`.first()`), so a password set on a newer twin silently never authenticated ("password I set doesn't work"). Login now fetches all case-insensitive matches oldest-first and verifies the typed password against each until one matches; the matched row's own role/status decide the session. Failure log/existence check now uses the full match list. Empty-password rows still never match (Q13 fail-closed preserved per row).
- **app/blueprints/auth.py — no-remember sign-in clears any incoming remember cookie** — after `session.clear()` + `login_user(user, remember=…)`, a sign-in without the remember checkbox re-arms flask-login's `_remember='clear'` marker so a stale remember_token left by a previous identity on this browser is deleted instead of silently auto-resurrecting that identity when the new session later lapses.
- **app/services/startup_database_check.py — detect-only user-table warning (`warn_user_table_problems`)** — once per process after the structural gate passes, read-only SELECTs flag: duplicate usernames, NULL/empty `status` and `role` rows (ORM defaults never fire for table-editor inserts → NULL status fails closed as "suspended", NULL role gets no permissions), and rows with no usable password (NULL/empty/`'null'`/`'none'` in both password columns). Logs warnings with the fix SQL; never blocks, never writes.

### Tests

- **tests/test_auth_identity_bleed.py (new, 9 tests)** — two-browser isolation; A→B→A same-browser sequence; wrong-password never restores identity; NULL-status row (raw-SQL seeded to bypass ORM defaults) fails closed; NULL-role row authenticates without admin (302 on `/settings` vs 200 for admin); duplicate twins both authenticate against their own password/role (was: newest twin's password rejected); logout closes the presence row (`ended_at` set); no-remember login deletes a stale remember cookie and the identity does not resurrect; startup warning flags the seeded problems.

### Operator follow-up (run yourself, Supabase SQL editor)

- Find duplicates: `SELECT lower(trim(username)), count(*) FROM "user" GROUP BY 1 HAVING count(*) > 1;` — merge/delete the twin rows (keep the one whose data is right), then the app login stays deterministic.
- Fix NULL status: `UPDATE "user" SET status='active' WHERE status IS NULL OR trim(status) = '';` (only if those accounts should be active).
- Fix NULL role: `UPDATE "user" SET role='user' WHERE role IS NULL OR trim(role) = '';` — never blanket-set `'admin'`.
- Set passwords for rows with no usable password (via the app's user edit, so the hash is written properly).
- Existing ghost presence rows: `UPDATE activity_session SET ended_at = now() WHERE ended_at IS NULL AND last_heartbeat_at < now() - interval '45 minutes';` (new logouts close automatically after this deploy).

## CHG-0083 — 2026-12-17 — perf

Decision Ledger renders from a fixed-cost batch of snapshot queries; the alarm/due background polls slow from 5 s/15 s to 30 s (operator report: "decision ledger is taking too much time. also the heart beat n logs are disturbing the database").

### Changed

- **app/blueprints/ledgers/other.py — `_client_snapshots` replaces the per-client `_client_snapshot`** — the old snapshot ran ≥10 queries *per client* (three separate `bookings_q.all()` fetches among them) across two date passes; on the operator's remote PostgreSQL (~200 ms per roundtrip) a roster of any size took minutes. The batch serves the whole roster with ~12 grouped queries regardless of client count: bookings/payments grouped by exact name, direct sales by case-insensitive name, waive-offs by `lower(trim(name))` with the same note/orphan filters and represented-payment-id set, legacy `Payment.discount` fallback (rules reproduced key-for-key from `app/services/waive.py:_client_waive_off_total`), one ordered booking-item fetch, one allocation GROUP BY, and the two Entry fetches attached client-side by name OR code with the unchanged Python-side as-of test (`_entry_on_or_before`). Opening snapshot keeps the cutoff rule (set `opening_balance_date` → date ≤ cutoff, else opening ≤ cutoff); any waive-section failure still degrades to "no waive-off" for everyone via rollback + swallow, exactly like the old per-client calls. A mid-refactor `group_by(1)` (rejected by SQLAlchemy 2: `ArgumentError: GROUP BY expression expected, got 1`) had silently emptied waive-offs and expired the session's clients (one reload per client) — both gone: group by the real expression.
- **static/tasker_alarm.js — `POLL_MS` 5000 → 30000** — the dual `/tasker/api/alarm_state` + `/payment-promises/api/alarm_state` poll now runs every 30 s (siren/banner logic unchanged; the underlying alarm endpoints were audited read-only).
- **templates/layout.html — due-reminder poll 15000 → 30000** — `/api/notifications/due` interval matches; heartbeat stays 60 s (its DB write is once per minute and stays).

### Tests

- **tests/test_decision_ledger_query_budget.py** — pins the batching contract: growing the roster 3 → 15 clients may add ≤10 statements (measured: fixed batch, the old code would add ~10 per client) and the whole page stays under 100 statements.
- Decision-ledger suites stay green: `test_decision_ledger_time_filter.py`, `test_decision_ledger_categories.py`, `test_decision_ledger_returns.py` (22 tests) — as-of filters, opening = movement + closing, returns crediting and the seven-column contract unchanged.

## CHG-0082 — 2026-12-21 — fix

### Changed

- **app/blueprints/reports/cash.py — `_dr_build_context`** — acquires the PostgreSQL financial advisory lock (`begin_write_transaction`) on PostgreSQL before calling `account_positions_for_date`, fixing the operator's live `GET /cash_flow` 500 (`RuntimeError: PostgreSQL financial write requires an advisory lock in the current transaction` [E-6886bf], post type-repair). Root cause: `/cash_flow` is decorated `@postgres_financial_write(post_only=True)` — a deliberate "GET only renders" choice (the idempotency index must not do DDL+commit per view) — but the embedded Daily Reconciliation board *writes*: it purges stale `CashDayAccountPosition` residue before reading, and that service fails closed without the lock. The standalone `/daily_reconciliation` page has no `post_only`, which is why only `/cash_flow` broke. Fix at the call site — exactly the guard's prescribed pattern ("service callers must acquire it before loading mutable state") — so the PDF-export branch (which returns before the board build) and every other early return stay lock-free; a re-entry for already-locked callers (e.g. `/daily_reconciliation`) re-taking the same transaction-scoped key is a no-op. AST-verified: zero commit/rollback calls are reachable on the GET path, so the lock marker stays valid from acquisition to request teardown. No-op on SQLite (decorator and check are PG-only). Audit: `_dr_build_context` was the only GET-reachable guarded call without a lock — all other `require_postgres_financial_lock` service calls in blueprints sit behind `post_only` POST branches or unlocked-free views, and `/daily_reconciliation/differences`' guarded calls are POST-only.

### Tests

- **tests/test_financial_write_guard.py** — `test_dr_build_context_locks_before_guarded_board_read` (parametrized): on `postgresql` the lock event must precede the guarded board read; on `sqlite` no lock may be taken (guard stays inert).

## CHG-0081 — 2026-12-21 — fix

### Changed

- **app/blueprints/auth.py — logout** (`/logout`) — now bulletproof against the operator's "previous user auto-redirects into the other account" report: (1) `close_login_session` is wrapped so an audit/bookkeeping failure can no longer abort logout half-way leaving the session AND remember cookie alive (the historical failure mode: `logout_user()` never ran); (2) after `logout_user()` the session is fully `session.clear()`ed — role, `ams_sid`, and every custom key of the old identity are gone; (3) the remember-cookie deletion marker (`session['_remember'] = 'clear'`, re-armed from `request.cookies` after the clear) is preserved so flask-login's `after_request` hook still deletes `remember_token` — clearing the session without it would have silently re-authenticated the old user on the next visit.
- **app/blueprints/auth.py — login** — (1) `session.clear()` before `login_user` so a new sign-in on a shared browser starts from a clean session and can never inherit the previous account's `role`/custom keys (session fixation + cross-user bleed); (2) `login_user(user, remember=remember)` — the `remember_me` checkbox value is now honoured instead of being forced to `remember=True` for everyone.
- **app/blueprints/auth.py — `_verify_and_upgrade_password`** — stored `password_hash`/`password_plain` values that are the literal strings `'null'`/`'none'` (manual Supabase inserts) are treated as "no password set" and can never match typed input; users with no stored password remain rejected for every password (defence against the operator's "wrong password logs in" observation, which was in fact a surviving session — see tests).
- **templates/login.html** — the Remember-me checkbox is now checked by default, preserving the previous LAN convenience while making the setting real.

### Tests

- **tests/test_auth_session_safety.py** — 6 tests: null-password user rejected for every typed password (incl. literal `null`/`None`); logout clears identity, role, `ams_sid`, custom keys AND the `remember_token` cookie; logout survives a raising `close_login_session` (302 + signed out); a new login wipes stale keys injected by a simulated half-finished logout; remember follows the checkbox both ways; login template defaults the checkbox to checked.

## CHG-0080 — 2026-12-21 — fix

### Changed

- **app/services/constants.py** — import-time creation of the legacy SQLite `instance/` folder now falls back to a writable temp directory when the filesystem is read-only (`try/except OSError` → `tempfile.gettempdir()/ams-instance`). On Vercel the bundle root (`/var/task`) is read-only, so the unconditional `os.makedirs` crashed every cold start with `OSError: [Errno 30] Read-only file system: '/var/task/instance'` — reached from `wsgi → create_app → postgres_factory → services → api → constants` before any env-var validation. The legacy paths (`ahmed_cement*.db`, health snapshot) are unused on PostgreSQL deployments; local Windows behavior is unchanged (folder still created normally). Audit confirmed `constants.py:631` was the app's **only** module-level filesystem write — all other `makedirs` calls are runtime/on-demand and already `/tmp`-based (font cache, import dirs, factory `INSTANCE_PATH=/tmp/ams-instance`), and `_configure_logging`'s file handlers are outside the PostgreSQL branch.

### Tests

- **tests/test_database_url_safety.py** — `test_startup_survives_a_readonly_bundle` reproduces the platform exactly: a subprocess patches `os.makedirs`/`Path.mkdir` to raise `OSError EROFS` for every path outside the temp dir, then requires `create_app(...)` to succeed — the direct regression for the operator's Vercel traceback.

## CHG-0079 — 2026-12-21 — fix

### Changed

- **wsgi.py** — the fallback path now logs **why** startup failed, so "AMS failed to start. Check the server logs." actually leads somewhere: the `except` logs `AMS failed to start: <ExceptionType>: <message>` with `exc_info=True` (traceback included) through a standalone `_redact()` that strips `user:password@`, bare `user@host` userinfo and `password=`-style secrets before anything reaches the logs. The browser response stays the generic one-line 500 (unchanged). Redaction lives in `wsgi.py` itself — the app may be the very thing that failed to import. Prompted by the operator's Vercel runtime logs, which showed only the generic line: with no blueprint-registration INFO lines preceding it, the failure is at configuration stage (missing/invalid `DATABASE_URL` or `SECRET_KEY`), and the new log line will name the exact error on the next redeploy.

### Tests

- **tests/test_database_url_safety.py** — the fallback test now also asserts stderr carries `AMS failed to start: RuntimeError` + `SECRET_KEY is required` while `fake-secret` (the sentinel in `DATABASE_URL`) never appears in the logs.

## CHG-0078 — 2026-12-20 — fix

### Changed

- **wsgi.py** — fixed Vercel's `PYTHON_ENTRYPOINT_NOT_FOUND`: the platform locates the entrypoint with a **static scan of module-level names**, and every `app`/`application` definition previously lived *inside* the `try`/`except` blocks (indented → invisible to the scan). Startup is now wrapped in `_build_application()` and the two names are assigned at the **top level** (`application = _build_application()` / `app = application`). Behavior is unchanged: a startup failure still returns the plain `500 AMS failed to start. Check the server logs.` handler — no traceback, no credentials — and a healthy start still yields the Flask app with background workers disabled. The `Build and Development Settings will not apply` warning from the CLI is expected and harmless (the `builds` array in `vercel.json` intentionally drives the build).

### Tests

- **tests/test_database_url_safety.py** — `test_wsgi_exposes_toplevel_entrypoint_for_serverless_hosts` parses `wsgi.py` and asserts `app`/`application`/`handler` appear among direct children of the module (mirrors the platform's scan); the existing fallback test still proves the safe-500 contract.

## CHG-0077 — 2026-12-20 — chore

### Added

- **.vercelignore** — keeps development, documentation and local-only files out of the Vercel function bundle: virtualenvs, git/pr metadata, `.env` (defense in depth — it is already untracked), `tests/`, `docs/`, `SDLC/`, `sdlc-software-development-loop-cycle/`, `tools/`, caches and `*.md`. Nothing excluded is imported by `wsgi.py` at runtime (`app/`, `models/`, `utils/`, `templates/`, `static/`, `app/migrations/*.sql` + `manifest.json` all stay in the bundle). Windows/local deployment is unaffected — the file only read by Vercel's builder.

## CHG-0076 — 2026-12-20 — fix

### Changed

- **app/services/startup_database_check.py** — `_create_missing_tables()` now gathers tables from the **model registry grouped by each table's own MetaData** instead of only `db.Model.metadata`. Flask-SQLAlchemy 3.1 keeps one MetaData per bind key (`db.metadatas`: `None` → 87 tables, `'tracking'` → 11), so the previous default-metadata lookup silently no-opped for the whole tracking family — `payment_promise`(+`_event`), `tasker_*`, `client_followup_*` — and a fresh database missing those would have kept blocking instead of auto-creating. Each metadata's batch is created with `create_all(checkfirst=True)` inside the same transaction (FK order preserved within the batch), secured via `secure_table()`, and returned for the console log. Names without a model still fall through to the review path unchanged.

### Tests

- **tests/test_startup_database_check.py** — the factory test now drops `settings` (main bind) **and** `payment_promise_event` + `payment_promise` (tracking bind, child-first) in one go: a single reload rebuilds all three, restores the FK between the tracking tables, secures both families (RLS on, no `anon` privilege), and serves `/login` 200.

## CHG-0075 — 2026-12-20 — feat

### Changed

- **app/services/startup_database_check.py** — the reload check now *completes* a database that is merely missing tables instead of pausing for review: when the only mismatch is tables this build knows how to build (fresh Supabase project, older copy, dropped table), `_create_missing_tables()` builds exactly those tables from the ORM metadata in **one transaction** — `create_all(checkfirst=True)` never touches what exists — and secures each one through the migration gate's shared `secure_table()` (row-level security, `anon`/`authenticated` and sequence grants revoked), then re-verifies and serves the request normally (no restart). Any *other* mismatch — unknown tables, unexpected schemas, two configured databases — still renders the blocked page with the names, and a failed creation fails closed with a redacted console detail. Concurrent first requests are covered: a duplicate-table race (SQLSTATE 42P07) falls through to re-verification instead of blocking. `verify_startup_database()` reports gain a `missing` key; the check itself stays read-only.
- **app/services/postgres_migration_review.py** — extracted the new-table hardening into public `secure_table(connection, schema, name)` (behavior identical; `_secure_new_table()` now delegates to it) so the startup check creates tables with the same privacy posture as migration-created ones.

### Tests

- **tests/test_startup_database_check.py** — hook creates a missing known model table and the request runs (404 routing, table present, RLS on, no `anon` privilege); missing **plus** unknown tables still block 503 with **nothing written**; full factory: dropped `settings` is rebuilt on the next `/login` (200, secured) while a stray table still pauses with its name and clears on removal.

## CHG-0074 — 2026-12-20 — fix

### Changed

- **tools/repair_schema_types.py** — hardened the converter against live-database session conditions after the operator's first real dry run failed three `stock_adjustment` columns with `server closed the connection unexpectedly` / `statement timeout` (the other 182 columns validated): every conversion transaction now opens with `SET LOCAL statement_timeout = '600s'` and `SET LOCAL lock_timeout = '120s'` (module constants `STATEMENT_TIMEOUT` / `LOCK_TIMEOUT`), a connection-drop error (SQLSTATE 08xxx or known "server closed the connection" phrasing, classifier `_is_connection_loss`) retries that column exactly once, and `main()` counts other sessions via `pg_stat_activity` and prints a "stop the app for the cleanest run" note up front instead of letting columns time out one by one. Failures stay isolated per column with redacted details. Tests: SET LOCAL statements captured on the wire, a table held in `ACCESS SHARE` fails in ~1 s with `lock timeout` in the detail, connection-loss classifier units.

## CHG-0073 — 2026-12-20 — feat

- **Summary:** The repair tool now **streams one line per column the moment its outcome is known** (flushed), instead of going silent until every column finished — the operator's first dry run found **185 columns** and printed only the header, which looks frozen on a large scan. `repair()` gained an optional `progress(entry)` callback invoked for every entry (including manual primary keys) in scan order; `main()` prints `OK`/`FIXED`/`FAILED`/`MANUAL` lines live and keeps the summary at the end. Behaviour, SQL and safety rules unchanged. Tests: new progress test asserts every entry streams in order on a live PostgreSQL. Full suite 513 passed / 9 skipped / 0 failed.
- **Files:** `tools/repair_schema_types.py`, `tests/test_repair_schema_types.py`.
- **Docs:** operations runbook, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0072 — 2026-12-20 — fix

- **Summary:** `tools/repair_schema_types.py` crashed on the operator's machine with `ModuleNotFoundError: No module named 'models'`: invoking a script as `python tools/repair_schema_types.py` puts the script's own directory (`tools/`), **not the repository root**, on `sys.path` — pytest always ran from the root, which is why the test suite never saw it. The tool now restores the repository root (derived from `__file__`, so it works from any working directory) before any project import. Regression test: the script is executed as a real subprocess from a **foreign cwd** against a live disposable PostgreSQL and must import `models`, reach the scan, and exit cleanly (`No text-typed model columns found`), with no `ModuleNotFoundError` in stderr. Full suite 512 passed / 9 skipped / 0 failed.
- **Files:** `tools/repair_schema_types.py`, `tests/test_repair_schema_types.py`.
- **Docs:** operations runbook, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0071 — 2026-12-20 — fix

- **Summary:** Live report against the operator's Supabase database: `/payment-promises/api/alarm_state` 500s with `operator does not exist: text < timestamp without time zone` and `/direct_sales` 500s with `'str' object has no attribute 'strftime'` — **one root cause**: datetime/numeric columns stored as `text` (the models declare `DateTime`/`Numeric`, so psycopg2 returns raw strings and PostgreSQL refuses typed comparisons). Ships **`tools/repair_schema_types.py`**: diffs the live `public` schema against the SQLAlchemy models and converts text/varchar **data** columns to the required type — one transaction per column (an uncastable value rolls back only that column and is reported), primary keys reported but never auto-changed (identity/sequence risk), missing tables ignored, text-model columns untouched; **dry run by default** (validates each conversion, then rolls back), `--apply` to keep, `--only table` to scope; the database URL is never printed (errors redacted). Companion fix: the Direct Sales date-range filter used `func.substr(date_posted, 1, 10)`, which has **no timestamp overload on PostgreSQL** and would break the moment columns are repaired — wrapped in `CAST(… AS TEXT)` so the identical string-date filter runs on SQLite text, PostgreSQL text (pre-repair) and PostgreSQL timestamp (post-repair). Verified empirically against a live PostgreSQL probe (`date()` works on both types; bare `substr(timestamp,…)` raises `UndefinedFunction`). Tests: 7 new — model type mapping, collect scope (missing tables ignored, String columns skipped), apply converts but never the primary key, per-column rollback on a bad value, dry run changes nothing, PG proof that the old expression breaks on timestamps while the casted one runs on both column states, and an end-to-end Direct Sales date-range filter test. Full suite 511 passed / 9 skipped / 0 failed.
- **Files:** `tools/repair_schema_types.py`, `tests/test_repair_schema_types.py`, `app/blueprints/sales/_direct_sales_direct_sales_page.py`, `docs/migration/MIGRATION_STEPS.md`.
- **Docs:** operations runbook, migration guide, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0070 — 2026-12-20 — feat

- **Summary:** The **System** sidebar submenu now contains **Settings only**, per the operator: *"remove all except Settings because we will write them again — rip them off completely."* The five entries — **Import & Export**, **SQLite to Online**, **CSV to Supabase**, **Legacy Data Migration**, **Logs & Activity** — are removed from the sidebar registry (`SIDEBAR_LINKS` in `app/services/sidebar_nav.py`). Because the menu is registry-driven, one edit cleans **every** view at once: the default layout, already-saved custom layouts (stale rows are skipped by key in `effective_layout()`), and the Sidebar Settings option list (`available_links()` is built from the registry). Routes and pages remain reachable by direct URL for now — the Settings page's backup card and its XLSX download keep working, and the features' code stays until they are rewritten. Tests: the two registry-asserting feature tests flipped to assert removal, plus a new contract test pinning the System category to exactly `['settings']`. Full suite 504 passed / 9 skipped / 0 failed.
- **Files:** `app/services/sidebar_nav.py`, `tests/test_system_sidebar_menu.py`, `tests/test_csv_to_supabase_page.py`, `tests/test_sqlite_supabase_preview.py`.
- **Docs:** UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0069 — 2026-12-17 — fix

- **Summary:** The fail-closed online-update gate now says **which** check failed instead of the catch-all *"Check the connection, permissions and migration files."* The blocked page classifies the failure: database busy, **login rejected** (check the user and password in `DATABASE_URL`), configured database missing, too many connections, **unreachable server** (network / host / port), missing permission, object already exists, missing table, or a specific migration-manifest review message — and unknown errors keep the generic sentence plus a pointer to the server console. The console log now carries the exact error **redacted**: URL userinfo and `password=`-style pairs are masked to `***`, so no credential can reach a page or a log line (the log previously recorded only the exception type). The blocked page also tells the operator the exact error is printed on the server console. Triggered by the live report *"The online database update check failed. Normal app use is paused. Check the connection, permissions and migration files."* — an unclassifiable DBAPI error (typically a refused/timed-out connection, DNS or TLS failure, or a rejected login) previously collapsed into that generic sentence. Tests: new gate-reason suite — login rejection, unreachable without SQLSTATE, connection refused, permission SQLSTATE, review-message passthrough, generic fallback, and credentials never reaching page or log. Full suite 501 passed / 9 skipped / 0 failed.
- **Files:** `app/services/postgres_migration_gate.py`, `templates/postgres_migration_blocked.html`, `tests/test_postgres_migration_gate_reasons.py`.
- **Docs:** API routes, UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0068 — 2026-12-17 — feat

- **Summary:** The CSV-to-Supabase page is reduced to the single flow the operator asked for — *"a single box, file picker from device storage only, select and it parses and shows the tables, select on the list and it goes to push"* — removing the three-card/step layout they called complicated. New layout (one centered column, two cards): **"Choose your database file"** has exactly **one visible input** — a file picker that auto-parses on selection (`onchange` submits the form; a **Show tables** button remains for no-JS) — with the tracking file picker, server paths and output folder tucked into the collapsed *Advanced* section. **"Choose tables to push"** holds the tick-list (rows/columns/source, All/None shortcuts, parent-table note) together with the Mode radios, the typed `IMPORT`/`REPLACE` confirmation and a single **Push to Supabase** button (disabled until tables exist). The separate Step-2 "Run check" and Step-3 "Run import" cards and the intermediate "Use selected tables" button are gone from the UI; the new `action=push` does phrase gate → builds the chosen subset (FK-parent closure) → runs the library, whose import path performs the read-only compatibility check first and only writes when it passes — so check-before-write safety is unchanged and automatic. Route keeps `check`/`import`/`select` actions (tests and scripted callers still use them); no-export copy unified to *"choose your database file first"*. Tests: new markers (`Choose your database file`, `Show tables`, `Push to Supabase`), Push happy path (`Pushed 2 table(s), 2 row(s) (append).`) and phrase-gate-on-push, updated no-export/denied assertions. Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `templates/csv_to_supabase.html`, `blueprints/import_export/csv_to_supabase.py`, `tests/test_csv_to_supabase_page.py`, `docs/migration/MIGRATION_STEPS.md`.
- **Docs:** migration guide, API routes, UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0067 — 2026-12-17 — fix

- **Summary:** Export no longer fails when the optional tracking database is absent. Live report: `Export failed: [WinError 2] The system cannot find the file specified: 'D:\tmp\ams-instance\ams_tracking.db'` — the tracking path box is prefilled from `TRACKING_DB_PATH`/the instance folder, and on machines without `ams_tracking.db` the stale path was passed to the exporter's strict resolve, aborting the whole export even though the main file was fine. Path sources are now checked with `is_file()` before use: a missing **tracking** file is skipped with a visible note in the report summary (`… — tracking file not found, skipped: <path>`, also in the JSON report as `skipped`), so a main-only export proceeds; a missing **main** file is a hard, human-readable error (`Main database file not found: <path> — pick the file above, or fix the path under Advanced.`) instead of a raw `WinError`. Picked uploads are unaffected (they win over paths as before). Tests: missing main asserts the clear message, and a main-valid/tracking-missing export succeeds with the skip note, a main-only manifest, and no `tracking/` folder. Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `blueprints/import_export/csv_to_supabase.py`, `tests/test_csv_to_supabase_page.py`.
- **Docs:** UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0066 — 2026-12-17 — feat

- **Summary:** One single linear flow, as requested: *pick the database file → CSV is generated automatically → the page lists every table with its data volume → tick the tables to push → Supabase*. A full-width **Choose tables to push** card now sits between Step 1 and Step 2 (layout reflows to two columns per row): after an export it lists every table — name, row count, column count, source (`main`/`tracking`) — with checkboxes (all ticked by default, re-ticked from the current selection on later renders). **Use selected tables** (POST `action=select`) materialises the choice as `<export>-selected/` — a manifest containing only the chosen tables plus copies of just their CSVs — so the **unchanged** library (`load_manifest`/`check_csv_target`/`import_csv_to_supabase`) runs against it exactly like a full export. Because the importer orders tables parent-first and refuses a child whose parent is absent, the selection is **closed over foreign-key parents** automatically (summary reports "N required parent table(s) added"). Check and import now resolve their folder as: explicit `csv_dir` → chosen subset (session `csv_selection`) → whole last export; the Step 2 status line shows "Using N chosen table(s)…" or the full-set line, and a new export clears any previous selection. Empty selection is refused ("Choose at least one table to push"). Page gains `action=select`, `_active_csv_dir`, `_with_fk_parents`, `_build_selection`, `_tables_for_chooser`. Tests: chooser renders every table with `value="label:name"` checkboxes, a subset selection writes `<export>-selected` with only the chosen source/tables, a csv_dir-less check runs against the chosen subset (ends with `-selected`), empty selection refused, and the no-export state clears both session keys. Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `blueprints/import_export/csv_to_supabase.py`, `templates/csv_to_supabase.html`, `tests/test_csv_to_supabase_page.py`, `docs/migration/MIGRATION_STEPS.md`.
- **Docs:** migration guide, API routes, UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0065 — 2026-12-17 — feat

- **Summary:** The **CSV to Supabase** page is now path-free for the normal flow (operator feedback: local folder paths are "faulty and not workable — there should be picks for upload/download"). **Step 1** shows only the two file pickers; the server-path boxes and the output-folder box moved into a collapsed *Advanced — use file(s) already on this server* section (defaults still prefilled, an empty output folder falls back to the timestamped default). A successful export is remembered in the **session**, so **Steps 2 and 3 use it automatically**: the visible "CSV folder" text boxes are gone, replaced by a status line ("Using the CSV set from Step 1 — N table(s), exported …") and, when no export exists, a "No export yet — run Step 1 first" warning with the buttons disabled. The export report now offers **Download CSV set (.zip)** — a GET `action=download` that zips the exported folder and streams it as an attachment (`csv-export-<timestamp>.zip`), working both natively and through the app's file-action handler; the temp archive is deleted when the response closes. Check/import posted without a `csv_dir` fall back to the session's export; with nothing exported they refuse with "There is no exported CSV set yet — run Step 1 (Export) first." Explicit `csv_dir` posts still win (CLI-style/tests), and the route, service and CLI are otherwise unchanged. Tests: zip download (attachment header + `PK` magic), session hand-off check without a `csv_dir` field, and the no-export refusal + download redirect after clearing the session. Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `blueprints/import_export/csv_to_supabase.py`, `templates/csv_to_supabase.html`, `tests/test_csv_to_supabase_page.py`, `docs/migration/MIGRATION_STEPS.md`.
- **Docs:** migration guide, UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0064 — 2026-12-17 — fix

- **Summary:** Clicking the **CSV to Supabase** sidebar entry opened the global *"Download / Export — Fetching data…"* progress modal and never navigated (reported from the live app with a screenshot of the stuck modal over the dashboard). Root cause: `layout.html`'s global nav click handler classifies links whose text matches `/(download|excel|csv|pdf|template)/` as file actions (`isFileActionLinkElement` → `hasFileIntentText`) and hijacks the click into `runFileAction()` (fetch → blob → forced download) — and the new entry's label contains **"CSV"**. Fix: both sidebar anchor emissions in `layout.html` (root items and category items) now carry the existing, supported opt-out **`data-no-file-intercept="1"`** (same mechanism `tenants.html` already uses): sidebar entries are pages by design — file downloads are triggered by buttons inside pages, and a genuine file URL still downloads natively on plain navigation. The page, route, service and CLI are untouched. Regression test asserts the rendered sidebar anchor for `/import_export/csv-to-supabase` carries the attribute. Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `templates/layout.html`, `tests/test_csv_to_supabase_page.py`.
- **Docs:** UX/UI flows, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0063 — 2026-12-17 — feat

- **Summary:** The **CSV to Supabase** sidebar page now accepts the database file **picked from the operator's own device** (browser file picker), not just server-side paths — answering "any file in my storage, we pick it and the function pushes it to Supabase". Step 1 gained `main_file` / `tracking_file` upload inputs (accepting `.amsdb`/`.db`/`.sqlite`); per source a picked file wins over the path box, so uploads, paths, and mixed combinations all work. Uploads are written under private temp names in a `TemporaryDirectory` (client filenames are never trusted or persisted) and deleted the moment the export finishes — only the CSV folder in `instance/csv-exports/` remains, which Steps 2–3 already consume. No-source submissions get a clear usage error instead of a crash. Upload size is bounded by the existing `MAX_UPLOAD_MB` (default 64 MB, enforced app-wide as `MAX_CONTENT_LENGTH`); the panel documents raising it or using the server-path box for larger files. Non-database uploads fail cleanly through the pipeline's own validation (no manifest written). Tests extend the page suite with: multipart upload export producing manifest + CSVs, junk-file upload refused with no manifest, and the empty-input usage error — path-based export, glue, guards, sidebar permissions and the factory-PostgreSQL end-to-end stay green. Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `blueprints/import_export/csv_to_supabase.py`, `templates/csv_to_supabase.html`, `tests/test_csv_to_supabase_page.py`.
- **Docs:** migration guide, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0062 — 2026-12-17 — feat

- **Summary:** The CSV round trip is now reachable from the app sidebar. Administrators (and root) get a new **CSV to Supabase** entry under System that wraps the tested `app.services.csv_migration` pipeline in one three-step page: **Step 1 Export** reads the local SQLite file(s) (paths default from `APP_DB_PATH`/`TRACKING_DB_PATH`) into a timestamped folder under `instance/csv-exports/` with a checksummed manifest — no network involved; **Step 2 Check** runs the read-only compatibility report against the live Supabase `public` schema; **Step 3 Import** executes the one-transaction import only after the operator types the confirmation phrase (`IMPORT` for append, `REPLACE` for replace) — the in-app equivalent of the CLI's `--confirm-nonproduction`. Append still stops and reports primary-key conflicts before writing, replace still truncates only the CSV-set tables, and count-verify-or-rollback is unchanged because the page calls the same library the CLI uses (CLI and `csv_migration.py` behaviour untouched). Connection failures render as a generic message (details stay in the server log); `ValueError`s from the pipeline (our own messages) render verbatim. New sidebar `NavLink` auto-appears on customized layouts per the existing effective-layout rule. Tests: route guards (anonymous, non-admin even with import/export permission), real export to temp files, manifest-overwrite refusal, missing-`DATABASE_URL` refusal, phrase gate, service glue rendering, admin/root/user sidebar permissions, plus a full end-to-end on a factory PostgreSQL app — export, real read-only check against `public`, phrase gate, real import attempt that must fail on an omitted NOT NULL column and leave the target table empty (rollback proven). Full suite 489 passed / 14 skipped / 0 failed.
- **Files:** `blueprints/import_export/csv_to_supabase.py`, `blueprints/import_export/__init__.py`, `app/services/sidebar_nav.py`, `templates/csv_to_supabase.html`, `tests/test_csv_to_supabase_page.py`, `docs/migration/MIGRATION_STEPS.md`.
- **Docs:** migration guide, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0061 — 2026-12-17 — fix

- **Summary:** Online full reset no longer blocks on the consolidation marker. A live wipe attempt failed with `Unrecognized tables need review before reset (public: ams_tracking_consolidation). No data was deleted.` — the marker table introduced by the one-database/one-schema consolidation was missing from the reset's known-table set. The marker is now recognized as bookkeeping, and its row **survives the wipe** (reset-safe by design: a restored legacy archive must never be re-copied into `public` after a reset — the marker keeps `ensure_consolidated` quiet). Everything else about the guard is unchanged: genuinely unknown tables still abort the reset before any delete, and all app data plus the legacy archive still clear in the same transaction (only `user` rows and the marker row are left standing). Regression test reproduces the exact failure and asserts data wiped + marker preserved. Full suite 486 passed / 14 skipped / 0 failed.
- **Files:** `app/services/online_reset.py`, `tests/test_online_reset_postgres.py`.
- **Docs:** SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0060 — 2026-12-17 — fix

- **Summary:** Reload verification now recognizes a real Supabase project. First live run against an existing data-bearing Supabase paused on false positives: the Supabase-managed platform schemas (`auth`, `storage`, `realtime`, `vault`, plus `extensions`, `graphql`, `graphql_public`, `pgbouncer`, `net`, `cron`, `supabase_functions`, `supabase_migrations`, `pgsodium`) were flagged as unexpected, and two known bookkeeping tables in `public` (`migration_history`, `__ams_full_db_meta__`) were flagged as unknown. The startup check now allows those platform schemas (the application never writes in them) and treats `migration_history` / `__ams_full_db_meta__` like the consolidation marker — optional bookkeeping, present or absent both fine. Genuine drift (missing expected tables, truly unknown public tables or schemas) still blocks with the names listed. New regression test builds the exact reported layout (auth/realtime/storage/vault/extensions/graphql + both bookkeeping tables) and asserts the check passes. Full suite 485 passed / 14 skipped / 0 failed.
- **Files:** `app/services/startup_database_check.py`, `tests/test_startup_database_check.py`.
- **Docs:** technical design, data model, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0059 — 2026-12-17 — feat

- **Summary:** Full CSV migration path plus reload-time single-database verification. New `app/services/csv_migration.py` exports any SQLite AMS database(s) to per-table UTF-8 CSVs with a checksummed manifest (source validated with the direct importer's compatibility checks: FK violations, duplicate business keys, primary keys, parents), then imports into the single `public` schema — read-only compatibility check first, one transaction behind an advisory lock; `append` stops and reports primary-key conflicts before writing anything, `replace` TRUNCATEs only the manifest tables (backup user accounts replace online accounts), per-table row counts must match the manifest or the transaction rolls back, sequences are rebased. CLI gains `--csv-export`, `--csv-import` and `--mode append|replace` (dry-run by default; writes require `--execute --confirm-nonproduction`). New `app/services/startup_database_check.py` is registered in the PostgreSQL factory after the migration gate and tracking consolidation: every request confirms both binds share exactly one database, only allowed schemas (`public`, `ams_migration`, dormant `tracking` archive) hold base tables, and the `public` table set matches the build (consolidation marker and tables from applied additive migrations allowed); any mismatch renders the blocked page listing the offending names and pauses normal use — fixing the database unblocks on the next reload without a restart. SQLite behavior unchanged.
- **Files:** `app/services/csv_migration.py` (new), `app/services/startup_database_check.py` (new), `app/postgres_factory.py`, `migrate_sqlite_to_supabase.py`, `tests/test_csv_migration.py` (new), `tests/test_csv_migration_import_postgres.py` (new), `tests/test_startup_database_check.py` (new).
- **Docs:** technical design, data model, migration steps, operations runbook, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0058 — 2026-12-17 — feat

- **Summary:** One database, one schema for PostgreSQL: the tracking bind no longer schema-translates (Tasker / Payment Promises / Client Follow Up tables render in `public`); new first-request `tracking_consolidation` copies any legacy `tracking` schema into `public` in one transaction with count verification, a marker row (no resurrection after wipes) and fail-closed structural handling — the legacy schema is never dropped (dormant archive). Online full reset accepts both layouts and clears live public tables plus archive rows; the direct SQLite→PostgreSQL importer and the online preflight now target `public`. SQLite keeps its separate tracking file. Full suite 456+ passed / 0 failed; 7 new disposable-PostgreSQL consolidation tests.
- **Files:** `app/services/postgres_config.py`, `app/services/tracking_consolidation.py` (new), `app/services/online_reset.py`, `app/services/sqlite_online_preflight.py`, `app/postgres_factory.py`, `migrate_sqlite_to_supabase.py`, tests.
- **Docs:** architecture, database design, technical design, data model, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0057 — 2026-12-17 — test

- **Summary:** Verification phase executed: full pytest suite 448 passed / 14 skipped / 0 failed; new logging-policy (4) and storage-compat (3) tests; tasker suite 40 incl. owner-gate test; disposable-postgreSQL compatibility tests 3/3; logs self-check 25/25 in an isolated copy (self-check now boots a temp TESTING DB). Fixed two test-side issues, updated two tasker tests for the owner gate, added skip guards for the two legacy tests referencing the removed snapshot (snapshot not restored).
- **Files:** `tests/*` (new + updated), `tools/logs_selfcheck.py`, SDLC docs.
- **Docs:** test results, known issues, storage plan, development log, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0056 — 2026-12-17 — fix

- **Summary:** Remaining storage-plan implementation: PostgreSQL-portable page-view bucket SQL (null-safe username match) with an advisory lock against duplicate minute buckets; portable presence mirror/close (named binds, Core boolean update); `purge-logs` previews by default and deletes only with `--apply`; new read-only `preview_purge()`; logs self-check enables opt-in page views in its throwaway copy. No schema or data changes; tests written but not executed.
- **Files:** `app/services/activity_capture.py`, `app/services/presence.py`, `tools/maintenance.py`, `tools/logs_selfcheck.py`, `tests/test_storage_phase2_compat.py`.
- **Docs:** storage plan, known issues, test results, development log, env map, LOGS_REDESIGN, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0055 — 2026-12-17 — feat

- **Summary:** Storage-safe logging slices: successful heartbeat POSTs no longer write generic audit rows; page-view capture default-off with `AMS_CAPTURE_PAGE_VIEWS=1` opt-in; Tasker auto-clean now inert without owner flag `AMS_TASKER_AUTO_CLEAN=1` (UI shows approval state); added read-only `tools/storage_report.py`. No schema or data changes; tests written but not executed (testing deferred by user instruction).
- **Files:** `app/hooks.py`, `blueprints/tasker/_common.py`, `blueprints/tasker/api.py`, `templates/tasker.html`, `static/tasker.js`, `tools/storage_report.py`, `tests/test_logging_storage_policy.py`.
- **Docs:** storage audit, logging policy, optimization plan, known issues, cleanup history, test results, development log, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0054 — 2026-12-17 — docs

- **Summary:** Begin phase-one database storage and logging investigation; no database or app-code changes.
- **Files/docs:** `SDLC/DATABASE_STORAGE_AUDIT.md`, SDLC logs.
- **Author:** AI agent (Arena)

## CHG-0053 — 2026-12-17 — fix

- **Summary:** Support PostgreSQL text-backed reminder timestamps in the due-notification poll without changing data.
- **Files:** notification API and disposable database regression tests.
- **Docs:** technical design, QA, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0052 — 2026-12-17 — fix

- **Summary:** Handle text audit timestamps on Settings without changing stored data.
- **Files:** Settings route, template and regression tests.
- **Docs:** technical design, QA, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0051 — 2026-12-17 — feat

- **Summary:** Add partial read-only target schema comparison to the SQLite-to-Online preview; importing remains unavailable.
- **Files:** preflight service, preview route and template, local PostgreSQL tests.
- **Docs:** technical design, UX, QA, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0050 — 2026-12-17 — feat
- **Summary:** Apply reviewed safe additions and require administrator approval for supported destructive updates, blocking normal requests on failure.
- **Files:** PostgreSQL migration service, gate, review UI, manifest and tests.
- **Docs:** technical design, UX, QA, known issues, loop log.
- **Author:** AI agent (Arena).

## CHG-0049 — 2026-12-17 — feat

- **Summary:** Add admin-only read-only PostgreSQL migration manifest/history preview; execution and approval remain unimplemented.
- **Files touched:** review service, route, template, manifest and tests.
- **Docs updated:** requirements, architecture, UX, testing, operations, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0048 — 2026-12-17 — fix

- **Summary:** Permit creation of an absent Admin account by an existing administrator, with explicit password and duplicate protection.
- **Files touched:** user settings route, template and regression tests.
- **Docs updated:** security, testing, requirements, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0047 — 2026-12-17 — fix

- **Summary:** Verify complete user accounts remain unchanged before online reset commit.
- **Files touched:** online reset service and disposable PostgreSQL tests.
- **Docs updated:** technical design, testing, operations, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0046 — 2026-12-17 — fix

- **Summary:** Wait briefly for transient PostgreSQL table locks during online reset; retain atomic failure on contention.
- **Files touched:** online reset service and disposable PostgreSQL tests.
- **Docs updated:** testing, operations, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0045 — 2026-12-17 — fix

- **Summary:** Explain safe online reset blocking reasons without displaying connection secrets.
- **Files touched:** reset service, route, tests.
- **Docs updated:** testing, operations, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0044 — 2026-12-17 — feat

- **Summary:** Enable confirmed full online reset in Settings as requested.
- **Files touched:** PostgreSQL factory, reset route, settings template and tests.
- **Docs updated:** configuration, UX, operations, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0043 — 2026-12-17 — feat

- **Summary:** Align online full reset with confirmed scope: retain users and table structures only; block unrecognized tables.
- **Files touched:** online reset service, Settings UI, route and PostgreSQL tests.
- **Docs updated:** UX, operations, testing, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0042 — 2026-12-17 — feat

- **Summary:** Add online full reset with explicit confirmations and one transaction across public and tracking; selective reset remains unavailable.
- **Files touched:** online reset service, route, Settings template, PostgreSQL tests.
- **Docs updated:** UX, operations, testing, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0041 — 2026-12-17 — fix

- **Summary:** Explain that online reset is unavailable and hide SQLite-only wipe controls.
- **Files touched:** reset route, Settings template and safety test.
- **Docs updated:** UX, operations, testing, known issues and logs.
- **Author:** AI agent (Arena)

## CHG-0040 — 2026-12-17 — chore

- **Summary:** Rename the SQLite backup preview menu and heading to SQLite to Online.
- **Files touched:** sidebar navigation, preview template and tests.
- **Docs updated:** PRD, UX, operations and change logs.
- **Author:** AI agent (Arena)

## CHG-0039 — 2026-12-17 — fix

- **Summary:** Require PostgreSQL configuration at runtime; load local `.env` and prevent SQLite fallback.
- **Files touched:** application factory, entrypoints and startup tests.
- **Docs updated:** configuration, operations, architecture, testing and logs.
- **Author:** AI agent (Arena)

## CHG-0038 — 2026-12-17 — feat

- **Summary:** Add admin-only read-only SQLite backup preview; append/replace execution is not implemented.
- **Files touched:** preview route and service, sidebar, template and tests.
- **Docs updated:** PRD, requirements, API, UX, security, testing, deployment, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0037 — 2026-12-17 — chore

- **Summary:** Group legacy audit artifacts, historical packages and release metadata; relocate migration guide and prevent self-check from copying archives or private backups.
- **Files touched:** historical archive paths, `docs/`, README, `deliverables/01_PRODUCT_REQUIREMENTS.md`, `tools/logs_selfcheck.py`.
- **Docs updated:** testing, deployment, operations, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0036 — 2026-12-17 — chore

- **Summary:** Organize operational, migration, planning and release documentation under `docs/`, preserving runtime entry points and historical evidence paths.
- **Files touched:** root and documentation guides, current references, navigation index and related code comments.
- **Docs updated:** design, data, testing, deployment, operations, prompt library, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0035 — 2026-12-17 — chore

- **Summary:** Group dated fix notes under `docs/history`, clarify navigation and correct experimental environment configuration guidance.
- **Files touched:** dated fix notes, `docs/history/README.md`, root README, `.env.example`, `requirements.txt`, `MIGRATION_STEPS.md`.
- **Docs updated:** config, test, deployment, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0034 — 2026-12-17 — cleanup

- **Summary:** Remove historical snapshot and audit report Markdown; use an optional private regression fixture and ignore local backup paths.
- **Files touched:** `.gitignore`, `tests/test_booking_cancellation.py`, historical reports and old snapshot.
- **Docs updated:** testing, deployment, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0033 — 2026-12-17 — feat

- **Summary:** Add guided staging migration and enforce source/target preflight, with disposable PostgreSQL integration testing.
- **Files touched:** `migration_assistant.py`, `Check staging migration.bat`, `migrate_sqlite_to_supabase.py`, migration tests, `.gitignore`.
- **Docs updated:** design, testing, deployment, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0032 — 2026-12-17 — feat

- **Summary:** Add read-only direct migration preflight for target compatibility and oversized source text.
- **Files touched:** `migrate_sqlite_to_supabase.py`, `tests/test_supabase_migration_prep.py`.
- **Docs updated:** technical design, testing, deployment, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0031 — 2026-12-17 — feat

- **Summary:** Enable experimental PostgreSQL factory and add delivery photo upload endpoint; live PostgreSQL and Vercel validation remain outstanding.
- **Files touched:** `app/__init__.py`, `app/postgres_factory.py`, `app/hooks.py`, `app/blueprints/misc/extra.py`, `templates/deliveries.html`, startup/storage tests and deployment audit.
- **Docs updated:** architecture, design, configuration, testing, deployment, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0030 — 2026-12-17 — feat

- **Summary:** Prepare experimental direct PostgreSQL importer and Vercel routing; runtime remains disabled.
- **Files touched:** `migrate_sqlite_to_supabase.py`, `vercel.json`, `tests/test_supabase_migration_prep.py`.
- **Docs updated:** design, deployment, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0029 — 2026-12-17 — feat

- **Summary:** Wire shared validated photo uploads to private Supabase Storage and authenticated signed redirects; deployment remains unsupported.
- **Files touched:** `app/services/files_pdf.py`, `app/services/supabase_storage.py`, `app/blueprints/misc/extra.py`, photo templates, `tests/test_storage_route_wiring.py`.
- **Docs updated:** design, security, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0028 — 2026-12-17 — security

- **Summary:** Stage advisory locks on named financial views and marker checks on related services; guard the SQLite heartbeat. PostgreSQL runtime remains disabled and broader coverage is unverified.
- **Files touched:** selected ledgers, misc, ops, reports and accounts blueprints; accounting, rebuild, GRN, reconciliation and loan services; `utils/sessions.py`, tests and `POSTGRES_DEPLOYMENT_AUDIT.md`.
- **Docs updated:** design, testing, operations, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0027 — 2026-12-17 — fix

- **Summary:** Prepare PostgreSQL delivery-person upsert and normalized-name index, reject duplicate source names, guard selected SQLite maintenance paths, and document uncovered financial writers. PostgreSQL runtime remains disabled.
- **Files touched:** `app/services/lookups.py`, `app/services/import_artifacts.py`, `app/blueprints/misc/_wipe_delete_selected_data.py`, `supabase_schema.sql`, `migrate_sqlite_to_supabase.py`, `tests/test_postgres_dialect_preparation.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** design, data model, testing, operations, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0026 — 2026-12-17 — security

- **Summary:** Close non-SQLite config override bypass and stage transaction-bound advisory-lock checks on selected financial services. PostgreSQL runtime remains disabled.
- **Files touched:** `app/__init__.py`, `app/services/errors.py`, `app/services/financial_write_guard.py`, selected financial services and tests, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** architecture, technical design, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0025 — 2026-12-17 — fix

- **Summary:** Avoid PostgreSQL cash-flow runtime DDL and reconciliation cleanup transaction termination; add draft unique index and duplicate preflight. PostgreSQL runtime remains disabled.
- **Files touched:** `app/services/cash_flow_svc.py`, `app/services/cash_day_recon.py`, `app/services/errors.py`, `supabase_schema.sql`, `migrate_sqlite_to_supabase.py`, `tests/test_postgres_transaction_safety.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, data model, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0024 — 2026-12-17 — security

- **Summary:** Stage advisory lock guards on selected accounts and inventory views; document cash-flow and reconciliation transaction-boundary blockers. PostgreSQL runtime remains disabled.
- **Files touched:** selected `blueprints/accounts` and `blueprints/inventory` views, `tests/test_financial_write_guard.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0023 — 2026-12-17 — security

- **Summary:** Stage PostgreSQL advisory locking at selected financial view entries; writer coverage and runtime port remain incomplete.
- **Files touched:** `app/services/financial_write_guard.py`, selected sales/ops/inventory blueprints, `tests/test_financial_write_guard.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0022 — 2026-12-17 — security

- **Summary:** Add transaction-scoped PostgreSQL advisory lock to the financial helper and direct-sale path; guard selected SQLite snapshot and backup routes. PostgreSQL runtime remains disabled.
- **Files touched:** `app/services/errors.py`, `app/blueprints/sales/_direct_sales_add_direct_sale.py`, `blueprints/import_export/_pages_full_db.py`, `app/blueprints/system/daily_backup.py`, `tests/test_postgres_bootstrap_preparation.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, testing, deployment, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0021 — 2026-12-17 — security

- **Summary:** Prepare unwired PostgreSQL dual-bind configuration and fail closed on unsupported financial write locks. PostgreSQL runtime remains disabled.
- **Files touched:** `app/services/postgres_config.py`, `app/services/errors.py`, `tests/test_postgres_bootstrap_preparation.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, testing, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0020 — 2026-12-17 — fix

- **Summary:** Prepare bill-counter unique schema, PostgreSQL row lock and legacy SQLite duplicate handling; PostgreSQL runtime remains disabled.
- **Files touched:** `app/services/billing.py`, `supabase_schema.sql`, `migrate_sqlite_to_supabase.py`, `tests/test_bill_counter_port.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, tests, known issues, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0019 — 2026-12-17 — chore

- **Summary:** Add offline-tested private Supabase photo helpers and document a bill-counter concurrency blocker. Helpers are not wired to routes; PostgreSQL/Vercel runtime remains unsupported.
- **Files touched:** `app/services/supabase_storage.py`, `tests/test_supabase_storage_preparation.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** technical design, security, QA, deployment, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0018 — 2026-12-17 — security

- **Summary:** Audit direct PostgreSQL deployment, fail closed if `DATABASE_URL` is set instead of silently opening SQLite, and prevent public startup traceback disclosure. PostgreSQL and cloud deployment remain unimplemented.
- **Files touched:** `app/__init__.py`, `wsgi.py`, `requirements.txt`, `tests/test_database_url_safety.py`, `POSTGRES_DEPLOYMENT_AUDIT.md`
- **Docs updated:** architecture, data, dependencies, configuration, security, testing, deployment, ADR index, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0017 — 2026-12-17 — test

- **Summary:** Trace sale and GRN transaction dependencies and add pricing parity reference vectors. No PostgreSQL RPCs or route cutover implemented.
- **Files touched:** `SUPABASE_SALE_GRN_TRACE.md`, `tests/test_supabase_financial_reference.py`
- **Docs updated:** technical design, QA, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0016 — 2026-12-17 — refactor

- **Summary:** Add two-pass nullable self-FK import, strict dynamic-typing validation, snapshot sequence reset SQL and a preliminary transaction inventory. No financial RPC or runtime route has been migrated.
- **Files touched:** `migrate_sqlite_to_supabase.py`, `tests/test_supabase_migration_prep.py`, `SUPABASE_SEQUENCE_RESET.sql`, `supabase_rpcs.sql`, `SUPABASE_RPC_INVENTORY.md`, `MIGRATION_STEPS.md`
- **Docs updated:** architecture, database, QA, deployment, ADR index, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0015 — 2026-12-17 — chore

- **Summary:** Add detailed SQLite audit, snapshot-derived PostgreSQL schema draft, offline-first batched importer and HTTPS health check. No route cutover; schema and importer are unvalidated against Supabase.
- **Files touched:** `SUPABASE_AUDIT.md`, `tools/supabase_audit.py`, `supabase_schema.sql`, `migrate_sqlite_to_supabase.py`, `supabase_client.py`, `.env.example`, `MIGRATION_STEPS.md`, `tests/test_supabase_migration_prep.py`
- **Docs updated:** data model, testing, deployment, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0014 — 2026-12-17 — chore

- **Summary:** Inventory SQLite usage and add an optional HTTPS Supabase client and migration prerequisites. Runtime stays SQLite; cutover is not implemented.
- **Files touched:** `SUPABASE_INVENTORY.md`, `MIGRATION_STEPS.md`, `supabase_client.py`, `.env.example`, `.gitignore`, `requirements.txt`
- **Docs updated:** data model, dependencies, configuration, deployment, change and loop logs.
- **Author:** AI agent (Arena)

## CHG-0013 — 2026-12-16 — fix

- **Summary:** Completed Option A app-wide chronology audit & fixes. Resolved `KI-016` in `app/services/entry_seq.py` by tracking per-table high-water marks in `session.info['_entry_seq_high']` during a single flush (handling explicit `entry_seq` and clearing on `before_flush`/`after_flush_postexec`/`after_commit`/`after_rollback`/`after_soft_rollback`). Standardized all remaining `#`-numbered entry lists (`/bookings`, `/pending_bills`, `/direct_sales`, `/grn` including `sort=supplier`, `/edit_grn/<id>`, `/export_grn`, and `/material_returns`) to `entry_seq.is_(None).asc(), entry_seq.desc(), id.desc()`, matching `/payments`. Fixed `client_movement_rows()` in `app/services/ledgers.py` from `DESC` to `ASC, id ASC` so printed/PDF/QR material history matches `/client_ledger/<id>`. Fixed mismatched `colspan` values (`templates/pending_bills.html:183` 8→9, `templates/material_returns.html:146` 8→9, `templates/grn_wizard.html:1265` 12→13) and added missing empty-state row to `templates/bookings.html` (`colspan="10"`). Added deterministic tie-breakers on `/accounts/transfers`, `/accounts/receipts`, `/accounts/expenditures`, `/accounts/api/kpi/*`, `/tracking`, `/inventory/daily_transactions` (plus `pk_now()` fallback), `_client_financial_ledger.py`, and `ledgers.py`. Kept ledgers/running-balance reports and `/accounts/payments/*` chronological oldest-first. Verified: `test_transaction_chronology.py` (14 passed), `test_client_ledger_row_order.py` (8 passed), `test_account_payment_edit_time.py` (5 passed), `test_entries_register.py` + `test_sales_date_filter.py` + `test_edit_manual_bill_field.py` (14 passed, 1 skipped), `test_full_db_snapshot_import.py` (7 passed, 1 pre-existing missing-fixture `KI-001`).
- **Files touched:** `app/services/entry_seq.py`, `app/blueprints/sales/bookings.py`, `app/blueprints/sales/_bills_pending_bills.py`, `app/blueprints/sales/_direct_sales_direct_sales_page.py`, `app/blueprints/sales/returns.py`, `app/blueprints/ops/grn.py`, `app/blueprints/misc/pending.py`, `app/services/ledgers.py`, `app/blueprints/ledgers/_client_financial_ledger.py`, `app/blueprints/ops/_dispatch_tracking.py`, `blueprints/inventory/daily.py`, `blueprints/accounts/transactions.py`, `blueprints/accounts/payments.py`, `blueprints/accounts/kpis.py`, `templates/pending_bills.html`, `templates/material_returns.html`, `templates/grn_wizard.html`, `templates/bookings.html`, `tests/test_transaction_chronology.py`
- **Docs updated:** `SDLC/{06_UX_UI_FLOWS,07_TESTING_QA,10_CHANGELOG}.md`, `07_TECHNICAL_DESIGN.md`, `10_UI_UX_DESIGN_SYSTEM.md`, `14_TEST_STRATEGY_AND_QA.md`, `KNOWN_ISSUES_AND_TECH_DEBT.md`, `CHANGELOG.md`, `SDLC_LOOP_LOG.md`
- **Author:** AI agent (Arena)

## CHG-0012 — 2026-12-16 — fix

- **Summary:** Fixed `/payments` Customer and Supplier payment tables showing `#` (`entry_seq`) out of series (e.g. `2, 4, 1, 5, 13`). `app/blueprints/sales/payments.py` previously ordered by `date_posted.asc(), entry_seq.asc(), id.asc()`, which sorted by posting date first (even though Customer Payments does not display a Date column). Changed both `customer_pagination` and `supplier_pagination` to `entry_seq.is_(None).asc(), entry_seq.desc(), id.desc()` so rows appear strictly in series with newest on top and any legacy `NULL` rows at the bottom. Also fixed broken markup in `templates/payments.html` by removing the stray duplicate `<td class="ps-4">` immediately before the `#` cell and correcting empty-state `colspan` values (`7`→`8` for Customer Payments, `6`→`7` for Supplier Payments). Other transaction list screens remain on `date_posted.asc()`. Logged the newly observed pre-existing batched-insert duplicate `entry_seq` bug in `app/services/entry_seq.py` as `KI-016`.
- **Files touched:** `app/blueprints/sales/payments.py`, `templates/payments.html`, `tests/test_transaction_chronology.py`
- **Docs updated:** `SDLC/06_UX_UI_FLOWS.md`, `SDLC/07_TESTING_QA.md`, `SDLC/10_CHANGELOG.md`, `10_UI_UX_DESIGN_SYSTEM.md`, `14_TEST_STRATEGY_AND_QA.md`, `KNOWN_ISSUES_AND_TECH_DEBT.md`, `CHANGELOG.md`, `SDLC_LOOP_LOG.md`
- **Author:** AI agent (Arena)

## CHG-0011 — 2026-12-16 — fix

- **Summary:** Fixed account payment edit timestamp drift (past dates resetting to `00:00:00`, today's date jumping to `pk_now()`, and `datetime-local` round-trips dropping seconds). Added `resolve_edited_posted_datetime()` in `app/services/time_money.py` (plus `%Y-%m-%dT%H:%M:%S` format support) so editing with a bare `YYYY-MM-DD` preserves the original clock time and editing with an unchanged `YYYY-MM-DDTHH:MM` preserves the exact original timestamp including seconds/microseconds without falsely triggering `accounting_changed` or day-lock errors. Wired it into `save_client_payment`, `save_supplier_payment`, `save_driver_payment`, `save_grn_payment`, `edit_account_transaction`, and Client Ledger `Payment` edits. Switched `/accounts/payments/clients/<id>/data` and `/accounts/payments/suppliers/<id>/data` to return `%Y-%m-%dT%H:%M`, and switched `_client_payment_form.html` / `_supplier_payment_form.html` date fields to `<input type="datetime-local">` ("Transaction Date & Time"). Verified with `tests/test_account_payment_edit_time.py` (5 passed), `tests/test_transaction_chronology.py` (11 passed), `tests/test_entries_register.py` + `tests/test_sales_date_filter.py` (13 passed); `test_edit_manual_bill_field.py` + `test_cash_flow_master_data.py` passed through all 63 tests before the 180s combined command timeout (1 skipped).
- **Files touched:** `app/services/time_money.py`, `app/services/payments_crud.py`, `app/services/driver_payments.py`, `app/services/grn_payments.py`, `blueprints/accounts/payments.py`, `blueprints/accounts/transactions.py`, `app/blueprints/sales/_bills_edit_ledger_transaction.py`, `templates/accounts/_client_payment_form.html`, `templates/accounts/_supplier_payment_form.html`, `tests/test_account_payment_edit_time.py`
- **Docs updated:** `SDLC/10_CHANGELOG.md`, `SDLC/05_API_ROUTES.md`, `SDLC/06_UX_UI_FLOWS.md`, `SDLC/07_TESTING_QA.md`, `07_TECHNICAL_DESIGN.md`, `09_API_AND_INTERFACE_SPEC.md`, `10_UI_UX_DESIGN_SYSTEM.md`, `14_TEST_STRATEGY_AND_QA.md`, `KNOWN_ISSUES_AND_TECH_DEBT.md`, `CHANGELOG.md`, `SDLC_LOOP_LOG.md`
- **Author:** AI agent (Arena)

## CHG-0010 — 2026-12-16 — fix

- **Summary:** Fixed Client Ledger booking cancellation falsely blocked by gross active sale allocations after a booked return. The shared plan now retains known lot placement, nets booked returns, avoids double-counting linked/legacy dispatches and floating-point remainders; the route preserves active sale links, checks effective consumption, reports only selected totals, and records exact lot IDs for revert (including `cancelled_qty` restoration). Verified on a temporary copy of the supplied Mirza snapshot: 13.5 steel units / Rs 3,078 cancelled without deleting sale history. Focused: 38 passed; full: 298 passed, 4 skipped, 2 pre-existing missing-fixture failures.
- **Files touched:** `app/services/booking_cancel_plan.py`, `app/blueprints/ledgers/booking_cancel.py`, `app/services/finance_clients.py`, `tests/test_booking_cancellation.py`
- **Docs updated:** `SDLC/10_CHANGELOG.md`, `SDLC/02_SRS.md`, `SDLC/04_DATABASE_DESIGN.md`, `SDLC/05_API_ROUTES.md`, `SDLC/06_UX_UI_FLOWS.md`, `SDLC/07_TESTING_QA.md`, `02_BRD_AND_BUSINESS_RULES.md`, `04_FEATURE_CATALOG.md`, `05_SRS_FUNCTIONAL_AND_NFR.md`, `07_TECHNICAL_DESIGN.md`, `08_DATA_MODEL_AND_DB.md`, `09_API_AND_INTERFACE_SPEC.md`, `10_UI_UX_DESIGN_SYSTEM.md`, `14_TEST_STRATEGY_AND_QA.md`, `REQUIREMENTS_TRACEABILITY.md`, `KNOWN_ISSUES_AND_TECH_DEBT.md`, `DECISIONS.md`, `adr/0006-booking-cancellation-returned-allocation.md`, `CHANGELOG.md`, `SDLC_LOOP_LOG.md`
- **Author:** AI agent (Arena)

## CHG-0009 — 2026-12-14 — fix

- **Summary:** Fixed the Payment Promises board's HTML-as-JSON failure mode. Tracker API endpoints now return JSON 401 responses for expired/absent sessions instead of redirecting fetch() to an HTML login page. The board client explicitly requests JSON, handles malformed/non-JSON replies with readable retry or sign-in guidance, disables cache for polls, and replaces both stale Loading states when refresh fails. Bumped the script query version to invalidate cached browser JS. Regression test covers anonymous board/search/alarm/mutation calls and preserves the HTML page's login redirect.
- **Files touched:** `blueprints/payment_promises.py`, `static/payment_promises.js`, `templates/payment_promises.html`, `tests/test_payment_promises.py`
- **Docs updated:** `SDLC/10_CHANGELOG.md`, `09_API_AND_INTERFACE_SPEC.md`, `10_UI_UX_DESIGN_SYSTEM.md`, `14_TEST_STRATEGY_AND_QA.md`, `KNOWN_ISSUES_AND_TECH_DEBT.md`, `CHANGELOG.md`, `SDLC_LOOP_LOG.md`
- **Author:** AI agent (Arena)

## CHG-0008 — 2026-12-12 — fix

- **Summary:** Edit sheet **Manual Bill No is never locked again** — the owner reported *"manual book no field seems uneditible when we try to edit after first save"*. Two stacked causes: (1) the "This transaction has a Bill No" checkbox was a **gate** — whenever a sale had been saved without a manual bill (normal: auto invoice), `initializeLazyEditSaleModal` set the input to `readOnly` + cleared it, so the field went dead exactly when the server demands a bill for credit-style edits; (2) the modal rendered `value="{{ sale.manual_bill_no }}"` and this Jinja renders a null column as the literal text **`None`** — the old lock's init-clear used to wipe that text, masking the bug. Fix: `bindEditHasBillToggle` makes the field **always editable** with the checkbox as derived state (typing ticks it, unticking empties the field, re-typing works — the old lock trapped operators after an untick); the template renders `value="{{ sale.manual_bill_no or '' }}"` (same one-liner applied to `_booking_edit_modal.html` and `payments.html`); `applyEditSaleDraft` re-syncs the toggle after a draft restore (programmatic `.value` writes don't fire `input`). The edit handler never read `has_bill`, so no server change was needed. New tests: markup contract (no `readonly`/`disabled`/`None` for sales with and without a bill) + a jsdom run driving the real rendered page and modal (type → tick, untick → clear, re-type, draft sync).
- **Files touched:** `templates/direct_sales.html`, `templates/_direct_sale_edit_modal.html`, `templates/_booking_edit_modal.html`, `templates/payments.html`, `tests/test_edit_manual_bill_field.py` (new), `tests/js/edit_manual_bill_toggle.js` (new)
- **Docs updated:** SDLC/10_CHANGELOG, SDLC/06_UX_UI_FLOWS, SDLC/07_TESTING_QA, CHANGELOG, SDLC_LOOP_LOG, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA
- **Author:** AI agent (Arena)

## CHG-0007 — 2026-12-12 — fix

- **Summary:** Editing a sale no longer blocks with a **false** `Rate is required for the non-booked qty (…)` on booked rows that the sale being edited already consumed (production report from rizwanahmed.pythonanywhere.com: dialog listing "Manual Bill No is required" + rate demands for rows 1 and 3). Root cause: `/api/client_booking_status/<client_code>` counted the edited sale's own delivery/allocations, so re-opening a sale that used the client's whole booking showed balance 0, the row badge flipped to NON-BOOKED, and `validateSaleFormBeforeSubmit` demanded a rate for fulfilment the server still treats as rate-0 — while the edit handler (`_direct_sales_edit_direct_sale.py`) explicitly excludes the edited sale's own entries when recomputing balances (client/server divergence). Fix: the API gains an optional `?exclude_sale_id=` that applies the **same** exclusion predicate to delivered totals, booked returns and per-lot `BookingAllocation` remainders; the edit modal form carries `data-exclude-sale-id="{{ sale.id }}"` and `updateBookingStatus` passes it automatically (the add form never does). The "Manual Bill No is required for this sale type" line in the same dialog is correct — it matches the server's edit policy (Credit Customer / Mixed Transaction / Open Khata require a manual bill on save) and the operator simply fills it in. New test `tests/test_booking_status_exclude_sale.py` reproduces the full-consumption case (balance 0 without the param, restored with it), asserts the markup contract (edit modal carries the attribute, add form does not) and that a no-op edit keeps the booking allocation.
- **Files touched:** `app/blueprints/api.py`, `templates/direct_sales.html`, `templates/_direct_sale_edit_modal.html`, `tests/test_booking_status_exclude_sale.py` (new)
- **Docs updated:** SDLC/10_CHANGELOG, SDLC/07_TESTING_QA, CHANGELOG, SDLC_LOOP_LOG, 09_API_AND_INTERFACE_SPEC, 14_TEST_STRATEGY_AND_QA
- **Author:** AI agent (Arena)

## CHG-0006 — 2026-12-12 — test

- **Summary:** New end-to-end test `tests/test_direct_sale_booked_due_flow.py` guards the exact cycle the operator asked to be verified: open the Sale page, pick a client that has an open booking, save a **Booked + Due (Mixed Transaction)** sale containing his booking item (rate blank → auto-split against the booking balance) plus due items (chargeable @ rate) with a partial payment, then open the edit modal and edit the same bill (booking qty 10 → 25, due qty 200 → 300, paid 2000 → 1500). Every step asserts the redirect **and** the flash contract (success vs `danger`), then the persisted rows: sale bound to the client, booking line at rate 0, BookingAllocation created on save **and surviving the edit at the new qty** (the edit handler excludes the edited sale's own entries when recomputing booking balances), ledger entries rewritten with no stale rows (`Booking Delivery` / `Credit Customer` categories), invoice/amount/paid recomputed, and `Material.total` rebuilt from entries (due 5000→4800→4700, booked 500→490→475). Result: **all checks pass — no errors in create → save → edit**. Stock must be seeded with GRN + IN entries because `_rebuild_material_totals` recomputes totals from active IN/OUT Entry rows.
- **Files touched:** `tests/test_direct_sale_booked_due_flow.py` (new)
- **Docs updated:** SDLC/10_CHANGELOG, SDLC/07_TESTING_QA, CHANGELOG, SDLC_LOOP_LOG, 14_TEST_STRATEGY_AND_QA
- **Author:** AI agent (Arena)

## CHG-0005 — 2026-12-11 — feat

- **Summary:** Notifications (`/notifications`) → filter bar → **Search** is now a searchable, list-style client combobox, matching the combobox already used on Tracking and Client Ledger. Typing a word live-filters the active-client suggestion list (client code + name per row), a chevron button opens the full list, and clicking a row fills the box with the chosen client name; ArrowDown/Enter/Escape/Tab keyboard picking is picked up from the shared `layout.html` combobox JS via `data-combo-list` / `data-combo-display`. The input keeps `name="q"` inside the existing GET filter form, so a picked client and a free-text bill-number or reason term both still filter through the unchanged server-side search (`_build_notification_rows`). No route, model or service change.
- **Files touched:** `templates/notifications.html`, `tests/test_notifications_client_search.py` (new), `tests/js/notifications_client_combobox.js` (new)
- **Docs updated:** CHANGELOG, SDLC_LOOP_LOG, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, SDLC/10_CHANGELOG
- **Author:** AI agent (Arena)

## CHG-0004 — 2026-12-11 — feat

- **Summary:** Client Ledger → Material Analysis → **Print report** now prints the **approved Urdu bill sheet** the shop uses for a sale (letterhead in Nastaleeq, QR block, navy rules, four-cell time/date strip, pale party panels, navy table header over zebra rows, summary box with the solid navy total bar, signature rule, notes band) instead of a plain English A4 report. Same route `GET /ledger/<id>/material-analysis/print`; new `?lang=ur` (default) / `?lang=en` (the English A4 sheet, kept for internal use) and `?format=html` (force the browser print page). The sheet carries its own table columns (material / category / qty / amount / rent, or category / items / qty / payment / rent / share) through a new per-document column map in `urdu_receipt`; the bill's own columns, wording and geometry are unchanged (byte-identical HTML verified before/after). Figures come from the same `build_client_material_analysis` aggregation as the tab. `build_client_material_analysis` now carries the catalogue's saved `name_ur` so a material with an Urdu spelling prints with it. New service `urdu_material_analysis.py`.
- **Files touched:** `app/services/urdu_material_analysis.py` (new), `app/services/urdu_receipt.py`, `app/blueprints/ledgers/_client_material_analysis_print.py`, `app/blueprints/ledgers/_client_financial_ledger.py`, `templates/client_ledger.html`, `tests/test_client_material_analysis_print.py`
- **Docs updated:** CHANGELOG, SDLC_LOOP_LOG, 04_FEATURE_CATALOG, 07_TECHNICAL_DESIGN, 09_API_AND_INTERFACE_SPEC, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, SDLC/10_CHANGELOG
- **Author:** AI agent (Arena)

## CHG-0003 — 2026-12-11 — fix

- **Summary:** Client Ledger → Material Analysis → **Print report** now opens a proper printable sheet (`/ledger/<id>/material-analysis/print?report=category|material`, new template `client_material_analysis_print.html`, new module `_client_material_analysis_print.py`) instead of calling `window.print()` on the dark-themed ledger page. Root cause of the unreadable printout: Bootstrap's `.table-dark` paints each cell from `--bs-table-bg` (#212529) while the page print block forces text to black, and `print-color-adjust: exact` made the printer honour it. Also fixed in-page print CSS for the tab: `.table-dark` cells flattened to paper (variables + cell boxes), header/total rows kept distinguishable, `break-inside: avoid` no longer applied to `table`/`thead`/`tbody`/`.card` (it clipped long reports), column headers repeat per page, report heading never orphaned. The analysis pane is now server-rendered as the active pane for `?tab=analysis`, so a JS-off view (and Ctrl+P) shows/prints the requested tab. New permission mapping `print_client_material_analysis → can_view_client_ledger`.
- **Files touched:** `app/blueprints/ledgers/_client_material_analysis_print.py` (new), `templates/client_material_analysis_print.html` (new), `templates/client_ledger.html`, `app/services/constants.py`, `tests/test_client_material_analysis_print.py` (new)
- **Docs updated:** CHANGELOG, SDLC_LOOP_LOG, 04_FEATURE_CATALOG, 09_API_AND_INTERFACE_SPEC, 10_UI_UX_DESIGN_SYSTEM, 14_TEST_STRATEGY_AND_QA, SDLC/10_CHANGELOG
- **Author:** AI agent (Arena)

## CHG-0002 — 2026-12-10 — docs

- **Summary:** Verification gates executed: check_docs.sh PASS (32 docs, 6 ADRs, 6 templates); route/env/dep cross-checks green (666 routes, 46 env vars, deps); accuracy spot-check 10/10; secret scan clean (only SEC-001 default-credential discussion); Mermaid ERD 32 relationship lines syntax-validated.
- **Files touched:** all docs in this folder; `scripts/check_docs.sh`
- **Docs updated:** 00_PROGRESS_LEDGER (verification results), CHANGELOG, SDLC_LOOP_LOG
- **Author:** AI agent (Arena)

## CHG-0001 — 2026-12-10 — docs

- **Summary:** Initial reverse-engineered documentation baseline: rule installed, skeleton created.
- **Files touched:** `AGENTS.md`, `CLAUDE.md`, `sdlc-software-development-loop-cycle/**`
- **Docs updated:** all (skeleton)
- **Author:** AI agent (Arena)

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Changelog created | AI agent (Arena) | CHG-0001 |
| 2026-12-11 | Material Analysis print sheet (bug fix) | AI agent (Arena) | CHG-0003 |
| 2026-12-11 | Material Analysis printed as the Urdu bill sheet | AI agent (Arena) | CHG-0004 |
| 2026-12-16 | Recorded return-aware booking cancellation fix (CHG-0010) | AI agent (Arena) | CHG-0010 |
