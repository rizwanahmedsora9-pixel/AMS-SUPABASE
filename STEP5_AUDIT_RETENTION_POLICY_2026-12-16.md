# Step 5 — Audit Retention Policy Investigation (2026-12-16)

**Status: investigation complete — proposal only. Nothing enabled, nothing changed.
`AMS_AUDIT_RETENTION_DAYS` remains unset/disabled in every environment.**

Branch: `arena/0e348d20-amsv6` (base `956cfcf0`).
Production DB: `old data bases/AMS_FULL_20261216-080313.amsdb`, 25,075,712 B,
MD5 `99dff95829946f48767934cd786b15aa` — re-verified unchanged after every experiment.
All destructive demonstrations ran on **throwaway copies** under `/tmp/dbremediation/`,
on the **production code path** (`TESTING=False`), never on production.

---

## 1. Current state: retention is disabled — verified three ways

1. `AMS_AUDIT_RETENTION_DAYS` is **not set** in any config/env file in the repo
   (grep over env/cfg/ini/toml/yml/Procfile/wsgi: zero references outside the
   implementation and docs).
2. Implementation defaults to `0` → `_ensure_audit_log_retention()` returns
   immediately (`app/services/schema.py:851-862`).
3. Empirical: every boot we have run left `audit_log` at exactly 19,724 rows.

**There is exactly ONE `audit_log` deletion path in the entire codebase:**

```
app/services/schema.py:869
DELETE FROM audit_log WHERE timestamp < :cutoff        # inside _ensure_audit_log_retention()
```

- Runs inside `_bootstrap_database()` (schema.py:1442), which executes at **every
  production boot** (`app/__init__.py:417`, the `TESTING=False` branch).
- It does **not** run under `TESTING=True` — the test bootstrap
  (`app/__init__.py:367-385`) skips `_bootstrap_database()` entirely. Consequence:
  **the test suite never exercises retention** (relevant when designing any future
  tests for it).
- Opt-in only: `int(os.environ.get("AMS_AUDIT_RETENTION_DAYS") or "0")`; `<= 0` → no-op.

**Even the full business-data wipe preserves `audit_log`:**
`app/services/full_wipe.py:89` lists `'audit_log'` in `PRESERVED_TABLES`
("authentication, configuration, system history and backup records survive").
The system already treats audit as permanent by design.

## 2. Inventory: what is actually in `audit_log` (19,724 rows, 90 distinct actions)

| Class | Rows | Share | Nature |
|---|---:|---:|---|
| `http.post.system.activity_heartbeat` | 16,480 | 83.6 % | pure presence telemetry (ISSUE-AMS-DB-001 now stops new rows) |
| Business HTTP breadcrumbs (`http.*`, 62 endpoints) | 2,709 | 13.7 % | who saved/edited/voided which module, when, status |
| Explicit business actions (27 actions) | 535 | 2.7 % | financial voids/deletes, hard-delete trail, auth, wipes, export/import |
| Pure-technical non-heartbeat (`api.*`, notifications, tasker, theme) | 43 | 0.2 % | UI/preferences/notifications |

**The 27 explicit business actions** (from the ~66 `utils.audit.audit_log` call sites):
`account.transaction.*` (receive/expense/refund/driver_payment/supplier_payment/transfer),
`transaction.void.*` (DirectSale/Payment/Booking/Entry), `transaction.delete.*`,
`payment.hard_delete`, `pending_bill.hard_delete`, `supplier.hard_delete`,
`loan.party.*`, `loan.movement.*`, `grn.payment.save`, `auth.login`, `auth.logout`,
`export.full_db`, `import.full_db`, `data.wipe.intentional_baseline`.

**Hard dependencies on these rows:**
- `app/services/entries_register.py:2103` — `financial_delete_actions`
  (`payment.hard_delete`, `pending_bill.hard_delete`, `supplier.hard_delete`) are
  read to reconstruct the payment-deletion trail. Code comment: *"hiding them would
  make the deletion trail incomplete"*.
- The 3 × `data.wipe.intentional_baseline` rows are the audit evidence of the
  intentional data resets.
- `accounting_audit_log` (416 rows) and `cash_flow_entry_audit` are separate
  append-only financial tables — **no retention code touches them at all**.

**Growth after ISSUE-AMS-DB-001:** ~80 business-HTTP + ~16 explicit ≈ **96 rows/day
≈ 28 KB/day ≈ ~10.2 MB/year** (292.2 B/row measured). Heartbeats no longer added.

## 3. Danger proof: what the existing knob does if enabled (throwaway copies, production path)

Booted a fresh copy with `AMS_AUDIT_RETENTION_DAYS=30` (`TESTING=False`):

```
WARNING [app]: AMS_AUDIT_RETENTION_DAYS=30: pruned 595 audit_log row(s) older than 2026-11-16 23:37:20
```

| What was destroyed | Rows lost |
|---|---:|
| `audit_log` total | **595** |
| — of which explicit **business** rows | **91** |
| `data.wipe.intentional_baseline` (all of them) | 3 / 3 |
| Financial hard-delete trail (`payment`/`pending_bill.hard_delete`) | 5 |
| `auth.login` evidence | 10 |
| `account.transaction.*` | 40 |
| `export.full_db` / `import.full_db` | 4 |
| Business tables (`direct_sale`, `entry`, …) | 0 (untouched — only `audit_log` is deleted) |

A 90-day value deletes 0 rows *today* (data starts 2026-11-10) but **any positive
value eventually deletes the oldest business rows**, because age does not
distinguish business from telemetry. The knob is indiscriminate by construction.

Also verified: retention's bare `except Exception: rollback` (schema.py:875-876)
swallows failures silently — a failed prune would be invisible (violates standing
rule 9 if relied upon).

**Deletion ≠ space reclaimed:** `auto_vacuum=NONE` — pruned rows only move to the
freelist (Step 4 proved: purges filled 1,964 pages ≈ 5.76 MB of freelist while the
file stayed 25,075,712 B). Reclaiming bytes requires VACUUM, which is a separate,
backup-gated operation requiring its own approval.

## 4. Proposed policy (for review — nothing implemented)

### Policy A — RECOMMENDED: class-aware, default-off, two tiers

| Tier | Content | Policy |
|---|---|---|
| **Business audit** | all 27 explicit actions, all 62 business-HTTP endpoints, `accounting_audit_log`, `cash_flow_entry_audit` | **never expires** (no auto-delete, ever) |
| **Technical telemetry** | heartbeat rows (16,480 legacy), 43 pure-technical rows | eligible for a **new** opt-in knob, default **0 = off** |

- New env `AMS_AUDIT_TECHNICAL_RETENTION_DAYS` (default 0) applying **only** to an
  explicit action allow-list (initially `http.post.system.activity_heartbeat` plus
  optionally the 43 theme/notification/tasker rows). Legacy heartbeat candidates if
  ever enabled: >7d 9,600 · >14d 6,357 · >21d 2,714 rows.
- `AMS_AUDIT_RETENTION_DAYS` (indiscriminate): **deprecate — never set >0**.
  Future hardening (proposed): make the function refuse/ignore when it would touch
  business-class rows, and replace the silent bare-except with loud logging.
- Any enabling of technical retention = a production data deletion → requires a
  separately reviewed and approved implementation (mandate rule 3), a verified
  backup first (rule 5), and a separate VACUUM decision to actually reclaim bytes.
- Expected steady-state growth under Policy A: ~10.2 MB/year of business evidence —
  acceptable; revisit only with a VACUUM policy.

### Policy B — REJECTED: single knob at a "safe" value (e.g. 90/180 days)
Age-based, class-blind: deletes 0 today, silently starts destroying business audit
the moment data ages past the threshold (proven at 30d: 91 business rows). Also
fails rule 9 (silent failure). Not acceptable.

### Policy C — REJECTED: expire business HTTP breadcrumbs to save space
They are the "who did what" evidence layer (~0.8 MB total today). Cheap insurance;
not worth the audit gap.

### Also proposed (not opened — awaiting approval)
- **ISSUE-AMS-DB-003**: `full_db_sync/cli.py:179` pre-existing `NameError: sp`
  (reproducible `python -m full_db_sync verify` — same defect class as DB-002).
- **ISSUE-AMS-DB-004**: class-aware audit retention per Policy A + loud failure
  logging + tests (note: tests must call `_ensure_audit_log_retention`/bootstrap
  directly, since the `TESTING=True` boot path skips it).

## 5. Verification performed (all executed, results recorded)

| Check | Result |
|---|---|
| Retention env/config references | none → default 0 → disabled |
| Count of `DELETE FROM audit_log` paths in codebase | exactly 1 (`schema.py:869`) |
| Production-path boot, retention OFF (multiple boots) | 0 rows deleted, audit stays 19,724 |
| Production-path boot, retention=30 (throwaway copy) | logged prune of 595 rows; 91 business-critical destroyed |
| Same copy, retention OFF re-boot after manual check | no further deletion |
| Business tables / `accounting_audit_log` during demo | byte-for-byte counts unchanged |
| Production MD5 after all Step-5 experiments | `99dff95829946f48767934cd786b15aa` unchanged |

## 6. Rollback / safety

No production or code change in this step. The only writes were to throwaway copies
under `/tmp/dbremediation/`. Production DB untouched; `AMS_AUDIT_RETENTION_DAYS`
stays unset.

---
*Prepared under mandate: business-data preservation has absolute priority over size
reduction. No production deletion occurred in Step 5.*
