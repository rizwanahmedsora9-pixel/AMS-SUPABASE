# 08 · Security & Access

> **LIVING DOCUMENT** — see [README THE RULE](README.md).
> New privileged surface or secret handling → update here.

## 1. Authentication

* Flask-Login with **session protection "basic"** (marks — not drops —
  IP+UA changes, so shared-NAT yard PCs survive).
* Login throttling (`app/services/login_throttle.py`), password hashing
  (Werkzeug), legacy `password_plain` purge (`AMS_PURGE_PASSWORD_PLAIN`),
  `root_recovery_code` for recovery flows.
* CHG-0085: the throttle also reads the shared `activity_event` login rows,
  so the 5-failure lock survives serverless cold starts (a success still
  resets it). With duplicate username rows the **active** twin is tried
  first, so a suspended older twin can no longer lock out a healthy account
  sharing the password. New/reset passwords must be entered explicitly
  (≥ 8 characters) — the old known-default `User@12345` fallback is gone.
  PostgreSQL additionally enforces one account per username via the
  approved unique-index migration `0001_user_username_unique_index`.
* Cookies: `ams_session`, HttpOnly, SameSite Lax/None+Secure via `AMS_HTTPS`.
* Default admin bootstrap via `DEFAULT_ADMIN_USER` / `DEFAULT_ADMIN_PASSWORD`
  only when no user exists.

## 2. Authorization model

| Layer | Mechanism |
|---|---|
| Role | `root` (mostly disabled via `require_root()`→404), `admin`, `user` |
| Per-user flags | `can_view_stock`, `can_view_daily`, `can_view_history`, module permissions |
| Read-only | `access_mode='read_only'` |
| Endpoint map | `ENDPOINT_PERMISSION_MAP` in `app/services/constants.py` |
| `/api` floor | deny-by-default (audit fix AMS-2026-1119-02) |
| Follow Up gate | **username allowlist** (Adnan Ahmed, tolerant match) — every route 403 otherwise (`app/services/followup_access.py`) |
| Tracking writes | Tasker create/reset/cancel = admin; stage buttons = any signed-in user; Promise reschedule/delete = admin |
| Import/export | admin-only; full-DB sync also gated by `FULL_DB_SYNC_ENABLED` |

## 3. Web hardening

* CSRF tokens per session (form `_csrf_token` / `X-CSRF-Token` header).
* Uploads capped (`MAX_UPLOAD_MB`, default 64), stored in instance temp dirs,
  secure filenames.
* Public QR pages are **signed, single-resource URLs** (bill / client ledger),
  read-only, no session.

## 4. Data protection

* Backups optionally encrypted (AUDIT-111/R16): `AMSENC1` container =
  magic + salt(16) + Fernet token, key = PBKDF2-HMAC-SHA256(passphrase, salt,
  200k). Passphrase lives out-of-band (`AMS_BACKUP_ENCRYPTION_PASSWORD`),
  never in the mailbox with the backup.
* SMTP passwords via env (`AMS_BACKUP_SMTP_PASSWORD`), never persisted in DB.
* Secret key persisted in `instance/secret_key` (mode-safe) when not in env.
* Audit trail: `audit_log`, `accounting_audit_log`, activity tables, module
  event tables (tracking) — attribution via username snapshots.

## 5. Threat notes (accepted/known)

* Root/tenant admin routes exist but return 404 — deliberate single-store
  posture.
* GET-side effects remain a design caveat on some legacy read routes (noted
  in the PRD).
* Anyone with filesystem access to `instance/` owns the data — rely on host
  permissions; use backup encryption when backups leave the host.

---

## Change log (append-only — never rewrite)

- 2026-12-10 · Document created from recursive app study · arena/cad15de0-amsv6 · (initial)

Signed photo redirects require login and an existing linked record but inherit the upload endpoint's broad logged-in-user access rather than record-specific authorization. Expiring URLs are not stored.

2026-12-17 · Wire shared photo Storage preparation · Arena agent · SDLC/08_SECURITY_ACCESS.md

Only admins may access SQLite backup preview; uploads use a request-scoped private temporary directory, are size-limited by the application, and are removed on completion. Normal activity logs may still be written.

2026-12-17 · Add read-only SQLite backup preview · Arena agent · 08_SECURITY_ACCESS.md
2026-12-18 · Allow an existing administrator to create a missing Admin account safely · working branch · 02_SRS.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md

Only administrators may create Admin; its password must be supplied and is not echoed in the success message. The root name remains reserved.
2026-12-22 · CHG-0085: login reliability — active-twin precedence, cross-instance activity-backed throttle, PG connect/statement timeouts + transient SQLSTATE retry, redundant password_plain purge, no known-default passwords, approval-required unique username index migration, heartbeat/static/due polls silenced in request log · CHG-0085 · 04_DATABASE_DESIGN.md, 07_TESTING_QA.md, 08_SECURITY_ACCESS.md, 09_OPERATIONS_RUNBOOK.md
2026-12-26 · Password changes now end existing browser sign-ins: the session stores a keyed HMAC of the password hash at login and the user loader rejects sessions whose fingerprint no longer matches (admin edit, self-service change, root recovery, tenant reset); remember-me cookie is cleared with it; own change keeps the current browser signed in; new tests/test_password_change_ends_sessions.py · arena/a85f50ac-ams-supabase · 08_SECURITY_ACCESS.md, 07_TESTING_QA.md
