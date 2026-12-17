# PostgreSQL/Vercel/Render migration audit — not deployable

The running application remains SQLite-only. A configured `DATABASE_URL` now
fails at factory startup instead of silently opening an unrelated SQLite file.
Do not deploy it with `DATABASE_URL` until the migration below is implemented
and verified. The earlier PythonAnywhere-free-tier HTTPS plan has been superseded
as a user-requested direction, but direct connections do not work on that tier.

## Startup and runtime blockers

- `app/__init__.py` creates the main and separate tracking SQLite databases,
  installs SQLite connection options and runs SQLite-specific boot, migration
  and health checks. `app/services/schema.py`, `auto_migrate.py`, `v44_schema.py`,
  `tracking_db.py`, `instance_files.py` and `health.py` depend on SQLite schema
  discovery, PRAGMAs, file operations or migration SQL. The existing SQLAlchemy
  tracking bind must be migrated deliberately; mapping two engines to the same
  URL does not make cross-bind operations atomic.
- `app/services/billing.py:get_next_bill_no` uses `INSERT OR IGNORE`; PostgreSQL
  requires conflict handling *and* row locking to preserve concurrency. Its
  string-to-integer cast and other `func.date` queries need PostgreSQL behavior
  and timezone tests. Merely replacing syntax does not preserve invariants.
- `app/services/full_wipe.py` uses `PRAGMA defer_foreign_keys` and
  `foreign_key_check`; `utils/sessions.py` writes directly via `sqlite3`, while
  `full_db_sync/`, backup, restore and maintenance operate on SQLite files.
  These need backend-specific implementations or explicit safe disabling.
  Some PRAGMAs in audit/presence are already dialect guarded.
- `wsgi.py` used to send startup tracebacks to clients; these are now kept in
  server logs only. `main.py` enables background workers, while `wsgi.py`
  disables them. Both call the same SQLite-only factory.
- `app/services/files_pdf.py:save_photo` and many handlers/templates assume
  filesystem paths. Imports, snapshots, generated reports, temp files, session
  secrets and backup paths also rely on writable durable files. A public bucket
  would expose sensitive attachments; Storage authorization and legacy paths
  need an explicit design. Vercel's filesystem cannot be treated as durable.
- Existing `supabase_schema.sql` is a snapshot-derived draft, not a validated
  model-compatible schema. Datetime timezone policy, model defaults, constraints,
  index equivalence, SQLite type coercions and two-database tracking isolation
  remain unresolved. `migrate_sqlite_to_supabase.py` still uses the HTTPS API;
  there is no direct SQLAlchemy importer and no production-safe cutover.
- Direct PostgreSQL access preserves Python code but does not preserve SQLite's
  database-wide write serialization. FIFO, bill numbers, stock, balances,
  reconciliation, idempotency and edit/void paths need transactional locks and
  concurrent regression tests before writes can be considered safe.

## Entry-point/dependency review

`requirements.txt` now includes `psycopg2-binary` and `gunicorn` as preparation,
plus existing Flask/SQLAlchemy, Supabase and dotenv dependencies. Optional heavy
PDF and data stacks are in separate requirements files. Local Python 3.11 venv
with core requirements **plus pytest** occupies about 131 MiB of site-packages;
this is not a Vercel build-size measurement and does not guarantee the bundled
function fits platform limits. `requirements-lock.txt` describes the old SQLite
stack and needs regeneration before it can be used for a reproducible deployment.

## Required acceptance gates

1. Port and test boot, both binds, migrations and SQLite-specific SQL; prohibit
   SQLite fallback in cloud environments. Choose and document safe PostgreSQL
   pooling, TLS, schema lifecycle and durable secret configuration.
2. Implement Storage for all photo consumers and migrate existing files with
   correct access control. Replace or disable file-based import, backup, restore,
   health and scheduling workflows explicitly rather than leaving broken routes.
3. Validate a schema against actual SQLAlchemy metadata and live data; implement
   and test transactional, restart-safe direct import, reference handling,
   sequences and post-import financial reconciliation on a disposable database.
4. Run PostgreSQL integration, concurrency, rollback, accounting, security,
   import/export and deployment tests. Only then add Vercel/Render deployment
   configs and remove the `DATABASE_URL` fail-closed guard. Do not assume Vercel
   ephemeral workers can safely perform long-running or local-file operations.

## Additional bill-number concurrency blocker

`BillCounter.namespace` is indexed but not unique (`models/sales.py`, and the
bundled snapshot). Therefore the current SQLite `INSERT OR IGNORE` does not
resolve a conflict on `namespace`. A PostgreSQL `ON CONFLICT (namespace)`
requires a unique constraint, a safe existing-duplicate reconciliation strategy,
and transaction/row-lock testing. Do not add a unique index or silently merge
historical counters without verifying the maximum issued number and preserving
existing data. Locking only a counter also does not solve all FIFO concurrency.

## Storage groundwork

`app/services/supabase_storage.py` provides tested-offline, private-bucket photo
upload and short-lived signed-URL helpers, but **no Flask route uses them**.
No bucket or RLS policy is created; no existing files are migrated. A stable
object key, rather than an expiring signed URL, must be stored and authorized
before generating a signed link. The requested public-URL approach would make
business attachments accessible to anyone with the URL and needs an explicit
privacy decision. Existing local upload handling is unchanged.

## Vercel environment planning (do not deploy yet)

- `DATABASE_URL`: future PostgreSQL connection URL; presently rejected at boot.
- `SECRET_KEY`: a stable, strong server-side secret for Flask signed cookies;
  the current fallback writes to the local filesystem and is not serverless-safe.
- `SUPABASE_URL`, `SUPABASE_KEY`: server-side Storage project URL and privileged
  key, respectively; do not expose keys to browsers or commit them. The helper
  is not yet connected to routes and requires a private `erp-uploads` bucket.
- `VERCEL` is provided by Vercel; do not manually rely on this flag to bypass
  the existing startup guard. This list is planning information, not a working
  deployment checklist; schema/bootstrap, routes, Storage, sessions and backup
  lifecycles are not ready.


## Counter allocation slice (2026-12-17)

The draft PostgreSQL schema now declares `uq_bill_counter_namespace`. The
main allocator has a PostgreSQL `ON CONFLICT DO NOTHING` and `FOR UPDATE`
path. Existing SQLite allocations now conditionally create a row and use the
maximum of any legacy duplicate counters. The HTTPS preparation importer emits
one row per exact namespace (minimum id, maximum count); it refuses to collapse
duplicates if any declared source FK references `bill_counter`. This is not a
migration of an existing PostgreSQL database, and does not verify all alternate
allocator paths. PostgreSQL's transaction must hold the lock through document
commit, and concurrency/rollback must be tested on a real server. Existing
issued bill references are also checked by the allocator; import reconciliation
against actual documents remains mandatory. The direct importer does not exist.

Dual-bind bootstrap has NOT been enabled. Separate Flask-SQLAlchemy bind engines
have separate transactions even against the same PostgreSQL database. Merely
setting both URLs or changing search paths cannot guarantee atomic operations
across binds, and the startup path still invokes SQLite-only schema and file
maintenance. No PostgreSQL server is available for integration testing. The
fail-closed startup guard remains required until these paths are ported and
validated. `blueprints/accounts/extra.py` also defines a legacy allocator and
requires a call-path audit before enabling PostgreSQL.

## Slice 2 preparation (2026-12-17)

`app/services/postgres_config.py` builds experimental dual-bind options without
connecting or touching the filesystem. It normalizes `postgres://`, applies
`NullPool` to both engines on Vercel, and uses SQLAlchemy schema translation for
tracking table expressions. **It is not wired into the app factory.** The
`tracking` schema must exist ahead of time; textual/raw SQL is not rewritten by
schema translation, and any business-table expression run through the tracking
engine would also need explicit review. Separate engines do not share an atomic
transaction. Pooler behavior, prepared statements, privileges, schema DDL and
live SQL require integration tests. The draft schema currently puts tracking
objects in `public`, not the proposed tracking schema.

The financial write helper now explicitly rejects non-SQLite dialects *before*
rolling back the session, rather than executing SQLite `BEGIN IMMEDIATE` against
PostgreSQL or silently proceeding without equivalent serialization. This is a
safety barrier, not a row-lock implementation. Sale and cement conversion call
this helper. Stock/FIFO/booking/payment/GRN paths still require a coherent
shared lock order and coverage of all writers, including concurrent inserts and
replays. The SQLite probe and local migration scripts remain SQLite-specific;
no blanket date-function or SQL conversion has been performed.

In particular, `get_or_create_delivery_person` inserts with SQLite `INSERT OR
IGNORE`: its precheck is case-insensitive but the model's unique `name` is not.
An `ON CONFLICT(name)` rewrite by itself would still allow simultaneous names
with different case. `auto_migrate.py` and `full_db_sync/tracking.py` also use
SQLite insert syntax and remain local-only. The existing WSGI entry point already
unconditionally disables background workers, including on Vercel. SQLite-only
backup, vacuum, restore and startup paths have not all been guarded yet. The
`DATABASE_URL` guard remains active until the requested later acceptance gates.

## Follow-up: advisory lock and selected file-route guards

The prior note that the financial helper rejects PostgreSQL is superseded:
`begin_write_transaction` now takes `pg_advisory_xact_lock(hashtext(...))`
inside the current PostgreSQL transaction, without an implicit rollback; the
caller owns commit/rollback. PostgreSQL wait time is controlled by server
`lock_timeout`, not the SQLite retry budget. Direct-sale creation now calls it
before relevant stock reads. This only serializes *cooperating* writers; most
other financial operations do not yet acquire the advisory lock, conversion
routes currently call it only on SQLite, and no row-lock scheme or live
concurrency/rollback testing has been completed. The guard remains active.

The full SQLite snapshot export/import and daily-backup save/run/download
routes now return HTTP 409 for non-SQLite engines, after authorization, rather
than accessing local SQLite files. Other file maintenance, restore, purge and
backup entry points still need a complete audit and guard. A targeted search of
`blueprints/tasker`, `blueprints/client_followup`, `blueprints/payment_promises.py`
and their tracking models found no `execute`, `text`, engine or SQLite calls;
this is not proof that all tracking-related raw SQL across the repository is
safe. `tracking_db.py` and `full_db_sync/tracking.py` are SQLite file lifecycle
code, not PostgreSQL tracking bind queries, and remain unported. The factory
still rejects `DATABASE_URL` and the experimental bind options are not wired.

## Selected financial view guards

A PostgreSQL-only view decorator now calls the shared advisory lock before the
body of these selected authenticated views: booking add/edit; direct sale
edit; document void/delete; material return add/edit; legacy sales payment
add/edit; GRN POST; dispatch add; and cement conversion save/reverse. Existing
sale creation calls the helper separately. GRN GET does not acquire it.
This is not complete financial-writer coverage: accounts blueprints, services
called outside these views, background processes, GRN cost editing, other stock
or delivery paths, and transactions that continue writing after a commit or
rollback require audit and explicit locking. A transaction-scoped lock cannot
survive a mid-request commit. Objects loaded before the lock, other database
isolation levels and multi-bind transactions need further evaluation. No live
PostgreSQL concurrency tests have run; PostgreSQL remains guarded.

The dual-bind configuration remains preparation only, not connected to the
factory: the user explicitly requires the top-level URL rejection guard to
remain active. Merely inserting unreachable configuration behind that guard
would not guard the factory's many SQLite bootstrap and file operations or
prove correct startup. SQLite lifecycle, remaining maintenance routes and SQL
ports still require implementation before the guard can be lifted.

## Additional account and stock writer audit

PostgreSQL-only view-entry guards now additionally cover account transfers,
account transaction add/edit/void/delete, account reconciliation POST, client
and supplier payment create/void/delete, GRN/expense payment POSTs, physical
stock-count save and lost-ledger adjustment create/edit/delete. These are
partial route-level preparations: internal service calls, other views, maintenance
jobs and arbitrary direct writes are not comprehensively covered. The guard is
released at every transaction end, so any second transaction must acquire a new
lock before state-dependent reads or writes. Several stock views do a second
commit for audit records after their financial commit. Those audit writes are
not currently covered by the original transaction lock.

Two material blockers were found for cash reconciliation: `_cf_ensure_indexes`
in `app/services/cash_flow_svc.py` commits or rolls back inside a write flow;
`purge_stale_reconciliation_state` in `app/services/cash_day_recon.py` may
commit, and `account_positions_for_date` may roll back and continue. A view
entry guard alone is insufficient for them. The draft cash-flow idempotency index
is non-unique; migration/duplicate policy must be addressed separately. No
application-wide mid-request transaction audit or lock re-acquisition is done.

Raw `BEGIN IMMEDIATE` remains in the SQLite helper, SQLite bootstrap and local
full-db sync engine. The top-level PostgreSQL startup rejection currently makes
these unreachable in the supported factory; that does NOT establish they would
be unreachable after enabling PostgreSQL. Runtime/bootstrap/tracking lifecycle,
remaining maintenance and dialect ports are still unimplemented, as are live
PostgreSQL lock-release and concurrency tests.

## Cash-flow and reconciliation transaction preparation

`_cf_ensure_indexes` now skips runtime DDL entirely for non-SQLite engines, so
it will not commit a PostgreSQL transaction. The draft schema includes a partial
unique `uq_cash_flow_entry_idempotency_key`; the HTTPS importer fails preflight
if the source has duplicate non-NULL keys. The index is not applied to any live
PostgreSQL instance: operators must resolve duplicate keys before migration,
review the schema and test it. SQLite runtime DDL and its commits are unchanged.

On PostgreSQL, the four reconciliation cleanup call sites now call cleanup with
`commit=False`, propagate failures, and do not roll back/continue in the helper;
SQLite retains its previous best-effort behavior. This does not itself acquire
the advisory lock: callers and internal jobs still require a complete locking
and transaction-boundary audit. Reads that use the reconciliation board may
now stage cleanup in their transaction; without an outer commit, teardown will
roll it back. Other mid-request commits, service writers, and cross-bind
transactions remain unresolved.

The SQLAlchemy `BEGIN IMMEDIATE` call is wrapped in a dialect-checking helper.
Two other raw statements operate on explicit `sqlite3.Connection` objects in
local bootstrap/full-db sync code, and the lock probe also uses sqlite3. They
are not PostgreSQL SQLAlchemy statements but their entry points still require
file-operation guards. The application `DATABASE_URL` guard remains active;
PostgreSQL bootstrap/tracking, remaining maintenance and SQL dialect ports are
not implemented. No PostgreSQL database or concurrency test has been run.

## Factory override and staged service fail-closed checks

The factory now rejects non-SQLite primary or tracking URLs supplied through
`test_config` before creating local files, closing an alternate bypass of the
`DATABASE_URL` guard. This is not PostgreSQL bootstrap: prepared dual-bind
options are still unwired, SQLite lifecycle remains unported, and the runtime
continues to reject PostgreSQL.

The PostgreSQL advisory-lock helper records the current outer Session transaction
only after acquiring the lock, and refuses acquisition inside a savepoint. Selected
stock-adjustment, payment, account-reconciliation and cash-flow service entry
points reject PostgreSQL writes unless the same active transaction has that
marker. Commit or rollback makes the old marker invalid. The marker does not
prove that callers acquired the lock *before* their earlier reads, that other
writers participate, or that raw SQL/other sessions obey the policy. The lock
is still cooperative; this is a staging safeguard, not complete writer coverage.
It has only fake-session tests; actual PostgreSQL, transaction-pooler, nested
transaction and concurrency behavior still require integration tests. Other
services and mid-request commits remain unaudited. No maintenance or dialect
port completion is asserted here.

## SQLite SQL and maintenance follow-up

The live delivery-person helper now branches by dialect: SQLite retains
`INSERT OR IGNORE`; PostgreSQL uses `ON CONFLICT DO NOTHING` with a draft
`lower(trim(name))` unique index. Import preflight rejects duplicates detected by
SQLite's normalization; PostgreSQL collation/Unicode case-folding can differ, so
check again with PostgreSQL semantics before migration. The new index has not
been applied to a live project. All consumers and case-equivalence semantics
need real concurrency tests. SQLite file-copy/import tooling and auto-migrations
still contain SQLite-only SQL and must not be treated as PostgreSQL code.

The selected-data reset route returns HTTP 400 on non-SQLite databases. The
post-import SQLite integrity check now refuses non-SQLite engines instead of
reporting `SELECT 1` as a passed integrity check; this fails closed for imports
using it. Full SQLite snapshot and daily-backup route guards already existed.
Other maintenance/administrative entry points still require full review.

The targeted source scan found `datetime('now')` in SQLite-specific v44 bootstrap
and many Python `.strftime` calls, which are not SQLite SQL; it did not establish
that all SQL functions or SQL embedded in dynamically constructed statements are
portable. There are many `func.date` expressions whose types and timezone
behavior require PostgreSQL verification. `DATABASE_URL` remains rejected.

## Known uncovered or incompletely covered financial writers

This is a non-exhaustive inventory; some paths may be reached from guarded views
but lack independent service-level checks or can read before acquiring the lock.
- `app/blueprints/ledgers/booking_cancel.py::client_booking_cancel`.
- `app/blueprints/misc/pending.py::edit_grn`, including landed-cost recosting.
- `app/blueprints/reports/cash.py` daily reconciliation/differences routes and
  cash-flow actions; several services now fail closed but the full request and
  transaction-boundary paths are not ported.
- `blueprints/accounts/loans.py` loan party/movement mutations.
- Delivery/driver and dispatch mutations outside the previously decorated views,
  e.g. `app/blueprints/ops/_dispatch_edit_entry.py`.
- Internal `app/services/void_rebuild.py`, `accounting.py`, `recon_counter.py`,
  `grn_edit.py`, `grn_costing.py` and `grn_payments.py` mutators; their callers,
  mid-operation commits and background/CLI use need individual audit.
- Import, wipe, repair/rebuild and other direct ORM/SQL writes, including models'
  event handlers and any external tools.

The existing cooperative lock and service markers do not prove all relevant
reads preceded locking, or serialization across independent binds. No live
PostgreSQL schema, Storage, migration, concurrency or Vercel tests were run.

## Follow-up: selected booking, GRN, reconciliation, loan and dispatch guards

Early PostgreSQL advisory-lock guards now cover booking cancel/revert, GRN edit
POST, dispatch edit/delete, loan-party and movement mutations, and selected
cash-flow/daily-reconciliation views. The daily board acquires a new lock before
building a JSON response following an operation that commits or rolls back.
Selected accounting effects, void/rebuild helpers, GRN item sync/recost,
reconciliation posting and daily-board writers, and loan services now require
the transaction-bound marker on PostgreSQL. These checks are staged; missing
markers fail closed. They do not establish exhaustive writer coverage, prevent
pre-lock reads in all callers, or provide cross-bind atomicity. A route or
service that commits and continues must reacquire before the next relevant
read/write; other such boundaries remain unaudited.

`utils/sessions.py` now checks the dialect before opening the SQLite heartbeat
file, so a PostgreSQL engine cannot silently create a local `.db`; the existing
ORM fallback is used instead. No claim is made that all file maintenance paths
are guarded. GRN `func.date` filters compile for both SQLAlchemy dialects in an
offline test, but PostgreSQL timestamp/timezone comparison behavior and other
date filters remain unverified on an actual server.

Tests cover selected existing SQLite booking, GRN, dispatch, reconciliation and
accounting flows and offline lock guards; dedicated end-to-end loan coverage and
real PostgreSQL concurrency/transaction-pooler testing remain absent. The
factory and DATABASE_URL safety guards remain active. The previous uncovered
writer list remains a starting inventory, not a definitive list; specific paths
above now have staged guards, while internal/background/import/repair paths and
other writers still need auditing.


## Experimental PostgreSQL bootstrap update

The former `DATABASE_URL` startup rejection is now removed. The factory routes
that URL into `app/postgres_factory.py`; SQLite file bootstrap and migrations
are not invoked by that branch. Main and tracking binds use the configured URL,
tracking SQLAlchemy table expressions use schema translation, and both engines
use `NullPool` on Vercel. A stable `SECRET_KEY` is required. This starts an app
without opening a database connection or provisioning/migrating either schema.
It has **not** been tested against PostgreSQL, Supabase, Vercel, or concurrent
financial writes. All earlier notes asserting that the URL is rejected are
superseded; earlier cautions about incomplete writer coverage, schema parity,
raw SQL and cross-bind atomicity remain valid. Use disposable staging data only.

A delivery photo upload endpoint now uses the shared photo saver and the
existing authenticated signed redirect. No live Storage test was performed.
