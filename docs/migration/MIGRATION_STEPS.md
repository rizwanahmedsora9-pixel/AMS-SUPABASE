# Supabase migration — NOT READY FOR CUTOVER

**Current status:** `DATABASE_URL` selects the experimental PostgreSQL
factory; without it normal app startup fails rather than falling back to SQLite. The schema must be provisioned in
advance, and the direct importer plus the `migration_assistant.py` guided
preflight are intended for disposable staging only. PostgreSQL/Supabase
integration, financial concurrency and complete reconciliation remain unproven.
Keep source backups, secure staging access and stop all writers before testing.
See `POSTGRES_DEPLOYMENT_AUDIT.md` (in this folder) for the current blockers.

The following older HTTPS migration notes are retained for context. They are
not current instructions for an automatic production cutover. The
snapshot-based `supabase_schema.sql` is a draft, not a verified production
schema. See `SUPABASE_INVENTORY.md` (in this folder) for the discovery results.

## Prerequisites and plan

1. PythonAnywhere lists `.supabase.co` in its free-tier allowlist. Test the
   specific project endpoint through its proxy; HTTPS availability is not a
   guarantee of successful authentication, schema access or proxy support.
2. Develop and test a complete PostgreSQL schema against both live databases,
   including migrations, foreign keys, defaults, indexes, and tracking data.
   Do not assume a snapshot alone represents the current schema. Convert naive
   Karachi timestamps with an explicit timezone policy, and reconcile decimal,
   boolean and NULL values. Importing explicit IDs requires resetting identity
   sequences afterwards.
3. Replace ORM workflows with Supabase HTTPS calls. Multi-row financial writes,
   allocation, locking, wipe and restore operations need atomic server-side RPCs
   and concurrency/idempotency tests; multiple REST requests are not a shared
   transaction. Review row-level security and grants for every exposed table and
   RPC. Server-side privileged credentials bypass RLS and must never reach clients.
4. Design private Storage buckets, authorization and URL lifecycle before migrating
   photos, backups, PDFs and import files. Avoid exposing sensitive documents as
   public URLs. Existing SQLite snapshot restore/backup features also require a
   PostgreSQL replacement; uploading the `.db` file is not a PostgreSQL restore.
5. Rehearse on a separate project with a verified backup and writes paused. Export
   both SQLite databases table by table to CSV with headers, preserving NULL vs
   empty string (plain CSV often conflates them), IDs, UTF-8, timestamps and
   references. Import in foreign-key dependency order using a validated importer;
   compare per-table counts and accounting/stock totals before enabling writes.
   Backup and storage artifacts need separate handling. Keep a tested rollback
   plan and do not merge separate tracking data without checking for collisions.
6. After conversion is complete and validated, install requirements in the
   PythonAnywhere virtualenv, copy `.env.example` to a private `.env`, set
   `SUPABASE_URL` and `SUPABASE_KEY`, protect the file and reload the web app.
   Environment variables override `.env`. Never commit keys. Verify access,
   security, imports, uploads, backup/restore and financial flows before cutover.

## Offline tools (preparation only)

- `python tools/supabase_audit.py /path/to/snapshot.amsdb > audit.md` regenerates
  the catalog and static source scan. It does not inspect row contents.
- `python migrate_sqlite_to_supabase.py /path/to/snapshot.amsdb` validates a
  single source database in read-only mode and prints counts; this is a dry run.
- After schema review and testing, a disposable test project can be targeted with
  `python migrate_sqlite_to_supabase.py /path/to/snapshot.amsdb --execute --confirm-nonproduction`.
  This uses `SUPABASE_URL` and `SUPABASE_KEY` and commits every batch separately.
  A failed run may leave partial data; restore or clear the disposable target
  before retrying. Upsert can overwrite existing rows: never point it at a live
  project. Verify the project endpoint independently before executing.
- The tool refuses unkeyed tables, FK violations, non-nullable self references,
  inter-table cycles, binary values and malformed supported values. Nullable
  self references are restored in a second pass, one update per row. Empty
  numeric/date/time values become NULL only for nullable columns. It assigns
  Asia/Karachi's UTC+05:00 offset to naive SQLite timestamps, which must be
  verified against the live data. It does not merge two SQLite files, copy
  attachments, verify target schema or row counts, or perform reconciliation.
- On successful execution it prints sequence-reset SQL for integer primary keys.
  Review that each target column is actually an identity before running it.
- `supabase_client.health_check()` queries `client.id` and propagates connection,
  proxy, authorization and schema errors; it is not used by Flask.

## CSV round trip (SQLite → CSV → Supabase)

Any SQLite AMS database (the main file and/or `ams_tracking.db`) can move through
CSV files with a checksummed manifest.

**In the app:** administrators get the same pipeline from the sidebar
(System → **CSV to Supabase**) as a single flow: **one file-picker box**
parses your SQLite file from the device (up to `MAX_UPLOAD_MB`, default
64 MB; tracking file, server paths and output folder live under the
collapsed *Advanced* section) and lists every table with its row/column
counts — untick what you do not want, type `IMPORT` (or `REPLACE`) and
press **Push to Supabase**. The push runs the read-only compatibility
check first and imports the chosen subset in one transaction (required
foreign-key parents are included automatically); the export report offers
**Download CSV set (.zip)** to keep a copy on your machine. The command
line below remains available for scripted runs and uses identical code:

```bash
# 1. Export (no DATABASE_URL needed; validates the source first)
python migrate_sqlite_to_supabase.py /path/to/main.amsdb \
  --tracking-database /path/to/ams_tracking.db --csv-export ./csv-export

# 2. Dry-run against Supabase: compatibility report only, no writes
DATABASE_URL=postgresql://... python migrate_sqlite_to_supabase.py \
  --csv-import ./csv-export

# 3. Execute (append stops and reports primary-key conflicts before writing)
DATABASE_URL=postgresql://... python migrate_sqlite_to_supabase.py \
  --csv-import ./csv-export --execute --confirm-nonproduction

# Or replace: truncates only the manifest tables first (backup user accounts
# replace online accounts; tables outside the CSV set are untouched)
DATABASE_URL=postgresql://... python migrate_sqlite_to_supabase.py \
  --csv-import ./csv-export --mode replace --execute --confirm-nonproduction
```

The import is one transaction behind an advisory lock: checksums are verified,
per-table row counts must match the manifest or everything rolls back, and
identity sequences are rebased. Known lossiness: NULL and the empty string both
round-trip as an empty CSV field; binary values are refused at export (use the
Storage migration). After any import or reload, the app re-verifies on every
request that it runs on exactly one database whose `public` tables match the
build — a mismatch pauses normal use and lists the offending names.

The SQL file is derived from the bundled snapshot and has only been parsed, not
executed against PostgreSQL. It has no business RPCs. It intentionally revokes
client-role access and enables RLS; the server-side service role bypasses RLS,
so protect its key and retain application authorization. Validate all schema,
constraints, indexes, ownership, default privileges, API grants and RPC designs
in a disposable Supabase project before any production migration.

A snapshot-specific identity reset script is in `SUPABASE_SEQUENCE_RESET.sql`;
the importer prints statements derived from the actual source after a successful
import. Stop all target writers before applying them; PostgreSQL sequence changes
are not rolled back with a failed SQL transaction. The importer is not atomic: a
failed first or second pass leaves a partial target, possibly with NULL links.
Clear and re-import a disposable destination after any failure.

## Schema type repair (text columns)

If pages fail with `operator does not exist: text < timestamp without time
zone` (e.g. the payment-promises alarm poll) or `'str' object has no attribute
'strftime'` (dates coming back as strings), the live database stores
datetime/number/boolean columns as `text`. `tools/repair_schema_types.py`
diffs the live `public` schema against the SQLAlchemy models and converts
them — one transaction per column, dry run by default:

```bash
# Dry run: lists every mismatch, validates each conversion, changes nothing
python -m dotenv -f .env run -- python tools/repair_schema_types.py

# Convert (primary keys are reported but never changed automatically)
python -m dotenv -f .env run -- python tools/repair_schema_types.py --apply

# Optional scope: --only payment_promise,direct_sale
```

Restart the app afterwards. A value that cannot be cast (for example
`not-a-date`) rolls back only that column and is reported for manual
cleanup; every other column still converts. The tool never prints the
database URL.
