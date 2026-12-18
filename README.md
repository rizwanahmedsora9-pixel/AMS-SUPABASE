# amsv6

AMS v6 — single-store building-materials trading ERP (schema v44).
Normal runtime requires `DATABASE_URL` pointing to PostgreSQL/Supabase; it never
falls back to SQLite. Supabase support remains experimental and must be
validated on disposable staging data before business use.

For local Windows use, put `DATABASE_URL` in the project-root `.env` (see
`.env.example`) and run `python main.py`. Existing environment variables take
precedence. Keep your SQLite backups unchanged for migration and recovery.

## Find your way around

- `main.py` and `wsgi.py`: local and deployment entry points.
- `app/`, `blueprints/`, `models/`, `templates/`, `static/`: application code.
- `tests/`: automated tests; `tools/`: maintenance utilities.
- [`Migration guide`](docs/migration/MIGRATION_STEPS.md): migration status and safeguards.
- `migration_assistant.py` / `Check staging migration.bat`: guided staging checks.
- [`docs/`](docs/README.md): operations, migration, planning and historical documentation.
- [`SDLC/`](SDLC/) and [`sdlc-software-development-loop-cycle/`](sdlc-software-development-loop-cycle/): required living documentation.

Keep real backups in the ignored `back/` folder or outside the repository. The
historical release metadata in `docs/history/releases/` and packages in
`archives/releases/` describe old snapshots;
they are not a checksum manifest for the current working tree.

## RULE — living SDLC documentation

**Any change to this app must append to [`SDLC/10_CHANGELOG.md`](SDLC/10_CHANGELOG.md)
and update the affected living documents in [`SDLC/`](SDLC/).** See
[`AGENTS.md`](AGENTS.md) and [`SDLC/README.md`](SDLC/README.md) for the full
software development life cycle process (PRD, SRS, architecture, database
design, routes, UX, testing, security, operations, roadmap, glossary).
