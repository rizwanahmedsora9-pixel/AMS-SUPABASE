# amsv6

AMS v6 — single-store building-materials trading ERP (schema v44).
SQLite is the established runtime. PostgreSQL/Supabase support is experimental
and must be validated on disposable staging data before business use.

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
