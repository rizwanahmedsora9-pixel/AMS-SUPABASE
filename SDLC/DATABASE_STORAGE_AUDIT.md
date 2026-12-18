# Database storage and logging investigation — phase 1

Status: **in progress, static repository investigation, 2026-12-17**. This is not a complete inventory or a measured production report. No production connection, write, cleanup, schema change or application-code change was performed. The checkout has no configured local `.env`. No live catalog, trigger, table-size or index statistics were inspected. Exact table sizes, row counts, retention, dead tuples, TOAST, growth and actual quota accounting remain **unknown**. Supabase project quota accounting must be verified against the project's own dashboard rather than assumed identical to `pg_database_size`.

## Safety classification

A = financial audit, B = business audit, C = security audit (all protected pending owner/legal review); D = operational telemetry; E = temporary operational state; F = debug/application log. Classification applies to **events**, not an entire table: `activity_event` mixes A–F and must never be deleted wholesale. No historic cleanup is authorized by this investigation.

## Findings, with evidence and uncertainty

| ID / severity | Source and trigger | Observed writes and classification | Candidate / risk / verification |
|---|---|---|---|
| ST-01 high | `templates/layout.html` presence script -> POST `/api/activity/heartbeat` -> `app/blueprints/system/logs.py:activity_heartbeat` -> `app/services/presence.py:record_heartbeat` -> `app/hooks.py:_stamp_actor_on_crud` | On a successful 200–399 response the generic hook attempts **one new `audit_log` row per POST** (`http.post.system.activity_heartbeat`), plus a presence insert/update. A 204 response does not meet the hook's audit criterion. D. | Exempt only this exact technical endpoint from generic audit insertion in a later reviewed change; preserve session update and all security/business event capture. UI/session regression tests required. Potential maximum for one continuously visible focused tab with 200 responses is ~1,440 audit rows/day, ~43,200/30 days, before extra visibility/navigation beats. This is an upper-bound scenario, **not observed traffic or a byte estimate**. |
| ST-02 high | `app/hooks.py:_capture_page_view` -> `activity_capture.log_page_view` -> `_upsert_bucket`; Logs Page views/CSV in `app/blueprints/system/logs.py`, `app/services/activity_queries.py` | `activity_event` view category, intended per-minute/user/path insert or hits update; session throttling ~45 s/path. D. View and business events share one table. | Review whether Page views UI is required before disabling/aggregating. The `username IS :u` SQL is SQLite-specific and may fail on PostgreSQL; exceptions are swallowed/debug-logged, so actual successful view-write rate is unknown. Confirm using a disposable PostgreSQL test, not assumptions. |
| ST-03 high | `activity_capture._stage`, `_finalize`, `_on_commit`, `_write_rows` SQLAlchemy session listeners | `activity_event` business create/update/delete; up to 60 staged events/request, up to 40 changed fields; before/after/changed JSON each truncated at 20,000 characters. It writes in an independent post-commit session and is best effort. A/B/C depending on entity. | Do not remove snapshots or assume this is a complete or transactionally guaranteed audit trail. Test coverage, truncation, dropped rows and reconstructability before proposing compression/deduplication. Explicit `accounting_audit_log` is separately transaction-bound and must remain protected. |
| ST-04 high | `tools/maintenance.py purge-logs` -> `activity_capture.purge` (also called by `tools/logs_selfcheck.py`) | Explicit maintenance command deletes `view` after 30 days and **all other activity categories** after 365 days by default; closed presence rows after 90 days. Other categories include business and security events. | Conflicts with requested protection if executed. Do not run it. Search found these explicit callers; external cron/schedulers and deployment config are unknown. Recommend owner inspect scheduled jobs; change only in a subsequent approved implementation phase. |
| ST-05 medium | `utils/sessions.py:open_login_session`, `touch_login_session`, `close_login_session`; `presence.record_heartbeat` | `user_login_session` created once per login, updates throttled at 300 s on normal requests, ended on logout; `activity_session` created per SID and updated by heartbeat. C/E, preserve session/security evidence. | Login also writes `audit_log` auth.login and `activity_event` login success; overlapping purposes, **not proven redundant**. `presence._mirror_to_login_session` / `close_presence` use `?` placeholders with `db.text`/positional params, and close uses `visible = 0`: PostgreSQL execution may fail and is debug-only; verify with tests before changes. Never delete active sessions. |
| ST-06 high | `utils/accounting_audit.py:record_accounting_audit`, `app/services/cash_flow_svc.py`, `app/services/cement_conversion.py`, accounting/payments/ledger routes | `accounting_audit_log` is added to the current transaction, while `cash_flow_entry_audit` and `cash_flow_reconciliation_audit` record specialized history. A. | Protect all; an activity row, request audit and accounting audit may describe the same operation yet provide different details/durability. No deletion or deduplication without record-level equivalence proof and owner approval. `future_account_audit_log` is explicitly a placeholder model, not assumed to be a genuine active financial audit. |
| ST-07 medium | `app/hooks.py:_stamp_actor_on_crud` and direct `utils.audit.audit_log` call sites | Generic POST/PUT/PATCH/DELETE 2xx/3xx records plus operation-specific audit rows. A/B/C/D vary by endpoint; redirect does not necessarily prove business success. | Inventory each candidate by route/action; preserve security/admin/business evidence and flash attribution. Exclude only proven technical events. Separate 2xx vs redirect semantics and test failures. |
| ST-08 medium | `app/services/activity_capture.py` / `app/services/presence.py` / `utils/audit.py`; `app/services/errors.py`; `app/hooks.py:_log_request_summary` | Some database logging is best effort, with DEBUG-only logging or swallowed errors. Error records may also be stored in `activity_event` and rotating local JSONL/request logs. F/D/C depending on event. | Avoid treating missing audit rows as proof no business action occurred. Local file logs do not consume PostgreSQL quota; external logging and actual retention need deployment review. Do not remove useful diagnostic/security evidence. |
| ST-09 medium | `blueprints/tasker/_common.py`, `blueprints/client_followup/_common.py`, `blueprints/payment_promises`, tracking models | Task, client-followup and payment-promise events represent operational history and may be produced by alarm transitions. B/D mixed. | Review dependencies and transitions individually, including alarm polling; not safe to purge on table name alone. Tracking schema and Supabase deployed functions/triggers must be inventoried separately. |
| ST-10 high | Actual Supabase catalog and all tables | Live table sizes, indexes, TOAST, trigger definitions, row estimates, largest values, index usage and growth are **not measured**; no historical measurements exist here. | A read-only catalog investigation with appropriate permissions and no user secrets in reports is required. Never drop an index solely due to low `pg_stat_user_indexes` usage, which resets and excludes important constraints/rare queries. |
| ST-11 critical | `static/tasker_alarm.js` -> GET `/tasker/api/alarm_state` -> `blueprints/tasker/api.py:api_alarm_state` -> `blueprints/tasker/_common.py:run_auto_clean` / `delete_task` | If `tracking.tasker_setting.auto_clean_enabled` is true, polling can delete delivered and optionally cancelled tasks after the configured retention, together with related tasker items, events and deadline resets through ORM cascades; a summary `tasker_cleanup_log` is inserted. The model default is off, but the deployed setting is **unknown**. B/E; tasker history can matter to operations. | Owner should check the Tasker auto-clean setting without changing it during investigation. Do not run cleanup. If enabled, normal polling can cause deletion, contrary to the requested approval policy; temporarily stop the app until the owner decides how to prevent it. Add focused review of Tasker settings and automatic cleanup before a Phase 3 change. |
| ST-12 medium | `blueprints/payment_promises.py:alarm_state`, `static/payment_promises.js`, `static/tasker_alarm.js` | Payment-promise alarm GET queries overdue pending promises; board polling refreshes data. The inspected alarm handler itself does not insert event rows. Other hooks and database triggers still require separate verification. D read / B data. | Do not classify all polling as writes; measure query load separately from durable growth. |
| ST-13 medium | `blueprints/client_followup/_common.py:sync_alarm`, `blueprints/tasker/_common.py:sync_alarms` | Changes alarm flags and appends domain events on transitions (`ALARM_ON` / `ALARM_OFF`), not necessarily on every poll. Business follow-up history and subsequent display depend on these records. B/D mixed. | Investigate concurrency and actual transition frequency before proposing aggregation or removal. |
| ST-14 medium | `app/services/import_jobs.py`, `models/imports.py`; `app/services/daily_backup.py`, `app/services/backup.py` | Import upload/job/history and backup history record status/diagnostics; history has JSON/text and relationships. B/C/E depending on entry. | Inspect status consumers and recovery requirements; never bulk-delete historical rows without separate preview and approval. |


## Known data stores and dependencies (partial; event-level classification required)

| Table/model family | Purpose observed in code | Classification / retention guard |
|---|---|---|
| `activity_event` | page views, authentication outcomes, ORM change snapshots, import/export and error events; Logs views | A/B/C/D/F mixed; protect nontechnical events, no blanket cleanup |
| `audit_log` | request-level mutating actions and explicit events; Settings and legacy Logs | B/C/D mixed; login/logout protected |
| `accounting_audit_log`, `cash_flow_entry_audit`, `cash_flow_reconciliation_audit` | accounting and cash-flow history and reconciliation | A, protected |
| `future_account_audit_log` | placeholder model (`models/core.py`), actual use and live contents not verified | unknown; do not infer purge safety |
| `activity_session`, `user_login_session` | presence and concurrent login state/history | C/E mixed; never delete active records |
| `tasker_event`, `tasker_deadline_reset`, `tasker_cleanup_log`, `payment_promise_event`, `client_followup_event` | workflow, transition, cleanup and alarm context | B/D mixed; inspect dependencies |
| `follow_up_reminder`, `follow_up_contact`, `tasker_task`, `tasker_item`, `payment_promise`, `client_followup_note`, `client_followup_tab` | customer/business follow-up state, not mere telemetry | B/business operational records; preserve |
| `tenant_wipe_backup_history`, `root_backup_email_history`, `daily_db_backup_history`, `import_job`, `import_history_entry` | backup/import administration and history | B/C/E mixed; review recovery and accountability dependencies |
| `root_recovery_code`, `system_lock` | security recovery and operational concurrency, not ordinary logs | C/E; never delete based solely on age |
| financial reconciliation and adjustment tables | accounting state and reports, not disposable caches | A/business data; protect |
| `ams_migration.history` | versioned update integrity outside public/tracking | protected technical integrity metadata |

The repository contains a historical schema draft, not an authoritative current Supabase catalog. The table list above is deliberately not represented as an exhaustive list of the live database.

## Preliminary change ranking (recommendations only; no implementation authorized by phase 1)

1. ST-01 precise heartbeat audit exemption: potentially high row savings, low-to-medium implementation complexity, medium security risk unless bounded to one endpoint and regression tested.
2. ST-04 retention hazard: high integrity risk, low implementation complexity but retention/security policy needs owner review. Inspect deployment schedulers before concluding it runs automatically.
3. ST-02 view telemetry: potentially material savings; medium complexity and user-visible Logs/CSV behavior change. First test actual PostgreSQL behavior and agree on reporting needs.
4. ST-05 session mirror: operational reliability issue; medium complexity, not a storage cleanup. Validate simultaneous sessions, idle states and logout first.
5. ST-03/ST-06 JSON and audit overlap: uncertain savings, high financial/accountability risk. No change until evidence demonstrates full equivalence, including failed/partial writes and recovery.

## Storage measurements and cleanup

No actual or estimated monthly **bytes** can be reported until table/index/TOAST size snapshots and event rates are measured. PostgreSQL `DELETE` does not necessarily immediately shrink physical files or quota; vacuum/reuse and provider accounting must be checked separately. No index recommendations or cleanup sizes have been established. No backup was made, no record was selected for deletion and no cleanup was performed. A later separate proposal must include exact predicates/counts, dependencies, backup verification, owner approval, transactional verification and non-destructive rollback planning.

## Static helper-call index (candidate discovery, not a full write inventory)

The following was generated by parsing Python source files under `app`, `blueprints`, `models`, `utils`, and `tools` for named calls. It includes different functions named `log_event` and may contain false positives. It excludes dynamic dispatch, direct SQL, arbitrary `session.add`, triggers, SQL files and JavaScript. The table shows **call site, enclosing function and called helper**, not a claim that the call creates exactly one row or is safe to remove. These locations remain to be traced individually before Phase 1 can be called complete.

| Source | Enclosing function | Called helper |
|---|---|---|
| `app/blueprints/auth.py:38` | `login` | `log_event` |
| `app/blueprints/auth.py:115` | `login` | `log_event` |
| `app/blueprints/auth.py:133` | `login` | `open_login_session` |
| `app/blueprints/auth.py:145` | `login` | `log_event` |
| `app/blueprints/auth.py:154` | `login` | `record_heartbeat` |
| `app/blueprints/auth.py:165` | `login` | `log_event` |
| `app/blueprints/auth.py:241` | `root_recovery_codes` | `audit_log` |
| `app/blueprints/auth.py:249` | `root_recovery_codes` | `audit_log` |
| `app/blueprints/auth.py:272` | `logout` | `close_login_session` |
| `app/blueprints/ledgers/_client_client_toggle_active.py:24` | `client_toggle_active` | `record_accounting_audit` |
| `app/blueprints/masters/delete_client.py:16` | `delete_client` | `record_accounting_audit` |
| `app/blueprints/masters/delete_supplier.py:51` | `delete_supplier` | `record_accounting_audit` |
| `app/blueprints/masters/edit_client.py:101` | `edit_client` | `record_accounting_audit` |
| `app/blueprints/masters/edit_supplier.py:72` | `edit_supplier` | `record_accounting_audit` |
| `app/blueprints/misc/_wipe_admin_accounts_domain_wipe.py:125` | `admin_accounts_domain_wipe` | `audit_log` |
| `app/blueprints/misc/terms.py:32` | `terms_conditions` | `audit_log` |
| `app/blueprints/misc/terms.py:62` | `toggle_term` | `audit_log` |
| `app/blueprints/misc/terms.py:84` | `delete_term` | `audit_log` |
| `app/blueprints/reports/cash.py:543` | `cash_flow` | `audit_log` |
| `app/blueprints/reports/cash.py:590` | `cash_flow` | `audit_log` |
| `app/blueprints/reports/cash.py:642` | `cash_flow` | `audit_log` |
| `app/blueprints/reports/cash.py:682` | `cash_flow` | `audit_log` |
| `app/blueprints/reports/cash.py:689` | `cash_flow` | `audit_log` |
| `app/blueprints/system/daily_backup.py:108` | `daily_backup_settings_save` | `audit_log` |
| `app/blueprints/system/daily_backup.py:123` | `daily_backup_run_now` | `audit_log` |
| `app/blueprints/system/logs.py:374` | `activity_heartbeat` | `record_heartbeat` |
| `app/blueprints/system/sidebar.py:73` | `sidebar_settings_save` | `audit_log` |
| `app/blueprints/system/sidebar.py:95` | `sidebar_settings_reset` | `audit_log` |
| `app/blueprints/system/tenants.py:100` | `tenants_create` | `audit_log` |
| `app/blueprints/system/tenants.py:134` | `tenants_reset_admin` | `audit_log` |
| `app/blueprints/system/tenants.py:162` | `tenants_reset_missing_passwords` | `audit_log` |
| `app/blueprints/system/tenants.py:184` | `tenants_update_status` | `audit_log` |
| `app/blueprints/system/tenants.py:231` | `tenants_update` | `audit_log` |
| `app/blueprints/system/tenants.py:324` | `tenants_delete` | `audit_log` |
| `app/hooks.py:242` | `_capture_page_view` | `log_page_view` |
| `app/hooks.py:268` | `_touch_concurrent_login_session` | `touch_login_session` |
| `app/hooks.py:308` | `_stamp_actor_on_crud` | `log_event` |
| `app/hooks.py:316` | `_stamp_actor_on_crud` | `audit_log` |
| `app/services/activity_capture.py:551` | `_on_commit` | `_write_rows` |
| `app/services/activity_capture.py:602` | `log_event` | `_write_rows` |
| `app/services/activity_capture.py:648` | `log_page_view` | `_upsert_bucket` |
| `app/services/driver_payments.py:364` | `save_driver_payment` | `record_accounting_audit` |
| `app/services/driver_payments.py:405` | `delete_driver_payment` | `record_accounting_audit` |
| `app/services/edit_policy.py:172` | `audit_override` | `audit_log` |
| `app/services/errors.py:411` | `record_exception` | `log_event` |
| `app/services/grn_payments.py:304` | `save_grn_payment` | `record_accounting_audit` |
| `app/services/grn_payments.py:322` | `save_grn_payment` | `audit_log` |
| `app/services/grn_payments.py:355` | `void_grn_payment` | `record_accounting_audit` |
| `app/services/loan_register.py:288` | `create_loan_party` | `record_accounting_audit` |
| `app/services/loan_register.py:322` | `create_loan_party` | `record_accounting_audit` |
| `app/services/loan_register.py:400` | `update_loan_party` | `record_accounting_audit` |
| `app/services/loan_register.py:427` | `toggle_loan_party` | `record_accounting_audit` |
| `app/services/loan_register.py:458` | `delete_loan_party` | `record_accounting_audit` |
| `app/services/loan_register.py:553` | `record_principal_movement` | `record_accounting_audit` |
| `app/services/loan_register.py:720` | `update_principal_movement` | `record_accounting_audit` |
| `app/services/loan_register.py:803` | `delete_principal_movement` | `record_accounting_audit` |
| `app/services/payments_crud.py:557` | `save_client_payment` | `record_accounting_audit` |
| `app/services/payments_crud.py:596` | `delete_client_payment` | `record_accounting_audit` |
| `app/services/payments_crud.py:755` | `save_supplier_payment` | `record_accounting_audit` |
| `app/services/payments_crud.py:798` | `delete_supplier_payment` | `record_accounting_audit` |
| `app/services/payments_crud.py:1084` | `reconcile_account` | `record_accounting_audit` |
| `app/services/presence.py:75` | `record_heartbeat` | `open_login_session` |
| `app/services/recon_counter.py:477` | `reverse_posting` | `record_accounting_audit` |
| `app/services/recon_counter.py:606` | `resolve_difference` | `record_accounting_audit` |
| `app/services/supplier_ledger_shift.py:377` | `create_target_supplier` | `audit_log` |
| `app/services/supplier_ledger_shift.py:675` | `shift_supplier_ledger` | `audit_log` |
| `app/services/supplier_ledger_shift.py:686` | `shift_supplier_ledger` | `record_accounting_audit` |
| `app/services/supplier_ledger_shift.py:770` | `shift_supplier_payment_to_supplier` | `audit_log` |
| `app/services/supplier_ledger_shift.py:779` | `shift_supplier_payment_to_supplier` | `record_accounting_audit` |
| `app/services/supplier_ledger_shift.py:970` | `reclaim_supplier_ledger` | `audit_log` |
| `app/services/supplier_ledger_shift.py:979` | `reclaim_supplier_ledger` | `record_accounting_audit` |
| `app/services/void_rebuild.py:576` | `hard_delete_payment` | `audit_log` |
| `app/services/void_rebuild.py:615` | `hard_delete_pending_bill` | `audit_log` |
| `app/services/void_rebuild.py:996` | `hard_delete_supplier` | `audit_log` |
| `app/services/void_rebuild.py:1001` | `hard_delete_supplier` | `record_accounting_audit` |
| `app/services/void_rebuild.py:1081` | `shift_grn_to_supplier` | `audit_log` |
| `app/services/void_rebuild.py:1086` | `shift_grn_to_supplier` | `record_accounting_audit` |
| `app/services/void_rebuild.py:1192` | `transfer_supplier` | `audit_log` |
| `app/services/void_rebuild.py:1197` | `transfer_supplier` | `record_accounting_audit` |
| `app/services/wipe.py:650` | `_complete_intentional_wipe_workflow` | `audit_log` |
| `blueprints/accounts/accounts_crud.py:81` | `add_account_category` | `audit_log` |
| `blueprints/accounts/accounts_crud.py:156` | `add_account` | `record_accounting_audit` |
| `blueprints/accounts/accounts_crud.py:407` | `edit_account` | `record_accounting_audit` |
| `blueprints/accounts/accounts_crud.py:611` | `toggle_account` | `record_accounting_audit` |
| `blueprints/accounts/accounts_crud.py:651` | `delete_account` | `record_accounting_audit` |
| `blueprints/accounts/accounts_crud.py:662` | `delete_account` | `record_accounting_audit` |
| `blueprints/accounts/accounts_crud.py:806` | `manage_categories` | `audit_log` |
| `blueprints/accounts/accounts_crud.py:866` | `edit_account_category_route` | `audit_log` |
| `blueprints/accounts/accounts_crud.py:879` | `toggle_account_category_route` | `audit_log` |
| `blueprints/accounts/accounts_crud.py:900` | `delete_account_category_route` | `audit_log` |
| `blueprints/accounts/accounts_crud.py:929` | `api_add_account_category` | `audit_log` |
| `blueprints/accounts/loans.py:138` | `add_loan_party` | `audit_log` |
| `blueprints/accounts/loans.py:171` | `edit_loan_party` | `audit_log` |
| `blueprints/accounts/loans.py:196` | `toggle_loan_party_route` | `audit_log` |
| `blueprints/accounts/loans.py:216` | `delete_loan_party_route` | `audit_log` |
| `blueprints/accounts/loans.py:287` | `edit_loan_movement` | `audit_log` |
| `blueprints/accounts/loans.py:316` | `delete_loan_movement` | `audit_log` |
| `blueprints/accounts/transactions.py:14` | `_audit_pending_account_transactions` | `record_accounting_audit` |
| `blueprints/accounts/transactions.py:127` | `delete_account_transaction` | `record_accounting_audit` |
| `blueprints/accounts/transactions.py:230` | `edit_account_transaction` | `record_accounting_audit` |
| `blueprints/accounts/transactions.py:312` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:331` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:368` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:421` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:441` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:469` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:492` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:517` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:549` | `add_transaction` | `audit_log` |
| `blueprints/accounts/transactions.py:580` | `add_transaction` | `audit_log` |
| `blueprints/client_followup/_common.py:152` | `sync_alarm` | `log_event` |
| `blueprints/client_followup/_common.py:157` | `sync_alarm` | `log_event` |
| `blueprints/client_followup/api.py:460` | `api_create` | `log_event` |
| `blueprints/client_followup/api.py:495` | `api_snooze` | `log_event` |
| `blueprints/client_followup/api.py:521` | `api_done` | `log_event` |
| `blueprints/client_followup/api.py:544` | `api_reopen` | `log_event` |
| `blueprints/client_followup/api.py:585` | `api_missed` | `log_event` |
| `blueprints/client_followup/api.py:603` | `api_missed` | `log_event` |
| `blueprints/import_export/_pages_execute_import.py:122` | `execute_import` | `audit_log` |
| `blueprints/import_export/_pages_export_data.py:175` | `export_data` | `audit_log` |
| `blueprints/import_export/_pages_full_db.py:239` | `full_db_export` | `audit_log` |
| `blueprints/import_export/_pages_full_db.py:447` | `full_db_import` | `audit_log` |
| `blueprints/import_export/_pages_full_raw_export.py:19` | `full_raw_export` | `audit_log` |
| `blueprints/import_export/_pages_full_raw_import.py:85` | `full_raw_import` | `audit_log` |
| `blueprints/import_export/misc_helpers.py:321` | `master_import_start` | `log_event` |
| `blueprints/tasker/_common.py:350` | `sync_alarms` | `log_event` |
| `blueprints/tasker/_common.py:355` | `sync_alarms` | `log_event` |
| `blueprints/tasker/_common.py:362` | `sync_alarms` | `log_event` |
| `blueprints/tasker/_common.py:367` | `sync_alarms` | `log_event` |
| `blueprints/tasker/api.py:231` | `api_task_open_sale` | `log_event` |
| `blueprints/tasker/api.py:403` | `api_create_task` | `log_event` |
| `blueprints/tasker/api.py:446` | `api_task_action` | `log_event` |
| `blueprints/tasker/api.py:458` | `api_task_action` | `log_event` |
| `blueprints/tasker/api.py:469` | `api_task_action` | `log_event` |
| `blueprints/tasker/api.py:518` | `api_task_reset_deadline` | `log_event` |
| `utils/sessions.py:60` | `open_login_session` | `audit_log` |
| `utils/sessions.py:110` | `touch_login_session` | `open_login_session` |
| `utils/sessions.py:150` | `close_login_session` | `audit_log` |
| `tools/logs_selfcheck.py:144` | `_inner` | `purge` |
| `tools/maintenance.py:93` | `main` | `purge` |

## Further work before completing phase 1

- Trace every candidate above and all direct ORM/raw SQL/trigger writes and all Javascript poll paths; record action, row counts, duplicate linkage, consumers and retention.
- With permission and a secure configured connection, inspect live public/tracking/technical schemas and non-internal triggers read-only; record table/heap/index/TOAST sizes and estimates without copying sensitive records.
- Establish at least two time-separated snapshots to measure real growth; calculate MB/month and quota headroom only from measurements.
- Verify admin/normal login, concurrent sessions, activity Logs and all protected business/financial audit paths before any code change.
- Phases 2–6 (policy, code, testing, monitoring and separate cleanup preview) are not complete. No user or business records may be removed in this phase.
2026-12-18 · Begin read-only storage and logging investigation · working branch · DATABASE_STORAGE_AUDIT.md


## Additional Phase 1 trace: alarms and workflow retention

The Tasker global alarm endpoint is **not necessarily read-only**: while its alarm query is read-only, it calls the auto-clean sweep first. The sweep only applies when the admin-controlled setting is enabled, selects closed `DELIVERED` tasks and optionally `CANCELLED` tasks older than the configured threshold (30 days by default), inserts a cleanup summary and deletes each task. Related item, event and deadline-reset detail follows configured ORM cascades. The setting in the user's actual database has not been checked. A schema named `tracking` is used by the PostgreSQL runtime, but actual deployed schema layout needs read-only verification. Do not run `tools/logs_selfcheck.py` against a real project: it mutates test records and calls purge; no such command was run.

Phase 1 remains blocked on complete per-event trace, deployment scheduler inspection, and read-only live catalog/trigger/size inspection. Phase 2 ranking remains provisional in this document and is **not the final recommendations phase**. No storage MB saved or quota compliance can be guaranteed without real measurements and a defined data-retention strategy for growing protected business records.

## Implementation status (2026-12-17, phases 2–4)

Per the user instruction to complete all phases before testing, four small
reversible slices were implemented on this branch (details and ranking in
`STORAGE_OPTIMIZATION_PLAN.md`, rules in `LOGGING_POLICY.md`):

- **IMP-1** heartbeat success responses no longer append generic `audit_log` rows.
- **IMP-2** page-view capture is off by default (`AMS_CAPTURE_PAGE_VIEWS=1` to enable).
- **IMP-3** Tasker auto-clean additionally requires `AMS_TASKER_AUTO_CLEAN=1`;
  without it the sweep deletes nothing (`skipped: not_approved`) and the UI
  shows the approval state.
- **IMP-4** read-only `tools/storage_report.py` for sizes/top tables/indexes
  with local JSON snapshots (never writes database rows).

New tests exist in `tests/test_logging_storage_policy.py` but have **not been
executed** — testing is deferred to the verification phase by user
instruction (see `TEST_RESULTS.md`).

Still unknown / not done (unchanged from above): live sizes and growth,
deployed triggers/indexes, actual savings, PostgreSQL behavior of capture and
presence SQL, deployed Tasker auto-clean switch state, and any cleanup.
No schema, data or production connection was touched.

## Continued implementation (2026-12-17, "implement all")

IMP-5 through IMP-8 were implemented on the same branch: portable page-view
bucket SQL + advisory-lock duplicate guard, portable presence mirror/close,
`purge-logs` preview-by-default with `--apply`, and `preview_purge()`.
See `STORAGE_OPTIMIZATION_PLAN.md` for the full implemented table. Tests for
these fixes exist but have not been executed (testing phase pending). Live
sizes, deployed triggers and real savings remain unknown.

## Change log (append-only)

2026-12-18 · Implement storage-safe logging slices: heartbeat audit skip, page-view opt-in, Tasker auto-clean owner flag, read-only storage report tool; tests written but not run · working branch · DATABASE_STORAGE_AUDIT.md, LOGGING_POLICY.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, DATABASE_CLEANUP_HISTORY.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
2026-12-18 · Make page-view and presence SQL PostgreSQL-portable with duplicate-bucket guard; purge-logs previews by default and requires --apply to delete · working branch · DATABASE_STORAGE_AUDIT.md, STORAGE_OPTIMIZATION_PLAN.md, KNOWN_ISSUES.md, TEST_RESULTS.md, DEVELOPMENT_LOG.md
