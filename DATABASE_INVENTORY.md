# AMS ERP — Full Database Inventory

> Generated 2026-12-19 from an isolated boot (temp directory; no real data).
> Source of truth: SQLAlchemy metadata (98 models) + actual SQLite files.

## 1. Databases

| # | Name | Type | Role | Where (local default) | Journal | Size (fresh) | Tables |
|---|------|------|------|-----------------------|---------|--------------|--------|
| 1 | `ahmed_cement_v44_fresh.db` | SQLite | main (business + system) | `/tmp/ams-full-inv-jo5um87z/ahmed_cement_v44_fresh.db` | wal | 1,351,680 B | 88 |
| 2 | `ams_tracking.db` | SQLite | tracking (Tasker/Payment Promises/Client Follow Up) | `/tmp/ams-full-inv-jo5um87z/ams_tracking.db` | wal | 4,096 B | 11 |

**Production (Windows + Supabase):** 1 database, **PostgreSQL**, name = the
database part of `DATABASE_URL` in `.env` (not present in this workspace, so
the live name/host cannot be read from here). Schemas: `public` (all app
tables + `ams_tracking_consolidation` marker), `ams_migration` (migration
history), optional legacy `tracking` (dormant archive, never dropped).
Normal deployment never uses SQLite.

## 2. Schemas

| Backend | Schemas | Notes |
|---------|---------|-------|
| SQLite (local/test) | none — 2 separate files | main file + `ams_tracking.db` via SQLAlchemy bind `tracking` |
| PostgreSQL (Supabase) | `public` (all app tables + marker), `ams_migration` (history), optional `tracking` (legacy archive) | one database, one schema since PR #17 |

## 3. Totals

- **Databases:** 2 SQLite files locally · 1 PostgreSQL database in production
- **ORM models:** 98 = 87 main + 11 tracking (+1 raw table `migration_history`, bookkeeping only)
- **Physical tables:** 88 in main file + 11 in tracking file = **99**
- **Columns:** 1327 (ORM)
- **Indexes:** 420 (main file, incl. PK/unique auto-indexes) · **Foreign keys:** 82 main + 6 tracking

### Column type histogram (all 98 ORM tables)

| Type | Columns |
|------|---------|
| VARCHAR | 563 |
| INTEGER | 277 |
| DATETIME | 173 |
| FLOAT | 146 |
| BOOLEAN | 100 |
| BIGINT | 32 |
| TEXT | 21 |
| DATE | 12 |
| JSON | 2 |
| NUMERIC | 1 |

### Seeded rows on fresh boot

| Table | Rows |
|-------|------|
| `user` | 1 |
| `terms_and_conditions` | 10 |
| `schema_version` | 1 |
| `material_category` | 1 |
| `migration_history` | 18 |
| *(all 11 tracking tables)* | 0 |

## 4. Main database tables (`ahmed_cement_v44_fresh.db`)

### `account` — 0 row(s), 35 columns, 13 index(es), 2 FK(s)
- Model: `Account` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `type` VARCHAR(50) NOT NULL · `category` VARCHAR(20) NOT NULL · `source_category` VARCHAR(100) · `account_type` VARCHAR(50) NOT NULL · `balance` FLOAT · `balance_minor` BIGINT · `opening_balance` FLOAT · `opening_balance_minor` BIGINT · `opening_balance_date` DATETIME · `bank_name` VARCHAR(100) · `account_holder_name` VARCHAR(100) · `account_number` VARCHAR(50) · `branch_code` VARCHAR(50) · `is_active` BOOLEAN · `revision` INTEGER · `created_at` DATETIME · `updated_at` DATETIME · `updated_by` VARCHAR(80) · `note` VARCHAR(500) · `class_category` VARCHAR(50) · `class_subcategory` VARCHAR(80) · `class_account_type` VARCHAR(100) · `channel` VARCHAR(30) · `cash_location` VARCHAR(120) · `cash_responsible` VARCHAR(120) · `wallet_provider` VARCHAR(100) · `wallet_number` VARCHAR(80) · `wallet_holder` VARCHAR(120) · `linked_entity_type` VARCHAR(30) · `linked_client_id` INTEGER · `linked_supplier_id` INTEGER · `linked_party_name` VARCHAR(160) · `account_status` VARCHAR(20)
- FKs: `linked_supplier_id -> supplier.id` · `linked_client_id -> client.id`
- Indexes: `ix_account_class_account_type` · `ix_account_updated_at` · `ix_account_linked_client_id` · `ix_account_class_subcategory` · `ix_account_created_at` · `ix_account_source_category` · `ix_account_opening_balance_date` · `ix_account_is_active` (+5 more)

### `account_category` — 0 row(s), 5 columns, 2 index(es), 0 FK(s)
- Model: `AccountCategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `note` VARCHAR(300) · `is_active` BOOLEAN · `created_at` DATETIME
- Indexes: `ix_account_category_name` · `ix_account_category_created_at`

### `account_reconciliation` — 0 row(s), 35 columns, 8 index(es), 2 FK(s)
- Model: `AccountReconciliation` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `account_id` INTEGER NOT NULL · `previous_reconciliation_id` INTEGER · `adjustment_transaction_id` INTEGER · `reconciliation_date` DATE NOT NULL · `period_start_at` DATETIME · `period_end_at` DATETIME · `previous_balance` FLOAT · `opening_balance` FLOAT · `transaction_in` FLOAT · `transaction_out` FLOAT · `transaction_net` FLOAT · `expected_balance` FLOAT · `actual_balance` FLOAT · `difference` FLOAT · `adjustment_amount` FLOAT · `final_reconciled_balance` FLOAT · `previous_balance_minor` BIGINT · `opening_balance_minor` BIGINT · `transaction_in_minor` BIGINT · `transaction_out_minor` BIGINT · `transaction_net_minor` BIGINT · `expected_balance_minor` BIGINT · `actual_balance_minor` BIGINT · `difference_minor` BIGINT · `final_reconciled_balance_minor` BIGINT · `difference_type` VARCHAR(20) · `status` VARCHAR(20) · `note` VARCHAR(500) · `created_by_id` INTEGER · `created_by` VARCHAR(80) · `created_ip` VARCHAR(80) · `session_id` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME
- FKs: `previous_reconciliation_id -> account_reconciliation.id` · `account_id -> account.id`
- Indexes: `ix_account_reconciliation_difference_type` · `ix_account_reconciliation_updated_at` · `ix_account_reconciliation_account_id` · `ix_account_reconciliation_previous_reconciliation_id` · `ix_account_reconciliation_status` · `ix_account_reconciliation_adjustment_transaction_id` · `ix_account_reconciliation_created_at` · `ix_account_reconciliation_reconciliation_date`

### `account_transaction` — 0 row(s), 24 columns, 19 index(es), 4 FK(s)
- Model: `AccountTransaction` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `from_account_id` INTEGER · `to_account_id` INTEGER · `amount` FLOAT · `amount_minor` BIGINT · `description` VARCHAR(200) · `date_posted` DATETIME · `is_void` BOOLEAN · `note` VARCHAR(500) · `transaction_type` VARCHAR(50) · `source_type` VARCHAR(50) · `source_id` INTEGER · `reconciliation_id` INTEGER · `reason` VARCHAR(300) · `idempotency_key` VARCHAR(64) · `created_by` VARCHAR(80) · `voided_by` VARCHAR(80) · `voided_at` DATETIME · `created_at` DATETIME · `grn_id` INTEGER · `party_type` VARCHAR(30) · `party_id` INTEGER · `party_name` VARCHAR(160)
- FKs: `grn_id -> grn.id` · `reconciliation_id -> account_reconciliation.id` · `to_account_id -> account.id` · `from_account_id -> account.id`
- Indexes: `idx_account_transaction_entry_seq` · `uq_account_tx_daydiff_key` · `ix_atx_party` · `ix_atx_grn` · `ix_account_transaction_source_type` · `ix_account_transaction_from_account_id` · `ix_account_transaction_party_name` · `ix_account_transaction_created_at` (+11 more)

### `accounting_audit_log` — 0 row(s), 19 columns, 8 index(es), 0 FK(s)
- Model: `AccountingAuditLog` · bind: `default`
- Columns: `id` VARCHAR(36) NOT NULL **PK** · `module` VARCHAR(50) NOT NULL · `action` VARCHAR(30) NOT NULL · `entity_type` VARCHAR(50) NOT NULL · `entity_id` INTEGER · `user_id` INTEGER · `username` VARCHAR(80) · `ip_address` VARCHAR(80) · `session_id` VARCHAR(80) · `before_json` TEXT · `after_json` TEXT · `amount_before_minor` BIGINT · `amount_after_minor` BIGINT · `account_before_id` INTEGER · `account_after_id` INTEGER · `party_before_id` INTEGER · `party_after_id` INTEGER · `reason` VARCHAR(500) · `created_at` DATETIME NOT NULL
- Indexes: `ix_accounting_audit_log_action` · `ix_accounting_audit_log_user_id` · `ix_accounting_audit_log_created_at` · `ix_accounting_audit_log_entity_id` · `ix_accounting_audit_log_module` · `ix_accounting_audit_log_entity_type` · `ix_accounting_audit_log_username` · `sqlite_autoindex_accounting_audit_log_1`

### `activity_event` — 0 row(s), 26 columns, 18 index(es), 0 FK(s)
- Model: `ActivityEvent` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `occurred_at` DATETIME NOT NULL · `category` VARCHAR(20) NOT NULL · `result` VARCHAR(20) NOT NULL · `module` VARCHAR(60) · `action` VARCHAR(120) NOT NULL · `entity_type` VARCHAR(60) · `entity_id` INTEGER · `entity_label` VARCHAR(200) · `amount_minor` BIGINT · `summary` VARCHAR(500) · `before_json` TEXT · `after_json` TEXT · `changed_json` TEXT · `user_id` INTEGER · `username` VARCHAR(80) · `role` VARCHAR(20) · `ip` VARCHAR(80) · `session_sid` VARCHAR(40) · `request_id` VARCHAR(40) · `method` VARCHAR(10) · `path` VARCHAR(300) · `status_code` INTEGER · `duration_ms` INTEGER · `bucket_minute` VARCHAR(12) · `hits` INTEGER
- Indexes: `ix_activity_event_sid` · `ix_activity_event_bucket` · `ix_activity_event_cat_time` · `ix_activity_event_user_time` · `ix_activity_event_entity` · `ix_activity_event_request_id` · `ix_activity_event_entity_id` · `ix_activity_event_user_id` (+10 more)

### `activity_session` — 0 row(s), 15 columns, 9 index(es), 0 FK(s)
- Model: `ActivitySession` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `activity_sid` VARCHAR(40) NOT NULL · `user_id` INTEGER NOT NULL · `username` VARCHAR(80) · `role` VARCHAR(20) · `ip` VARCHAR(80) · `user_agent` VARCHAR(300) · `current_path` VARCHAR(300) · `current_label` VARCHAR(200) · `first_seen_at` DATETIME NOT NULL · `last_heartbeat_at` DATETIME · `last_input_at` DATETIME · `visible` BOOLEAN · `ended_at` DATETIME · `beat_count` INTEGER
- Indexes: `ix_activity_session_ended` · `ix_activity_session_beat` · `ix_activity_session_user` · `ix_activity_session_sid` · `ix_activity_session_last_heartbeat_at` · `ix_activity_session_username` · `ix_activity_session_activity_sid` · `ix_activity_session_ended_at` (+1 more)

### `audit_log` — 0 row(s), 6 columns, 3 index(es), 0 FK(s)
- Model: `AuditLog` · bind: `default`
- Columns: `id` VARCHAR(36) NOT NULL **PK** · `user_id` INTEGER · `username` VARCHAR(80) · `action` VARCHAR(200) NOT NULL · `details` VARCHAR(1000) · `timestamp` DATETIME
- Indexes: `ix_audit_log_timestamp` · `ix_audit_log_username` · `sqlite_autoindex_audit_log_1`

### `bill_counter` — 0 row(s), 3 columns, 1 index(es), 0 FK(s)
- Model: `BillCounter` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `namespace` VARCHAR(12) NOT NULL · `count` INTEGER
- Indexes: `ix_bill_counter_namespace`

### `booking` — 0 row(s), 15 columns, 4 index(es), 1 FK(s)
- Model: `Booking` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `client_name` VARCHAR(100) · `amount` FLOAT · `paid_amount` FLOAT · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `photo_path` VARCHAR(200) · `photo_url` VARCHAR(500) · `date_posted` DATETIME · `is_void` BOOLEAN · `note` VARCHAR(500) · `discount` FLOAT · `discount_reason` VARCHAR(200) · `receive_in_account_id` INTEGER
- FKs: `receive_in_account_id -> account.id`
- Indexes: `idx_booking_entry_seq` · `ix_booking_receive_in_account_id` · `ix_booking_entry_seq` · `ix_booking_date_posted`

### `booking_allocation` — 0 row(s), 6 columns, 3 index(es), 3 FK(s)
- Model: `BookingAllocation` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `sale_id` INTEGER NOT NULL · `sale_item_id` INTEGER NOT NULL · `booking_item_id` INTEGER NOT NULL · `qty` FLOAT · `is_void` BOOLEAN
- FKs: `booking_item_id -> booking_item.id` · `sale_item_id -> direct_sale_item.id` · `sale_id -> direct_sale.id`
- Indexes: `ix_booking_allocation_sale_id` · `ix_booking_allocation_sale_item_id` · `ix_booking_allocation_booking_item_id`

### `booking_allocation_repair_archive` — 0 row(s), 16 columns, 3 index(es), 0 FK(s)
- Model: `BookingAllocationRepairArchive` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `original_allocation_id` INTEGER NOT NULL · `sale_id` INTEGER NOT NULL · `sale_item_id` INTEGER NOT NULL · `booking_item_id` INTEGER NOT NULL · `qty` FLOAT · `was_void` BOOLEAN · `violations` VARCHAR(200) NOT NULL · `repair_reason` VARCHAR(500) NOT NULL · `repair_run_id` VARCHAR(64) NOT NULL · `source_row_json` TEXT NOT NULL · `sale_snapshot_json` TEXT · `sale_item_snapshot_json` TEXT · `booking_item_snapshot_json` TEXT · `booking_snapshot_json` TEXT · `archived_at` DATETIME NOT NULL
- Indexes: `ix_booking_allocation_repair_archive_original_allocation_id` · `ix_booking_allocation_repair_archive_repair_run_id` · `ix_booking_allocation_repair_archive_archived_at`

### `booking_item` — 0 row(s), 8 columns, 1 index(es), 1 FK(s)
- Model: `BookingItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `booking_id` INTEGER NOT NULL · `material_name` VARCHAR(100) · `qty` FLOAT · `price_at_time` FLOAT · `discount` FLOAT · `discount_reason` VARCHAR(200) · `cancelled_qty` FLOAT
- FKs: `booking_id -> booking.id`
- Indexes: `ix_booking_item_booking_id`

### `cash_day_account_position` — 0 row(s), 17 columns, 4 index(es), 0 FK(s)
- Model: `CashDayAccountPosition` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `position_date` DATE NOT NULL · `account_id` INTEGER NOT NULL · `account_name` VARCHAR(100) · `opening` FLOAT · `amount_in` FLOAT · `amount_out` FLOAT · `transfer_in` FLOAT · `transfer_out` FLOAT · `expected_closing` FLOAT · `counted` FLOAT · `difference` FLOAT · `is_locked` BOOLEAN · `locked_by` VARCHAR(80) · `locked_at` DATETIME · `updated_by` VARCHAR(80) · `updated_at` DATETIME
- Indexes: `ix_cash_day_account_position_position_date` · `ix_cash_day_account_position_is_locked` · `ix_cash_day_account_position_account_id` · `sqlite_autoindex_cash_day_account_position_1`

### `cash_day_difference` — 0 row(s), 30 columns, 10 index(es), 0 FK(s)
- Model: `CashDayDifference` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `position_date` DATE NOT NULL · `account_id` INTEGER NOT NULL · `account_created_at` DATETIME · `account_name` VARCHAR(100) NOT NULL · `kind` VARCHAR(10) NOT NULL · `expected` FLOAT NOT NULL · `counted` FLOAT NOT NULL · `difference` FLOAT NOT NULL · `status` VARCHAR(16) NOT NULL · `source` VARCHAR(16) NOT NULL · `recorded_by` VARCHAR(80) · `recorded_at` DATETIME NOT NULL · `closed_by` VARCHAR(80) · `closed_at` DATETIME · `closed_expected` FLOAT · `closed_counted` FLOAT · `posted_status` VARCHAR(16) · `posted_out_tx_id` INTEGER · `posted_in_tx_id` INTEGER · `posted_at` DATETIME · `posted_by` VARCHAR(80) · `posted_expected` FLOAT · `posted_counted` FLOAT · `resolved_at` DATETIME · `resolved_by` VARCHAR(80) · `resolution_kind` VARCHAR(24) · `resolution_note` VARCHAR(500) · `resolution_out_tx_id` INTEGER · `resolution_in_tx_id` INTEGER
- Indexes: `ix_cash_day_difference_status` · `ix_cash_day_difference_resolution_out_tx_id` · `ix_cash_day_difference_posted_in_tx_id` · `ix_cash_day_difference_posted_status` · `ix_cash_day_difference_account_id` · `ix_cash_day_difference_resolution_in_tx_id` · `ix_cash_day_difference_recorded_at` · `ix_cash_day_difference_posted_out_tx_id` (+2 more)

### `cash_day_lock` — 0 row(s), 10 columns, 2 index(es), 0 FK(s)
- Model: `CashDayLock` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `lock_date` DATE NOT NULL · `total_expected` FLOAT · `total_counted` FLOAT · `difference` FLOAT · `posted_total` FLOAT · `note` VARCHAR(500) · `locked_by` VARCHAR(80) · `locked_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_cash_day_lock_lock_date` · `sqlite_autoindex_cash_day_lock_1`

### `cash_day_shift_close` — 0 row(s), 9 columns, 2 index(es), 0 FK(s)
- Model: `CashDayShiftClose` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `close_date` DATE NOT NULL · `shift_name` VARCHAR(80) NOT NULL · `closed_by` VARCHAR(80) · `closed_at` DATETIME NOT NULL · `note` VARCHAR(500) · `total_expected` FLOAT · `total_counted` FLOAT · `difference` FLOAT
- Indexes: `ix_cash_day_shift_close_close_date` · `ix_cash_day_shift_close_closed_at`

### `cash_day_shift_close_position` — 0 row(s), 10 columns, 2 index(es), 1 FK(s)
- Model: `CashDayShiftClosePosition` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `shift_close_id` INTEGER NOT NULL · `account_id` INTEGER NOT NULL · `account_name` VARCHAR(100) · `opening` FLOAT · `amount_in` FLOAT · `amount_out` FLOAT · `expected_closing` FLOAT · `counted` FLOAT NOT NULL · `difference` FLOAT
- FKs: `shift_close_id -> cash_day_shift_close.id`
- Indexes: `ix_cash_day_shift_close_position_account_id` · `ix_cash_day_shift_close_position_shift_close_id`

### `cash_flow_category` — 0 row(s), 8 columns, 3 index(es), 0 FK(s)
- Model: `CashFlowCategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(120) NOT NULL · `direction` VARCHAR(10) · `is_active` BOOLEAN · `sort_order` INTEGER · `notes` VARCHAR(300) · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_cash_flow_category_direction` · `ix_cash_flow_category_is_active` · `ix_cash_flow_category_name`

### `cash_flow_difference_adjustment` — 0 row(s), 15 columns, 4 index(es), 0 FK(s)
- Model: `CashFlowDifferenceAdjustment` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `adjustment_date` DATE NOT NULL · `amount` FLOAT · `note` VARCHAR(500) · `physical_cash_available` FLOAT · `calculated_closing` FLOAT · `difference` FLOAT · `reason` VARCHAR(500) · `old_physical_cash` FLOAT · `edited_by` VARCHAR(80) · `edited_date` DATETIME · `edit_count` INTEGER · `created_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_cash_flow_difference_adjustment_adjustment_date` · `ix_cash_flow_difference_adjustment_updated_at` · `ix_cash_flow_difference_adjustment_created_at` · `sqlite_autoindex_cash_flow_difference_adjustment_1`

### `cash_flow_entry` — 0 row(s), 28 columns, 17 index(es), 6 FK(s)
- Model: `CashFlowEntry` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `direction` VARCHAR(10) NOT NULL · `amount` FLOAT · `amount_minor` BIGINT · `account_id` INTEGER · `destination_account_id` INTEGER · `category_id` INTEGER · `subcategory_id` INTEGER · `party_id` INTEGER · `party_name` VARCHAR(160) · `party_type` VARCHAR(40) · `description` VARCHAR(200) · `note` VARCHAR(500) · `reference` VARCHAR(80) · `date_posted` DATETIME · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `source_type` VARCHAR(50) · `source_id` INTEGER · `account_tx_id` INTEGER · `is_void` BOOLEAN · `voided_at` DATETIME · `voided_by` VARCHAR(80) · `void_reason` VARCHAR(300) · `idempotency_key` VARCHAR(64) · `revision` INTEGER · `created_at` DATETIME · `updated_at` DATETIME
- FKs: `account_tx_id -> account_transaction.id` · `party_id -> cash_flow_party.id` · `subcategory_id -> cash_flow_subcategory.id` · `category_id -> cash_flow_category.id` · `destination_account_id -> account.id` · `account_id -> account.id`
- Indexes: `ix_cash_flow_entry_account_tx_id` · `ix_cash_flow_entry_date_posted` · `ix_cash_flow_entry_category_id` · `ix_cash_flow_entry_is_void` · `ix_cash_flow_entry_party_id` · `ix_cash_flow_entry_source_type` · `ix_cash_flow_entry_idempotency_key` · `ix_cash_flow_entry_created_by` (+9 more)

### `cash_flow_entry_audit` — 0 row(s), 8 columns, 3 index(es), 1 FK(s)
- Model: `CashFlowEntryAudit` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `entry_id` INTEGER NOT NULL · `action` VARCHAR(20) NOT NULL · `before_json` TEXT · `after_json` TEXT · `reason` VARCHAR(300) · `changed_by` VARCHAR(80) · `changed_at` DATETIME
- FKs: `entry_id -> cash_flow_entry.id`
- Indexes: `ix_cash_flow_entry_audit_changed_at` · `ix_cash_flow_entry_audit_entry_id` · `ix_cash_flow_entry_audit_action`

### `cash_flow_party` — 0 row(s), 13 columns, 5 index(es), 0 FK(s)
- Model: `CashFlowParty` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(160) NOT NULL · `party_type` VARCHAR(40) · `phone` VARCHAR(40) · `note` VARCHAR(300) · `is_active` BOOLEAN · `created_at` DATETIME · `updated_at` DATETIME · `party_role` VARCHAR(30) · `is_payee_active` BOOLEAN · `opening_balance` FLOAT · `opening_balance_date` DATETIME · `created_by` VARCHAR(80)
- Indexes: `ix_cash_flow_party_party_type` · `ix_cash_flow_party_is_payee_active` · `ix_cash_flow_party_party_role` · `ix_cash_flow_party_is_active` · `ix_cash_flow_party_name`

### `cash_flow_reconciliation_audit` — 0 row(s), 12 columns, 3 index(es), 1 FK(s)
- Model: `CashFlowReconciliationAudit` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `reconciliation_id` INTEGER NOT NULL · `adjustment_date` DATE NOT NULL · `change_type` VARCHAR(20) NOT NULL · `old_physical_cash` FLOAT · `new_physical_cash` FLOAT · `old_difference` FLOAT · `new_difference` FLOAT · `old_reason` VARCHAR(500) · `new_reason` VARCHAR(500) · `changed_by` VARCHAR(80) · `changed_at` DATETIME
- FKs: `reconciliation_id -> cash_flow_difference_adjustment.id`
- Indexes: `ix_cash_flow_reconciliation_audit_changed_at` · `ix_cash_flow_reconciliation_audit_reconciliation_id` · `ix_cash_flow_reconciliation_audit_adjustment_date`

### `cash_flow_subcategory` — 0 row(s), 7 columns, 3 index(es), 1 FK(s)
- Model: `CashFlowSubcategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `category_id` INTEGER NOT NULL · `name` VARCHAR(120) NOT NULL · `is_active` BOOLEAN · `notes` VARCHAR(300) · `created_at` DATETIME · `updated_at` DATETIME
- FKs: `category_id -> cash_flow_category.id`
- Indexes: `ix_cash_flow_subcategory_is_active` · `ix_cash_flow_subcategory_name` · `ix_cash_flow_subcategory_category_id`

### `cement_conversion` — 0 row(s), 33 columns, 17 index(es), 5 FK(s)
- Model: `CementConversion` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `reference` VARCHAR(50) NOT NULL · `conversion_date` VARCHAR(20) NOT NULL · `conversion_time` VARCHAR(20) · `date_posted` DATETIME · `source_material_id` INTEGER · `source_material` VARCHAR(100) NOT NULL · `source_unit` VARCHAR(20) · `bags_converted` FLOAT NOT NULL · `weight_per_bag_kg` FLOAT NOT NULL · `kg_produced` FLOAT NOT NULL · `source_stock_after` FLOAT · `dest_stock_after` FLOAT · `dest_material_id` INTEGER · `dest_material` VARCHAR(100) NOT NULL · `dest_unit` VARCHAR(20) · `source_cost_per_bag` FLOAT · `source_cost_per_kg` FLOAT · `total_transferred_cost` FLOAT · `cost_basis` VARCHAR(400) · `source_entry_id` INTEGER · `dest_entry_id` INTEGER · `reversal_entry_id` INTEGER · `status` VARCHAR(20) · `note` VARCHAR(500) · `idempotency_key` VARCHAR(64) · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `reversed_at` DATETIME · `reversed_by` VARCHAR(80) · `reverse_reason` VARCHAR(300)
- FKs: `reversal_entry_id -> entry.id` · `dest_entry_id -> entry.id` · `source_entry_id -> entry.id` · `dest_material_id -> material.id` · `source_material_id -> material.id`
- Indexes: `ix_cement_conversion_idempotency` · `ix_cement_conversion_reversal_entry` · `ix_cement_conversion_dest_entry` · `ix_cement_conversion_source_entry` · `ix_cement_conversion_dest_material` · `ix_cement_conversion_source_material` · `ix_cement_conversion_reference` · `ix_cement_conversion_created_at` (+9 more)

### `cement_conversion_layer` — 0 row(s), 13 columns, 7 index(es), 3 FK(s)
- Model: `CementConversionLayer` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `conversion_id` INTEGER NOT NULL · `grn_item_id` INTEGER · `grn_id` INTEGER · `reference` VARCHAR(50) · `supplier` VARCHAR(100) · `lot_date` VARCHAR(20) · `source_qty_bags` FLOAT · `source_unit_cost` FLOAT · `kg_qty` FLOAT · `kg_unit_cost` FLOAT · `cost_amount` FLOAT · `is_void` BOOLEAN
- FKs: `grn_id -> grn.id` · `grn_item_id -> grn_item.id` · `conversion_id -> cement_conversion.id`
- Indexes: `ix_cement_conversion_layer_grn` · `ix_cement_conversion_layer_grn_item` · `ix_cement_conversion_layer_conversion` · `ix_cement_conversion_layer_grn_id` · `ix_cement_conversion_layer_conversion_id` · `ix_cement_conversion_layer_grn_item_id` · `ix_cement_conversion_layer_is_void`

### `client` — 0 row(s), 24 columns, 4 index(es), 1 FK(s)
- Model: `Client` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `code` VARCHAR(50) NOT NULL · `name` VARCHAR(100) NOT NULL · `name_ur` VARCHAR(150) · `phone` VARCHAR(20) · `address` VARCHAR(200) · `category` VARCHAR(50) · `opening_balance` FLOAT · `opening_balance_date` DATETIME · `is_active` BOOLEAN · `transferred_to_id` INTEGER · `require_manual_invoice` BOOLEAN · `book_no` VARCHAR(50) · `financial_page` VARCHAR(50) · `cement_page` VARCHAR(50) · `steel_page` VARCHAR(50) · `financial_book_no` VARCHAR(50) · `cement_book_no` VARCHAR(50) · `steel_book_no` VARCHAR(50) · `location_url` VARCHAR(500) · `page_notes` VARCHAR(300) · `client_ledger_qr_token_hash` VARCHAR(64) · `client_ledger_qr_token_salt` VARCHAR(64) · `created_at` DATETIME
- FKs: `transferred_to_id -> client.id`
- Indexes: `ix_client_transferred_to_id` · `uq_client_ledger_qr_token_hash` · `ix_client_opening_balance_date` · `ix_client_created_at`

### `client_category` — 0 row(s), 4 columns, 2 index(es), 0 FK(s)
- Model: `ClientCategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(50) NOT NULL · `is_active` BOOLEAN NOT NULL · `created_at` DATETIME
- Indexes: `ix_client_category_created_at` · `sqlite_autoindex_client_category_1`

### `daily_db_backup_history` — 0 row(s), 12 columns, 3 index(es), 0 FK(s)
- Model: `DailyDbBackupHistory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `trigger_type` VARCHAR(20) NOT NULL · `status` VARCHAR(20) NOT NULL · `backup_path` VARCHAR(1000) · `backup_name` VARCHAR(255) · `size_bytes` INTEGER · `recipients` VARCHAR(500) · `email_status` VARCHAR(20) · `email_error` VARCHAR(1000) · `message` VARCHAR(1000) · `started_at` DATETIME · `finished_at` DATETIME
- Indexes: `ix_daily_db_backup_history_finished_at` · `ix_daily_db_backup_history_status` · `ix_daily_db_backup_history_trigger_type`

### `daily_db_backup_settings` — 0 row(s), 18 columns, 0 index(es), 0 FK(s)
- Model: `DailyDbBackupSettings` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `enabled` BOOLEAN NOT NULL · `run_at` VARCHAR(5) NOT NULL · `recipient_emails` VARCHAR(500) · `include_db` BOOLEAN NOT NULL · `include_uploads` BOOLEAN NOT NULL · `keep_days` INTEGER NOT NULL · `email_db_attachment` BOOLEAN NOT NULL · `mail_host` VARCHAR(200) · `mail_port` INTEGER NOT NULL · `mail_security` VARCHAR(10) NOT NULL · `mail_username` VARCHAR(200) · `mail_from` VARCHAR(200) · `smtp_timeout_seconds` INTEGER NOT NULL · `last_run_at` DATETIME · `last_status` VARCHAR(20) · `last_message` VARCHAR(1000) · `updated_at` DATETIME

### `delivery` — 0 row(s), 6 columns, 1 index(es), 0 FK(s)
- Model: `Delivery` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `client_name` VARCHAR(100) · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `photo_path` VARCHAR(200) · `date_posted` DATETIME
- Indexes: `ix_delivery_date_posted`

### `delivery_item` — 0 row(s), 4 columns, 1 index(es), 1 FK(s)
- Model: `DeliveryItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `delivery_id` INTEGER NOT NULL · `product` VARCHAR(100) · `qty` FLOAT
- FKs: `delivery_id -> delivery.id`
- Indexes: `ix_delivery_item_delivery_id`

### `delivery_person` — 0 row(s), 8 columns, 3 index(es), 0 FK(s)
- Model: `DeliveryPerson` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `name_ur` VARCHAR(150) · `phone` VARCHAR(30) · `opening_balance` FLOAT · `opening_balance_date` DATETIME · `is_active` BOOLEAN · `created_at` DATETIME
- Indexes: `ix_delivery_person_created_at` · `ix_delivery_person_opening_balance_date` · `sqlite_autoindex_delivery_person_1`

### `delivery_person_payment` — 0 row(s), 20 columns, 10 index(es), 4 FK(s)
- Model: `DeliveryPersonPayment` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `delivery_person_id` INTEGER NOT NULL · `sale_id` INTEGER · `allocation_id` INTEGER · `amount_paid` FLOAT · `amount_paid_minor` BIGINT · `waive_off_amount` FLOAT · `waive_off_minor` BIGINT · `payment_account_id` INTEGER · `method` VARCHAR(50) · `reference` VARCHAR(50) · `note` VARCHAR(500) · `date_posted` DATETIME · `idempotency_key` VARCHAR(64) · `revision` INTEGER · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `is_void` BOOLEAN
- FKs: `payment_account_id -> account.id` · `allocation_id -> sale_delivery_persons.id` · `sale_id -> direct_sale.id` · `delivery_person_id -> delivery_person.id`
- Indexes: `ix_delivery_person_payment_sale_id` · `ix_delivery_person_payment_is_void` · `ix_delivery_person_payment_idempotency_key` · `ix_delivery_person_payment_allocation_id` · `ix_delivery_person_payment_created_at` · `ix_delivery_person_payment_date_posted` · `ix_delivery_person_payment_payment_account_id` · `ix_delivery_person_payment_updated_at` (+2 more)

### `delivery_rent` — 0 row(s), 9 columns, 5 index(es), 1 FK(s)
- Model: `DeliveryRent` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `sale_id` INTEGER · `delivery_person_name` VARCHAR(100) NOT NULL · `bill_no` VARCHAR(50) · `amount` FLOAT · `note` VARCHAR(500) · `date_posted` DATETIME · `created_by` VARCHAR(80) · `is_void` BOOLEAN
- FKs: `sale_id -> direct_sale.id`
- Indexes: `ix_delivery_rent_sale_id` · `ix_delivery_rent_date_posted` · `ix_delivery_rent_is_void` · `ix_delivery_rent_bill_no` · `ix_delivery_rent_delivery_person_name`

### `direct_sale` — 0 row(s), 28 columns, 8 index(es), 2 FK(s)
- Model: `DirectSale` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `idempotency_key` VARCHAR(64) · `idempotency_payload_hash` VARCHAR(64) · `client_name` VARCHAR(100) · `client_code` VARCHAR(50) · `category` VARCHAR(50) · `amount` FLOAT · `paid_amount` FLOAT · `discount` FLOAT · `discount_reason` VARCHAR(200) · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `photo_path` VARCHAR(200) · `photo_url` VARCHAR(500) · `invoice_id` INTEGER · `date_posted` DATETIME · `is_void` BOOLEAN · `note` VARCHAR(500) · `driver_name` VARCHAR(100) · `rent_item_revenue` FLOAT · `delivery_rent_cost` FLOAT · `rent_variance_loss` FLOAT · `payment_method` VARCHAR(50) · `payment_account_id` INTEGER · `bank_name` VARCHAR(100) · `account_name` VARCHAR(100) · `account_no` VARCHAR(50)
- FKs: `payment_account_id -> account.id` · `invoice_id -> invoice.id`
- Indexes: `idx_direct_sale_entry_seq` · `ix_direct_sale_payment_account_id` · `ix_direct_sale_invoice_id` · `ix_direct_sale_idempotency_payload_hash` · `ix_direct_sale_entry_seq` · `ix_direct_sale_client_code` · `ix_direct_sale_idempotency_key` · `ix_direct_sale_date_posted`

### `direct_sale_draft` — 0 row(s), 14 columns, 2 index(es), 0 FK(s)
- Model: `DirectSaleDraft` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `client_code` VARCHAR(50) · `client_name` VARCHAR(100) · `manual_client_name` VARCHAR(100) · `category` VARCHAR(50) · `driver_name` VARCHAR(100) · `manual_bill_no` VARCHAR(50) · `item_count` INTEGER · `total_qty` FLOAT · `total_amount` FLOAT · `payload` TEXT · `created_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_direct_sale_draft_updated_at` · `ix_direct_sale_draft_created_at`

### `direct_sale_item` — 0 row(s), 10 columns, 2 index(es), 2 FK(s)
- Model: `DirectSaleItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `sale_id` INTEGER NOT NULL · `product_name` VARCHAR(100) · `qty` FLOAT · `price_at_time` FLOAT · `grn_item_id` INTEGER · `cost_rate_at_sale` FLOAT · `discount` FLOAT · `discount_kind` VARCHAR(20) · `discount_reason` VARCHAR(200)
- FKs: `grn_item_id -> grn_item.id` · `sale_id -> direct_sale.id`
- Indexes: `ix_direct_sale_item_sale_id` · `ix_direct_sale_item_grn_item_id`

### `entry` — 0 row(s), 26 columns, 8 index(es), 1 FK(s)
- Model: `Entry` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `date` VARCHAR(20) · `time` VARCHAR(20) · `type` VARCHAR(10) · `material` VARCHAR(100) · `client` VARCHAR(100) · `client_code` VARCHAR(50) · `client_category` VARCHAR(50) · `qty` FLOAT · `bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `nimbus_no` VARCHAR(50) · `invoice_id` INTEGER · `created_by` VARCHAR(80) · `created_at` DATETIME · `is_void` BOOLEAN · `transaction_category` VARCHAR(50) · `driver_name` VARCHAR(100) · `note` VARCHAR(500) · `booked_material` VARCHAR(100) · `is_alternate` BOOLEAN · `source_module` VARCHAR(50) · `source_table` VARCHAR(50) · `source_id` INTEGER · `source_bill_no` VARCHAR(50) · `transaction_type` VARCHAR(50)
- FKs: `invoice_id -> invoice.id`
- Indexes: `ix_entry_invoice_id` · `ix_entry_auto_bill_no` · `ix_entry_source_module` · `ix_entry_transaction_type` · `ix_entry_source_table` · `ix_entry_source_id` · `ix_entry_source_bill_no` · `ix_entry_created_at`

### `fbm_cash_drawer_category` — 0 row(s), 4 columns, 3 index(es), 0 FK(s)
- Model: `FbmCashDrawerCategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `is_active` BOOLEAN · `created_at` DATETIME
- Indexes: `ix_fbm_cash_drawer_category_created_at` · `ix_fbm_cash_drawer_category_name` · `ix_fbm_cash_drawer_category_is_active`

### `fbm_cash_drawer_entry` — 0 row(s), 10 columns, 5 index(es), 0 FK(s)
- Model: `FbmCashDrawerEntry` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `entry_type` VARCHAR(10) · `amount` FLOAT · `category` VARCHAR(100) · `method` VARCHAR(20) · `note` VARCHAR(500) · `source` VARCHAR(20) · `date_posted` DATETIME · `created_by` VARCHAR(80) · `is_void` BOOLEAN
- Indexes: `ix_fbm_cash_drawer_entry_date_posted` · `ix_fbm_cash_drawer_entry_method` · `ix_fbm_cash_drawer_entry_is_void` · `ix_fbm_cash_drawer_entry_source` · `ix_fbm_cash_drawer_entry_entry_type`

### `fbm_client` — 0 row(s), 8 columns, 1 index(es), 0 FK(s)
- Model: `FBMClient` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `full_name` VARCHAR(150) NOT NULL · `address` VARCHAR(250) · `phone` VARCHAR(50) · `identity_card` VARCHAR(100) · `is_active` BOOLEAN · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_fbm_client_created_at`

### `fbm_rental` — 0 row(s), 16 columns, 6 index(es), 3 FK(s)
- Model: `FBMRental` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `client_id` INTEGER NOT NULL · `item_id` INTEGER NOT NULL · `qty` INTEGER · `rent_per_unit` FLOAT · `total_amount` FLOAT · `qty_returned` INTEGER · `paid_amount` FLOAT · `discount_amount` FLOAT · `start_datetime` DATETIME · `return_datetime` DATETIME · `status` VARCHAR(20) · `payment_account_id` INTEGER · `note` VARCHAR(500) · `created_at` DATETIME · `updated_at` DATETIME
- FKs: `payment_account_id -> account.id` · `item_id -> fbm_rental_item.id` · `client_id -> fbm_client.id`
- Indexes: `ix_fbm_rental_payment_account_id` · `ix_fbm_rental_item_id` · `ix_fbm_rental_client_id` · `ix_fbm_rental_start_datetime` · `ix_fbm_rental_created_at` · `ix_fbm_rental_return_datetime`

### `fbm_rental_item` — 0 row(s), 8 columns, 1 index(es), 0 FK(s)
- Model: `FBMRentalItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(120) NOT NULL · `opening_qty` INTEGER · `available_qty` INTEGER · `rent_per_day` FLOAT · `is_void` BOOLEAN · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_fbm_rental_item_created_at`

### `follow_up_contact` — 0 row(s), 10 columns, 3 index(es), 2 FK(s)
- Model: `FollowUpContact` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `pending_bill_id` INTEGER NOT NULL · `reminder_id` INTEGER · `contacted_at` DATETIME NOT NULL · `channel` VARCHAR(30) · `response` VARCHAR(200) · `outcome` VARCHAR(20) · `note` VARCHAR(500) · `created_by` VARCHAR(80) · `created_at` DATETIME
- FKs: `reminder_id -> follow_up_reminder.id` · `pending_bill_id -> pending_bill.id`
- Indexes: `ix_follow_up_contact_reminder_id` · `ix_follow_up_contact_pending_bill_id` · `ix_follow_up_contact_created_at`

### `follow_up_reminder` — 0 row(s), 8 columns, 2 index(es), 1 FK(s)
- Model: `FollowUpReminder` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `pending_bill_id` INTEGER NOT NULL · `remind_at` DATETIME NOT NULL · `note` VARCHAR(500) · `is_done` BOOLEAN · `alerted_at` DATETIME · `acknowledged_at` DATETIME · `created_at` DATETIME
- FKs: `pending_bill_id -> pending_bill.id`
- Indexes: `ix_follow_up_reminder_pending_bill_id` · `ix_follow_up_reminder_created_at`

### `future_account_audit_log` — 0 row(s), 3 columns, 1 index(es), 0 FK(s)
- Model: `FutureAccountAuditLog` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `message` VARCHAR(500) · `created_at` DATETIME
- Indexes: `ix_future_account_audit_log_created_at`

### `grn` — 0 row(s), 46 columns, 7 index(es), 2 FK(s)
- Model: `GRN` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `supplier_id` INTEGER · `supplier` VARCHAR(100) · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `photo_path` VARCHAR(200) · `photo_url` VARCHAR(500) · `loading_cost` FLOAT · `freight_cost` FLOAT · `other_expense` FLOAT · `adjustment_amount` FLOAT · `discount` FLOAT · `paid_amount` FLOAT · `payment_type` VARCHAR(50) · `payment_account_id` INTEGER · `tax_percent` FLOAT · `tax_amount` FLOAT · `tax_type` VARCHAR(50) · `bank_name` VARCHAR(100) · `account_name` VARCHAR(100) · `account_no` VARCHAR(50) · `supplier_invoice_no` VARCHAR(50) · `due_date` DATE · `bill_date` DATE · `date_posted` DATETIME · `is_void` BOOLEAN · `note` VARCHAR(500) · `costing_mode` VARCHAR(20) · `supplier_material_amount` FLOAT · `supplier_material_amount_minor` BIGINT · `capitalised_charge_total` FLOAT · `capitalised_charge_total_minor` BIGINT · `landed_cost_total` FLOAT · `landed_cost_total_minor` BIGINT · `expense_charge_total` FLOAT · `expense_charge_total_minor` BIGINT · `allocation_basis_default` VARCHAR(20) · `include_charges_in_supplier` BOOLEAN NOT NULL · `revision` INTEGER · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `is_cancelled` BOOLEAN · `cancelled_at` DATETIME · `cancelled_by` VARCHAR(80) · `cancel_reason` VARCHAR(500)
- FKs: `payment_account_id -> account.id` · `supplier_id -> supplier.id`
- Indexes: `idx_grn_entry_seq` · `ix_grn_supplier_id` · `ix_grn_payment_account_id` · `ix_grn_entry_seq` · `ix_grn_date_posted` · `ix_grn_is_cancelled` · `ix_grn_costing_mode`

### `grn_allocation` — 0 row(s), 7 columns, 4 index(es), 3 FK(s)
- Model: `GRNAllocation` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `sale_id` INTEGER NOT NULL · `sale_item_id` INTEGER NOT NULL · `grn_item_id` INTEGER NOT NULL · `qty` FLOAT · `cost_rate` FLOAT · `is_void` BOOLEAN
- FKs: `grn_item_id -> grn_item.id` · `sale_item_id -> direct_sale_item.id` · `sale_id -> direct_sale.id`
- Indexes: `ix_grn_allocation_is_void` · `ix_grn_allocation_sale_item_id` · `ix_grn_allocation_grn_item_id` · `ix_grn_allocation_sale_id`

### `grn_charge` — 0 row(s), 23 columns, 15 index(es), 2 FK(s)
- Model: `GRNCharge` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `grn_id` INTEGER NOT NULL · `charge_type` VARCHAR(30) · `label` VARCHAR(160) · `amount` FLOAT · `amount_minor` BIGINT NOT NULL · `recipient_type` VARCHAR(30) · `recipient_party_id` INTEGER · `recipient_name` VARCHAR(160) · `declared_status` VARCHAR(20) · `cost_treatment` VARCHAR(30) · `include_in_supplier` BOOLEAN · `allocation_basis` VARCHAR(20) · `allocation_json` TEXT · `is_void` BOOLEAN · `is_legacy_mirror` BOOLEAN · `legacy_column` VARCHAR(40) · `revision` INTEGER · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `note` VARCHAR(500)
- FKs: `recipient_party_id -> cash_flow_party.id` · `grn_id -> grn.id`
- Indexes: `uq_grn_charge_legacy` · `ix_grn_charge_recipient` · `ix_grn_charge_party` · `ix_grn_charge_grn` · `ix_grn_charge_cost_treatment` · `ix_grn_charge_created_at` · `ix_grn_charge_is_legacy_mirror` · `ix_grn_charge_grn_active` (+7 more)

### `grn_item` — 0 row(s), 15 columns, 3 index(es), 1 FK(s)
- Model: `GRNItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `grn_id` INTEGER NOT NULL · `mat_name` VARCHAR(100) · `qty` FLOAT · `price_at_time` FLOAT · `is_void` BOOLEAN · `is_locked` BOOLEAN · `base_rate_minor` BIGINT · `allocated_charges_minor` BIGINT · `line_landed_cost_minor` BIGINT · `landed_unit_cost` FLOAT · `landed_unit_cost_minor` BIGINT · `allocation_basis` VARCHAR(20) · `cost_revision` INTEGER · `cost_revised_at` DATETIME
- FKs: `grn_id -> grn.id`
- Indexes: `ix_grn_item_grn_id` · `ix_grn_item_is_locked` · `ix_grn_item_is_void`

### `import_history_entry` — 0 row(s), 10 columns, 2 index(es), 1 FK(s)
- Model: `ImportHistoryEntry` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `import_job_id` INTEGER NOT NULL · `event_type` VARCHAR(50) NOT NULL · `sheet_name` VARCHAR(50) · `row_number` INTEGER · `message` TEXT · `status_snapshot` JSON · `recorded_at` DATETIME NOT NULL · `created_by` VARCHAR(100) · `created_at` DATETIME NOT NULL
- FKs: `import_job_id -> import_job.id`
- Indexes: `ix_import_history_entry_recorded_at` · `ix_import_history_entry_import_job_id`

### `import_job` — 0 row(s), 14 columns, 3 index(es), 2 FK(s)
- Model: `ImportJob` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `upload_id` INTEGER NOT NULL · `started_at` DATETIME · `finished_at` DATETIME · `status` VARCHAR(20) NOT NULL · `current_sheet` VARCHAR(50) · `current_row` INTEGER · `total_rows` INTEGER · `processed_rows` INTEGER · `error_message` TEXT · `import_stats` JSON · `initiated_by` INTEGER · `created_at` DATETIME NOT NULL · `updated_at` DATETIME NOT NULL
- FKs: `initiated_by -> user.id` · `upload_id -> import_upload.id`
- Indexes: `ix_import_job_initiated_by` · `ix_import_job_status` · `sqlite_autoindex_import_job_1`

### `import_upload` — 0 row(s), 11 columns, 3 index(es), 1 FK(s)
- Model: `ImportUpload` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `upload_id` VARCHAR(36) NOT NULL · `filename` VARCHAR(255) NOT NULL · `stored_filename` VARCHAR(255) NOT NULL · `size_bytes` INTEGER NOT NULL · `uploaded_by` INTEGER · `uploaded_at` DATETIME NOT NULL · `status` VARCHAR(20) NOT NULL · `notes` TEXT · `created_at` DATETIME NOT NULL · `updated_at` DATETIME NOT NULL
- FKs: `uploaded_by -> user.id`
- Indexes: `ix_import_upload_uploaded_by` · `ix_import_upload_status` · `ix_import_upload_upload_id`

### `invoice` — 0 row(s), 14 columns, 0 index(es), 0 FK(s)
- Model: `Invoice` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `client_code` VARCHAR(50) · `client_name` VARCHAR(100) · `invoice_no` VARCHAR(50) · `is_manual` BOOLEAN · `date` DATE · `total_amount` FLOAT · `balance` FLOAT · `status` VARCHAR(20) · `is_cash` BOOLEAN · `created_at` VARCHAR(50) · `created_by` VARCHAR(80) · `is_void` BOOLEAN · `note` VARCHAR(500)

### `loan_movement` — 0 row(s), 12 columns, 8 index(es), 3 FK(s)
- Model: `LoanMovement` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `loan_party_id` INTEGER NOT NULL · `movement_type` VARCHAR(16) NOT NULL · `amount_minor` BIGINT NOT NULL · `cash_account_id` INTEGER NOT NULL · `account_tx_id` INTEGER · `date_posted` DATETIME NOT NULL · `reference` VARCHAR(100) · `note` VARCHAR(500) · `idempotency_key` VARCHAR(64) · `created_by` VARCHAR(80) · `created_at` DATETIME NOT NULL
- FKs: `account_tx_id -> account_transaction.id` · `cash_account_id -> account.id` · `loan_party_id -> loan_party.id`
- Indexes: `ix_loan_movement_party_date` · `ix_loan_movement_loan_party_id` · `ix_loan_movement_account_tx_id` · `ix_loan_movement_movement_type` · `ix_loan_movement_cash_account_id` · `ix_loan_movement_created_at` · `ix_loan_movement_date_posted` · `ix_loan_movement_idempotency_key`

### `loan_party` — 0 row(s), 8 columns, 3 index(es), 0 FK(s)
- Model: `LoanParty` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(160) NOT NULL · `note` VARCHAR(500) · `opening_principal_minor` BIGINT NOT NULL · `opening_principal_date` DATE · `is_active` BOOLEAN NOT NULL · `created_at` DATETIME NOT NULL · `created_by` VARCHAR(80)
- Indexes: `ix_loan_party_is_active` · `ix_loan_party_name` · `ix_loan_party_created_at`

### `material` — 0 row(s), 12 columns, 3 index(es), 2 FK(s)
- Model: `Material` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `code` VARCHAR(50) NOT NULL · `name` VARCHAR(100) NOT NULL · `name_ur` VARCHAR(150) · `category_id` INTEGER · `unit_price` FLOAT · `total` FLOAT · `unit` VARCHAR(20) · `is_active` BOOLEAN · `created_at` DATETIME · `source_material_id` INTEGER · `bag_weight_kg` FLOAT
- FKs: `source_material_id -> material.id` · `category_id -> material_category.id`
- Indexes: `ix_material_source_material_id` · `ix_material_category_id` · `ix_material_created_at`

### `material_category` — 1 row(s), 4 columns, 1 index(es), 0 FK(s)
- Model: `MaterialCategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `is_active` BOOLEAN · `created_at` DATETIME
- Indexes: `ix_material_category_created_at`

### `material_return` — 0 row(s), 14 columns, 8 index(es), 1 FK(s)
- Model: `MaterialReturn` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `client_name` VARCHAR(100) · `return_type` VARCHAR(20) · `amount` FLOAT · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `date_posted` DATETIME · `note` VARCHAR(500) · `payment_id` INTEGER · `source_sale_id` INTEGER · `source_bill_no` VARCHAR(50) · `is_void` BOOLEAN · `voided_with_sale` BOOLEAN
- FKs: `payment_id -> payment.id`
- Indexes: `idx_material_return_entry_seq` · `ix_material_return_voided_with_sale` · `ix_material_return_entry_seq` · `ix_material_return_payment_id` · `ix_material_return_date_posted` · `ix_material_return_is_void` · `ix_material_return_source_bill_no` · `ix_material_return_source_sale_id`

### `material_return_item` — 0 row(s), 8 columns, 1 index(es), 1 FK(s)
- Model: `MaterialReturnItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `material_return_id` INTEGER NOT NULL · `material_name` VARCHAR(100) · `qty` FLOAT · `unit_rate` FLOAT · `rent_rate` FLOAT · `price_at_time` FLOAT · `discount_reversed` FLOAT
- FKs: `material_return_id -> material_return.id`
- Indexes: `ix_material_return_item_material_return_id`

### `migration_mapping` — 0 row(s), 7 columns, 4 index(es), 1 FK(s)
- Model: `MigrationMapping` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `template_type` VARCHAR(40) NOT NULL · `legacy_reference` VARCHAR(150) NOT NULL · `entity_type` VARCHAR(50) NOT NULL · `entity_id` INTEGER NOT NULL · `run_id` INTEGER NOT NULL · `created_at` DATETIME NOT NULL
- FKs: `run_id -> migration_run.id`
- Indexes: `ix_migration_mapping_run_id` · `ix_migration_mapping_legacy_reference` · `ix_migration_mapping_template_type` · `sqlite_autoindex_migration_mapping_1`

### `migration_row` — 0 row(s), 12 columns, 4 index(es), 1 FK(s)
- Model: `MigrationRow` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `run_id` INTEGER NOT NULL · `source_sheet` VARCHAR(80) NOT NULL · `source_row` INTEGER NOT NULL · `legacy_reference` VARCHAR(150) · `row_hash` VARCHAR(64) NOT NULL · `status` VARCHAR(30) NOT NULL · `entity_type` VARCHAR(50) · `new_entity_id` INTEGER · `data_json` TEXT NOT NULL · `error_json` TEXT · `imported_at` DATETIME
- FKs: `run_id -> migration_run.id`
- Indexes: `ix_migration_row_status` · `ix_migration_row_legacy_reference` · `ix_migration_row_run_id` · `ix_migration_row_row_hash`

### `migration_run` — 0 row(s), 11 columns, 5 index(es), 0 FK(s)
- Model: `MigrationRun` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `run_key` VARCHAR(36) NOT NULL · `template_type` VARCHAR(40) NOT NULL · `filename` VARCHAR(255) NOT NULL · `source_hash` VARCHAR(64) NOT NULL · `status` VARCHAR(30) NOT NULL · `mode` VARCHAR(20) NOT NULL · `summary_json` TEXT · `uploaded_by` VARCHAR(100) · `created_at` DATETIME NOT NULL · `imported_at` DATETIME
- Indexes: `ix_migration_run_template_type` · `ix_migration_run_source_hash` · `ix_migration_run_run_key` · `ix_migration_run_created_at` · `ix_migration_run_status`

### `payment` — 0 row(s), 31 columns, 13 index(es), 2 FK(s)
- Model: `Payment` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `client_id` INTEGER · `client_name` VARCHAR(100) · `amount` FLOAT · `amount_minor` BIGINT · `method` VARCHAR(50) · `payment_type` VARCHAR(30) · `source_type` VARCHAR(50) · `source_id` INTEGER · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `photo_path` VARCHAR(200) · `photo_url` VARCHAR(500) · `date_posted` DATETIME · `is_void` BOOLEAN · `note` VARCHAR(500) · `discount` FLOAT · `discount_minor` BIGINT · `discount_reason` VARCHAR(200) · `bank_name` VARCHAR(100) · `account_name` VARCHAR(100) · `account_no` VARCHAR(50) · `payment_account_id` INTEGER · `idempotency_key` VARCHAR(64) · `idempotency_payload_hash` VARCHAR(64) · `revision` INTEGER · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME
- FKs: `payment_account_id -> account.id` · `client_id -> client.id`
- Indexes: `idx_payment_entry_seq` · `ix_payment_payment_account_id` · `ix_payment_updated_at` · `ix_payment_client_id` · `ix_payment_idempotency_payload_hash` · `ix_payment_date_posted` · `ix_payment_source_id` · `ix_payment_created_at` (+5 more)

### `pending_bill` — 0 row(s), 24 columns, 8 index(es), 0 FK(s)
- Model: `PendingBill` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `client_code` VARCHAR(50) · `client_name` VARCHAR(100) · `bill_no` VARCHAR(50) · `bill_kind` VARCHAR(10) · `nimbus_no` VARCHAR(50) · `amount` FLOAT · `reason` VARCHAR(200) · `photo_url` VARCHAR(200) · `photo_path` VARCHAR(200) · `is_paid` BOOLEAN · `is_cash` BOOLEAN · `is_manual` BOOLEAN · `created_at` VARCHAR(50) · `created_by` VARCHAR(80) · `is_void` BOOLEAN · `note` VARCHAR(500) · `risk_override` VARCHAR(20) · `source_module` VARCHAR(50) · `source_table` VARCHAR(50) · `source_id` INTEGER · `source_bill_no` VARCHAR(50) · `transaction_type` VARCHAR(50)
- Indexes: `idx_pending_bill_entry_seq` · `ix_pending_bill_source_bill_no` · `ix_pending_bill_source_module` · `ix_pending_bill_source_id` · `ix_pending_bill_bill_kind` · `ix_pending_bill_transaction_type` · `ix_pending_bill_entry_seq` · `ix_pending_bill_source_table`

### `recon_basket` — 0 row(s), 10 columns, 1 index(es), 0 FK(s)
- Model: `ReconBasket` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `bill_no` VARCHAR(50) · `inv_date` DATE · `inv_client` VARCHAR(100) · `fin_client` VARCHAR(100) · `inv_material` VARCHAR(100) · `inv_qty` FLOAT · `status` VARCHAR(20) · `match_score` INTEGER · `created_at` DATETIME
- Indexes: `ix_recon_basket_created_at`

### `root_backup_email_history` — 0 row(s), 10 columns, 3 index(es), 0 FK(s)
- Model: `RootBackupEmailHistory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `trigger_type` VARCHAR(30) NOT NULL · `status` VARCHAR(20) NOT NULL · `recipient_emails` VARCHAR(1000) · `subject` VARCHAR(300) · `attachment_name` VARCHAR(255) · `attachment_size_kb` INTEGER · `backup_path` VARCHAR(1000) · `message` VARCHAR(1000) · `created_at` DATETIME
- Indexes: `ix_root_backup_email_history_trigger_type` · `ix_root_backup_email_history_status` · `ix_root_backup_email_history_created_at`

### `root_backup_settings` — 0 row(s), 12 columns, 1 index(es), 0 FK(s)
- Model: `RootBackupSettings` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `enabled` BOOLEAN NOT NULL · `frequency` VARCHAR(20) NOT NULL · `recipient_emails` VARCHAR(1000) · `include_full_raw_xlsx` BOOLEAN NOT NULL · `include_sqlite_db` BOOLEAN NOT NULL · `subject_prefix` VARCHAR(120) NOT NULL · `keep_history_count` INTEGER NOT NULL · `last_sent_at` DATETIME · `last_status` VARCHAR(20) · `last_message` VARCHAR(500) · `updated_at` DATETIME
- Indexes: `ix_root_backup_settings_updated_at`

### `root_recovery_code` — 0 row(s), 7 columns, 3 index(es), 0 FK(s)
- Model: `RootRecoveryCode` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `username` VARCHAR(80) NOT NULL · `code_hash` VARCHAR(255) NOT NULL · `created_at` DATETIME · `used_at` DATETIME · `generated_by` VARCHAR(80) · `note` VARCHAR(300)
- Indexes: `ix_root_recovery_code_created_at` · `ix_root_recovery_code_used_at` · `ix_root_recovery_code_username`

### `sale_delivery_persons` — 0 row(s), 7 columns, 4 index(es), 2 FK(s)
- Model: `SaleDeliveryPerson` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `sale_id` INTEGER NOT NULL · `delivery_person_id` INTEGER NOT NULL · `bags_delivered` FLOAT · `rent_amount` FLOAT · `created_at` DATETIME · `is_void` BOOLEAN
- FKs: `delivery_person_id -> delivery_person.id` · `sale_id -> direct_sale.id`
- Indexes: `ix_sale_delivery_persons_sale_id` · `ix_sale_delivery_persons_delivery_person_id` · `ix_sale_delivery_persons_created_at` · `ix_sale_delivery_persons_is_void`

### `schema_version` — 1 row(s), 3 columns, 0 index(es), 0 FK(s)
- Model: `SchemaVersion` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `version` INTEGER · `applied_at` DATETIME

### `service` — 0 row(s), 8 columns, 1 index(es), 0 FK(s)
- Model: `Service` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `code` VARCHAR(50) NOT NULL · `name` VARCHAR(100) NOT NULL · `unit` VARCHAR(20) · `unit_price` FLOAT · `is_active` BOOLEAN · `created_at` DATETIME · `converted_from_material_id` INTEGER
- Indexes: `ix_service_created_at`

### `settings` — 0 row(s), 22 columns, 0 index(es), 0 FK(s)
- Model: `Settings` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `currency` VARCHAR(10) · `company_name` VARCHAR(100) · `company_address` VARCHAR(200) · `company_phone` VARCHAR(50) · `proprietor_name_ur` VARCHAR(120) · `company_note_ur` VARCHAR(500) · `company_email` VARCHAR(100) · `tax_rate` FLOAT · `invoice_prefix` VARCHAR(10) · `bill_prefix` VARCHAR(10) · `ui_theme` VARCHAR(20) · `allow_global_negative_stock` BOOLEAN NOT NULL · `google_client_id` VARCHAR(500) · `google_client_secret` VARCHAR(500) · `google_refresh_token` VARCHAR(1000) · `google_access_token` VARCHAR(1000) · `google_token_expiry` VARCHAR(50) · `google_sender_email` VARCHAR(200) · `recon_less_account_id` INTEGER · `recon_excess_account_id` INTEGER · `public_base_url` VARCHAR(300)

### `sidebar_category` — 0 row(s), 8 columns, 2 index(es), 0 FK(s)
- Model: `SidebarCategory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `key` VARCHAR(60) NOT NULL · `name` VARCHAR(120) NOT NULL · `icon` VARCHAR(80) NOT NULL · `sort_order` INTEGER NOT NULL · `is_active` BOOLEAN NOT NULL · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_sidebar_category_sort_order` · `ix_sidebar_category_key`

### `sidebar_item` — 0 row(s), 9 columns, 3 index(es), 0 FK(s)
- Model: `SidebarItem` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `key` VARCHAR(80) NOT NULL · `category_key` VARCHAR(60) · `sort_order` INTEGER NOT NULL · `is_hidden` BOOLEAN NOT NULL · `label` VARCHAR(120) · `icon` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_sidebar_item_key` · `ix_sidebar_item_sort_order` · `ix_sidebar_item_category_key`

### `staff_email` — 0 row(s), 4 columns, 2 index(es), 0 FK(s)
- Model: `StaffEmail` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `email` VARCHAR(200) NOT NULL · `is_active` BOOLEAN · `created_at` DATETIME
- Indexes: `ix_staff_email_created_at` · `sqlite_autoindex_staff_email_1`

### `stock_adjustment` — 0 row(s), 27 columns, 11 index(es), 1 FK(s)
- Model: `StockAdjustment` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `reference` VARCHAR(50) NOT NULL · `adjustment_date` VARCHAR(20) NOT NULL · `adjustment_time` VARCHAR(20) · `date_posted` DATETIME · `material` VARCHAR(100) NOT NULL · `direction` VARCHAR(10) NOT NULL · `qty` FLOAT NOT NULL · `system_qty` FLOAT · `physical_qty` FLOAT · `diff_qty` FLOAT NOT NULL · `reason` VARCHAR(80) NOT NULL · `note` VARCHAR(500) · `unit_cost` FLOAT · `total_value` FLOAT · `cost_source` VARCHAR(200) · `source` VARCHAR(40) · `conversion_reference` VARCHAR(50) · `entry_id` INTEGER · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `is_void` BOOLEAN · `void_reason` VARCHAR(300) · `voided_by` VARCHAR(80) · `voided_at` DATETIME
- FKs: `entry_id -> entry.id`
- Indexes: `ix_stock_adjustment_date` · `ix_stock_adjustment_entry_id` · `ix_stock_adjustment_reference` · `ix_stock_adjustment_is_void` · `ix_stock_adjustment_reason` · `ix_stock_adjustment_direction` · `ix_stock_adjustment_material` · `ix_stock_adjustment_date_posted` (+3 more)

### `supplier` — 0 row(s), 9 columns, 3 index(es), 1 FK(s)
- Model: `Supplier` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `transferred_to_id` INTEGER · `phone` VARCHAR(20) · `address` VARCHAR(200) · `opening_balance` FLOAT · `opening_balance_date` DATETIME · `is_active` BOOLEAN · `created_at` DATETIME
- FKs: `transferred_to_id -> supplier.id`
- Indexes: `ix_supplier_transferred_to_id` · `ix_supplier_created_at` · `ix_supplier_opening_balance_date`

### `supplier_payment` — 0 row(s), 33 columns, 26 index(es), 5 FK(s)
- Model: `SupplierPayment` · bind: `default`
- Columns: `entry_seq` INTEGER · `id` INTEGER NOT NULL **PK** · `supplier_id` INTEGER NOT NULL · `amount` FLOAT · `amount_minor` BIGINT · `method` VARCHAR(50) · `payment_type` VARCHAR(30) · `source_type` VARCHAR(50) · `source_id` INTEGER · `date_posted` DATETIME · `note` VARCHAR(500) · `is_void` BOOLEAN · `bank_name` VARCHAR(100) · `account_name` VARCHAR(100) · `account_no` VARCHAR(50) · `payment_account_id` INTEGER · `manual_bill_no` VARCHAR(50) · `auto_bill_no` VARCHAR(50) · `idempotency_key` VARCHAR(64) · `idempotency_payload_hash` VARCHAR(64) · `revision` INTEGER · `created_by` VARCHAR(80) · `updated_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `grn_id` INTEGER · `grn_charge_id` INTEGER · `recipient_type` VARCHAR(30) · `recipient_party_id` INTEGER · `recipient_name` VARCHAR(160) · `payment_kind` VARCHAR(30) · `cash_posted` BOOLEAN · `reference` VARCHAR(80)
- FKs: `recipient_party_id -> cash_flow_party.id` · `grn_charge_id -> grn_charge.id` · `grn_id -> grn.id` · `payment_account_id -> account.id` · `supplier_id -> supplier.id`
- Indexes: `idx_supplier_payment_entry_seq` · `ix_supplier_payment_payment_account_id` · `ix_sp_payment_kind` · `ix_sp_recipient_party` · `ix_sp_recipient_type` · `ix_sp_grn_charge` · `ix_sp_grn` · `ix_supplier_payment_grn_id` (+18 more)

### `system_lock` — 0 row(s), 7 columns, 3 index(es), 0 FK(s)
- Model: `SystemLock` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(100) NOT NULL · `status` VARCHAR(20) NOT NULL · `owner` VARCHAR(100) · `acquired_at` DATETIME · `ttl_seconds` INTEGER · `note` VARCHAR(500)
- Indexes: `ix_system_lock_status` · `ix_system_lock_name` · `ix_system_lock_acquired_at`

### `tenant_wipe_backup_history` — 0 row(s), 9 columns, 2 index(es), 0 FK(s)
- Model: `TenantWipeBackupHistory` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `tenant_name` VARCHAR(120) · `performed_by` VARCHAR(80) · `targets` VARCHAR(1000) · `backup_filename` VARCHAR(255) · `backup_path` VARCHAR(1000) · `wipe_status` VARCHAR(20) · `note` VARCHAR(500) · `created_at` DATETIME
- Indexes: `ix_tenant_wipe_backup_history_created_at` · `ix_tenant_wipe_backup_history_wipe_status`

### `terms_and_conditions` — 10 row(s), 6 columns, 1 index(es), 0 FK(s)
- Model: `TermsAndCondition` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `title` VARCHAR(120) NOT NULL · `content_ur` TEXT NOT NULL · `is_active` BOOLEAN NOT NULL · `sort_order` INTEGER NOT NULL · `created_at` DATETIME
- Indexes: `ix_terms_and_conditions_created_at`

### `user` — 1 row(s), 33 columns, 0 index(es), 0 FK(s)
- Model: `User` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `username` VARCHAR(80) NOT NULL · `password_hash` VARCHAR(200) · `password_plain` VARCHAR(200) · `role` VARCHAR(20) · `status` VARCHAR(20) · `can_view_stock` BOOLEAN · `can_view_daily` BOOLEAN · `can_view_history` BOOLEAN · `can_import_export` BOOLEAN · `can_manage_directory` BOOLEAN · `can_view_dashboard` BOOLEAN · `can_manage_grn` BOOLEAN · `can_manage_bookings` BOOLEAN · `can_manage_payments` BOOLEAN · `can_manage_sales` BOOLEAN · `can_view_delivery_rent` BOOLEAN · `can_manage_pending_bills` BOOLEAN · `can_view_reports` BOOLEAN · `can_manage_notifications` BOOLEAN · `can_view_client_ledger` BOOLEAN · `can_view_supplier_ledger` BOOLEAN · `can_view_decision_ledger` BOOLEAN · `can_manage_clients` BOOLEAN · `can_manage_suppliers` BOOLEAN · `can_manage_materials` BOOLEAN · `can_manage_delivery_persons` BOOLEAN · `can_access_settings` BOOLEAN · `can_manage_accounts` BOOLEAN · `can_view_cash_flow` BOOLEAN · `restrict_backdated_edit` BOOLEAN · `access_mode` VARCHAR(20) · `created_at` DATETIME

### `user_login_session` — 0 row(s), 10 columns, 7 index(es), 0 FK(s)
- Model: `UserLoginSession` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `sid` VARCHAR(40) NOT NULL · `user_id` INTEGER NOT NULL · `username` VARCHAR(80) · `role` VARCHAR(20) · `ip` VARCHAR(80) · `user_agent` VARCHAR(300) · `created_at` DATETIME · `last_seen_at` DATETIME · `ended_at` DATETIME
- Indexes: `ix_user_login_session_ended_at` · `ix_user_login_session_last_seen_at` · `ix_user_login_session_user_id` · `ix_user_login_session_username` · `ix_user_login_session_sid` · `ix_user_login_session_ip` · `ix_user_login_session_created_at`

### `waive_off` — 0 row(s), 11 columns, 6 index(es), 1 FK(s)
- Model: `WaiveOff` · bind: `default`
- Columns: `id` INTEGER NOT NULL **PK** · `payment_id` INTEGER · `client_code` VARCHAR(50) · `client_name` VARCHAR(100) · `bill_no` VARCHAR(50) · `amount` FLOAT · `reason` VARCHAR(300) · `date_posted` DATETIME · `created_by` VARCHAR(80) · `note` VARCHAR(500) · `is_void` BOOLEAN
- FKs: `payment_id -> payment.id`
- Indexes: `ix_waive_off_client_name` · `ix_waive_off_date_posted` · `ix_waive_off_payment_id` · `ix_waive_off_client_code` · `ix_waive_off_bill_no` · `ix_waive_off_is_void`

### `migration_history` — 18 row(s), ? columns, 1 index(es), 0 FK(s)
- Raw table (no ORM model; auto-migrate bookkeeping)
- Indexes: `sqlite_autoindex_migration_history_1`

## 5. Tracking database tables (`ams_tracking.db`)

### `client_followup_event` — 0 row(s), 6 columns, 2 index(es), 1 FK(s)
- Model: `ClientFollowupEvent` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `note_id` INTEGER NOT NULL · `event` VARCHAR(30) NOT NULL · `by_user` VARCHAR(80) · `at` DATETIME · `detail` VARCHAR(300)
- FKs: `note_id -> client_followup_note.id`
- Indexes: `ix_client_followup_event_note_id` · `ix_client_followup_event_at`

### `client_followup_note` — 0 row(s), 20 columns, 6 index(es), 1 FK(s)
- Model: `ClientFollowupNote` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `tab_id` INTEGER · `note_no` VARCHAR(20) NOT NULL · `client_ref_id` INTEGER · `client_code` VARCHAR(50) · `client_name` VARCHAR(160) NOT NULL · `subject` VARCHAR(300) NOT NULL · `details` VARCHAR(1000) · `follow_up_at` DATETIME NOT NULL · `status` VARCHAR(20) NOT NULL · `missed_at` DATETIME · `missed_reason` VARCHAR(1000) · `alarm_on` BOOLEAN NOT NULL · `overdue_since` DATETIME · `snooze_count` INTEGER NOT NULL · `created_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `done_by` VARCHAR(80) · `done_at` DATETIME
- FKs: `tab_id -> client_followup_tab.id`
- Indexes: `ix_client_followup_note_missed_at` · `ix_client_followup_note_follow_up_at` · `ix_client_followup_note_note_no` · `ix_client_followup_note_status` · `ix_client_followup_note_created_at` · `ix_client_followup_note_tab_id`

### `client_followup_tab` — 0 row(s), 10 columns, 4 index(es), 0 FK(s)
- Model: `ClientFollowupTab` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `name` VARCHAR(60) NOT NULL · `name_key` VARCHAR(120) NOT NULL · `slug` VARCHAR(80) NOT NULL · `entry_mode` VARCHAR(10) NOT NULL · `sort_order` INTEGER NOT NULL · `is_default` BOOLEAN NOT NULL · `created_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME
- Indexes: `ix_client_followup_tab_created_at` · `ix_client_followup_tab_slug` · `ix_client_followup_tab_sort_order` · `ix_client_followup_tab_name_key`

### `payment_promise` — 0 row(s), 11 columns, 2 index(es), 0 FK(s)
- Model: `PaymentPromise` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `party_name` VARCHAR(160) NOT NULL · `party_type` VARCHAR(20) NOT NULL · `amount` NUMERIC(16, 2) NOT NULL · `due_at` DATETIME NOT NULL · `note` VARCHAR(500) NOT NULL · `status` VARCHAR(20) NOT NULL · `created_at` DATETIME NOT NULL · `created_by` VARCHAR(80) NOT NULL · `completed_at` DATETIME · `completed_by` VARCHAR(80)
- Indexes: `ix_payment_promise_status` · `ix_payment_promise_due_at`

### `payment_promise_event` — 0 row(s), 6 columns, 1 index(es), 1 FK(s)
- Model: `PaymentPromiseEvent` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `promise_id` INTEGER NOT NULL · `action` VARCHAR(30) NOT NULL · `detail` VARCHAR(500) NOT NULL · `by_user` VARCHAR(80) NOT NULL · `at` DATETIME NOT NULL
- FKs: `promise_id -> payment_promise.id`
- Indexes: `ix_payment_promise_event_promise_id`

### `tasker_cleanup_log` — 0 row(s), 10 columns, 3 index(es), 0 FK(s)
- Model: `TaskerCleanupLog` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `task_id` INTEGER NOT NULL · `task_no` VARCHAR(20) NOT NULL · `client_name` VARCHAR(160) · `status` VARCHAR(20) · `items_count` INTEGER NOT NULL · `mode` VARCHAR(20) NOT NULL · `deleted_by` VARCHAR(80) · `deleted_at` DATETIME · `reason` VARCHAR(300)
- Indexes: `ix_tasker_cleanup_log_task_id` · `ix_tasker_cleanup_log_task_no` · `ix_tasker_cleanup_log_deleted_at`

### `tasker_deadline_reset` — 0 row(s), 8 columns, 1 index(es), 1 FK(s)
- Model: `TaskerDeadlineReset` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `task_id` INTEGER NOT NULL · `kind` VARCHAR(10) NOT NULL · `old_deadline` DATETIME · `new_deadline` DATETIME · `by_user` VARCHAR(80) · `at` DATETIME · `reason` VARCHAR(200)
- FKs: `task_id -> tasker_task.id`
- Indexes: `ix_tasker_deadline_reset_task_id`

### `tasker_event` — 0 row(s), 6 columns, 2 index(es), 1 FK(s)
- Model: `TaskerEvent` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `task_id` INTEGER NOT NULL · `event` VARCHAR(30) NOT NULL · `by_user` VARCHAR(80) · `at` DATETIME · `detail` VARCHAR(300)
- FKs: `task_id -> tasker_task.id`
- Indexes: `ix_tasker_event_at` · `ix_tasker_event_task_id`

### `tasker_item` — 0 row(s), 10 columns, 1 index(es), 1 FK(s)
- Model: `TaskerItem` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `task_id` INTEGER NOT NULL · `line_no` INTEGER NOT NULL · `material_ref_id` INTEGER · `material_code` VARCHAR(50) · `material_name` VARCHAR(160) NOT NULL · `qty` FLOAT NOT NULL · `unit` VARCHAR(20) · `warranty` VARCHAR(80) · `note` VARCHAR(300)
- FKs: `task_id -> tasker_task.id`
- Indexes: `ix_tasker_item_task_id`

### `tasker_setting` — 0 row(s), 6 columns, 0 index(es), 0 FK(s)
- Model: `TaskerSetting` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `auto_clean_enabled` BOOLEAN NOT NULL · `auto_clean_days` INTEGER NOT NULL · `auto_clean_include_cancelled` BOOLEAN NOT NULL · `updated_by` VARCHAR(80) · `updated_at` DATETIME

### `tasker_task` — 0 row(s), 30 columns, 5 index(es), 0 FK(s)
- Model: `TaskerTask` · bind: `tracking`
- Columns: `id` INTEGER NOT NULL **PK** · `task_no` VARCHAR(20) NOT NULL · `client_ref_id` INTEGER · `client_code` VARCHAR(50) · `client_name` VARCHAR(160) NOT NULL · `status` VARCHAR(20) NOT NULL · `status_before_cancel` VARCHAR(20) · `note_deadline_at` DATETIME · `delivery_deadline_at` DATETIME · `noted_by` VARCHAR(80) · `noted_at` DATETIME · `loaded_by` VARCHAR(80) · `loaded_at` DATETIME · `dispatched_by` VARCHAR(80) · `dispatched_at` DATETIME · `delivered_by` VARCHAR(80) · `delivered_at` DATETIME · `delivered_note` VARCHAR(300) · `note_alarm_on` BOOLEAN NOT NULL · `delivery_alarm_on` BOOLEAN NOT NULL · `note_overdue_since` DATETIME · `delivery_overdue_since` DATETIME · `deadline_reset_count` INTEGER NOT NULL · `task_note` VARCHAR(500) · `created_by` VARCHAR(80) · `created_at` DATETIME · `updated_at` DATETIME · `cancelled_by` VARCHAR(80) · `cancelled_at` DATETIME · `cancel_reason` VARCHAR(300)
- Indexes: `ix_tasker_task_delivery_deadline_at` · `ix_tasker_task_note_deadline_at` · `ix_tasker_task_status` · `ix_tasker_task_created_at` · `ix_tasker_task_task_no`

## 6. Production SQL to reproduce this inventory (read-only)

```sql
SELECT current_database() AS db, current_schema() AS default_schema;
SELECT table_schema, count(*) AS tables FROM information_schema.tables
 WHERE table_type='BASE TABLE' GROUP BY table_schema ORDER BY table_schema;
SELECT c.relname AS table_name, pg_total_relation_size(c.oid) AS bytes,
       c.reltuples::bigint AS est_rows
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='public' AND c.relkind='r' ORDER BY bytes DESC LIMIT 30;
```