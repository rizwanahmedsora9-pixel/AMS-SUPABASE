---
title: DevOps, CI/CD and Deployment
doc_version: 1.0.17
last_updated: 2026-12-17
owner: UNVERIFIED
status: living
update_triggers: pipeline/infra/deploy/release change
---

# 15 · DevOps, CI/CD & Deployment

**No CI/CD in repo** (`VERIFIED`: no `.github/`, Dockerfile, gitlab-ci). Releases are
manual zips with checksum manifests. Git history in this checkout: single squashed
import commit (`1f1fb90 Merge pull request #43`).


> Supabase cutover is not ready; see `../docs/migration/MIGRATION_STEPS.md`. PythonAnywhere free outbound HTTPS also requires allowlist/proxy verification.


> The opt-in migration script defaults to dry-run and writes in separate 500-row HTTPS batches only after confirmation. The draft schema and importer are not ready for production. See `../docs/migration/MIGRATION_STEPS.md`.


> A failed two-pass import can leave a partial destination and NULL links. Reset and retry only a disposable destination. Stop writers before running sequence resets; see `../docs/migration/MIGRATION_STEPS.md`.


> Vercel/Render direct PostgreSQL deployment is not ready. See `../docs/migration/POSTGRES_DEPLOYMENT_AUDIT.md`; no deploy configuration is provided yet.


> Vercel remains unsupported; `../docs/migration/POSTGRES_DEPLOYMENT_AUDIT.md` lists tentative environment names, not deployment instructions.


> SQLite full snapshot export/import and daily backup save/run/download reject non-SQLite engines. This does not guard every maintenance or restore entry point.


> SQLite reset and SQLite post-import integrity verification now fail closed on non-SQLite databases; additional administrative paths still need audit.


> SQLite session heartbeat checks the dialect before opening a local file; other file maintenance and PostgreSQL bootstrap still require review.


> Candidate Vercel routing exists but the app still rejects DATABASE_URL; PostgreSQL startup is not deployable.


> DATABASE_URL rejection is removed. Experimental startup requires reviewed pre-existing schemas and stable SECRET_KEY; do not treat the app as production ready.


> Before staging import, run the new --check-target mode; do not assume it proves full data integrity.


> Windows staging assistant loads .env and runs checks before an explicit IMPORT confirmation. Protect and stop staging writers; source contains business records and credentials.


> The historical tracked snapshot was removed from the working tree and snapshot/backup paths are ignored. Existing Git history still contains the old snapshot and would require separate coordinated history remediation.


> Root README now indexes application and migration materials; dated FIXES notes are preserved in docs/history. Existing packaged archives and checksum manifest are historical, not current builds.


> Documentation is grouped by purpose under `docs/`; root runtime and migration commands retain their existing paths. Historical records may refer to earlier locations.


> Historical release metadata now lives under docs/history/releases and packaged archives under archives/releases. Migration guide is docs/migration/MIGRATION_STEPS.md; old manifests describe old layouts, not the current checkout.


> The browser preview uses local temporary storage and synchronous requests; Vercel request limits and timeouts have not been validated. It cannot import data.

## 1. Environments

| Env | How | Notes |
|-----|-----|-------|
| Local dev | `python main.py` → http://127.0.0.1:5000 | workers ON; `LOCAL_RUN.md` |
| Test | pytest (temp DBs) | never touches `instance/` |
| Production | PythonAnywhere free tier, `wsgi.py` | 1 worker, cron task, journal DELETE (`DEPLOY_PA.md`) |
| Public QR origin | Cloudflare Worker `still-base-ac7a…workers.dev` | `wsgi.py:19` |

## 2. Build & release procedure (as practiced — from BUILD_INFO/RELEASE docs)

1. Apply fixes; run test suite + audit probes (86/86 chain etc.).
2. Bump `VERSION` (6.0), write `RELEASE_METADATA.json` (base commit, findings table).
3. Zip whitelist of app files (`amsv6.zip` / `AMS-full-app-<date>-<sha>.zip`).
4. Generate `MANIFEST_SHA256.txt` for verification.
5. Deploy: upload to PA, `pip install -r requirements-lock.txt`, point WSGI at `wsgi.py`.
6. Verify: login, `sha256sum -c MANIFEST_SHA256.txt`.

## 3. Runtime processes

| Process | Command | Schedule |
|---------|---------|----------|
| Web | PA WSGI (`wsgi.py`) | always |
| Daily backup + reconcile | `python tools/maintenance.py backup-daily` | cron on PA (per `wsgi.py:31` comment) |
| Dev server | `python main.py` | manual |
| Restore drill | `python tools/restore_drill.py <file>` | on demand |
| Data status | `python tools/data_status.py` | on demand |

Web process deliberately runs **no background workers** (`wsgi.py:24–33`).

## 4. Database migrations in deploy

- Auto-migrations `app/migrations/0001–0018` apply at boot (idempotent).
- Destructive statements gated by `MIGRATIONS_ALLOW_DESTRUCTIVE=0`.
- v44 baseline: `v44_schema.py` bootstraps fresh DBs; legacy files retired.
- Rollback: restore previous backup (`.amsdb`/`.amsenc`) via tools; **no down-migrations**
  (`INFERRED` risk: schema rollback = restore-only).

## 5. Rollback & hotfix

- **Rollback:** restore DB snapshot + redeploy previous zip (manifest-verified).
- **Hotfix path:** `INFERRED` from `FIXES-2026-MM-DD-*.md` practice: fix → evidence doc
  at repo root → suite run → new zip. No branch/PR automation visible (PR #43 merged on
  GitHub though — `gh` available).
- **Branching:** `INFERRED` single mainline + feature branches (`arena/*`); no protected-
  branch config in repo.

## 6. Runbooks (pointer)

Ops detail lives in [16_OBSERVABILITY](16_OBSERVABILITY_AND_OPERATIONS.md) and repo docs:
`DEPLOY_PA.md` (deploy), `DEPLOY_SAFETY.md`, `DEPLOY_QR_DOWNLOADS.md`, `TROUBLESHOOT_500.md`,
`PATCH-DB-LOCKED-FIX.md`, `DATA_RESET.md`, `PROBLEM_REPORTING.md`, `SDLC/09_OPERATIONS_RUNBOOK.md`.

## 7. Recommendations (gaps)

1. Add CI (GitHub Actions) running `pytest` on PR — currently human-only.
2. Pin Python version in a `.python-version`/runtime.txt for PA parity.
3. Automate manifest generation as a `tools/release.py`.
4. Protect `main` with required checks once CI exists.

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-10 | Deployment/release picture documented from build & deploy docs | AI agent (Arena) | CHG-0001 |

| 2026-12-17 | Supabase migration groundwork; SQLite remains active | AI agent (Arena) | CHG-0014 |

| 2026-12-17 | Supabase audit and offline migration preparation | AI agent (Arena) | CHG-0015 |

| 2026-12-17 | Two-pass importer and planned HTTPS transaction migration | AI agent (Arena) | CHG-0016 |

| 2026-12-17 | Direct PostgreSQL deployment audit and fail-closed guard | AI agent (Arena) | CHG-0018 |

| 2026-12-17 | Private photo-storage preparation and bill-counter migration audit | AI agent (Arena) | CHG-0019 |

| 2026-12-17 | PostgreSQL advisory lock and selected backup route guards | AI agent (Arena) | CHG-0022 |

| 2026-12-17 | Stage PostgreSQL driver upsert and selected maintenance guards | AI agent (Arena) | CHG-0027 |

| 2026-12-17 | Stage named financial guards and SQLite heartbeat check | AI agent (Arena) | CHG-0028 |

| 2026-12-17 | Prepare experimental direct importer and Vercel routing | AI agent (Arena) | CHG-0030 |

| 2026-12-17 | Enable experimental PostgreSQL bootstrap and delivery photo endpoint | AI agent (Arena) | CHG-0031 |

| 2026-12-17 | Add read-only target preflight | AI agent (Arena) | CHG-0032 |

| 2026-12-17 | Guided staging migration and local PostgreSQL testing | AI agent (Arena) | CHG-0033 |

| 2026-12-17 | Remove historical snapshot and audit reports | AI agent (Arena) | CHG-0034 |

| 2026-12-17 | Organize historical notes and clarify configuration | AI agent (Arena) | CHG-0035 |

| 2026-12-17 | Organize documentation by purpose | AI agent (Arena) | CHG-0036 |

| 2026-12-17 | Organize historical artifacts and metadata | AI agent (Arena) | CHG-0037 |

| 2026-12-17 | Add read-only SQLite backup preview | AI agent (Arena) | CHG-0038 |
