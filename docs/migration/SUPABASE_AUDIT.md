# Supabase migration — detailed audit

Static heuristic: includes false positives and cannot discover all dynamic SQL, aliases or ORM relationships. Review manually. Catalog describes the supplied snapshot, not necessarily the live schema. No row data is included.

## Snapshot schema

### `__ams_full_db_meta__`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `key` | `TEXT` | no | 1 | `None` |
| `value` | `TEXT` | no | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE "__ams_full_db_meta__" (key TEXT PRIMARY KEY, value TEXT NOT NULL);
```

### `account`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `type` | `VARCHAR(50)` | no | — | `None` |
| `category` | `VARCHAR(20)` | no | — | `None` |
| `source_category` | `VARCHAR(100)` | yes | — | `None` |
| `account_type` | `VARCHAR(50)` | no | — | `None` |
| `balance` | `FLOAT` | yes | — | `None` |
| `balance_minor` | `BIGINT` | yes | — | `None` |
| `opening_balance` | `FLOAT` | yes | — | `None` |
| `opening_balance_minor` | `BIGINT` | yes | — | `None` |
| `opening_balance_date` | `DATETIME` | yes | — | `None` |
| `bank_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_holder_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_number` | `VARCHAR(50)` | yes | — | `None` |
| `branch_code` | `VARCHAR(50)` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `class_category` | `VARCHAR(50)` | yes | — | `None` |
| `class_subcategory` | `VARCHAR(80)` | yes | — | `None` |
| `class_account_type` | `VARCHAR(100)` | yes | — | `None` |
| `channel` | `VARCHAR(30)` | yes | — | `None` |
| `cash_location` | `VARCHAR(120)` | yes | — | `None` |
| `cash_responsible` | `VARCHAR(120)` | yes | — | `None` |
| `wallet_provider` | `VARCHAR(100)` | yes | — | `None` |
| `wallet_number` | `VARCHAR(80)` | yes | — | `None` |
| `wallet_holder` | `VARCHAR(120)` | yes | — | `None` |
| `linked_entity_type` | `VARCHAR(30)` | yes | — | `None` |
| `linked_client_id` | `INTEGER` | yes | — | `None` |
| `linked_supplier_id` | `INTEGER` | yes | — | `None` |
| `linked_party_name` | `VARCHAR(160)` | yes | — | `None` |
| `account_status` | `VARCHAR(20)` | yes | — | `None` |

Foreign keys:
- `linked_supplier_id` → `supplier.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `linked_client_id` → `client.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE account (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	type VARCHAR(50) NOT NULL,
	category VARCHAR(20) NOT NULL,
	source_category VARCHAR(100),
	account_type VARCHAR(50) NOT NULL,
	balance FLOAT,
	balance_minor BIGINT,
	opening_balance FLOAT,
	opening_balance_minor BIGINT,
	opening_balance_date DATETIME,
	bank_name VARCHAR(100),
	account_holder_name VARCHAR(100),
	account_number VARCHAR(50),
	branch_code VARCHAR(50),
	is_active BOOLEAN,
	revision INTEGER,
	created_at DATETIME,
	updated_at DATETIME,
	updated_by VARCHAR(80),
	note VARCHAR(500),
	class_category VARCHAR(50),
	class_subcategory VARCHAR(80),
	class_account_type VARCHAR(100),
	channel VARCHAR(30),
	cash_location VARCHAR(120),
	cash_responsible VARCHAR(120),
	wallet_provider VARCHAR(100),
	wallet_number VARCHAR(80),
	wallet_holder VARCHAR(120),
	linked_entity_type VARCHAR(30),
	linked_client_id INTEGER,
	linked_supplier_id INTEGER,
	linked_party_name VARCHAR(160),
	account_status VARCHAR(20),
	PRIMARY KEY (id),
	FOREIGN KEY(linked_client_id) REFERENCES client (id),
	FOREIGN KEY(linked_supplier_id) REFERENCES supplier (id)
);
```

### `account_category`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `note` | `VARCHAR(300)` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE account_category (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	note VARCHAR(300),
	is_active BOOLEAN,
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `account_reconciliation`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `account_id` | `INTEGER` | no | — | `None` |
| `previous_reconciliation_id` | `INTEGER` | yes | — | `None` |
| `adjustment_transaction_id` | `INTEGER` | yes | — | `None` |
| `reconciliation_date` | `DATE` | no | — | `None` |
| `period_start_at` | `DATETIME` | yes | — | `None` |
| `period_end_at` | `DATETIME` | yes | — | `None` |
| `previous_balance` | `FLOAT` | yes | — | `None` |
| `opening_balance` | `FLOAT` | yes | — | `None` |
| `transaction_in` | `FLOAT` | yes | — | `None` |
| `transaction_out` | `FLOAT` | yes | — | `None` |
| `transaction_net` | `FLOAT` | yes | — | `None` |
| `expected_balance` | `FLOAT` | yes | — | `None` |
| `actual_balance` | `FLOAT` | yes | — | `None` |
| `difference` | `FLOAT` | yes | — | `None` |
| `adjustment_amount` | `FLOAT` | yes | — | `None` |
| `final_reconciled_balance` | `FLOAT` | yes | — | `None` |
| `previous_balance_minor` | `BIGINT` | yes | — | `None` |
| `opening_balance_minor` | `BIGINT` | yes | — | `None` |
| `transaction_in_minor` | `BIGINT` | yes | — | `None` |
| `transaction_out_minor` | `BIGINT` | yes | — | `None` |
| `transaction_net_minor` | `BIGINT` | yes | — | `None` |
| `expected_balance_minor` | `BIGINT` | yes | — | `None` |
| `actual_balance_minor` | `BIGINT` | yes | — | `None` |
| `difference_minor` | `BIGINT` | yes | — | `None` |
| `final_reconciled_balance_minor` | `BIGINT` | yes | — | `None` |
| `difference_type` | `VARCHAR(20)` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `created_by_id` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_ip` | `VARCHAR(80)` | yes | — | `None` |
| `session_id` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `previous_reconciliation_id` → `account_reconciliation.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `account_id` → `account.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE account_reconciliation (
	id INTEGER NOT NULL,
	account_id INTEGER NOT NULL,
	previous_reconciliation_id INTEGER,
	adjustment_transaction_id INTEGER,
	reconciliation_date DATE NOT NULL,
	period_start_at DATETIME,
	period_end_at DATETIME,
	previous_balance FLOAT,
	opening_balance FLOAT,
	transaction_in FLOAT,
	transaction_out FLOAT,
	transaction_net FLOAT,
	expected_balance FLOAT,
	actual_balance FLOAT,
	difference FLOAT,
	adjustment_amount FLOAT,
	final_reconciled_balance FLOAT,
	previous_balance_minor BIGINT,
	opening_balance_minor BIGINT,
	transaction_in_minor BIGINT,
	transaction_out_minor BIGINT,
	transaction_net_minor BIGINT,
	expected_balance_minor BIGINT,
	actual_balance_minor BIGINT,
	difference_minor BIGINT,
	final_reconciled_balance_minor BIGINT,
	difference_type VARCHAR(20),
	status VARCHAR(20),
	note VARCHAR(500),
	created_by_id INTEGER,
	created_by VARCHAR(80),
	created_ip VARCHAR(80),
	session_id VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(account_id) REFERENCES account (id),
	FOREIGN KEY(previous_reconciliation_id) REFERENCES account_reconciliation (id)
);
```

### `account_transaction`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `from_account_id` | `INTEGER` | yes | — | `None` |
| `to_account_id` | `INTEGER` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `amount_minor` | `BIGINT` | yes | — | `None` |
| `description` | `VARCHAR(200)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `transaction_type` | `VARCHAR(50)` | yes | — | `None` |
| `source_type` | `VARCHAR(50)` | yes | — | `None` |
| `source_id` | `INTEGER` | yes | — | `None` |
| `reconciliation_id` | `INTEGER` | yes | — | `None` |
| `reason` | `VARCHAR(300)` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `voided_by` | `VARCHAR(80)` | yes | — | `None` |
| `voided_at` | `DATETIME` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `grn_id` | `INTEGER` | yes | — | `None` |
| `party_type` | `VARCHAR(30)` | yes | — | `None` |
| `party_id` | `INTEGER` | yes | — | `None` |
| `party_name` | `VARCHAR(160)` | yes | — | `None` |

Foreign keys:
- `grn_id` → `grn.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `reconciliation_id` → `account_reconciliation.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `to_account_id` → `account.id` (group 2, position 0, update NO ACTION, delete NO ACTION)
- `from_account_id` → `account.id` (group 3, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE account_transaction (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	from_account_id INTEGER,
	to_account_id INTEGER,
	amount FLOAT,
	amount_minor BIGINT,
	description VARCHAR(200),
	date_posted DATETIME,
	is_void BOOLEAN,
	note VARCHAR(500),
	transaction_type VARCHAR(50),
	source_type VARCHAR(50),
	source_id INTEGER,
	reconciliation_id INTEGER,
	reason VARCHAR(300),
	idempotency_key VARCHAR(64),
	created_by VARCHAR(80),
	voided_by VARCHAR(80),
	voided_at DATETIME,
	created_at DATETIME,
	grn_id INTEGER,
	party_type VARCHAR(30),
	party_id INTEGER,
	party_name VARCHAR(160),
	PRIMARY KEY (id),
	FOREIGN KEY(from_account_id) REFERENCES account (id),
	FOREIGN KEY(to_account_id) REFERENCES account (id),
	FOREIGN KEY(reconciliation_id) REFERENCES account_reconciliation (id),
	FOREIGN KEY(grn_id) REFERENCES grn (id)
);
```

### `accounting_audit_log`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | no | 1 | `None` |
| `module` | `VARCHAR(50)` | no | — | `None` |
| `action` | `VARCHAR(30)` | no | — | `None` |
| `entity_type` | `VARCHAR(50)` | no | — | `None` |
| `entity_id` | `INTEGER` | yes | — | `None` |
| `user_id` | `INTEGER` | yes | — | `None` |
| `username` | `VARCHAR(80)` | yes | — | `None` |
| `ip_address` | `VARCHAR(80)` | yes | — | `None` |
| `session_id` | `VARCHAR(80)` | yes | — | `None` |
| `before_json` | `TEXT` | yes | — | `None` |
| `after_json` | `TEXT` | yes | — | `None` |
| `amount_before_minor` | `BIGINT` | yes | — | `None` |
| `amount_after_minor` | `BIGINT` | yes | — | `None` |
| `account_before_id` | `INTEGER` | yes | — | `None` |
| `account_after_id` | `INTEGER` | yes | — | `None` |
| `party_before_id` | `INTEGER` | yes | — | `None` |
| `party_after_id` | `INTEGER` | yes | — | `None` |
| `reason` | `VARCHAR(500)` | yes | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE accounting_audit_log (
	id VARCHAR(36) NOT NULL,
	module VARCHAR(50) NOT NULL,
	action VARCHAR(30) NOT NULL,
	entity_type VARCHAR(50) NOT NULL,
	entity_id INTEGER,
	user_id INTEGER,
	username VARCHAR(80),
	ip_address VARCHAR(80),
	session_id VARCHAR(80),
	before_json TEXT,
	after_json TEXT,
	amount_before_minor BIGINT,
	amount_after_minor BIGINT,
	account_before_id INTEGER,
	account_after_id INTEGER,
	party_before_id INTEGER,
	party_after_id INTEGER,
	reason VARCHAR(500),
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id)
);
```

### `activity_event`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `occurred_at` | `DATETIME` | no | — | `None` |
| `category` | `VARCHAR(20)` | no | — | `None` |
| `result` | `VARCHAR(20)` | no | — | `None` |
| `module` | `VARCHAR(60)` | yes | — | `None` |
| `action` | `VARCHAR(120)` | no | — | `None` |
| `entity_type` | `VARCHAR(60)` | yes | — | `None` |
| `entity_id` | `INTEGER` | yes | — | `None` |
| `entity_label` | `VARCHAR(200)` | yes | — | `None` |
| `amount_minor` | `BIGINT` | yes | — | `None` |
| `summary` | `VARCHAR(500)` | yes | — | `None` |
| `before_json` | `TEXT` | yes | — | `None` |
| `after_json` | `TEXT` | yes | — | `None` |
| `changed_json` | `TEXT` | yes | — | `None` |
| `user_id` | `INTEGER` | yes | — | `None` |
| `username` | `VARCHAR(80)` | yes | — | `None` |
| `role` | `VARCHAR(20)` | yes | — | `None` |
| `ip` | `VARCHAR(80)` | yes | — | `None` |
| `session_sid` | `VARCHAR(40)` | yes | — | `None` |
| `request_id` | `VARCHAR(40)` | yes | — | `None` |
| `method` | `VARCHAR(10)` | yes | — | `None` |
| `path` | `VARCHAR(300)` | yes | — | `None` |
| `status_code` | `INTEGER` | yes | — | `None` |
| `duration_ms` | `INTEGER` | yes | — | `None` |
| `bucket_minute` | `VARCHAR(12)` | yes | — | `None` |
| `hits` | `INTEGER` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE activity_event (
	id INTEGER NOT NULL,
	occurred_at DATETIME NOT NULL,
	category VARCHAR(20) NOT NULL,
	result VARCHAR(20) NOT NULL,
	module VARCHAR(60),
	action VARCHAR(120) NOT NULL,
	entity_type VARCHAR(60),
	entity_id INTEGER,
	entity_label VARCHAR(200),
	amount_minor BIGINT,
	summary VARCHAR(500),
	before_json TEXT,
	after_json TEXT,
	changed_json TEXT,
	user_id INTEGER,
	username VARCHAR(80),
	role VARCHAR(20),
	ip VARCHAR(80),
	session_sid VARCHAR(40),
	request_id VARCHAR(40),
	method VARCHAR(10),
	path VARCHAR(300),
	status_code INTEGER,
	duration_ms INTEGER,
	bucket_minute VARCHAR(12),
	hits INTEGER,
	PRIMARY KEY (id)
);
```

### `activity_session`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `activity_sid` | `VARCHAR(40)` | no | — | `None` |
| `user_id` | `INTEGER` | no | — | `None` |
| `username` | `VARCHAR(80)` | yes | — | `None` |
| `role` | `VARCHAR(20)` | yes | — | `None` |
| `ip` | `VARCHAR(80)` | yes | — | `None` |
| `user_agent` | `VARCHAR(300)` | yes | — | `None` |
| `current_path` | `VARCHAR(300)` | yes | — | `None` |
| `current_label` | `VARCHAR(200)` | yes | — | `None` |
| `first_seen_at` | `DATETIME` | no | — | `None` |
| `last_heartbeat_at` | `DATETIME` | yes | — | `None` |
| `last_input_at` | `DATETIME` | yes | — | `None` |
| `visible` | `BOOLEAN` | yes | — | `None` |
| `ended_at` | `DATETIME` | yes | — | `None` |
| `beat_count` | `INTEGER` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE activity_session (
	id INTEGER NOT NULL,
	activity_sid VARCHAR(40) NOT NULL,
	user_id INTEGER NOT NULL,
	username VARCHAR(80),
	role VARCHAR(20),
	ip VARCHAR(80),
	user_agent VARCHAR(300),
	current_path VARCHAR(300),
	current_label VARCHAR(200),
	first_seen_at DATETIME NOT NULL,
	last_heartbeat_at DATETIME,
	last_input_at DATETIME,
	visible BOOLEAN,
	ended_at DATETIME,
	beat_count INTEGER,
	PRIMARY KEY (id)
);
```

### `audit_log`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | no | 1 | `None` |
| `user_id` | `INTEGER` | yes | — | `None` |
| `username` | `VARCHAR(80)` | yes | — | `None` |
| `action` | `VARCHAR(200)` | no | — | `None` |
| `details` | `VARCHAR(1000)` | yes | — | `None` |
| `timestamp` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE audit_log (
	id VARCHAR(36) NOT NULL,
	user_id INTEGER,
	username VARCHAR(80),
	action VARCHAR(200) NOT NULL,
	details VARCHAR(1000),
	timestamp DATETIME,
	PRIMARY KEY (id)
);
```

### `bill_counter`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `namespace` | `VARCHAR(12)` | no | — | `None` |
| `count` | `INTEGER` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE bill_counter (
	id INTEGER NOT NULL,
	namespace VARCHAR(12) NOT NULL,
	count INTEGER,
	PRIMARY KEY (id)
);
```

### `booking`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `paid_amount` | `FLOAT` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `photo_path` | `VARCHAR(200)` | yes | — | `None` |
| `photo_url` | `VARCHAR(500)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `discount` | `FLOAT` | yes | — | `None` |
| `discount_reason` | `VARCHAR(200)` | yes | — | `None` |
| `receive_in_account_id` | `INTEGER` | yes | — | `None` |

Foreign keys:
- `receive_in_account_id` → `account.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE booking (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	client_name VARCHAR(100),
	amount FLOAT,
	paid_amount FLOAT,
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	photo_path VARCHAR(200),
	photo_url VARCHAR(500),
	date_posted DATETIME,
	is_void BOOLEAN,
	note VARCHAR(500),
	discount FLOAT,
	discount_reason VARCHAR(200),
	receive_in_account_id INTEGER,
	PRIMARY KEY (id),
	FOREIGN KEY(receive_in_account_id) REFERENCES account (id)
);
```

### `booking_allocation`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `sale_id` | `INTEGER` | no | — | `None` |
| `sale_item_id` | `INTEGER` | no | — | `None` |
| `booking_item_id` | `INTEGER` | no | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `booking_item_id` → `booking_item.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `sale_item_id` → `direct_sale_item.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `sale_id` → `direct_sale.id` (group 2, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE booking_allocation (
	id INTEGER NOT NULL,
	sale_id INTEGER NOT NULL,
	sale_item_id INTEGER NOT NULL,
	booking_item_id INTEGER NOT NULL,
	qty FLOAT,
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(sale_id) REFERENCES direct_sale (id),
	FOREIGN KEY(sale_item_id) REFERENCES direct_sale_item (id),
	FOREIGN KEY(booking_item_id) REFERENCES booking_item (id)
);
```

### `booking_allocation_repair_archive`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `original_allocation_id` | `INTEGER` | no | — | `None` |
| `sale_id` | `INTEGER` | no | — | `None` |
| `sale_item_id` | `INTEGER` | no | — | `None` |
| `booking_item_id` | `INTEGER` | no | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `was_void` | `BOOLEAN` | yes | — | `None` |
| `violations` | `VARCHAR(200)` | no | — | `None` |
| `repair_reason` | `VARCHAR(500)` | no | — | `None` |
| `repair_run_id` | `VARCHAR(64)` | no | — | `None` |
| `source_row_json` | `TEXT` | no | — | `None` |
| `sale_snapshot_json` | `TEXT` | yes | — | `None` |
| `sale_item_snapshot_json` | `TEXT` | yes | — | `None` |
| `booking_item_snapshot_json` | `TEXT` | yes | — | `None` |
| `booking_snapshot_json` | `TEXT` | yes | — | `None` |
| `archived_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE booking_allocation_repair_archive (
	id INTEGER NOT NULL,
	original_allocation_id INTEGER NOT NULL,
	sale_id INTEGER NOT NULL,
	sale_item_id INTEGER NOT NULL,
	booking_item_id INTEGER NOT NULL,
	qty FLOAT,
	was_void BOOLEAN,
	violations VARCHAR(200) NOT NULL,
	repair_reason VARCHAR(500) NOT NULL,
	repair_run_id VARCHAR(64) NOT NULL,
	source_row_json TEXT NOT NULL,
	sale_snapshot_json TEXT,
	sale_item_snapshot_json TEXT,
	booking_item_snapshot_json TEXT,
	booking_snapshot_json TEXT,
	archived_at DATETIME NOT NULL,
	PRIMARY KEY (id)
);
```

### `booking_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `booking_id` | `INTEGER` | no | — | `None` |
| `material_name` | `VARCHAR(100)` | yes | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `price_at_time` | `FLOAT` | yes | — | `None` |
| `discount` | `FLOAT` | yes | — | `None` |
| `discount_reason` | `VARCHAR(200)` | yes | — | `None` |
| `cancelled_qty` | `FLOAT` | yes | — | `None` |

Foreign keys:
- `booking_id` → `booking.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE booking_item (
	id INTEGER NOT NULL,
	booking_id INTEGER NOT NULL,
	material_name VARCHAR(100),
	qty FLOAT,
	price_at_time FLOAT,
	discount FLOAT,
	discount_reason VARCHAR(200),
	cancelled_qty FLOAT,
	PRIMARY KEY (id),
	FOREIGN KEY(booking_id) REFERENCES booking (id)
);
```

### `cash_day_account_position`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `position_date` | `DATE` | no | — | `None` |
| `account_id` | `INTEGER` | no | — | `None` |
| `account_name` | `VARCHAR(100)` | yes | — | `None` |
| `opening` | `FLOAT` | yes | — | `None` |
| `amount_in` | `FLOAT` | yes | — | `None` |
| `amount_out` | `FLOAT` | yes | — | `None` |
| `transfer_in` | `FLOAT` | yes | — | `None` |
| `transfer_out` | `FLOAT` | yes | — | `None` |
| `expected_closing` | `FLOAT` | yes | — | `None` |
| `counted` | `FLOAT` | yes | — | `None` |
| `difference` | `FLOAT` | yes | — | `None` |
| `is_locked` | `BOOLEAN` | yes | — | `None` |
| `locked_by` | `VARCHAR(80)` | yes | — | `None` |
| `locked_at` | `DATETIME` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_day_account_position (
	id INTEGER NOT NULL,
	position_date DATE NOT NULL,
	account_id INTEGER NOT NULL,
	account_name VARCHAR(100),
	opening FLOAT,
	amount_in FLOAT,
	amount_out FLOAT,
	transfer_in FLOAT,
	transfer_out FLOAT,
	expected_closing FLOAT,
	counted FLOAT,
	difference FLOAT,
	is_locked BOOLEAN,
	locked_by VARCHAR(80),
	locked_at DATETIME,
	updated_by VARCHAR(80),
	updated_at DATETIME,
	PRIMARY KEY (id),
	CONSTRAINT uq_cash_day_position UNIQUE (position_date, account_id)
);
```

### `cash_day_difference`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `position_date` | `DATE` | no | — | `None` |
| `account_id` | `INTEGER` | no | — | `None` |
| `account_created_at` | `DATETIME` | yes | — | `None` |
| `account_name` | `VARCHAR(100)` | no | — | `None` |
| `kind` | `VARCHAR(10)` | no | — | `None` |
| `expected` | `FLOAT` | no | — | `None` |
| `counted` | `FLOAT` | no | — | `None` |
| `difference` | `FLOAT` | no | — | `None` |
| `status` | `VARCHAR(16)` | no | — | `None` |
| `source` | `VARCHAR(16)` | no | — | `None` |
| `recorded_by` | `VARCHAR(80)` | yes | — | `None` |
| `recorded_at` | `DATETIME` | no | — | `None` |
| `closed_by` | `VARCHAR(80)` | yes | — | `None` |
| `closed_at` | `DATETIME` | yes | — | `None` |
| `closed_expected` | `FLOAT` | yes | — | `None` |
| `closed_counted` | `FLOAT` | yes | — | `None` |
| `posted_status` | `VARCHAR(16)` | yes | — | `None` |
| `posted_out_tx_id` | `INTEGER` | yes | — | `None` |
| `posted_in_tx_id` | `INTEGER` | yes | — | `None` |
| `posted_at` | `DATETIME` | yes | — | `None` |
| `posted_by` | `VARCHAR(80)` | yes | — | `None` |
| `posted_expected` | `FLOAT` | yes | — | `None` |
| `posted_counted` | `FLOAT` | yes | — | `None` |
| `resolved_at` | `DATETIME` | yes | — | `None` |
| `resolved_by` | `VARCHAR(80)` | yes | — | `None` |
| `resolution_kind` | `VARCHAR(24)` | yes | — | `None` |
| `resolution_note` | `VARCHAR(500)` | yes | — | `None` |
| `resolution_out_tx_id` | `INTEGER` | yes | — | `None` |
| `resolution_in_tx_id` | `INTEGER` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_day_difference (
	id INTEGER NOT NULL,
	position_date DATE NOT NULL,
	account_id INTEGER NOT NULL,
	account_created_at DATETIME,
	account_name VARCHAR(100) NOT NULL,
	kind VARCHAR(10) NOT NULL,
	expected FLOAT NOT NULL,
	counted FLOAT NOT NULL,
	difference FLOAT NOT NULL,
	status VARCHAR(16) NOT NULL,
	source VARCHAR(16) NOT NULL,
	recorded_by VARCHAR(80),
	recorded_at DATETIME NOT NULL,
	closed_by VARCHAR(80),
	closed_at DATETIME,
	closed_expected FLOAT,
	closed_counted FLOAT,
	posted_status VARCHAR(16),
	posted_out_tx_id INTEGER,
	posted_in_tx_id INTEGER,
	posted_at DATETIME,
	posted_by VARCHAR(80),
	posted_expected FLOAT,
	posted_counted FLOAT,
	resolved_at DATETIME,
	resolved_by VARCHAR(80),
	resolution_kind VARCHAR(24),
	resolution_note VARCHAR(500),
	resolution_out_tx_id INTEGER,
	resolution_in_tx_id INTEGER,
	PRIMARY KEY (id)
);
```

### `cash_day_lock`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `lock_date` | `DATE` | no | — | `None` |
| `total_expected` | `FLOAT` | yes | — | `None` |
| `total_counted` | `FLOAT` | yes | — | `None` |
| `difference` | `FLOAT` | yes | — | `None` |
| `posted_total` | `FLOAT` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `locked_by` | `VARCHAR(80)` | yes | — | `None` |
| `locked_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_day_lock (
	id INTEGER NOT NULL,
	lock_date DATE NOT NULL,
	total_expected FLOAT,
	total_counted FLOAT,
	difference FLOAT,
	posted_total FLOAT,
	note VARCHAR(500),
	locked_by VARCHAR(80),
	locked_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	CONSTRAINT uq_cash_day_lock_date UNIQUE (lock_date)
);
```

### `cash_day_shift_close`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `close_date` | `DATE` | no | — | `None` |
| `shift_name` | `VARCHAR(80)` | no | — | `None` |
| `closed_by` | `VARCHAR(80)` | yes | — | `None` |
| `closed_at` | `DATETIME` | no | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `total_expected` | `FLOAT` | yes | — | `None` |
| `total_counted` | `FLOAT` | yes | — | `None` |
| `difference` | `FLOAT` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_day_shift_close (
	id INTEGER NOT NULL,
	close_date DATE NOT NULL,
	shift_name VARCHAR(80) NOT NULL,
	closed_by VARCHAR(80),
	closed_at DATETIME NOT NULL,
	note VARCHAR(500),
	total_expected FLOAT,
	total_counted FLOAT,
	difference FLOAT,
	PRIMARY KEY (id)
);
```

### `cash_day_shift_close_position`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `shift_close_id` | `INTEGER` | no | — | `None` |
| `account_id` | `INTEGER` | no | — | `None` |
| `account_name` | `VARCHAR(100)` | yes | — | `None` |
| `opening` | `FLOAT` | yes | — | `None` |
| `amount_in` | `FLOAT` | yes | — | `None` |
| `amount_out` | `FLOAT` | yes | — | `None` |
| `expected_closing` | `FLOAT` | yes | — | `None` |
| `counted` | `FLOAT` | no | — | `None` |
| `difference` | `FLOAT` | yes | — | `None` |

Foreign keys:
- `shift_close_id` → `cash_day_shift_close.id` (group 0, position 0, update NO ACTION, delete CASCADE)

SQLite DDL:
```sql
CREATE TABLE cash_day_shift_close_position (
	id INTEGER NOT NULL,
	shift_close_id INTEGER NOT NULL,
	account_id INTEGER NOT NULL,
	account_name VARCHAR(100),
	opening FLOAT,
	amount_in FLOAT,
	amount_out FLOAT,
	expected_closing FLOAT,
	counted FLOAT NOT NULL,
	difference FLOAT,
	PRIMARY KEY (id),
	FOREIGN KEY(shift_close_id) REFERENCES cash_day_shift_close (id) ON DELETE CASCADE
);
```

### `cash_flow_category`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(120)` | no | — | `None` |
| `direction` | `VARCHAR(10)` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `sort_order` | `INTEGER` | yes | — | `None` |
| `notes` | `VARCHAR(300)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_flow_category (
	id INTEGER NOT NULL,
	name VARCHAR(120) NOT NULL,
	direction VARCHAR(10),
	is_active BOOLEAN,
	sort_order INTEGER,
	notes VARCHAR(300),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `cash_flow_difference_adjustment`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `adjustment_date` | `DATE` | no | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `physical_cash_available` | `FLOAT` | yes | — | `None` |
| `calculated_closing` | `FLOAT` | yes | — | `None` |
| `difference` | `FLOAT` | yes | — | `None` |
| `reason` | `VARCHAR(500)` | yes | — | `None` |
| `old_physical_cash` | `FLOAT` | yes | — | `None` |
| `edited_by` | `VARCHAR(80)` | yes | — | `None` |
| `edited_date` | `DATETIME` | yes | — | `None` |
| `edit_count` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_flow_difference_adjustment (
	id INTEGER NOT NULL,
	adjustment_date DATE NOT NULL,
	amount FLOAT,
	note VARCHAR(500),
	physical_cash_available FLOAT,
	calculated_closing FLOAT,
	difference FLOAT,
	reason VARCHAR(500),
	old_physical_cash FLOAT,
	edited_by VARCHAR(80),
	edited_date DATETIME,
	edit_count INTEGER,
	created_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	CONSTRAINT uq_cash_flow_difference_adjustment_date UNIQUE (adjustment_date)
);
```

### `cash_flow_entry`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `direction` | `VARCHAR(10)` | no | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `amount_minor` | `BIGINT` | yes | — | `None` |
| `account_id` | `INTEGER` | yes | — | `None` |
| `destination_account_id` | `INTEGER` | yes | — | `None` |
| `category_id` | `INTEGER` | yes | — | `None` |
| `subcategory_id` | `INTEGER` | yes | — | `None` |
| `party_id` | `INTEGER` | yes | — | `None` |
| `party_name` | `VARCHAR(160)` | yes | — | `None` |
| `party_type` | `VARCHAR(40)` | yes | — | `None` |
| `description` | `VARCHAR(200)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `reference` | `VARCHAR(80)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `source_type` | `VARCHAR(50)` | yes | — | `None` |
| `source_id` | `INTEGER` | yes | — | `None` |
| `account_tx_id` | `INTEGER` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `voided_at` | `DATETIME` | yes | — | `None` |
| `voided_by` | `VARCHAR(80)` | yes | — | `None` |
| `void_reason` | `VARCHAR(300)` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `account_tx_id` → `account_transaction.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `party_id` → `cash_flow_party.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `subcategory_id` → `cash_flow_subcategory.id` (group 2, position 0, update NO ACTION, delete NO ACTION)
- `category_id` → `cash_flow_category.id` (group 3, position 0, update NO ACTION, delete NO ACTION)
- `destination_account_id` → `account.id` (group 4, position 0, update NO ACTION, delete NO ACTION)
- `account_id` → `account.id` (group 5, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE cash_flow_entry (
	id INTEGER NOT NULL,
	direction VARCHAR(10) NOT NULL,
	amount FLOAT,
	amount_minor BIGINT,
	account_id INTEGER,
	destination_account_id INTEGER,
	category_id INTEGER,
	subcategory_id INTEGER,
	party_id INTEGER,
	party_name VARCHAR(160),
	party_type VARCHAR(40),
	description VARCHAR(200),
	note VARCHAR(500),
	reference VARCHAR(80),
	date_posted DATETIME,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	source_type VARCHAR(50),
	source_id INTEGER,
	account_tx_id INTEGER,
	is_void BOOLEAN,
	voided_at DATETIME,
	voided_by VARCHAR(80),
	void_reason VARCHAR(300),
	idempotency_key VARCHAR(64),
	revision INTEGER,
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(account_id) REFERENCES account (id),
	FOREIGN KEY(destination_account_id) REFERENCES account (id),
	FOREIGN KEY(category_id) REFERENCES cash_flow_category (id),
	FOREIGN KEY(subcategory_id) REFERENCES cash_flow_subcategory (id),
	FOREIGN KEY(party_id) REFERENCES cash_flow_party (id),
	FOREIGN KEY(account_tx_id) REFERENCES account_transaction (id)
);
```

### `cash_flow_entry_audit`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `entry_id` | `INTEGER` | no | — | `None` |
| `action` | `VARCHAR(20)` | no | — | `None` |
| `before_json` | `TEXT` | yes | — | `None` |
| `after_json` | `TEXT` | yes | — | `None` |
| `reason` | `VARCHAR(300)` | yes | — | `None` |
| `changed_by` | `VARCHAR(80)` | yes | — | `None` |
| `changed_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `entry_id` → `cash_flow_entry.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE cash_flow_entry_audit (
	id INTEGER NOT NULL,
	entry_id INTEGER NOT NULL,
	action VARCHAR(20) NOT NULL,
	before_json TEXT,
	after_json TEXT,
	reason VARCHAR(300),
	changed_by VARCHAR(80),
	changed_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(entry_id) REFERENCES cash_flow_entry (id)
);
```

### `cash_flow_party`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(160)` | no | — | `None` |
| `party_type` | `VARCHAR(40)` | yes | — | `None` |
| `phone` | `VARCHAR(40)` | yes | — | `None` |
| `note` | `VARCHAR(300)` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `party_role` | `VARCHAR(30)` | yes | — | `None` |
| `is_payee_active` | `BOOLEAN` | yes | — | `None` |
| `opening_balance` | `FLOAT` | yes | — | `None` |
| `opening_balance_date` | `DATETIME` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE cash_flow_party (
	id INTEGER NOT NULL,
	name VARCHAR(160) NOT NULL,
	party_type VARCHAR(40),
	phone VARCHAR(40),
	note VARCHAR(300),
	is_active BOOLEAN,
	created_at DATETIME,
	updated_at DATETIME,
	party_role VARCHAR(30),
	is_payee_active BOOLEAN,
	opening_balance FLOAT,
	opening_balance_date DATETIME,
	created_by VARCHAR(80),
	PRIMARY KEY (id)
);
```

### `cash_flow_reconciliation_audit`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `reconciliation_id` | `INTEGER` | no | — | `None` |
| `adjustment_date` | `DATE` | no | — | `None` |
| `change_type` | `VARCHAR(20)` | no | — | `None` |
| `old_physical_cash` | `FLOAT` | yes | — | `None` |
| `new_physical_cash` | `FLOAT` | yes | — | `None` |
| `old_difference` | `FLOAT` | yes | — | `None` |
| `new_difference` | `FLOAT` | yes | — | `None` |
| `old_reason` | `VARCHAR(500)` | yes | — | `None` |
| `new_reason` | `VARCHAR(500)` | yes | — | `None` |
| `changed_by` | `VARCHAR(80)` | yes | — | `None` |
| `changed_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `reconciliation_id` → `cash_flow_difference_adjustment.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE cash_flow_reconciliation_audit (
	id INTEGER NOT NULL,
	reconciliation_id INTEGER NOT NULL,
	adjustment_date DATE NOT NULL,
	change_type VARCHAR(20) NOT NULL,
	old_physical_cash FLOAT,
	new_physical_cash FLOAT,
	old_difference FLOAT,
	new_difference FLOAT,
	old_reason VARCHAR(500),
	new_reason VARCHAR(500),
	changed_by VARCHAR(80),
	changed_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(reconciliation_id) REFERENCES cash_flow_difference_adjustment (id)
);
```

### `cash_flow_subcategory`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `category_id` | `INTEGER` | no | — | `None` |
| `name` | `VARCHAR(120)` | no | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `notes` | `VARCHAR(300)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `category_id` → `cash_flow_category.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE cash_flow_subcategory (
	id INTEGER NOT NULL,
	category_id INTEGER NOT NULL,
	name VARCHAR(120) NOT NULL,
	is_active BOOLEAN,
	notes VARCHAR(300),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(category_id) REFERENCES cash_flow_category (id)
);
```

### `cement_conversion`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `reference` | `VARCHAR(50)` | no | — | `None` |
| `conversion_date` | `VARCHAR(20)` | no | — | `None` |
| `conversion_time` | `VARCHAR(20)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `source_material_id` | `INTEGER` | yes | — | `None` |
| `source_material` | `VARCHAR(100)` | no | — | `None` |
| `source_unit` | `VARCHAR(20)` | yes | — | `None` |
| `bags_converted` | `FLOAT` | no | — | `None` |
| `weight_per_bag_kg` | `FLOAT` | no | — | `None` |
| `kg_produced` | `FLOAT` | no | — | `None` |
| `source_stock_after` | `FLOAT` | yes | — | `None` |
| `dest_stock_after` | `FLOAT` | yes | — | `None` |
| `dest_material_id` | `INTEGER` | yes | — | `None` |
| `dest_material` | `VARCHAR(100)` | no | — | `None` |
| `dest_unit` | `VARCHAR(20)` | yes | — | `None` |
| `source_cost_per_bag` | `FLOAT` | yes | — | `None` |
| `source_cost_per_kg` | `FLOAT` | yes | — | `None` |
| `total_transferred_cost` | `FLOAT` | yes | — | `None` |
| `cost_basis` | `VARCHAR(400)` | yes | — | `None` |
| `source_entry_id` | `INTEGER` | yes | — | `None` |
| `dest_entry_id` | `INTEGER` | yes | — | `None` |
| `reversal_entry_id` | `INTEGER` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `reversed_at` | `DATETIME` | yes | — | `None` |
| `reversed_by` | `VARCHAR(80)` | yes | — | `None` |
| `reverse_reason` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- `reversal_entry_id` → `entry.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `dest_entry_id` → `entry.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `source_entry_id` → `entry.id` (group 2, position 0, update NO ACTION, delete NO ACTION)
- `dest_material_id` → `material.id` (group 3, position 0, update NO ACTION, delete NO ACTION)
- `source_material_id` → `material.id` (group 4, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE cement_conversion (
	id INTEGER NOT NULL,
	reference VARCHAR(50) NOT NULL,
	conversion_date VARCHAR(20) NOT NULL,
	conversion_time VARCHAR(20),
	date_posted DATETIME,
	source_material_id INTEGER,
	source_material VARCHAR(100) NOT NULL,
	source_unit VARCHAR(20),
	bags_converted FLOAT NOT NULL,
	weight_per_bag_kg FLOAT NOT NULL,
	kg_produced FLOAT NOT NULL,
	source_stock_after FLOAT,
	dest_stock_after FLOAT,
	dest_material_id INTEGER,
	dest_material VARCHAR(100) NOT NULL,
	dest_unit VARCHAR(20),
	source_cost_per_bag FLOAT,
	source_cost_per_kg FLOAT,
	total_transferred_cost FLOAT,
	cost_basis VARCHAR(400),
	source_entry_id INTEGER,
	dest_entry_id INTEGER,
	reversal_entry_id INTEGER,
	status VARCHAR(20),
	note VARCHAR(500),
	idempotency_key VARCHAR(64),
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	reversed_at DATETIME,
	reversed_by VARCHAR(80),
	reverse_reason VARCHAR(300),
	PRIMARY KEY (id),
	FOREIGN KEY(source_material_id) REFERENCES material (id),
	FOREIGN KEY(dest_material_id) REFERENCES material (id),
	FOREIGN KEY(source_entry_id) REFERENCES entry (id),
	FOREIGN KEY(dest_entry_id) REFERENCES entry (id),
	FOREIGN KEY(reversal_entry_id) REFERENCES entry (id)
);
```

### `cement_conversion_layer`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `conversion_id` | `INTEGER` | no | — | `None` |
| `grn_item_id` | `INTEGER` | yes | — | `None` |
| `grn_id` | `INTEGER` | yes | — | `None` |
| `reference` | `VARCHAR(50)` | yes | — | `None` |
| `supplier` | `VARCHAR(100)` | yes | — | `None` |
| `lot_date` | `VARCHAR(20)` | yes | — | `None` |
| `source_qty_bags` | `FLOAT` | yes | — | `None` |
| `source_unit_cost` | `FLOAT` | yes | — | `None` |
| `kg_qty` | `FLOAT` | yes | — | `None` |
| `kg_unit_cost` | `FLOAT` | yes | — | `None` |
| `cost_amount` | `FLOAT` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `grn_id` → `grn.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `grn_item_id` → `grn_item.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `conversion_id` → `cement_conversion.id` (group 2, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE cement_conversion_layer (
	id INTEGER NOT NULL,
	conversion_id INTEGER NOT NULL,
	grn_item_id INTEGER,
	grn_id INTEGER,
	reference VARCHAR(50),
	supplier VARCHAR(100),
	lot_date VARCHAR(20),
	source_qty_bags FLOAT,
	source_unit_cost FLOAT,
	kg_qty FLOAT,
	kg_unit_cost FLOAT,
	cost_amount FLOAT,
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(conversion_id) REFERENCES cement_conversion (id),
	FOREIGN KEY(grn_item_id) REFERENCES grn_item (id),
	FOREIGN KEY(grn_id) REFERENCES grn (id)
);
```

### `client`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `code` | `VARCHAR(50)` | no | — | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `name_ur` | `VARCHAR(150)` | yes | — | `None` |
| `phone` | `VARCHAR(20)` | yes | — | `None` |
| `address` | `VARCHAR(200)` | yes | — | `None` |
| `category` | `VARCHAR(50)` | yes | — | `None` |
| `opening_balance` | `FLOAT` | yes | — | `None` |
| `opening_balance_date` | `DATETIME` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `transferred_to_id` | `INTEGER` | yes | — | `None` |
| `require_manual_invoice` | `BOOLEAN` | yes | — | `None` |
| `book_no` | `VARCHAR(50)` | yes | — | `None` |
| `financial_page` | `VARCHAR(50)` | yes | — | `None` |
| `cement_page` | `VARCHAR(50)` | yes | — | `None` |
| `steel_page` | `VARCHAR(50)` | yes | — | `None` |
| `financial_book_no` | `VARCHAR(50)` | yes | — | `None` |
| `cement_book_no` | `VARCHAR(50)` | yes | — | `None` |
| `steel_book_no` | `VARCHAR(50)` | yes | — | `None` |
| `location_url` | `VARCHAR(500)` | yes | — | `None` |
| `page_notes` | `VARCHAR(300)` | yes | — | `None` |
| `client_ledger_qr_token_hash` | `VARCHAR(64)` | yes | — | `None` |
| `client_ledger_qr_token_salt` | `VARCHAR(64)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `transferred_to_id` → `client.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE client (
	id INTEGER NOT NULL,
	code VARCHAR(50) NOT NULL,
	name VARCHAR(100) NOT NULL,
	name_ur VARCHAR(150),
	phone VARCHAR(20),
	address VARCHAR(200),
	category VARCHAR(50),
	opening_balance FLOAT,
	opening_balance_date DATETIME,
	is_active BOOLEAN,
	transferred_to_id INTEGER,
	require_manual_invoice BOOLEAN,
	book_no VARCHAR(50),
	financial_page VARCHAR(50),
	cement_page VARCHAR(50),
	steel_page VARCHAR(50),
	financial_book_no VARCHAR(50),
	cement_book_no VARCHAR(50),
	steel_book_no VARCHAR(50),
	location_url VARCHAR(500),
	page_notes VARCHAR(300),
	client_ledger_qr_token_hash VARCHAR(64),
	client_ledger_qr_token_salt VARCHAR(64),
	created_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(transferred_to_id) REFERENCES client (id)
);
```

### `client_category`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(50)` | no | — | `None` |
| `is_active` | `BOOLEAN` | no | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE client_category (
	id INTEGER NOT NULL,
	name VARCHAR(50) NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_at DATETIME,
	PRIMARY KEY (id),
	UNIQUE (name)
);
```

### `client_followup_event`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `note_id` | `INTEGER` | no | — | `None` |
| `event` | `VARCHAR(30)` | no | — | `None` |
| `by_user` | `VARCHAR(80)` | yes | — | `None` |
| `at` | `DATETIME` | yes | — | `None` |
| `detail` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- `note_id` → `client_followup_note.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE client_followup_event (
	id INTEGER NOT NULL,
	note_id INTEGER NOT NULL,
	event VARCHAR(30) NOT NULL,
	by_user VARCHAR(80),
	at DATETIME,
	detail VARCHAR(300),
	PRIMARY KEY (id),
	FOREIGN KEY(note_id) REFERENCES client_followup_note (id)
);
```

### `client_followup_note`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `tab_id` | `INTEGER` | yes | — | `None` |
| `note_no` | `VARCHAR(20)` | no | — | `None` |
| `client_ref_id` | `INTEGER` | yes | — | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_name` | `VARCHAR(160)` | no | — | `None` |
| `subject` | `VARCHAR(300)` | no | — | `None` |
| `details` | `VARCHAR(1000)` | yes | — | `None` |
| `follow_up_at` | `DATETIME` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `missed_at` | `DATETIME` | yes | — | `None` |
| `missed_reason` | `VARCHAR(1000)` | yes | — | `None` |
| `alarm_on` | `BOOLEAN` | no | — | `None` |
| `overdue_since` | `DATETIME` | yes | — | `None` |
| `snooze_count` | `INTEGER` | no | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `done_by` | `VARCHAR(80)` | yes | — | `None` |
| `done_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `tab_id` → `client_followup_tab.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE client_followup_note (
	id INTEGER NOT NULL,
	tab_id INTEGER,
	note_no VARCHAR(20) NOT NULL,
	client_ref_id INTEGER,
	client_code VARCHAR(50),
	client_name VARCHAR(160) NOT NULL,
	subject VARCHAR(300) NOT NULL,
	details VARCHAR(1000),
	follow_up_at DATETIME NOT NULL,
	status VARCHAR(20) NOT NULL,
	missed_at DATETIME,
	missed_reason VARCHAR(1000),
	alarm_on BOOLEAN NOT NULL,
	overdue_since DATETIME,
	snooze_count INTEGER NOT NULL,
	created_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	done_by VARCHAR(80),
	done_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(tab_id) REFERENCES client_followup_tab (id)
);
```

### `client_followup_tab`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(60)` | no | — | `None` |
| `name_key` | `VARCHAR(120)` | no | — | `None` |
| `slug` | `VARCHAR(80)` | no | — | `None` |
| `entry_mode` | `VARCHAR(10)` | no | — | `None` |
| `sort_order` | `INTEGER` | no | — | `None` |
| `is_default` | `BOOLEAN` | no | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE client_followup_tab (
	id INTEGER NOT NULL,
	name VARCHAR(60) NOT NULL,
	name_key VARCHAR(120) NOT NULL,
	slug VARCHAR(80) NOT NULL,
	entry_mode VARCHAR(10) NOT NULL,
	sort_order INTEGER NOT NULL,
	is_default BOOLEAN NOT NULL,
	created_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `daily_db_backup_history`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `trigger_type` | `VARCHAR(20)` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `backup_path` | `VARCHAR(1000)` | yes | — | `None` |
| `backup_name` | `VARCHAR(255)` | yes | — | `None` |
| `size_bytes` | `INTEGER` | yes | — | `None` |
| `recipients` | `VARCHAR(500)` | yes | — | `None` |
| `email_status` | `VARCHAR(20)` | yes | — | `None` |
| `email_error` | `VARCHAR(1000)` | yes | — | `None` |
| `message` | `VARCHAR(1000)` | yes | — | `None` |
| `started_at` | `DATETIME` | yes | — | `None` |
| `finished_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE daily_db_backup_history (
	id INTEGER NOT NULL,
	trigger_type VARCHAR(20) NOT NULL,
	status VARCHAR(20) NOT NULL,
	backup_path VARCHAR(1000),
	backup_name VARCHAR(255),
	size_bytes INTEGER,
	recipients VARCHAR(500),
	email_status VARCHAR(20),
	email_error VARCHAR(1000),
	message VARCHAR(1000),
	started_at DATETIME,
	finished_at DATETIME,
	PRIMARY KEY (id)
);
```

### `daily_db_backup_settings`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `enabled` | `BOOLEAN` | no | — | `None` |
| `run_at` | `VARCHAR(5)` | no | — | `None` |
| `recipient_emails` | `VARCHAR(500)` | yes | — | `None` |
| `include_db` | `BOOLEAN` | no | — | `None` |
| `include_uploads` | `BOOLEAN` | no | — | `None` |
| `keep_days` | `INTEGER` | no | — | `None` |
| `email_db_attachment` | `BOOLEAN` | no | — | `None` |
| `mail_host` | `VARCHAR(200)` | yes | — | `None` |
| `mail_port` | `INTEGER` | no | — | `None` |
| `mail_security` | `VARCHAR(10)` | no | — | `None` |
| `mail_username` | `VARCHAR(200)` | yes | — | `None` |
| `mail_from` | `VARCHAR(200)` | yes | — | `None` |
| `smtp_timeout_seconds` | `INTEGER` | no | — | `None` |
| `last_run_at` | `DATETIME` | yes | — | `None` |
| `last_status` | `VARCHAR(20)` | yes | — | `None` |
| `last_message` | `VARCHAR(1000)` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE daily_db_backup_settings (
	id INTEGER NOT NULL,
	enabled BOOLEAN NOT NULL,
	run_at VARCHAR(5) NOT NULL,
	recipient_emails VARCHAR(500),
	include_db BOOLEAN NOT NULL,
	include_uploads BOOLEAN NOT NULL,
	keep_days INTEGER NOT NULL,
	email_db_attachment BOOLEAN NOT NULL,
	mail_host VARCHAR(200),
	mail_port INTEGER NOT NULL,
	mail_security VARCHAR(10) NOT NULL,
	mail_username VARCHAR(200),
	mail_from VARCHAR(200),
	smtp_timeout_seconds INTEGER NOT NULL,
	last_run_at DATETIME,
	last_status VARCHAR(20),
	last_message VARCHAR(1000),
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `delivery`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `photo_path` | `VARCHAR(200)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE delivery (
	id INTEGER NOT NULL,
	client_name VARCHAR(100),
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	photo_path VARCHAR(200),
	date_posted DATETIME,
	PRIMARY KEY (id)
);
```

### `delivery_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `delivery_id` | `INTEGER` | no | — | `None` |
| `product` | `VARCHAR(100)` | yes | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |

Foreign keys:
- `delivery_id` → `delivery.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE delivery_item (
	id INTEGER NOT NULL,
	delivery_id INTEGER NOT NULL,
	product VARCHAR(100),
	qty FLOAT,
	PRIMARY KEY (id),
	FOREIGN KEY(delivery_id) REFERENCES delivery (id)
);
```

### `delivery_person`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `name_ur` | `VARCHAR(150)` | yes | — | `None` |
| `phone` | `VARCHAR(30)` | yes | — | `None` |
| `opening_balance` | `FLOAT` | yes | — | `None` |
| `opening_balance_date` | `DATETIME` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE delivery_person (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	name_ur VARCHAR(150),
	phone VARCHAR(30),
	opening_balance FLOAT,
	opening_balance_date DATETIME,
	is_active BOOLEAN,
	created_at DATETIME,
	PRIMARY KEY (id),
	UNIQUE (name)
);
```

### `delivery_person_payment`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `delivery_person_id` | `INTEGER` | no | — | `None` |
| `sale_id` | `INTEGER` | yes | — | `None` |
| `allocation_id` | `INTEGER` | yes | — | `None` |
| `amount_paid` | `FLOAT` | yes | — | `None` |
| `amount_paid_minor` | `BIGINT` | yes | — | `None` |
| `waive_off_amount` | `FLOAT` | yes | — | `None` |
| `waive_off_minor` | `BIGINT` | yes | — | `None` |
| `payment_account_id` | `INTEGER` | yes | — | `None` |
| `method` | `VARCHAR(50)` | yes | — | `None` |
| `reference` | `VARCHAR(50)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `payment_account_id` → `account.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `allocation_id` → `sale_delivery_persons.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `sale_id` → `direct_sale.id` (group 2, position 0, update NO ACTION, delete NO ACTION)
- `delivery_person_id` → `delivery_person.id` (group 3, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE delivery_person_payment (
	id INTEGER NOT NULL,
	delivery_person_id INTEGER NOT NULL,
	sale_id INTEGER,
	allocation_id INTEGER,
	amount_paid FLOAT,
	amount_paid_minor BIGINT,
	waive_off_amount FLOAT,
	waive_off_minor BIGINT,
	payment_account_id INTEGER,
	method VARCHAR(50),
	reference VARCHAR(50),
	note VARCHAR(500),
	date_posted DATETIME,
	idempotency_key VARCHAR(64),
	revision INTEGER,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(delivery_person_id) REFERENCES delivery_person (id),
	FOREIGN KEY(sale_id) REFERENCES direct_sale (id),
	FOREIGN KEY(allocation_id) REFERENCES sale_delivery_persons (id),
	FOREIGN KEY(payment_account_id) REFERENCES account (id)
);
```

### `delivery_rent`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `sale_id` | `INTEGER` | yes | — | `None` |
| `delivery_person_name` | `VARCHAR(100)` | no | — | `None` |
| `bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `sale_id` → `direct_sale.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE delivery_rent (
	id INTEGER NOT NULL,
	sale_id INTEGER,
	delivery_person_name VARCHAR(100) NOT NULL,
	bill_no VARCHAR(50),
	amount FLOAT,
	note VARCHAR(500),
	date_posted DATETIME,
	created_by VARCHAR(80),
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(sale_id) REFERENCES direct_sale (id)
);
```

### `direct_sale`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `idempotency_payload_hash` | `VARCHAR(64)` | yes | — | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `category` | `VARCHAR(50)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `paid_amount` | `FLOAT` | yes | — | `None` |
| `discount` | `FLOAT` | yes | — | `None` |
| `discount_reason` | `VARCHAR(200)` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `photo_path` | `VARCHAR(200)` | yes | — | `None` |
| `photo_url` | `VARCHAR(500)` | yes | — | `None` |
| `invoice_id` | `INTEGER` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `driver_name` | `VARCHAR(100)` | yes | — | `None` |
| `rent_item_revenue` | `FLOAT` | yes | — | `None` |
| `delivery_rent_cost` | `FLOAT` | yes | — | `None` |
| `rent_variance_loss` | `FLOAT` | yes | — | `None` |
| `payment_method` | `VARCHAR(50)` | yes | — | `None` |
| `payment_account_id` | `INTEGER` | yes | — | `None` |
| `bank_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_no` | `VARCHAR(50)` | yes | — | `None` |

Foreign keys:
- `payment_account_id` → `account.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `invoice_id` → `invoice.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE direct_sale (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	idempotency_key VARCHAR(64),
	idempotency_payload_hash VARCHAR(64),
	client_name VARCHAR(100),
	client_code VARCHAR(50),
	category VARCHAR(50),
	amount FLOAT,
	paid_amount FLOAT,
	discount FLOAT,
	discount_reason VARCHAR(200),
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	photo_path VARCHAR(200),
	photo_url VARCHAR(500),
	invoice_id INTEGER,
	date_posted DATETIME,
	is_void BOOLEAN,
	note VARCHAR(500),
	driver_name VARCHAR(100),
	rent_item_revenue FLOAT,
	delivery_rent_cost FLOAT,
	rent_variance_loss FLOAT,
	payment_method VARCHAR(50),
	payment_account_id INTEGER,
	bank_name VARCHAR(100),
	account_name VARCHAR(100),
	account_no VARCHAR(50),
	PRIMARY KEY (id),
	FOREIGN KEY(invoice_id) REFERENCES invoice (id),
	FOREIGN KEY(payment_account_id) REFERENCES account (id)
);
```

### `direct_sale_draft`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `manual_client_name` | `VARCHAR(100)` | yes | — | `None` |
| `category` | `VARCHAR(50)` | yes | — | `None` |
| `driver_name` | `VARCHAR(100)` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `item_count` | `INTEGER` | yes | — | `None` |
| `total_qty` | `FLOAT` | yes | — | `None` |
| `total_amount` | `FLOAT` | yes | — | `None` |
| `payload` | `TEXT` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE direct_sale_draft (
	id INTEGER NOT NULL,
	client_code VARCHAR(50),
	client_name VARCHAR(100),
	manual_client_name VARCHAR(100),
	category VARCHAR(50),
	driver_name VARCHAR(100),
	manual_bill_no VARCHAR(50),
	item_count INTEGER,
	total_qty FLOAT,
	total_amount FLOAT,
	payload TEXT,
	created_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `direct_sale_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `sale_id` | `INTEGER` | no | — | `None` |
| `product_name` | `VARCHAR(100)` | yes | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `price_at_time` | `FLOAT` | yes | — | `None` |
| `grn_item_id` | `INTEGER` | yes | — | `None` |
| `cost_rate_at_sale` | `FLOAT` | yes | — | `None` |
| `discount` | `FLOAT` | yes | — | `None` |
| `discount_kind` | `VARCHAR(20)` | yes | — | `None` |
| `discount_reason` | `VARCHAR(200)` | yes | — | `None` |

Foreign keys:
- `grn_item_id` → `grn_item.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `sale_id` → `direct_sale.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE direct_sale_item (
	id INTEGER NOT NULL,
	sale_id INTEGER NOT NULL,
	product_name VARCHAR(100),
	qty FLOAT,
	price_at_time FLOAT,
	grn_item_id INTEGER,
	cost_rate_at_sale FLOAT,
	discount FLOAT,
	discount_kind VARCHAR(20),
	discount_reason VARCHAR(200),
	PRIMARY KEY (id),
	FOREIGN KEY(sale_id) REFERENCES direct_sale (id),
	FOREIGN KEY(grn_item_id) REFERENCES grn_item (id)
);
```

### `entry`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `date` | `VARCHAR(20)` | yes | — | `None` |
| `time` | `VARCHAR(20)` | yes | — | `None` |
| `type` | `VARCHAR(10)` | yes | — | `None` |
| `material` | `VARCHAR(100)` | yes | — | `None` |
| `client` | `VARCHAR(100)` | yes | — | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_category` | `VARCHAR(50)` | yes | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `nimbus_no` | `VARCHAR(50)` | yes | — | `None` |
| `invoice_id` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `transaction_category` | `VARCHAR(50)` | yes | — | `None` |
| `driver_name` | `VARCHAR(100)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `booked_material` | `VARCHAR(100)` | yes | — | `None` |
| `is_alternate` | `BOOLEAN` | yes | — | `None` |
| `source_module` | `VARCHAR(50)` | yes | — | `None` |
| `source_table` | `VARCHAR(50)` | yes | — | `None` |
| `source_id` | `INTEGER` | yes | — | `None` |
| `source_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `transaction_type` | `VARCHAR(50)` | yes | — | `None` |

Foreign keys:
- `invoice_id` → `invoice.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE entry (
	id INTEGER NOT NULL,
	date VARCHAR(20),
	time VARCHAR(20),
	type VARCHAR(10),
	material VARCHAR(100),
	client VARCHAR(100),
	client_code VARCHAR(50),
	client_category VARCHAR(50),
	qty FLOAT,
	bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	nimbus_no VARCHAR(50),
	invoice_id INTEGER,
	created_by VARCHAR(80),
	created_at DATETIME,
	is_void BOOLEAN,
	transaction_category VARCHAR(50),
	driver_name VARCHAR(100),
	note VARCHAR(500),
	booked_material VARCHAR(100),
	is_alternate BOOLEAN,
	source_module VARCHAR(50),
	source_table VARCHAR(50),
	source_id INTEGER,
	source_bill_no VARCHAR(50),
	transaction_type VARCHAR(50),
	PRIMARY KEY (id),
	FOREIGN KEY(invoice_id) REFERENCES invoice (id)
);
```

### `fbm_cash_drawer_category`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE fbm_cash_drawer_category (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	is_active BOOLEAN,
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `fbm_cash_drawer_entry`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `entry_type` | `VARCHAR(10)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `category` | `VARCHAR(100)` | yes | — | `None` |
| `method` | `VARCHAR(20)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `source` | `VARCHAR(20)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE fbm_cash_drawer_entry (
	id INTEGER NOT NULL,
	entry_type VARCHAR(10),
	amount FLOAT,
	category VARCHAR(100),
	method VARCHAR(20),
	note VARCHAR(500),
	source VARCHAR(20),
	date_posted DATETIME,
	created_by VARCHAR(80),
	is_void BOOLEAN,
	PRIMARY KEY (id)
);
```

### `fbm_client`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `full_name` | `VARCHAR(150)` | no | — | `None` |
| `address` | `VARCHAR(250)` | yes | — | `None` |
| `phone` | `VARCHAR(50)` | yes | — | `None` |
| `identity_card` | `VARCHAR(100)` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE fbm_client (
	id INTEGER NOT NULL,
	full_name VARCHAR(150) NOT NULL,
	address VARCHAR(250),
	phone VARCHAR(50),
	identity_card VARCHAR(100),
	is_active BOOLEAN,
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `fbm_rental`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `client_id` | `INTEGER` | no | — | `None` |
| `item_id` | `INTEGER` | no | — | `None` |
| `qty` | `INTEGER` | yes | — | `None` |
| `rent_per_unit` | `FLOAT` | yes | — | `None` |
| `total_amount` | `FLOAT` | yes | — | `None` |
| `qty_returned` | `INTEGER` | yes | — | `None` |
| `paid_amount` | `FLOAT` | yes | — | `None` |
| `discount_amount` | `FLOAT` | yes | — | `None` |
| `start_datetime` | `DATETIME` | yes | — | `None` |
| `return_datetime` | `DATETIME` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `payment_account_id` | `INTEGER` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `payment_account_id` → `account.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `item_id` → `fbm_rental_item.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `client_id` → `fbm_client.id` (group 2, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE fbm_rental (
	id INTEGER NOT NULL,
	client_id INTEGER NOT NULL,
	item_id INTEGER NOT NULL,
	qty INTEGER,
	rent_per_unit FLOAT,
	total_amount FLOAT,
	qty_returned INTEGER,
	paid_amount FLOAT,
	discount_amount FLOAT,
	start_datetime DATETIME,
	return_datetime DATETIME,
	status VARCHAR(20),
	payment_account_id INTEGER,
	note VARCHAR(500),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(client_id) REFERENCES fbm_client (id),
	FOREIGN KEY(item_id) REFERENCES fbm_rental_item (id),
	FOREIGN KEY(payment_account_id) REFERENCES account (id)
);
```

### `fbm_rental_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(120)` | no | — | `None` |
| `opening_qty` | `INTEGER` | yes | — | `None` |
| `available_qty` | `INTEGER` | yes | — | `None` |
| `rent_per_day` | `FLOAT` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE fbm_rental_item (
	id INTEGER NOT NULL,
	name VARCHAR(120) NOT NULL,
	opening_qty INTEGER,
	available_qty INTEGER,
	rent_per_day FLOAT,
	is_void BOOLEAN,
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `follow_up_contact`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `pending_bill_id` | `INTEGER` | no | — | `None` |
| `reminder_id` | `INTEGER` | yes | — | `None` |
| `contacted_at` | `DATETIME` | no | — | `None` |
| `channel` | `VARCHAR(30)` | yes | — | `None` |
| `response` | `VARCHAR(200)` | yes | — | `None` |
| `outcome` | `VARCHAR(20)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `reminder_id` → `follow_up_reminder.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `pending_bill_id` → `pending_bill.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE follow_up_contact (
	id INTEGER NOT NULL,
	pending_bill_id INTEGER NOT NULL,
	reminder_id INTEGER,
	contacted_at DATETIME NOT NULL,
	channel VARCHAR(30),
	response VARCHAR(200),
	outcome VARCHAR(20),
	note VARCHAR(500),
	created_by VARCHAR(80),
	created_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(pending_bill_id) REFERENCES pending_bill (id),
	FOREIGN KEY(reminder_id) REFERENCES follow_up_reminder (id)
);
```

### `follow_up_reminder`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `pending_bill_id` | `INTEGER` | no | — | `None` |
| `remind_at` | `DATETIME` | no | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `is_done` | `BOOLEAN` | yes | — | `None` |
| `alerted_at` | `DATETIME` | yes | — | `None` |
| `acknowledged_at` | `DATETIME` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `pending_bill_id` → `pending_bill.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE follow_up_reminder (
	id INTEGER NOT NULL,
	pending_bill_id INTEGER NOT NULL,
	remind_at DATETIME NOT NULL,
	note VARCHAR(500),
	is_done BOOLEAN,
	alerted_at DATETIME,
	acknowledged_at DATETIME,
	created_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(pending_bill_id) REFERENCES pending_bill (id)
);
```

### `future_account_audit_log`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `message` | `VARCHAR(500)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE future_account_audit_log (
	id INTEGER NOT NULL,
	message VARCHAR(500),
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `grn`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `supplier_id` | `INTEGER` | yes | — | `None` |
| `supplier` | `VARCHAR(100)` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `photo_path` | `VARCHAR(200)` | yes | — | `None` |
| `photo_url` | `VARCHAR(500)` | yes | — | `None` |
| `loading_cost` | `FLOAT` | yes | — | `None` |
| `freight_cost` | `FLOAT` | yes | — | `None` |
| `other_expense` | `FLOAT` | yes | — | `None` |
| `adjustment_amount` | `FLOAT` | yes | — | `None` |
| `discount` | `FLOAT` | yes | — | `None` |
| `paid_amount` | `FLOAT` | yes | — | `None` |
| `payment_type` | `VARCHAR(50)` | yes | — | `None` |
| `payment_account_id` | `INTEGER` | yes | — | `None` |
| `tax_percent` | `FLOAT` | yes | — | `None` |
| `tax_amount` | `FLOAT` | yes | — | `None` |
| `tax_type` | `VARCHAR(50)` | yes | — | `None` |
| `bank_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_no` | `VARCHAR(50)` | yes | — | `None` |
| `supplier_invoice_no` | `VARCHAR(50)` | yes | — | `None` |
| `due_date` | `DATE` | yes | — | `None` |
| `bill_date` | `DATE` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `costing_mode` | `VARCHAR(20)` | yes | — | `None` |
| `supplier_material_amount` | `FLOAT` | yes | — | `None` |
| `supplier_material_amount_minor` | `BIGINT` | yes | — | `None` |
| `capitalised_charge_total` | `FLOAT` | yes | — | `None` |
| `capitalised_charge_total_minor` | `BIGINT` | yes | — | `None` |
| `landed_cost_total` | `FLOAT` | yes | — | `None` |
| `landed_cost_total_minor` | `BIGINT` | yes | — | `None` |
| `expense_charge_total` | `FLOAT` | yes | — | `None` |
| `expense_charge_total_minor` | `BIGINT` | yes | — | `None` |
| `allocation_basis_default` | `VARCHAR(20)` | yes | — | `None` |
| `include_charges_in_supplier` | `BOOLEAN` | no | — | `'0'` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `is_cancelled` | `BOOLEAN` | yes | — | `None` |
| `cancelled_at` | `DATETIME` | yes | — | `None` |
| `cancelled_by` | `VARCHAR(80)` | yes | — | `None` |
| `cancel_reason` | `VARCHAR(500)` | yes | — | `None` |

Foreign keys:
- `payment_account_id` → `account.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `supplier_id` → `supplier.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE grn (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	supplier_id INTEGER,
	supplier VARCHAR(100),
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	photo_path VARCHAR(200),
	photo_url VARCHAR(500),
	loading_cost FLOAT,
	freight_cost FLOAT,
	other_expense FLOAT,
	adjustment_amount FLOAT,
	discount FLOAT,
	paid_amount FLOAT,
	payment_type VARCHAR(50),
	payment_account_id INTEGER,
	tax_percent FLOAT,
	tax_amount FLOAT,
	tax_type VARCHAR(50),
	bank_name VARCHAR(100),
	account_name VARCHAR(100),
	account_no VARCHAR(50),
	supplier_invoice_no VARCHAR(50),
	due_date DATE,
	bill_date DATE,
	date_posted DATETIME,
	is_void BOOLEAN,
	note VARCHAR(500),
	costing_mode VARCHAR(20),
	supplier_material_amount FLOAT,
	supplier_material_amount_minor BIGINT,
	capitalised_charge_total FLOAT,
	capitalised_charge_total_minor BIGINT,
	landed_cost_total FLOAT,
	landed_cost_total_minor BIGINT,
	expense_charge_total FLOAT,
	expense_charge_total_minor BIGINT,
	allocation_basis_default VARCHAR(20),
	include_charges_in_supplier BOOLEAN DEFAULT '0' NOT NULL,
	revision INTEGER,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	is_cancelled BOOLEAN,
	cancelled_at DATETIME,
	cancelled_by VARCHAR(80),
	cancel_reason VARCHAR(500),
	PRIMARY KEY (id),
	FOREIGN KEY(supplier_id) REFERENCES supplier (id),
	FOREIGN KEY(payment_account_id) REFERENCES account (id)
);
```

### `grn_allocation`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `sale_id` | `INTEGER` | no | — | `None` |
| `sale_item_id` | `INTEGER` | no | — | `None` |
| `grn_item_id` | `INTEGER` | no | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `cost_rate` | `FLOAT` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `grn_item_id` → `grn_item.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `sale_item_id` → `direct_sale_item.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `sale_id` → `direct_sale.id` (group 2, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE grn_allocation (
	id INTEGER NOT NULL,
	sale_id INTEGER NOT NULL,
	sale_item_id INTEGER NOT NULL,
	grn_item_id INTEGER NOT NULL,
	qty FLOAT,
	cost_rate FLOAT,
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(sale_id) REFERENCES direct_sale (id),
	FOREIGN KEY(sale_item_id) REFERENCES direct_sale_item (id),
	FOREIGN KEY(grn_item_id) REFERENCES grn_item (id)
);
```

### `grn_charge`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `grn_id` | `INTEGER` | no | — | `None` |
| `charge_type` | `VARCHAR(30)` | yes | — | `None` |
| `label` | `VARCHAR(160)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `amount_minor` | `BIGINT` | no | — | `None` |
| `recipient_type` | `VARCHAR(30)` | yes | — | `None` |
| `recipient_party_id` | `INTEGER` | yes | — | `None` |
| `recipient_name` | `VARCHAR(160)` | yes | — | `None` |
| `declared_status` | `VARCHAR(20)` | yes | — | `None` |
| `cost_treatment` | `VARCHAR(30)` | yes | — | `None` |
| `include_in_supplier` | `BOOLEAN` | yes | — | `'0'` |
| `allocation_basis` | `VARCHAR(20)` | yes | — | `None` |
| `allocation_json` | `TEXT` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `is_legacy_mirror` | `BOOLEAN` | yes | — | `None` |
| `legacy_column` | `VARCHAR(40)` | yes | — | `None` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |

Foreign keys:
- `recipient_party_id` → `cash_flow_party.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `grn_id` → `grn.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE grn_charge (
	id INTEGER NOT NULL,
	grn_id INTEGER NOT NULL,
	charge_type VARCHAR(30),
	label VARCHAR(160),
	amount FLOAT,
	amount_minor BIGINT NOT NULL,
	recipient_type VARCHAR(30),
	recipient_party_id INTEGER,
	recipient_name VARCHAR(160),
	declared_status VARCHAR(20),
	cost_treatment VARCHAR(30),
	include_in_supplier BOOLEAN DEFAULT '0',
	allocation_basis VARCHAR(20),
	allocation_json TEXT,
	is_void BOOLEAN,
	is_legacy_mirror BOOLEAN,
	legacy_column VARCHAR(40),
	revision INTEGER,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	note VARCHAR(500),
	PRIMARY KEY (id),
	FOREIGN KEY(grn_id) REFERENCES grn (id),
	FOREIGN KEY(recipient_party_id) REFERENCES cash_flow_party (id)
);
```

### `grn_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `grn_id` | `INTEGER` | no | — | `None` |
| `mat_name` | `VARCHAR(100)` | yes | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `price_at_time` | `FLOAT` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `is_locked` | `BOOLEAN` | yes | — | `None` |
| `base_rate_minor` | `BIGINT` | yes | — | `None` |
| `allocated_charges_minor` | `BIGINT` | yes | — | `None` |
| `line_landed_cost_minor` | `BIGINT` | yes | — | `None` |
| `landed_unit_cost` | `FLOAT` | yes | — | `None` |
| `landed_unit_cost_minor` | `BIGINT` | yes | — | `None` |
| `allocation_basis` | `VARCHAR(20)` | yes | — | `None` |
| `cost_revision` | `INTEGER` | yes | — | `None` |
| `cost_revised_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `grn_id` → `grn.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE grn_item (
	id INTEGER NOT NULL,
	grn_id INTEGER NOT NULL,
	mat_name VARCHAR(100),
	qty FLOAT,
	price_at_time FLOAT,
	is_void BOOLEAN,
	is_locked BOOLEAN,
	base_rate_minor BIGINT,
	allocated_charges_minor BIGINT,
	line_landed_cost_minor BIGINT,
	landed_unit_cost FLOAT,
	landed_unit_cost_minor BIGINT,
	allocation_basis VARCHAR(20),
	cost_revision INTEGER,
	cost_revised_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(grn_id) REFERENCES grn (id)
);
```

### `import_history_entry`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `import_job_id` | `INTEGER` | no | — | `None` |
| `event_type` | `VARCHAR(50)` | no | — | `None` |
| `sheet_name` | `VARCHAR(50)` | yes | — | `None` |
| `row_number` | `INTEGER` | yes | — | `None` |
| `message` | `TEXT` | yes | — | `None` |
| `status_snapshot` | `JSON` | yes | — | `None` |
| `recorded_at` | `DATETIME` | no | — | `None` |
| `created_by` | `VARCHAR(100)` | yes | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- `import_job_id` → `import_job.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE import_history_entry (
	id INTEGER NOT NULL,
	import_job_id INTEGER NOT NULL,
	event_type VARCHAR(50) NOT NULL,
	sheet_name VARCHAR(50),
	row_number INTEGER,
	message TEXT,
	status_snapshot JSON,
	recorded_at DATETIME NOT NULL,
	created_by VARCHAR(100),
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(import_job_id) REFERENCES import_job (id)
);
```

### `import_job`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `upload_id` | `INTEGER` | no | — | `None` |
| `started_at` | `DATETIME` | yes | — | `None` |
| `finished_at` | `DATETIME` | yes | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `current_sheet` | `VARCHAR(50)` | yes | — | `None` |
| `current_row` | `INTEGER` | yes | — | `None` |
| `total_rows` | `INTEGER` | yes | — | `None` |
| `processed_rows` | `INTEGER` | yes | — | `None` |
| `error_message` | `TEXT` | yes | — | `None` |
| `import_stats` | `JSON` | yes | — | `None` |
| `initiated_by` | `INTEGER` | yes | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |
| `updated_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- `initiated_by` → `user.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `upload_id` → `import_upload.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE import_job (
	id INTEGER NOT NULL,
	upload_id INTEGER NOT NULL,
	started_at DATETIME,
	finished_at DATETIME,
	status VARCHAR(20) NOT NULL,
	current_sheet VARCHAR(50),
	current_row INTEGER,
	total_rows INTEGER,
	processed_rows INTEGER,
	error_message TEXT,
	import_stats JSON,
	initiated_by INTEGER,
	created_at DATETIME NOT NULL,
	updated_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (upload_id),
	FOREIGN KEY(upload_id) REFERENCES import_upload (id),
	FOREIGN KEY(initiated_by) REFERENCES user (id)
);
```

### `import_upload`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `upload_id` | `VARCHAR(36)` | no | — | `None` |
| `filename` | `VARCHAR(255)` | no | — | `None` |
| `stored_filename` | `VARCHAR(255)` | no | — | `None` |
| `size_bytes` | `INTEGER` | no | — | `None` |
| `uploaded_by` | `INTEGER` | yes | — | `None` |
| `uploaded_at` | `DATETIME` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `notes` | `TEXT` | yes | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |
| `updated_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- `uploaded_by` → `user.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE import_upload (
	id INTEGER NOT NULL,
	upload_id VARCHAR(36) NOT NULL,
	filename VARCHAR(255) NOT NULL,
	stored_filename VARCHAR(255) NOT NULL,
	size_bytes INTEGER NOT NULL,
	uploaded_by INTEGER,
	uploaded_at DATETIME NOT NULL,
	status VARCHAR(20) NOT NULL,
	notes TEXT,
	created_at DATETIME NOT NULL,
	updated_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(uploaded_by) REFERENCES user (id)
);
```

### `invoice`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `invoice_no` | `VARCHAR(50)` | yes | — | `None` |
| `is_manual` | `BOOLEAN` | yes | — | `None` |
| `date` | `DATE` | yes | — | `None` |
| `total_amount` | `FLOAT` | yes | — | `None` |
| `balance` | `FLOAT` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `is_cash` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `VARCHAR(50)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE invoice (
	id INTEGER NOT NULL,
	client_code VARCHAR(50),
	client_name VARCHAR(100),
	invoice_no VARCHAR(50),
	is_manual BOOLEAN,
	date DATE,
	total_amount FLOAT,
	balance FLOAT,
	status VARCHAR(20),
	is_cash BOOLEAN,
	created_at VARCHAR(50),
	created_by VARCHAR(80),
	is_void BOOLEAN,
	note VARCHAR(500),
	PRIMARY KEY (id)
);
```

### `loan_movement`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `loan_party_id` | `INTEGER` | no | — | `None` |
| `movement_type` | `VARCHAR(16)` | no | — | `None` |
| `amount_minor` | `BIGINT` | no | — | `None` |
| `cash_account_id` | `INTEGER` | no | — | `None` |
| `account_tx_id` | `INTEGER` | yes | — | `None` |
| `date_posted` | `DATETIME` | no | — | `None` |
| `reference` | `VARCHAR(100)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- `account_tx_id` → `account_transaction.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `cash_account_id` → `account.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `loan_party_id` → `loan_party.id` (group 2, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE loan_movement (
	id INTEGER NOT NULL,
	loan_party_id INTEGER NOT NULL,
	movement_type VARCHAR(16) NOT NULL,
	amount_minor BIGINT NOT NULL,
	cash_account_id INTEGER NOT NULL,
	account_tx_id INTEGER,
	date_posted DATETIME NOT NULL,
	reference VARCHAR(100),
	note VARCHAR(500),
	idempotency_key VARCHAR(64),
	created_by VARCHAR(80),
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT ck_loan_movement_type CHECK (movement_type IN ('received', 'repaid')),
	CONSTRAINT ck_loan_movement_amount_positive CHECK (amount_minor > 0),
	FOREIGN KEY(loan_party_id) REFERENCES loan_party (id),
	FOREIGN KEY(cash_account_id) REFERENCES account (id),
	FOREIGN KEY(account_tx_id) REFERENCES account_transaction (id)
);
```

### `loan_party`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(160)` | no | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `opening_principal_minor` | `BIGINT` | no | — | `None` |
| `opening_principal_date` | `DATE` | yes | — | `None` |
| `is_active` | `BOOLEAN` | no | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE loan_party (
	id INTEGER NOT NULL,
	name VARCHAR(160) NOT NULL,
	note VARCHAR(500),
	opening_principal_minor BIGINT NOT NULL,
	opening_principal_date DATE,
	is_active BOOLEAN NOT NULL,
	created_at DATETIME NOT NULL,
	created_by VARCHAR(80),
	PRIMARY KEY (id)
);
```

### `material`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `code` | `VARCHAR(50)` | no | — | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `name_ur` | `VARCHAR(150)` | yes | — | `None` |
| `category_id` | `INTEGER` | yes | — | `None` |
| `unit_price` | `FLOAT` | yes | — | `None` |
| `total` | `FLOAT` | yes | — | `None` |
| `unit` | `VARCHAR(20)` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `source_material_id` | `INTEGER` | yes | — | `None` |
| `bag_weight_kg` | `FLOAT` | yes | — | `None` |

Foreign keys:
- `source_material_id` → `material.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `category_id` → `material_category.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE material (
	id INTEGER NOT NULL,
	code VARCHAR(50) NOT NULL,
	name VARCHAR(100) NOT NULL,
	name_ur VARCHAR(150),
	category_id INTEGER,
	unit_price FLOAT,
	total FLOAT,
	unit VARCHAR(20),
	is_active BOOLEAN,
	created_at DATETIME,
	source_material_id INTEGER,
	bag_weight_kg FLOAT,
	PRIMARY KEY (id),
	FOREIGN KEY(category_id) REFERENCES material_category (id),
	FOREIGN KEY(source_material_id) REFERENCES material (id)
);
```

### `material_category`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE material_category (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	is_active BOOLEAN,
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `material_return`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `return_type` | `VARCHAR(20)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `payment_id` | `INTEGER` | yes | — | `None` |
| `source_sale_id` | `INTEGER` | yes | — | `None` |
| `source_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `voided_with_sale` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `payment_id` → `payment.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE material_return (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	client_name VARCHAR(100),
	return_type VARCHAR(20),
	amount FLOAT,
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	date_posted DATETIME,
	note VARCHAR(500),
	payment_id INTEGER,
	source_sale_id INTEGER,
	source_bill_no VARCHAR(50),
	is_void BOOLEAN,
	voided_with_sale BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(payment_id) REFERENCES payment (id)
);
```

### `material_return_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `material_return_id` | `INTEGER` | no | — | `None` |
| `material_name` | `VARCHAR(100)` | yes | — | `None` |
| `qty` | `FLOAT` | yes | — | `None` |
| `unit_rate` | `FLOAT` | yes | — | `None` |
| `rent_rate` | `FLOAT` | yes | — | `None` |
| `price_at_time` | `FLOAT` | yes | — | `None` |
| `discount_reversed` | `FLOAT` | yes | — | `None` |

Foreign keys:
- `material_return_id` → `material_return.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE material_return_item (
	id INTEGER NOT NULL,
	material_return_id INTEGER NOT NULL,
	material_name VARCHAR(100),
	qty FLOAT,
	unit_rate FLOAT,
	rent_rate FLOAT,
	price_at_time FLOAT,
	discount_reversed FLOAT,
	PRIMARY KEY (id),
	FOREIGN KEY(material_return_id) REFERENCES material_return (id)
);
```

### `migration_history`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `filename` | `TEXT` | no | 1 | `None` |
| `applied_at` | `TEXT` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE migration_history (filename TEXT PRIMARY KEY, applied_at TEXT);
```

### `migration_mapping`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `template_type` | `VARCHAR(40)` | no | — | `None` |
| `legacy_reference` | `VARCHAR(150)` | no | — | `None` |
| `entity_type` | `VARCHAR(50)` | no | — | `None` |
| `entity_id` | `INTEGER` | no | — | `None` |
| `run_id` | `INTEGER` | no | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |

Foreign keys:
- `run_id` → `migration_run.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE migration_mapping (
	id INTEGER NOT NULL,
	template_type VARCHAR(40) NOT NULL,
	legacy_reference VARCHAR(150) NOT NULL,
	entity_type VARCHAR(50) NOT NULL,
	entity_id INTEGER NOT NULL,
	run_id INTEGER NOT NULL,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_migration_legacy_mapping UNIQUE (template_type, legacy_reference),
	FOREIGN KEY(run_id) REFERENCES migration_run (id)
);
```

### `migration_row`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `run_id` | `INTEGER` | no | — | `None` |
| `source_sheet` | `VARCHAR(80)` | no | — | `None` |
| `source_row` | `INTEGER` | no | — | `None` |
| `legacy_reference` | `VARCHAR(150)` | yes | — | `None` |
| `row_hash` | `VARCHAR(64)` | no | — | `None` |
| `status` | `VARCHAR(30)` | no | — | `None` |
| `entity_type` | `VARCHAR(50)` | yes | — | `None` |
| `new_entity_id` | `INTEGER` | yes | — | `None` |
| `data_json` | `TEXT` | no | — | `None` |
| `error_json` | `TEXT` | yes | — | `None` |
| `imported_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `run_id` → `migration_run.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE migration_row (
	id INTEGER NOT NULL,
	run_id INTEGER NOT NULL,
	source_sheet VARCHAR(80) NOT NULL,
	source_row INTEGER NOT NULL,
	legacy_reference VARCHAR(150),
	row_hash VARCHAR(64) NOT NULL,
	status VARCHAR(30) NOT NULL,
	entity_type VARCHAR(50),
	new_entity_id INTEGER,
	data_json TEXT NOT NULL,
	error_json TEXT,
	imported_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(run_id) REFERENCES migration_run (id)
);
```

### `migration_run`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `run_key` | `VARCHAR(36)` | no | — | `None` |
| `template_type` | `VARCHAR(40)` | no | — | `None` |
| `filename` | `VARCHAR(255)` | no | — | `None` |
| `source_hash` | `VARCHAR(64)` | no | — | `None` |
| `status` | `VARCHAR(30)` | no | — | `None` |
| `mode` | `VARCHAR(20)` | no | — | `None` |
| `summary_json` | `TEXT` | yes | — | `None` |
| `uploaded_by` | `VARCHAR(100)` | yes | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |
| `imported_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE migration_run (
	id INTEGER NOT NULL,
	run_key VARCHAR(36) NOT NULL,
	template_type VARCHAR(40) NOT NULL,
	filename VARCHAR(255) NOT NULL,
	source_hash VARCHAR(64) NOT NULL,
	status VARCHAR(30) NOT NULL,
	mode VARCHAR(20) NOT NULL,
	summary_json TEXT,
	uploaded_by VARCHAR(100),
	created_at DATETIME NOT NULL,
	imported_at DATETIME,
	PRIMARY KEY (id)
);
```

### `payment`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `client_id` | `INTEGER` | yes | — | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `amount_minor` | `BIGINT` | yes | — | `None` |
| `method` | `VARCHAR(50)` | yes | — | `None` |
| `payment_type` | `VARCHAR(30)` | yes | — | `None` |
| `source_type` | `VARCHAR(50)` | yes | — | `None` |
| `source_id` | `INTEGER` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `photo_path` | `VARCHAR(200)` | yes | — | `None` |
| `photo_url` | `VARCHAR(500)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `discount` | `FLOAT` | yes | — | `None` |
| `discount_minor` | `BIGINT` | yes | — | `None` |
| `discount_reason` | `VARCHAR(200)` | yes | — | `None` |
| `bank_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_no` | `VARCHAR(50)` | yes | — | `None` |
| `payment_account_id` | `INTEGER` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `idempotency_payload_hash` | `VARCHAR(64)` | yes | — | `None` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `payment_account_id` → `account.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `client_id` → `client.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE payment (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	client_id INTEGER,
	client_name VARCHAR(100),
	amount FLOAT,
	amount_minor BIGINT,
	method VARCHAR(50),
	payment_type VARCHAR(30),
	source_type VARCHAR(50),
	source_id INTEGER,
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	photo_path VARCHAR(200),
	photo_url VARCHAR(500),
	date_posted DATETIME,
	is_void BOOLEAN,
	note VARCHAR(500),
	discount FLOAT,
	discount_minor BIGINT,
	discount_reason VARCHAR(200),
	bank_name VARCHAR(100),
	account_name VARCHAR(100),
	account_no VARCHAR(50),
	payment_account_id INTEGER,
	idempotency_key VARCHAR(64),
	idempotency_payload_hash VARCHAR(64),
	revision INTEGER,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(client_id) REFERENCES client (id),
	FOREIGN KEY(payment_account_id) REFERENCES account (id)
);
```

### `payment_promise`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `party_name` | `VARCHAR(160)` | no | — | `None` |
| `party_type` | `VARCHAR(20)` | no | — | `None` |
| `amount` | `NUMERIC(16, 2)` | no | — | `None` |
| `due_at` | `DATETIME` | no | — | `None` |
| `note` | `VARCHAR(500)` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `created_at` | `DATETIME` | no | — | `None` |
| `created_by` | `VARCHAR(80)` | no | — | `None` |
| `completed_at` | `DATETIME` | yes | — | `None` |
| `completed_by` | `VARCHAR(80)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE payment_promise (
	id INTEGER NOT NULL,
	party_name VARCHAR(160) NOT NULL,
	party_type VARCHAR(20) NOT NULL,
	amount NUMERIC(16, 2) NOT NULL,
	due_at DATETIME NOT NULL,
	note VARCHAR(500) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at DATETIME NOT NULL,
	created_by VARCHAR(80) NOT NULL,
	completed_at DATETIME,
	completed_by VARCHAR(80),
	PRIMARY KEY (id)
);
```

### `payment_promise_event`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `promise_id` | `INTEGER` | no | — | `None` |
| `action` | `VARCHAR(30)` | no | — | `None` |
| `detail` | `VARCHAR(500)` | no | — | `None` |
| `by_user` | `VARCHAR(80)` | no | — | `None` |
| `at` | `DATETIME` | no | — | `None` |

Foreign keys:
- `promise_id` → `payment_promise.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE payment_promise_event (
	id INTEGER NOT NULL,
	promise_id INTEGER NOT NULL,
	action VARCHAR(30) NOT NULL,
	detail VARCHAR(500) NOT NULL,
	by_user VARCHAR(80) NOT NULL,
	at DATETIME NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(promise_id) REFERENCES payment_promise (id)
);
```

### `pending_bill`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `bill_kind` | `VARCHAR(10)` | yes | — | `None` |
| `nimbus_no` | `VARCHAR(50)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `reason` | `VARCHAR(200)` | yes | — | `None` |
| `photo_url` | `VARCHAR(200)` | yes | — | `None` |
| `photo_path` | `VARCHAR(200)` | yes | — | `None` |
| `is_paid` | `BOOLEAN` | yes | — | `None` |
| `is_cash` | `BOOLEAN` | yes | — | `None` |
| `is_manual` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `VARCHAR(50)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `risk_override` | `VARCHAR(20)` | yes | — | `None` |
| `source_module` | `VARCHAR(50)` | yes | — | `None` |
| `source_table` | `VARCHAR(50)` | yes | — | `None` |
| `source_id` | `INTEGER` | yes | — | `None` |
| `source_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `transaction_type` | `VARCHAR(50)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE pending_bill (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	client_code VARCHAR(50),
	client_name VARCHAR(100),
	bill_no VARCHAR(50),
	bill_kind VARCHAR(10),
	nimbus_no VARCHAR(50),
	amount FLOAT,
	reason VARCHAR(200),
	photo_url VARCHAR(200),
	photo_path VARCHAR(200),
	is_paid BOOLEAN,
	is_cash BOOLEAN,
	is_manual BOOLEAN,
	created_at VARCHAR(50),
	created_by VARCHAR(80),
	is_void BOOLEAN,
	note VARCHAR(500),
	risk_override VARCHAR(20),
	source_module VARCHAR(50),
	source_table VARCHAR(50),
	source_id INTEGER,
	source_bill_no VARCHAR(50),
	transaction_type VARCHAR(50),
	PRIMARY KEY (id)
);
```

### `recon_basket`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `inv_date` | `DATE` | yes | — | `None` |
| `inv_client` | `VARCHAR(100)` | yes | — | `None` |
| `fin_client` | `VARCHAR(100)` | yes | — | `None` |
| `inv_material` | `VARCHAR(100)` | yes | — | `None` |
| `inv_qty` | `FLOAT` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `match_score` | `INTEGER` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE recon_basket (
	id INTEGER NOT NULL,
	bill_no VARCHAR(50),
	inv_date DATE,
	inv_client VARCHAR(100),
	fin_client VARCHAR(100),
	inv_material VARCHAR(100),
	inv_qty FLOAT,
	status VARCHAR(20),
	match_score INTEGER,
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `root_backup_email_history`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `trigger_type` | `VARCHAR(30)` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `recipient_emails` | `VARCHAR(1000)` | yes | — | `None` |
| `subject` | `VARCHAR(300)` | yes | — | `None` |
| `attachment_name` | `VARCHAR(255)` | yes | — | `None` |
| `attachment_size_kb` | `INTEGER` | yes | — | `None` |
| `backup_path` | `VARCHAR(1000)` | yes | — | `None` |
| `message` | `VARCHAR(1000)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE root_backup_email_history (
	id INTEGER NOT NULL,
	trigger_type VARCHAR(30) NOT NULL,
	status VARCHAR(20) NOT NULL,
	recipient_emails VARCHAR(1000),
	subject VARCHAR(300),
	attachment_name VARCHAR(255),
	attachment_size_kb INTEGER,
	backup_path VARCHAR(1000),
	message VARCHAR(1000),
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `root_backup_settings`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `enabled` | `BOOLEAN` | no | — | `None` |
| `frequency` | `VARCHAR(20)` | no | — | `None` |
| `recipient_emails` | `VARCHAR(1000)` | yes | — | `None` |
| `include_full_raw_xlsx` | `BOOLEAN` | no | — | `None` |
| `include_sqlite_db` | `BOOLEAN` | no | — | `None` |
| `subject_prefix` | `VARCHAR(120)` | no | — | `None` |
| `keep_history_count` | `INTEGER` | no | — | `None` |
| `last_sent_at` | `DATETIME` | yes | — | `None` |
| `last_status` | `VARCHAR(20)` | yes | — | `None` |
| `last_message` | `VARCHAR(500)` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE root_backup_settings (
	id INTEGER NOT NULL,
	enabled BOOLEAN NOT NULL,
	frequency VARCHAR(20) NOT NULL,
	recipient_emails VARCHAR(1000),
	include_full_raw_xlsx BOOLEAN NOT NULL,
	include_sqlite_db BOOLEAN NOT NULL,
	subject_prefix VARCHAR(120) NOT NULL,
	keep_history_count INTEGER NOT NULL,
	last_sent_at DATETIME,
	last_status VARCHAR(20),
	last_message VARCHAR(500),
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `root_recovery_code`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `username` | `VARCHAR(80)` | no | — | `None` |
| `code_hash` | `VARCHAR(255)` | no | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `used_at` | `DATETIME` | yes | — | `None` |
| `generated_by` | `VARCHAR(80)` | yes | — | `None` |
| `note` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE root_recovery_code (
	id INTEGER NOT NULL,
	username VARCHAR(80) NOT NULL,
	code_hash VARCHAR(255) NOT NULL,
	created_at DATETIME,
	used_at DATETIME,
	generated_by VARCHAR(80),
	note VARCHAR(300),
	PRIMARY KEY (id)
);
```

### `sale_delivery_persons`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `sale_id` | `INTEGER` | no | — | `None` |
| `delivery_person_id` | `INTEGER` | no | — | `None` |
| `bags_delivered` | `FLOAT` | yes | — | `None` |
| `rent_amount` | `FLOAT` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `delivery_person_id` → `delivery_person.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `sale_id` → `direct_sale.id` (group 1, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE sale_delivery_persons (
	id INTEGER NOT NULL,
	sale_id INTEGER NOT NULL,
	delivery_person_id INTEGER NOT NULL,
	bags_delivered FLOAT,
	rent_amount FLOAT,
	created_at DATETIME,
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(sale_id) REFERENCES direct_sale (id),
	FOREIGN KEY(delivery_person_id) REFERENCES delivery_person (id)
);
```

### `schema_version`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `version` | `INTEGER` | yes | — | `None` |
| `applied_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE schema_version (
	id INTEGER NOT NULL,
	version INTEGER,
	applied_at DATETIME,
	PRIMARY KEY (id)
);
```

### `service`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `code` | `VARCHAR(50)` | no | — | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `unit` | `VARCHAR(20)` | yes | — | `None` |
| `unit_price` | `FLOAT` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `converted_from_material_id` | `INTEGER` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE service (
	id INTEGER NOT NULL,
	code VARCHAR(50) NOT NULL,
	name VARCHAR(100) NOT NULL,
	unit VARCHAR(20),
	unit_price FLOAT,
	is_active BOOLEAN,
	created_at DATETIME,
	converted_from_material_id INTEGER,
	PRIMARY KEY (id)
);
```

### `settings`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `currency` | `VARCHAR(10)` | yes | — | `None` |
| `company_name` | `VARCHAR(100)` | yes | — | `None` |
| `company_address` | `VARCHAR(200)` | yes | — | `None` |
| `company_phone` | `VARCHAR(50)` | yes | — | `None` |
| `proprietor_name_ur` | `VARCHAR(120)` | yes | — | `None` |
| `company_note_ur` | `VARCHAR(500)` | yes | — | `None` |
| `company_email` | `VARCHAR(100)` | yes | — | `None` |
| `tax_rate` | `FLOAT` | yes | — | `None` |
| `invoice_prefix` | `VARCHAR(10)` | yes | — | `None` |
| `bill_prefix` | `VARCHAR(10)` | yes | — | `None` |
| `ui_theme` | `VARCHAR(20)` | yes | — | `None` |
| `allow_global_negative_stock` | `BOOLEAN` | no | — | `None` |
| `google_client_id` | `VARCHAR(500)` | yes | — | `None` |
| `google_client_secret` | `VARCHAR(500)` | yes | — | `None` |
| `google_refresh_token` | `VARCHAR(1000)` | yes | — | `None` |
| `google_access_token` | `VARCHAR(1000)` | yes | — | `None` |
| `google_token_expiry` | `VARCHAR(50)` | yes | — | `None` |
| `google_sender_email` | `VARCHAR(200)` | yes | — | `None` |
| `recon_less_account_id` | `INTEGER` | yes | — | `None` |
| `recon_excess_account_id` | `INTEGER` | yes | — | `None` |
| `public_base_url` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE settings (
	id INTEGER NOT NULL,
	currency VARCHAR(10),
	company_name VARCHAR(100),
	company_address VARCHAR(200),
	company_phone VARCHAR(50),
	proprietor_name_ur VARCHAR(120),
	company_note_ur VARCHAR(500),
	company_email VARCHAR(100),
	tax_rate FLOAT,
	invoice_prefix VARCHAR(10),
	bill_prefix VARCHAR(10),
	ui_theme VARCHAR(20),
	allow_global_negative_stock BOOLEAN NOT NULL,
	google_client_id VARCHAR(500),
	google_client_secret VARCHAR(500),
	google_refresh_token VARCHAR(1000),
	google_access_token VARCHAR(1000),
	google_token_expiry VARCHAR(50),
	google_sender_email VARCHAR(200),
	recon_less_account_id INTEGER,
	recon_excess_account_id INTEGER,
	public_base_url VARCHAR(300),
	PRIMARY KEY (id)
);
```

### `sidebar_category`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `key` | `VARCHAR(60)` | no | — | `None` |
| `name` | `VARCHAR(120)` | no | — | `None` |
| `icon` | `VARCHAR(80)` | no | — | `None` |
| `sort_order` | `INTEGER` | no | — | `None` |
| `is_active` | `BOOLEAN` | no | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE sidebar_category (
	id INTEGER NOT NULL,
	"key" VARCHAR(60) NOT NULL,
	name VARCHAR(120) NOT NULL,
	icon VARCHAR(80) NOT NULL,
	sort_order INTEGER NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `sidebar_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `key` | `VARCHAR(80)` | no | — | `None` |
| `category_key` | `VARCHAR(60)` | yes | — | `None` |
| `sort_order` | `INTEGER` | no | — | `None` |
| `is_hidden` | `BOOLEAN` | no | — | `None` |
| `label` | `VARCHAR(120)` | yes | — | `None` |
| `icon` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE sidebar_item (
	id INTEGER NOT NULL,
	"key" VARCHAR(80) NOT NULL,
	category_key VARCHAR(60),
	sort_order INTEGER NOT NULL,
	is_hidden BOOLEAN NOT NULL,
	label VARCHAR(120),
	icon VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `staff_email`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `email` | `VARCHAR(200)` | no | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE staff_email (
	id INTEGER NOT NULL,
	email VARCHAR(200) NOT NULL,
	is_active BOOLEAN,
	created_at DATETIME,
	PRIMARY KEY (id),
	UNIQUE (email)
);
```

### `stock_adjustment`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `reference` | `VARCHAR(50)` | no | — | `None` |
| `adjustment_date` | `VARCHAR(20)` | no | — | `None` |
| `adjustment_time` | `VARCHAR(20)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `material` | `VARCHAR(100)` | no | — | `None` |
| `direction` | `VARCHAR(10)` | no | — | `None` |
| `qty` | `FLOAT` | no | — | `None` |
| `system_qty` | `FLOAT` | yes | — | `None` |
| `physical_qty` | `FLOAT` | yes | — | `None` |
| `diff_qty` | `FLOAT` | no | — | `None` |
| `reason` | `VARCHAR(80)` | no | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `unit_cost` | `FLOAT` | yes | — | `None` |
| `total_value` | `FLOAT` | yes | — | `None` |
| `cost_source` | `VARCHAR(200)` | yes | — | `None` |
| `source` | `VARCHAR(40)` | yes | — | `None` |
| `conversion_reference` | `VARCHAR(50)` | yes | — | `None` |
| `entry_id` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `void_reason` | `VARCHAR(300)` | yes | — | `None` |
| `voided_by` | `VARCHAR(80)` | yes | — | `None` |
| `voided_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `entry_id` → `entry.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE stock_adjustment (
	id INTEGER NOT NULL,
	reference VARCHAR(50) NOT NULL,
	adjustment_date VARCHAR(20) NOT NULL,
	adjustment_time VARCHAR(20),
	date_posted DATETIME,
	material VARCHAR(100) NOT NULL,
	direction VARCHAR(10) NOT NULL,
	qty FLOAT NOT NULL,
	system_qty FLOAT,
	physical_qty FLOAT,
	diff_qty FLOAT NOT NULL,
	reason VARCHAR(80) NOT NULL,
	note VARCHAR(500),
	unit_cost FLOAT,
	total_value FLOAT,
	cost_source VARCHAR(200),
	source VARCHAR(40),
	conversion_reference VARCHAR(50),
	entry_id INTEGER,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	is_void BOOLEAN,
	void_reason VARCHAR(300),
	voided_by VARCHAR(80),
	voided_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(entry_id) REFERENCES entry (id)
);
```

### `supplier`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `transferred_to_id` | `INTEGER` | yes | — | `None` |
| `phone` | `VARCHAR(20)` | yes | — | `None` |
| `address` | `VARCHAR(200)` | yes | — | `None` |
| `opening_balance` | `FLOAT` | yes | — | `None` |
| `opening_balance_date` | `DATETIME` | yes | — | `None` |
| `is_active` | `BOOLEAN` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- `transferred_to_id` → `supplier.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE supplier (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	transferred_to_id INTEGER,
	phone VARCHAR(20),
	address VARCHAR(200),
	opening_balance FLOAT,
	opening_balance_date DATETIME,
	is_active BOOLEAN,
	created_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(transferred_to_id) REFERENCES supplier (id)
);
```

### `supplier_payment`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `entry_seq` | `INTEGER` | yes | — | `None` |
| `id` | `INTEGER` | no | 1 | `None` |
| `supplier_id` | `INTEGER` | no | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `amount_minor` | `BIGINT` | yes | — | `None` |
| `method` | `VARCHAR(50)` | yes | — | `None` |
| `payment_type` | `VARCHAR(30)` | yes | — | `None` |
| `source_type` | `VARCHAR(50)` | yes | — | `None` |
| `source_id` | `INTEGER` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |
| `bank_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_name` | `VARCHAR(100)` | yes | — | `None` |
| `account_no` | `VARCHAR(50)` | yes | — | `None` |
| `payment_account_id` | `INTEGER` | yes | — | `None` |
| `manual_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `auto_bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `idempotency_key` | `VARCHAR(64)` | yes | — | `None` |
| `idempotency_payload_hash` | `VARCHAR(64)` | yes | — | `None` |
| `revision` | `INTEGER` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `grn_id` | `INTEGER` | yes | — | `None` |
| `grn_charge_id` | `INTEGER` | yes | — | `None` |
| `recipient_type` | `VARCHAR(30)` | yes | — | `None` |
| `recipient_party_id` | `INTEGER` | yes | — | `None` |
| `recipient_name` | `VARCHAR(160)` | yes | — | `None` |
| `payment_kind` | `VARCHAR(30)` | yes | — | `None` |
| `cash_posted` | `BOOLEAN` | yes | — | `None` |
| `reference` | `VARCHAR(80)` | yes | — | `None` |

Foreign keys:
- `recipient_party_id` → `cash_flow_party.id` (group 0, position 0, update NO ACTION, delete NO ACTION)
- `grn_charge_id` → `grn_charge.id` (group 1, position 0, update NO ACTION, delete NO ACTION)
- `grn_id` → `grn.id` (group 2, position 0, update NO ACTION, delete NO ACTION)
- `payment_account_id` → `account.id` (group 3, position 0, update NO ACTION, delete NO ACTION)
- `supplier_id` → `supplier.id` (group 4, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE supplier_payment (
	entry_seq INTEGER,
	id INTEGER NOT NULL,
	supplier_id INTEGER NOT NULL,
	amount FLOAT,
	amount_minor BIGINT,
	method VARCHAR(50),
	payment_type VARCHAR(30),
	source_type VARCHAR(50),
	source_id INTEGER,
	date_posted DATETIME,
	note VARCHAR(500),
	is_void BOOLEAN,
	bank_name VARCHAR(100),
	account_name VARCHAR(100),
	account_no VARCHAR(50),
	payment_account_id INTEGER,
	manual_bill_no VARCHAR(50),
	auto_bill_no VARCHAR(50),
	idempotency_key VARCHAR(64),
	idempotency_payload_hash VARCHAR(64),
	revision INTEGER,
	created_by VARCHAR(80),
	updated_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	grn_id INTEGER,
	grn_charge_id INTEGER,
	recipient_type VARCHAR(30),
	recipient_party_id INTEGER,
	recipient_name VARCHAR(160),
	payment_kind VARCHAR(30),
	cash_posted BOOLEAN,
	reference VARCHAR(80),
	PRIMARY KEY (id),
	FOREIGN KEY(supplier_id) REFERENCES supplier (id),
	FOREIGN KEY(payment_account_id) REFERENCES account (id),
	FOREIGN KEY(grn_id) REFERENCES grn (id),
	FOREIGN KEY(grn_charge_id) REFERENCES grn_charge (id),
	FOREIGN KEY(recipient_party_id) REFERENCES cash_flow_party (id)
);
```

### `system_lock`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `name` | `VARCHAR(100)` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `owner` | `VARCHAR(100)` | yes | — | `None` |
| `acquired_at` | `DATETIME` | yes | — | `None` |
| `ttl_seconds` | `INTEGER` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE system_lock (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	status VARCHAR(20) NOT NULL,
	owner VARCHAR(100),
	acquired_at DATETIME,
	ttl_seconds INTEGER,
	note VARCHAR(500),
	PRIMARY KEY (id)
);
```

### `tasker_cleanup_log`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `task_id` | `INTEGER` | no | — | `None` |
| `task_no` | `VARCHAR(20)` | no | — | `None` |
| `client_name` | `VARCHAR(160)` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `items_count` | `INTEGER` | no | — | `None` |
| `mode` | `VARCHAR(20)` | no | — | `None` |
| `deleted_by` | `VARCHAR(80)` | yes | — | `None` |
| `deleted_at` | `DATETIME` | yes | — | `None` |
| `reason` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE tasker_cleanup_log (
	id INTEGER NOT NULL,
	task_id INTEGER NOT NULL,
	task_no VARCHAR(20) NOT NULL,
	client_name VARCHAR(160),
	status VARCHAR(20),
	items_count INTEGER NOT NULL,
	mode VARCHAR(20) NOT NULL,
	deleted_by VARCHAR(80),
	deleted_at DATETIME,
	reason VARCHAR(300),
	PRIMARY KEY (id)
);
```

### `tasker_deadline_reset`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `task_id` | `INTEGER` | no | — | `None` |
| `kind` | `VARCHAR(10)` | no | — | `None` |
| `old_deadline` | `DATETIME` | yes | — | `None` |
| `new_deadline` | `DATETIME` | yes | — | `None` |
| `by_user` | `VARCHAR(80)` | yes | — | `None` |
| `at` | `DATETIME` | yes | — | `None` |
| `reason` | `VARCHAR(200)` | yes | — | `None` |

Foreign keys:
- `task_id` → `tasker_task.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE tasker_deadline_reset (
	id INTEGER NOT NULL,
	task_id INTEGER NOT NULL,
	kind VARCHAR(10) NOT NULL,
	old_deadline DATETIME,
	new_deadline DATETIME,
	by_user VARCHAR(80),
	at DATETIME,
	reason VARCHAR(200),
	PRIMARY KEY (id),
	FOREIGN KEY(task_id) REFERENCES tasker_task (id)
);
```

### `tasker_event`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `task_id` | `INTEGER` | no | — | `None` |
| `event` | `VARCHAR(30)` | no | — | `None` |
| `by_user` | `VARCHAR(80)` | yes | — | `None` |
| `at` | `DATETIME` | yes | — | `None` |
| `detail` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- `task_id` → `tasker_task.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE tasker_event (
	id INTEGER NOT NULL,
	task_id INTEGER NOT NULL,
	event VARCHAR(30) NOT NULL,
	by_user VARCHAR(80),
	at DATETIME,
	detail VARCHAR(300),
	PRIMARY KEY (id),
	FOREIGN KEY(task_id) REFERENCES tasker_task (id)
);
```

### `tasker_item`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `task_id` | `INTEGER` | no | — | `None` |
| `line_no` | `INTEGER` | no | — | `None` |
| `material_ref_id` | `INTEGER` | yes | — | `None` |
| `material_code` | `VARCHAR(50)` | yes | — | `None` |
| `material_name` | `VARCHAR(160)` | no | — | `None` |
| `qty` | `FLOAT` | no | — | `None` |
| `unit` | `VARCHAR(20)` | yes | — | `None` |
| `warranty` | `VARCHAR(80)` | yes | — | `None` |
| `note` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- `task_id` → `tasker_task.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE tasker_item (
	id INTEGER NOT NULL,
	task_id INTEGER NOT NULL,
	line_no INTEGER NOT NULL,
	material_ref_id INTEGER,
	material_code VARCHAR(50),
	material_name VARCHAR(160) NOT NULL,
	qty FLOAT NOT NULL,
	unit VARCHAR(20),
	warranty VARCHAR(80),
	note VARCHAR(300),
	PRIMARY KEY (id),
	FOREIGN KEY(task_id) REFERENCES tasker_task (id)
);
```

### `tasker_setting`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `auto_clean_enabled` | `BOOLEAN` | no | — | `None` |
| `auto_clean_days` | `INTEGER` | no | — | `None` |
| `auto_clean_include_cancelled` | `BOOLEAN` | no | — | `None` |
| `updated_by` | `VARCHAR(80)` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE tasker_setting (
	id INTEGER NOT NULL,
	auto_clean_enabled BOOLEAN NOT NULL,
	auto_clean_days INTEGER NOT NULL,
	auto_clean_include_cancelled BOOLEAN NOT NULL,
	updated_by VARCHAR(80),
	updated_at DATETIME,
	PRIMARY KEY (id)
);
```

### `tasker_task`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `task_no` | `VARCHAR(20)` | no | — | `None` |
| `client_ref_id` | `INTEGER` | yes | — | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_name` | `VARCHAR(160)` | no | — | `None` |
| `status` | `VARCHAR(20)` | no | — | `None` |
| `status_before_cancel` | `VARCHAR(20)` | yes | — | `None` |
| `note_deadline_at` | `DATETIME` | yes | — | `None` |
| `delivery_deadline_at` | `DATETIME` | yes | — | `None` |
| `noted_by` | `VARCHAR(80)` | yes | — | `None` |
| `noted_at` | `DATETIME` | yes | — | `None` |
| `loaded_by` | `VARCHAR(80)` | yes | — | `None` |
| `loaded_at` | `DATETIME` | yes | — | `None` |
| `dispatched_by` | `VARCHAR(80)` | yes | — | `None` |
| `dispatched_at` | `DATETIME` | yes | — | `None` |
| `delivered_by` | `VARCHAR(80)` | yes | — | `None` |
| `delivered_at` | `DATETIME` | yes | — | `None` |
| `delivered_note` | `VARCHAR(300)` | yes | — | `None` |
| `note_alarm_on` | `BOOLEAN` | no | — | `None` |
| `delivery_alarm_on` | `BOOLEAN` | no | — | `None` |
| `note_overdue_since` | `DATETIME` | yes | — | `None` |
| `delivery_overdue_since` | `DATETIME` | yes | — | `None` |
| `deadline_reset_count` | `INTEGER` | no | — | `None` |
| `task_note` | `VARCHAR(500)` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `updated_at` | `DATETIME` | yes | — | `None` |
| `cancelled_by` | `VARCHAR(80)` | yes | — | `None` |
| `cancelled_at` | `DATETIME` | yes | — | `None` |
| `cancel_reason` | `VARCHAR(300)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE tasker_task (
	id INTEGER NOT NULL,
	task_no VARCHAR(20) NOT NULL,
	client_ref_id INTEGER,
	client_code VARCHAR(50),
	client_name VARCHAR(160) NOT NULL,
	status VARCHAR(20) NOT NULL,
	status_before_cancel VARCHAR(20),
	note_deadline_at DATETIME,
	delivery_deadline_at DATETIME,
	noted_by VARCHAR(80),
	noted_at DATETIME,
	loaded_by VARCHAR(80),
	loaded_at DATETIME,
	dispatched_by VARCHAR(80),
	dispatched_at DATETIME,
	delivered_by VARCHAR(80),
	delivered_at DATETIME,
	delivered_note VARCHAR(300),
	note_alarm_on BOOLEAN NOT NULL,
	delivery_alarm_on BOOLEAN NOT NULL,
	note_overdue_since DATETIME,
	delivery_overdue_since DATETIME,
	deadline_reset_count INTEGER NOT NULL,
	task_note VARCHAR(500),
	created_by VARCHAR(80),
	created_at DATETIME,
	updated_at DATETIME,
	cancelled_by VARCHAR(80),
	cancelled_at DATETIME,
	cancel_reason VARCHAR(300),
	PRIMARY KEY (id)
);
```

### `tenant_wipe_backup_history`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `tenant_name` | `VARCHAR(120)` | yes | — | `None` |
| `performed_by` | `VARCHAR(80)` | yes | — | `None` |
| `targets` | `VARCHAR(1000)` | yes | — | `None` |
| `backup_filename` | `VARCHAR(255)` | yes | — | `None` |
| `backup_path` | `VARCHAR(1000)` | yes | — | `None` |
| `wipe_status` | `VARCHAR(20)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE tenant_wipe_backup_history (
	id INTEGER NOT NULL,
	tenant_name VARCHAR(120),
	performed_by VARCHAR(80),
	targets VARCHAR(1000),
	backup_filename VARCHAR(255),
	backup_path VARCHAR(1000),
	wipe_status VARCHAR(20),
	note VARCHAR(500),
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `terms_and_conditions`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `title` | `VARCHAR(120)` | no | — | `None` |
| `content_ur` | `TEXT` | no | — | `None` |
| `is_active` | `BOOLEAN` | no | — | `None` |
| `sort_order` | `INTEGER` | no | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE terms_and_conditions (
	id INTEGER NOT NULL,
	title VARCHAR(120) NOT NULL,
	content_ur TEXT NOT NULL,
	is_active BOOLEAN NOT NULL,
	sort_order INTEGER NOT NULL,
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `user`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `username` | `VARCHAR(80)` | no | — | `None` |
| `password_hash` | `VARCHAR(200)` | yes | — | `None` |
| `password_plain` | `VARCHAR(200)` | yes | — | `None` |
| `role` | `VARCHAR(20)` | yes | — | `None` |
| `status` | `VARCHAR(20)` | yes | — | `None` |
| `can_view_stock` | `BOOLEAN` | yes | — | `None` |
| `can_view_daily` | `BOOLEAN` | yes | — | `None` |
| `can_view_history` | `BOOLEAN` | yes | — | `None` |
| `can_import_export` | `BOOLEAN` | yes | — | `None` |
| `can_manage_directory` | `BOOLEAN` | yes | — | `None` |
| `can_view_dashboard` | `BOOLEAN` | yes | — | `None` |
| `can_manage_grn` | `BOOLEAN` | yes | — | `None` |
| `can_manage_bookings` | `BOOLEAN` | yes | — | `None` |
| `can_manage_payments` | `BOOLEAN` | yes | — | `None` |
| `can_manage_sales` | `BOOLEAN` | yes | — | `None` |
| `can_view_delivery_rent` | `BOOLEAN` | yes | — | `None` |
| `can_manage_pending_bills` | `BOOLEAN` | yes | — | `None` |
| `can_view_reports` | `BOOLEAN` | yes | — | `None` |
| `can_manage_notifications` | `BOOLEAN` | yes | — | `None` |
| `can_view_client_ledger` | `BOOLEAN` | yes | — | `None` |
| `can_view_supplier_ledger` | `BOOLEAN` | yes | — | `None` |
| `can_view_decision_ledger` | `BOOLEAN` | yes | — | `None` |
| `can_manage_clients` | `BOOLEAN` | yes | — | `None` |
| `can_manage_suppliers` | `BOOLEAN` | yes | — | `None` |
| `can_manage_materials` | `BOOLEAN` | yes | — | `None` |
| `can_manage_delivery_persons` | `BOOLEAN` | yes | — | `None` |
| `can_access_settings` | `BOOLEAN` | yes | — | `None` |
| `can_manage_accounts` | `BOOLEAN` | yes | — | `None` |
| `can_view_cash_flow` | `BOOLEAN` | yes | — | `None` |
| `restrict_backdated_edit` | `BOOLEAN` | yes | — | `None` |
| `access_mode` | `VARCHAR(20)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE user (
	id INTEGER NOT NULL,
	username VARCHAR(80) NOT NULL,
	password_hash VARCHAR(200),
	password_plain VARCHAR(200),
	role VARCHAR(20),
	status VARCHAR(20),
	can_view_stock BOOLEAN,
	can_view_daily BOOLEAN,
	can_view_history BOOLEAN,
	can_import_export BOOLEAN,
	can_manage_directory BOOLEAN,
	can_view_dashboard BOOLEAN,
	can_manage_grn BOOLEAN,
	can_manage_bookings BOOLEAN,
	can_manage_payments BOOLEAN,
	can_manage_sales BOOLEAN,
	can_view_delivery_rent BOOLEAN,
	can_manage_pending_bills BOOLEAN,
	can_view_reports BOOLEAN,
	can_manage_notifications BOOLEAN,
	can_view_client_ledger BOOLEAN,
	can_view_supplier_ledger BOOLEAN,
	can_view_decision_ledger BOOLEAN,
	can_manage_clients BOOLEAN,
	can_manage_suppliers BOOLEAN,
	can_manage_materials BOOLEAN,
	can_manage_delivery_persons BOOLEAN,
	can_access_settings BOOLEAN,
	can_manage_accounts BOOLEAN,
	can_view_cash_flow BOOLEAN,
	restrict_backdated_edit BOOLEAN,
	access_mode VARCHAR(20),
	created_at DATETIME,
	PRIMARY KEY (id)
);
```

### `user_login_session`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `sid` | `VARCHAR(40)` | no | — | `None` |
| `user_id` | `INTEGER` | no | — | `None` |
| `username` | `VARCHAR(80)` | yes | — | `None` |
| `role` | `VARCHAR(20)` | yes | — | `None` |
| `ip` | `VARCHAR(80)` | yes | — | `None` |
| `user_agent` | `VARCHAR(300)` | yes | — | `None` |
| `created_at` | `DATETIME` | yes | — | `None` |
| `last_seen_at` | `DATETIME` | yes | — | `None` |
| `ended_at` | `DATETIME` | yes | — | `None` |
| `last_active_at` | `DATETIME` | yes | — | `None` |
| `activity_state` | `VARCHAR(20)` | yes | — | `None` |

Foreign keys:
- None declared

SQLite DDL:
```sql
CREATE TABLE user_login_session (
	id INTEGER NOT NULL,
	sid VARCHAR(40) NOT NULL,
	user_id INTEGER NOT NULL,
	username VARCHAR(80),
	role VARCHAR(20),
	ip VARCHAR(80),
	user_agent VARCHAR(300),
	created_at DATETIME,
	last_seen_at DATETIME,
	ended_at DATETIME, last_active_at DATETIME, activity_state VARCHAR(20),
	PRIMARY KEY (id)
);
```

### `waive_off`

| Column | SQLite type | Nullable | PK order | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | no | 1 | `None` |
| `payment_id` | `INTEGER` | yes | — | `None` |
| `client_code` | `VARCHAR(50)` | yes | — | `None` |
| `client_name` | `VARCHAR(100)` | yes | — | `None` |
| `bill_no` | `VARCHAR(50)` | yes | — | `None` |
| `amount` | `FLOAT` | yes | — | `None` |
| `reason` | `VARCHAR(300)` | yes | — | `None` |
| `date_posted` | `DATETIME` | yes | — | `None` |
| `created_by` | `VARCHAR(80)` | yes | — | `None` |
| `note` | `VARCHAR(500)` | yes | — | `None` |
| `is_void` | `BOOLEAN` | yes | — | `None` |

Foreign keys:
- `payment_id` → `payment.id` (group 0, position 0, update NO ACTION, delete NO ACTION)

SQLite DDL:
```sql
CREATE TABLE waive_off (
	id INTEGER NOT NULL,
	payment_id INTEGER,
	client_code VARCHAR(50),
	client_name VARCHAR(100),
	bill_no VARCHAR(50),
	amount FLOAT,
	reason VARCHAR(300),
	date_posted DATETIME,
	created_by VARCHAR(80),
	note VARCHAR(500),
	is_void BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(payment_id) REFERENCES payment (id)
);
```

## Source locations

### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/autofix_check.py`
- `<module/class>`: 19 (commit()); 20 (.query)
- `snap`: 22 (connect()); 23 (SQL-like string); 23 (execute()); 24 (SQL-like string); 24 (execute()); 25 (SQL-like string); 25 (execute()); 26 (SQL-like string); 26 (execute()); 27 (SQL-like string); 27 (execute())
### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/delete_seq.py`
- `<module/class>`: 1 (SQL-like string); 19 (commit()); 20 (.query); 38 (SQL-like string); 58 (SQL-like string); 74 (connect()); 75 (SQL-like string); 75 (execute())
- `lastid`: 34 (SQL-like string); 34 (connect()); 34 (execute())
- `st`: 22 (connect()); 23 (SQL-like string); 23 (execute()); 24 (SQL-like string); 24 (execute()); 25 (SQL-like string); 25 (execute()); 26 (SQL-like string); 26 (execute()); 27 (SQL-like string); 27 (execute()); 28 (SQL-like string); 28 (execute()); 29 (SQL-like string); 29 (execute())
### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/delete_suite.py`
- `<module/class>`: 1 (SQL-like string); 19 (commit()); 20 (.query); 53 (SQL-like string); 104 (SQL-like string)
- `lastid`: 50 (connect()); 51 (SQL-like string); 51 (execute())
- `snap`: 26 (connect()); 29 (SQL-like string); 29 (execute()); 31 (SQL-like string); 31 (execute()); 32 (SQL-like string); 32 (execute()); 33 (SQL-like string); 33 (execute())
### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/deltest.py`
- `<module/class>`: 1 (SQL-like string); 19 (commit()); 20 (.query); 49 (SQL-like string); 64 (connect()); 65 (SQL-like string); 65 (execute()); 68 (SQL-like string)
- `snap`: 26 (connect()); 30 (SQL-like string); 30 (execute()); 34 (SQL-like string); 34 (execute()); 35 (SQL-like string); 35 (execute()); 36 (SQL-like string); 36 (execute())
### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/deltest2.py`
- `<module/class>`: 1 (SQL-like string); 18 (commit()); 19 (.query); 39 (SQL-like string); 49 (connect()); 50 (SQL-like string); 50 (execute()); 52 (SQL-like string); 52 (execute()); 53 (SQL-like string); 53 (execute()); 54 (SQL-like string); 54 (execute()); 58 (SQL-like string)
- `snap`: 24 (connect()); 27 (SQL-like string); 27 (execute()); 29 (SQL-like string); 29 (execute()); 30 (SQL-like string); 30 (execute())
### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/deltest3.py`
- `<module/class>`: 1 (SQL-like string); 19 (commit()); 20 (.query); 35 (SQL-like string); 45 (SQL-like string); 47 (SQL-like string); 49 (SQL-like string); 50 (SQL-like string); 51 (SQL-like string); 55 (SQL-like string); 68 (SQL-like string); 70 (SQL-like string); 74 (SQL-like string); 75 (SQL-like string)
- `q`: 22 (connect()); 22 (execute())
- `state`: 25 (SQL-like string); 26 (SQL-like string); 27 (SQL-like string); 28 (SQL-like string); 29 (SQL-like string); 30 (SQL-like string)
### `APPLICATION_AUDIT/STRESS_TEST/DELETE_TESTS/deltest4.py`
- `<module/class>`: 1 (SQL-like string); 19 (commit()); 20 (.query); 32 (SQL-like string); 45 (SQL-like string); 53 (SQL-like string); 54 (SQL-like string)
- `q`: 22 (connect()); 22 (execute())
- `st`: 24 (SQL-like string); 25 (SQL-like string); 26 (SQL-like string)
### `APPLICATION_AUDIT/STRESS_TEST/run_all_tests.py`
- `last_id`: 185 (SQL-like string)
- `main`: 783 (join()); 823 (join())
- `open_amount`: 393 (SQL-like string)
- `ro`: 124 (connect())
- `scalar`: 130 (execute())
- `section_accounting`: 555 (join()); 585 (SQL-like string); 586 (SQL-like string); 587 (SQL-like string); 591 (SQL-like string); 594 (SQL-like string); 601 (SQL-like string); 604 (SQL-like string); 610 (SQL-like string); 614 (SQL-like string); 616 (SQL-like string); 617 (SQL-like string); 625 (SQL-like string)
- `section_advance`: 438 (SQL-like string); 439 (SQL-like string); 440 (join()); 499 (SQL-like string); 500 (SQL-like string)
- `section_autofix`: 506 (join())
- `section_delete`: 245 (SQL-like string); 246 (SQL-like string); 247 (SQL-like string); 247 (join()); 332 (SQL-like string); 334 (SQL-like string); 336 (SQL-like string); 338 (SQL-like string); 340 (SQL-like string); 356 (SQL-like string); 362 (SQL-like string)
- `section_integrity`: 192 (join()); 202 (SQL-like string); 203 (SQL-like string); 204 (SQL-like string); 205 (SQL-like string); 208 (SQL-like string); 215 (SQL-like string); 224 (join()); 231 (join())
- `section_legacy`: 768 (join())
- `section_reopen`: 369 (join()); 424 (SQL-like string); 427 (execute()); 428 (SQL-like string)
- `section_reports`: 716 (join()); 725 (SQL-like string); 748 (join())
- `section_volume`: 632 (join()); 695 (SQL-like string); 696 (SQL-like string); 697 (SQL-like string); 698 (SQL-like string); 703 (SQL-like string); 706 (SQL-like string); 707 (SQL-like string); 708 (SQL-like string)
- `seed_base`: 160 (commit()); 162 (.query); 163 (.query); 164 (.query)
- `sig`: 530 (SQL-like string); 530 (execute()); 531 (execute()); 532 (SQL-like string); 534 (SQL-like string); 534 (execute()); 535 (SQL-like string); 535 (execute()); 536 (SQL-like string); 536 (execute())
- `snapshot`: 266 (SQL-like string); 266 (execute()); 270 (SQL-like string); 270 (execute()); 272 (SQL-like string); 272 (execute()); 273 (execute()); 274 (SQL-like string)
- `state`: 448 (execute()); 449 (SQL-like string); 452 (execute()); 453 (SQL-like string); 456 (execute()); 457 (SQL-like string)
### `_EXTRA_2026-11-18/audit/extras/db_inspect.py`
- `<module/class>`: 2 (SQL-like string)
- `main`: 74 (connect()); 89 (SQL-like string); 89 (execute()); 90 (SQL-like string); 90 (execute()); 91 (SQL-like string); 91 (execute()); 95 (execute()); 96 (SQL-like string); 99 (SQL-like string); 99 (execute()); 108 (SQL-like string); 110 (SQL-like string); 114 (SQL-like string)
- `pragma`: 31 (SQL-like string); 31 (execute())
- `q`: 104 (execute())
### `_EXTRA_2026-11-18/audit/r2/tools/harness.py`
- `columns`: 85 (SQL-like string)
- `counts`: 101 (SQL-like string)
- `dump`: 89 (SQL-like string)
- `flash_messages`: 121 (join())
- `ledger_dump`: 93 (SQL-like string)
- `q`: 63 (execute())
- `ro`: 55 (connect())
- `tables`: 80 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/r2_deliverables.py`
- `<module/class>`: 70 (SQL-like string); 75 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/r2_sweep.py`
- `<module/class>`: 21 (join()); 23 (SQL-like string); 25 (join())
### `_EXTRA_2026-11-18/audit/r2/tools/r2lib.py`
- `cash`: 44 (SQL-like string)
- `open_payable_supplier`: 53 (SQL-like string)
- `open_receivable`: 49 (SQL-like string)
- `qty_from_entries`: 38 (SQL-like string); 39 (SQL-like string)
- `stock`: 32 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s10_regressions.py`
- `<module/class>`: 24 (SQL-like string); 27 (SQL-like string); 38 (SQL-like string); 40 (SQL-like string); 41 (SQL-like string); 42 (SQL-like string); 46 (SQL-like string); 52 (SQL-like string); 62 (SQL-like string); 67 (SQL-like string); 80 (SQL-like string); 90 (SQL-like string); 92 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s1_masters.py`
- `<module/class>`: 15 (SQL-like string); 24 (SQL-like string); 27 (SQL-like string); 41 (SQL-like string); 58 (SQL-like string); 67 (SQL-like string); 77 (SQL-like string); 103 (SQL-like string); 108 (SQL-like string); 133 (SQL-like string); 141 (SQL-like string); 142 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s2_purchases.py`
- `<module/class>`: 42 (SQL-like string); 43 (SQL-like string); 45 (SQL-like string); 77 (SQL-like string); 78 (SQL-like string); 79 (SQL-like string); 117 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s3_supplier_payments.py`
- `<module/class>`: 36 (SQL-like string); 105 (SQL-like string); 118 (SQL-like string); 123 (SQL-like string); 124 (SQL-like string); 139 (SQL-like string); 160 (SQL-like string); 170 (SQL-like string); 171 (SQL-like string); 173 (SQL-like string); 188 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s4_bookings.py`
- `<module/class>`: 52 (SQL-like string); 68 (SQL-like string); 81 (SQL-like string); 82 (SQL-like string); 104 (SQL-like string); 105 (SQL-like string); 109 (SQL-like string); 121 (SQL-like string); 122 (SQL-like string); 126 (SQL-like string); 127 (SQL-like string); 138 (SQL-like string); 153 (SQL-like string); 155 (SQL-like string); 159 (SQL-like string); 160 (SQL-like string); 164 (SQL-like string)
- `allocs`: 23 (SQL-like string)
- `client_ledger`: 144 (.query)
### `_EXTRA_2026-11-18/audit/r2/tools/s5_sales.py`
- `<module/class>`: 47 (SQL-like string); 62 (SQL-like string); 63 (SQL-like string); 76 (SQL-like string); 77 (SQL-like string); 107 (SQL-like string); 113 (SQL-like string); 126 (SQL-like string); 157 (SQL-like string); 169 (SQL-like string); 173 (SQL-like string); 175 (SQL-like string); 177 (SQL-like string); 178 (SQL-like string); 186 (SQL-like string)
- `client_net`: 38 (.query)
- `due`: 31 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s6_accounts.py`
- `<module/class>`: 55 (SQL-like string); 85 (SQL-like string); 108 (SQL-like string); 113 (SQL-like string); 131 (SQL-like string); 139 (SQL-like string); 149 (SQL-like string); 152 (SQL-like string); 154 (SQL-like string)
- `acct`: 19 (SQL-like string)
- `client_net`: 25 (.query)
- `total_cash`: 15 (SQL-like string)
- `_EXTRA_2026-11-18/audit/r2/tools/s7_recon.py`: could not parse; manual review required
### `_EXTRA_2026-11-18/audit/r2/tools/s8_register.py`
- `<module/class>`: 39 (join()); 54 (SQL-like string); 55 (SQL-like string); 57 (SQL-like string); 61 (SQL-like string); 68 (SQL-like string); 71 (SQL-like string); 88 (SQL-like string); 99 (SQL-like string); 109 (SQL-like string); 114 (SQL-like string); 142 (SQL-like string); 154 (SQL-like string); 155 (SQL-like string); 156 (SQL-like string); 176 (SQL-like string); 184 (SQL-like string); 185 (SQL-like string); 187 (SQL-like string); 189 (SQL-like string); 190 (SQL-like string); 191 (SQL-like string)
- `due`: 22 (SQL-like string)
- `ledger`: 29 (.query)
### `_EXTRA_2026-11-18/audit/r2/tools/s9_security.py`
- `<module/class>`: 32 (join()); 56 (SQL-like string); 60 (SQL-like string); 107 (SQL-like string); 108 (SQL-like string); 111 (SQL-like string); 186 (SQL-like string); 191 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r2/tools/s9b_csrf.py`
- `<module/class>`: 9 (SQL-like string); 13 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/harness.py`
- `columns`: 85 (SQL-like string)
- `counts`: 101 (SQL-like string)
- `dump`: 89 (SQL-like string)
- `flash_messages`: 121 (join())
- `ledger_dump`: 93 (SQL-like string)
- `q`: 63 (execute())
- `ro`: 55 (connect())
- `tables`: 80 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/r2_deliverables.py`
- `<module/class>`: 70 (SQL-like string); 75 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/r2_sweep.py`
- `<module/class>`: 21 (join()); 23 (SQL-like string); 25 (join())
### `_EXTRA_2026-11-18/audit/r3/tools/r2lib.py`
- `cash`: 44 (SQL-like string)
- `open_payable_supplier`: 53 (SQL-like string)
- `open_receivable`: 49 (SQL-like string)
- `qty_from_entries`: 38 (SQL-like string); 39 (SQL-like string)
- `stock`: 32 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s10_regressions.py`
- `<module/class>`: 24 (SQL-like string); 27 (SQL-like string); 38 (SQL-like string); 40 (SQL-like string); 41 (SQL-like string); 42 (SQL-like string); 46 (SQL-like string); 52 (SQL-like string); 62 (SQL-like string); 67 (SQL-like string); 80 (SQL-like string); 90 (SQL-like string); 92 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s1_masters.py`
- `<module/class>`: 15 (SQL-like string); 24 (SQL-like string); 27 (SQL-like string); 41 (SQL-like string); 58 (SQL-like string); 67 (SQL-like string); 77 (SQL-like string); 103 (SQL-like string); 108 (SQL-like string); 133 (SQL-like string); 141 (SQL-like string); 142 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s2_purchases.py`
- `<module/class>`: 42 (SQL-like string); 43 (SQL-like string); 45 (SQL-like string); 77 (SQL-like string); 78 (SQL-like string); 79 (SQL-like string); 117 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s3_supplier_payments.py`
- `<module/class>`: 36 (SQL-like string); 105 (SQL-like string); 118 (SQL-like string); 123 (SQL-like string); 124 (SQL-like string); 139 (SQL-like string); 160 (SQL-like string); 170 (SQL-like string); 171 (SQL-like string); 173 (SQL-like string); 188 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s4_bookings.py`
- `<module/class>`: 52 (SQL-like string); 68 (SQL-like string); 81 (SQL-like string); 82 (SQL-like string); 104 (SQL-like string); 105 (SQL-like string); 109 (SQL-like string); 121 (SQL-like string); 122 (SQL-like string); 126 (SQL-like string); 127 (SQL-like string); 138 (SQL-like string); 153 (SQL-like string); 155 (SQL-like string); 159 (SQL-like string); 160 (SQL-like string); 164 (SQL-like string)
- `allocs`: 23 (SQL-like string)
- `client_ledger`: 144 (.query)
### `_EXTRA_2026-11-18/audit/r3/tools/s5_sales.py`
- `<module/class>`: 47 (SQL-like string); 62 (SQL-like string); 63 (SQL-like string); 76 (SQL-like string); 77 (SQL-like string); 107 (SQL-like string); 113 (SQL-like string); 126 (SQL-like string); 157 (SQL-like string); 169 (SQL-like string); 173 (SQL-like string); 175 (SQL-like string); 177 (SQL-like string); 178 (SQL-like string); 186 (SQL-like string)
- `client_net`: 38 (.query)
- `due`: 31 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s6_accounts.py`
- `<module/class>`: 55 (SQL-like string); 85 (SQL-like string); 108 (SQL-like string); 113 (SQL-like string); 131 (SQL-like string); 139 (SQL-like string); 149 (SQL-like string); 152 (SQL-like string); 154 (SQL-like string)
- `acct`: 19 (SQL-like string)
- `client_net`: 25 (.query)
- `total_cash`: 15 (SQL-like string)
- `_EXTRA_2026-11-18/audit/r3/tools/s7_recon.py`: could not parse; manual review required
### `_EXTRA_2026-11-18/audit/r3/tools/s8_register.py`
- `<module/class>`: 39 (join()); 54 (SQL-like string); 55 (SQL-like string); 57 (SQL-like string); 61 (SQL-like string); 68 (SQL-like string); 71 (SQL-like string); 88 (SQL-like string); 99 (SQL-like string); 109 (SQL-like string); 114 (SQL-like string); 142 (SQL-like string); 154 (SQL-like string); 155 (SQL-like string); 156 (SQL-like string); 176 (SQL-like string); 184 (SQL-like string); 185 (SQL-like string); 187 (SQL-like string); 189 (SQL-like string); 190 (SQL-like string); 191 (SQL-like string)
- `due`: 22 (SQL-like string)
- `ledger`: 29 (.query)
### `_EXTRA_2026-11-18/audit/r3/tools/s9_security.py`
- `<module/class>`: 32 (join()); 56 (SQL-like string); 60 (SQL-like string); 107 (SQL-like string); 108 (SQL-like string); 111 (SQL-like string); 186 (SQL-like string); 191 (SQL-like string)
### `_EXTRA_2026-11-18/audit/r3/tools/s9b_csrf.py`
- `<module/class>`: 9 (SQL-like string); 13 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/harness.py`
- `columns`: 85 (SQL-like string)
- `counts`: 101 (SQL-like string)
- `dump`: 89 (SQL-like string)
- `flash_messages`: 121 (join())
- `ledger_dump`: 93 (SQL-like string)
- `q`: 63 (execute())
- `ro`: 55 (connect())
- `tables`: 80 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/make_deliverables.py`
- `<module/class>`: 123 (SQL-like string); 129 (SQL-like string); 133 (SQL-like string); 135 (SQL-like string); 138 (SQL-like string); 139 (SQL-like string); 142 (SQL-like string); 143 (SQL-like string); 152 (SQL-like string); 213 (SQL-like string); 280 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/retest_all.py`
- `<module/class>`: 66 (SQL-like string); 67 (SQL-like string); 68 (SQL-like string); 71 (SQL-like string); 82 (SQL-like string); 83 (SQL-like string); 100 (SQL-like string); 101 (SQL-like string); 102 (SQL-like string); 103 (SQL-like string); 133 (SQL-like string); 134 (SQL-like string); 151 (SQL-like string); 165 (SQL-like string); 183 (SQL-like string); 207 (SQL-like string); 208 (SQL-like string); 223 (SQL-like string); 233 (SQL-like string); 262 (SQL-like string); 265 (SQL-like string); 268 (SQL-like string); 270 (SQL-like string); 272 (SQL-like string); 274 (SQL-like string); 288 (SQL-like string); 289 (SQL-like string); 290 (SQL-like string); 341 (SQL-like string); 342 (SQL-like string); 373 (SQL-like string); 377 (SQL-like string); 382 (SQL-like string); 402 (SQL-like string); 409 (SQL-like string); 420 (SQL-like string); 425 (SQL-like string); 468 (SQL-like string); 470 (SQL-like string); 471 (SQL-like string); 472 (SQL-like string); 473 (SQL-like string); 474 (SQL-like string); 475 (SQL-like string); 476 (SQL-like string)
- `bill`: 46 (SQL-like string)
- `cash`: 42 (SQL-like string)
- `open_receivable`: 405 (SQL-like string)
- `stock`: 37 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/retest_recon.py`
- `<module/class>`: 40 (SQL-like string); 41 (SQL-like string); 42 (SQL-like string); 43 (SQL-like string); 47 (SQL-like string); 59 (SQL-like string); 63 (SQL-like string); 65 (SQL-like string); 72 (SQL-like string); 76 (SQL-like string); 79 (SQL-like string); 80 (SQL-like string); 83 (SQL-like string); 88 (SQL-like string); 94 (.query); 175 (SQL-like string); 176 (SQL-like string); 177 (SQL-like string); 178 (SQL-like string); 179 (SQL-like string); 180 (SQL-like string); 181 (SQL-like string); 182 (SQL-like string); 183 (SQL-like string); 184 (SQL-like string); 185 (SQL-like string); 186 (SQL-like string); 187 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step10_linkage.py`
- `<module/class>`: 1 (SQL-like string); 13 (SQL-like string); 21 (SQL-like string); 42 (SQL-like string); 43 (SQL-like string); 44 (SQL-like string); 45 (SQL-like string); 46 (SQL-like string); 61 (join()); 62 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step11_final.py`
- `<module/class>`: 67 (SQL-like string); 68 (SQL-like string); 69 (SQL-like string); 70 (SQL-like string); 71 (SQL-like string); 73 (SQL-like string); 74 (SQL-like string); 75 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step1_masters.py`
- `<module/class>`: 37 (SQL-like string); 38 (SQL-like string); 39 (SQL-like string); 40 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step2_grn.py`
- `<module/class>`: 32 (SQL-like string); 38 (SQL-like string); 43 (SQL-like string); 53 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step2b_grn_charges.py`
- `<module/class>`: 40 (SQL-like string); 45 (SQL-like string); 50 (SQL-like string); 55 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step3_sales_returns.py`
- `<module/class>`: 31 (SQL-like string); 32 (SQL-like string); 53 (SQL-like string); 54 (SQL-like string); 56 (SQL-like string); 57 (SQL-like string); 71 (SQL-like string); 73 (SQL-like string); 87 (SQL-like string); 105 (SQL-like string); 106 (SQL-like string); 122 (SQL-like string); 135 (SQL-like string)
- `acct_balance`: 17 (SQL-like string)
- `stock`: 12 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step4_credit_booking.py`
- `<module/class>`: 26 (SQL-like string); 27 (SQL-like string); 48 (SQL-like string); 49 (SQL-like string); 64 (SQL-like string); 80 (SQL-like string); 82 (SQL-like string); 100 (SQL-like string); 101 (SQL-like string); 113 (SQL-like string); 115 (SQL-like string)
- `cash`: 17 (SQL-like string)
- `stock`: 12 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step5_delivery_reports.py`
- `<module/class>`: 27 (SQL-like string); 29 (SQL-like string); 42 (SQL-like string); 53 (SQL-like string); 54 (SQL-like string); 76 (SQL-like string); 78 (SQL-like string)
- `cash`: 17 (SQL-like string)
- `stock`: 12 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step6_reports.py`
- `<module/class>`: 81 (SQL-like string); 82 (SQL-like string); 83 (SQL-like string); 84 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step7_dashboard_booking.py`
- `<module/class>`: 34 (SQL-like string); 36 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step8_rootcause_auth.py`
- `<module/class>`: 21 (.query); 26 (.query); 75 (SQL-like string); 87 (SQL-like string); 88 (SQL-like string); 89 (SQL-like string); 90 (SQL-like string); 91 (SQL-like string); 92 (SQL-like string); 93 (SQL-like string); 94 (SQL-like string); 95 (SQL-like string); 96 (SQL-like string); 97 (SQL-like string); 98 (SQL-like string); 99 (SQL-like string); 100 (SQL-like string); 106 (SQL-like string)
### `_EXTRA_2026-11-18/audit/tools/step9_safety.py`
- `<module/class>`: 29 (SQL-like string); 47 (SQL-like string); 48 (SQL-like string); 56 (SQL-like string); 57 (SQL-like string); 75 (SQL-like string); 77 (SQL-like string); 89 (SQL-like string); 95 (SQL-like string); 96 (SQL-like string); 104 (SQL-like string); 106 (SQL-like string); 107 (SQL-like string)
- `cash`: 17 (SQL-like string)
- `stock`: 12 (SQL-like string)
### `app/__init__.py`
- `_enable_sqlite_foreign_keys`: 255 (SQL-like string); 255 (execute()); 259 (SQL-like string); 259 (execute()); 260 (SQL-like string); 260 (execute())
- `_resolve_sqlite_journal_mode`: 566 (SQL-like string); 571 (SQL-like string); 580 (SQL-like string)
### `app/blueprints/api.py`
- `_ledger_revision`: 454 (join())
- `api_client_booking_status`: 67 (.query); 96 (.query); 131 (.query); 151 (.query); 172 (.query); 172 (join()); 172 (query()); 184 (group_by())
- `api_client_financial_summary`: 270 (SQL-like string); 290 (SQL-like string)
- `api_clients_search`: 512 (.query)
- `api_last_sold_price`: 302 (.query); 302 (join()); 302 (query())
- `api_notifications_contact_history`: 354 (.query)
- `api_notifications_due`: 384 (.query); 384 (join())
- `api_notifications_due_ack`: 421 (.query); 428 (commit())
- `api_suppliers_search`: 525 (.query)
- `check_bill_api`: 591 (.query)
### `app/blueprints/auth.py`
- `_verify_and_upgrade_password`: 84 (commit()); 86 (rollback()); 103 (commit()); 105 (rollback())
- `login`: 50 (.query); 55 (rollback()); 136 (rollback())
- `root_backup_settings`: 284 (.query)
- `root_backup_settings_history_clear`: 362 (.query); 373 (commit())
- `root_backup_settings_history_download`: 344 (join())
- `root_backup_settings_save`: 307 (SQL-like string); 310 (commit())
- `root_recovery`: 209 (.query); 221 (commit())
- `root_recovery_codes`: 240 (commit()); 244 (.query); 248 (commit()); 252 (.query)
### `app/blueprints/core.py`
- `index`: 24 (.query); 24 (query()); 33 (.query); 33 (group_by()); 33 (query()); 41 (.query); 45 (.query); 111 (.query); 111 (query()); 120 (.query); 120 (query()); 125 (.query); 125 (group_by()); 125 (query())
### `app/blueprints/ledgers/_client_client_ledger.py`
- `client_ledger`: 14 (.query); 20 (.query); 23 (.query); 24 (.query)
### `app/blueprints/ledgers/_client_client_toggle_active.py`
- `client_toggle_active`: 31 (commit())
### `app/blueprints/ledgers/_client_download_client_clearance.py`
- `download_client_clearance`: 7 (.query); 19 (.query)
### `app/blueprints/ledgers/_client_download_client_ledger.py`
- `download_client_ledger`: 7 (.query)
### `app/blueprints/ledgers/_client_download_full_client_history.py`
- `download_full_client_history`: 7 (.query); 20 (.query)
### `app/blueprints/ledgers/_client_financial_ledger.py`
- `build_client_material_analysis`: 241 (.query); 243 (.query); 357 (.query); 379 (.query); 379 (group_by()); 379 (join()); 379 (query())
- `financial_ledger`: 503 (.query); 561 (.query); 575 (.query); 575 (query()); 580 (.query); 580 (query()); 600 (.query); 600 (query()); 607 (.query); 607 (query()); 632 (.query); 683 (.query); 761 (.query); 787 (join()); 942 (.query); 1013 (.query); 1033 (.query); 1166 (.query); 1166 (query()); 1410 (.query); 1411 (.query); 1412 (.query)
### `app/blueprints/ledgers/_client_ledger_page.py`
- `ledger_page`: 7 (.query); 8 (.query)
### `app/blueprints/ledgers/_client_ledger_qr.py`
- `_active_qr_view_state`: 145 (commit())
- `_qr_svg_path`: 87 (join())
- `client_ledger_qr`: 265 (.query); 283 (commit()); 356 (commit())
- `client_ledger_qr_dialog`: 206 (.query)
- `public_client_ledger`: 368 (.query); 377 (.query)
### `app/blueprints/ledgers/_client_material_analysis_print.py`
- `print_client_material_analysis`: 43 (.query); 54 (.query); 55 (.query); 85 (.query)
### `app/blueprints/ledgers/booking_cancel.py`
- `client_booking_cancel`: 38 (SQL-like string); 56 (.query); 56 (outerjoin()); 56 (query()); 113 (.query); 125 (.query); 131 (.query); 152 (commit())
- `client_booking_cancel_revert`: 187 (.query); 193 (.query); 212 (.query); 257 (.query); 261 (.query); 287 (commit())
### `app/blueprints/ledgers/delivery_person.py`
- `_driver_payment_accounts`: 52 (.query)
- `_render_driver_ledger`: 62 (.query)
- `delivery_person_ledger`: 98 (.query); 101 (.query)
- `delivery_person_ledger_api`: 290 (.query)
- `delivery_person_opening_balance`: 117 (.query); 123 (commit())
- `delivery_person_search_api`: 279 (.query)
- `download_delivery_person_ledger`: 240 (.query)
- `edit_delivery_person_payment`: 179 (.query); 198 (commit()); 201 (rollback()); 204 (rollback()); 206 (SQL-like string)
- `settle_delivery_person`: 140 (.query); 156 (commit()); 163 (rollback()); 166 (rollback())
- `void_delivery_person_payment`: 213 (SQL-like string); 217 (.query); 222 (commit()); 227 (rollback()); 230 (rollback())
### `app/blueprints/ledgers/other.py`
- `_client_snapshot`: 52 (.query); 55 (.query); 58 (.query); 93 (group_by()); 94 (.query); 94 (join()); 94 (query()); 111 (.query); 111 (join()); 124 (.query); 124 (group_by()); 124 (join()); 124 (query()); 135 (.query); 161 (.query)
- `decision_ledger`: 263 (.query); 265 (.query)
- `material_ledger_page`: 374 (.query); 377 (.query); 421 (.query); 422 (.query)
### `app/blueprints/masters/_common.py`
- `ensure_client_category_options`: 36 (.query); 36 (query()); 43 (.query); 53 (commit()); 55 (rollback()); 56 (.query)
- `resolve_client_category`: 72 (.query); 85 (rollback()); 86 (.query)
### `app/blueprints/masters/activate_all_clients.py`
- `activate_all_clients`: 9 (.query); 10 (commit())
### `app/blueprints/masters/activate_all_materials.py`
- `activate_all_materials`: 9 (.query); 10 (commit())
### `app/blueprints/masters/add_client.py`
- `add_client`: 14 (.query); 19 (SQL-like string); 23 (SQL-like string); 44 (join()); 70 (commit()); 75 (rollback())
### `app/blueprints/masters/add_delivery_person.py`
- `add_delivery_person`: 16 (commit())
### `app/blueprints/masters/add_supplier.py`
- `add_supplier`: 14 (.query); 33 (commit())
### `app/blueprints/masters/client_categories.py`
- `_client_category_counts`: 10 (.query); 10 (group_by()); 10 (query())
- `_client_category_list`: 23 (.query)
- `_count_clients_using`: 52 (.query)
- `_find_category_by_name`: 36 (.query)
- `_rename_clients_category`: 43 (.query)
- `add_client_category`: 98 (commit()); 105 (commit())
- `delete_client_category`: 187 (SQL-like string); 213 (commit())
- `manage_client_categories`: 60 (SQL-like string)
- `rename_client_category`: 142 (commit())
- `toggle_client_category`: 178 (commit())
### `app/blueprints/masters/client_opening_balance.py`
- `client_opening_balance`: 18 (commit())
### `app/blueprints/masters/clients.py`
- `client_modals`: 111 (.query)
- `clients`: 12 (.query); 20 (.query); 87 (.query); 87 (query())
### `app/blueprints/masters/delete_client.py`
- `delete_client`: 21 (commit())
### `app/blueprints/masters/delete_supplier.py`
- `delete_supplier`: 8 (SQL-like string); 31 (commit()); 39 (rollback()); 42 (rollback()); 43 (SQL-like string); 44 (SQL-like string); 57 (commit())
- `hard_delete_supplier`: 65 (SQL-like string)
- `shift_grn_supplier`: 128 (commit()); 134 (rollback()); 137 (rollback())
- `transfer_supplier`: 87 (commit()); 95 (rollback()); 98 (rollback())
### `app/blueprints/masters/delivery_persons_page.py`
- `delivery_persons_page`: 9 (.query)
### `app/blueprints/masters/edit_client.py`
- `edit_client`: 23 (SQL-like string); 34 (.query); 56 (.query); 63 (.query); 68 (.query); 74 (join()); 106 (commit())
### `app/blueprints/masters/edit_delivery_person.py`
- `edit_delivery_person`: 21 (.query); 35 (.query); 39 (commit())
### `app/blueprints/masters/edit_supplier.py`
- `edit_supplier`: 21 (.query); 38 (.query); 51 (.query); 77 (commit())
### `app/blueprints/masters/materials.py`
- `materials`: 9 (.query); 25 (commit()); 27 (rollback()); 31 (.query); 32 (.query); 33 (.query); 33 (query())
### `app/blueprints/masters/rename_material_label.py`
- `rename_material_label`: 6 (SQL-like string); 46 (.query); 51 (commit()); 53 (join()); 56 (rollback())
### `app/blueprints/masters/services.py`
- `_cascade_rename_service_label`: 332 (.query)
- `_collision_error`: 62 (.query); 69 (.query)
- `_find_orphan_rent_entry_names`: 159 (.query); 159 (query())
- `_next_service_code`: 296 (.query); 298 (.query)
- `_service_usage`: 80 (SQL-like string); 86 (.query); 87 (.query); 88 (.query); 89 (.query)
- `add_service`: 193 (commit()); 197 (rollback())
- `delete_service`: 264 (SQL-like string); 275 (SQL-like string); 283 (commit()); 287 (rollback())
- `edit_service`: 235 (commit()); 239 (rollback())
- `merge_services`: 450 (SQL-like string); 464 (commit()); 468 (rollback())
- `migrate_rent_to_services`: 362 (.query); 364 (.query); 374 (.query); 419 (commit()); 422 (rollback()); 428 (join())
- `services`: 105 (.query); 112 (.query)
- `toggle_service`: 254 (commit()); 259 (rollback())
### `app/blueprints/masters/shift_supplier_ledger.py`
- `_supplier_options`: 66 (.query)
- `reclaim_supplier_ledger`: 256 (commit()); 264 (rollback()); 267 (rollback())
- `shift_supplier_ledger`: 166 (commit()); 168 (rollback()); 172 (rollback())
- `shift_supplier_payment`: 221 (commit()); 231 (rollback()); 234 (rollback())
### `app/blueprints/masters/supplier_opening_balance.py`
- `supplier_opening_balance`: 18 (commit())
### `app/blueprints/masters/suppliers.py`
- `_supplier_matches_search`: 50 (join())
- `suppliers`: 114 (.query)
### `app/blueprints/masters/toggle_delivery_person.py`
- `toggle_delivery_person`: 12 (commit())
### `app/blueprints/migration.py`
- `dashboard`: 16 (.query)
- `do_import`: 48 (.query)
- `dry_run`: 44 (.query)
- `errors`: 55 (.query)
- `preview`: 39 (.query)
### `app/blueprints/misc/_wipe_admin_accounts_domain_wipe.py`
- `admin_accounts_domain_wipe`: 49 (commit()); 51 (rollback()); 62 (commit()); 64 (rollback()); 102 (commit()); 104 (rollback()); 134 (commit()); 136 (rollback())
### `app/blueprints/misc/_wipe_admin_rebuild_erp_consistency.py`
- `admin_rebuild_erp_consistency`: 18 (commit()); 21 (rollback())
### `app/blueprints/misc/_wipe_delete_selected_data.py`
- `_purge_driver_payment_ledger`: 131 (.query)
- `_purge_grn_payment_ledger`: 165 (.query); 165 (query()); 171 (.query); 175 (.query); 181 (.query); 191 (.query)
- `_tq`: 117 (.query)
- `delete_selected_data`: 53 (SQL-like string); 56 (SQL-like string); 103 (join()); 110 (commit()); 112 (rollback()); 216 (SQL-like string); 217 (join()); 224 (join()); 248 (join()); 249 (commit()); 253 (rollback()); 256 (join()); 259 (join()); 556 (execute()); 686 (join()); 687 (commit()); 691 (rollback()); 694 (join()); 696 (rollback()); 704 (commit()); 706 (rollback())
### `app/blueprints/misc/_wipe_reconcile_data.py`
- `reconcile_data`: 14 (commit()); 21 (join()); 44 (rollback())
### `app/blueprints/misc/_wipe_system_report.py`
- `system_report`: 20 (.query); 20 (query()); 34 (.query); 37 (.query); 43 (.query); 59 (.query); 61 (.query); 78 (.query); 88 (.query); 110 (.query); 111 (.query); 128 (.query); 134 (.query); 150 (.query); 152 (.query); 152 (query()); 153 (.query); 153 (query()); 192 (.query); 194 (.query); 194 (query())
### `app/blueprints/misc/extra.py`
- `_grouped`: 87 (.query); 87 (group_by()); 87 (query())
- `change_password`: 134 (commit())
- `fix_system_issues`: 44 (SQL-like string); 63 (.query); 70 (.query); 92 (.query); 103 (join())
- `toggle_bill_paid`: 24 (commit())
- `uploaded_file`: 115 (join())
### `app/blueprints/misc/materials.py`
- `_cascade_rename`: 237 (.query); 242 (rollback())
- `_cascade_rename_material_label`: 36 (.query)
- `add_material`: 96 (.query); 103 (.query); 136 (SQL-like string); 140 (.query); 143 (.query); 156 (commit()); 158 (rollback())
- `add_material_category`: 317 (.query); 324 (commit())
- `bulk_update_material_unit`: 297 (.query); 302 (commit())
- `delete_material`: 396 (commit())
- `edit_material`: 188 (.query); 194 (.query); 198 (.query); 201 (.query); 279 (SQL-like string); 282 (commit())
- `merge_materials`: 58 (.query); 60 (join()); 77 (commit()); 80 (rollback())
- `rename_material_category`: 351 (.query); 358 (commit())
- `toggle_material_category`: 382 (commit())
### `app/blueprints/misc/pending.py`
- `add_pending_bill`: 43 (commit())
- `delete_pending_bill`: 107 (rollback()); 108 (.query); 110 (.query); 113 (commit())
- `edit_grn`: 189 (.query); 321 (.query); 323 (SQL-like string); 416 (rollback()); 437 (rollback()); 456 (commit()); 458 (rollback()); 462 (rollback()); 468 (join()); 492 (.query); 497 (.query); 498 (.query); 499 (.query); 500 (.query); 502 (.query); 523 (.query)
- `edit_pending_bill`: 89 (.query); 91 (commit())
- `export_grn`: 549 (.query)
- `import_pending_bills`: 166 (SQL-like string); 171 (commit()); 178 (rollback())
### `app/blueprints/misc/suppliers.py`
- `add_supplier_payment`: 297 (commit()); 300 (rollback()); 303 (rollback())
- `delete_supplier_payment`: 351 (SQL-like string); 355 (.query); 359 (commit()); 364 (rollback()); 367 (rollback()); 368 (SQL-like string); 369 (SQL-like string)
- `download_supplier_ledger`: 95 (.query); 145 (.query)
- `download_supplier_payment`: 193 (.query)
- `edit_supplier_payment`: 321 (.query); 336 (commit()); 339 (rollback()); 342 (rollback()); 344 (SQL-like string)
- `party_ledger`: 386 (.query); 403 (.query)
- `supplier_ledger`: 14 (.query); 48 (.query)
### `app/blueprints/misc/terms.py`
- `delete_term`: 70 (SQL-like string); 82 (commit())
- `terms_conditions`: 30 (commit()); 37 (rollback()); 42 (.query)
- `toggle_term`: 60 (commit())
### `app/blueprints/misc/users_settings.py`
- `add_user`: 78 (.query); 100 (commit())
- `delete_user`: 150 (commit())
- `edit_user_permissions`: 130 (commit())
- `export_clients`: 13 (.query); 14 (.query); 14 (group_by()); 14 (query())
- `toggle_user_status`: 168 (commit())
- `update_settings`: 181 (.query); 206 (commit())
### `app/blueprints/ops/_dispatch_add_record.py`
- `add_record`: 61 (.query); 61 (join()); 70 (.query); 132 (rollback()); 150 (.query); 152 (.query); 157 (rollback()); 161 (.query); 189 (commit())
### `app/blueprints/ops/_dispatch_delete_entry.py`
- `delete_entry`: 24 (SQL-like string); 35 (commit()); 38 (SQL-like string); 41 (commit())
### `app/blueprints/ops/_dispatch_dispatching.py`
- `dispatching`: 7 (.query); 8 (.query); 9 (.query); 13 (.query)
### `app/blueprints/ops/_dispatch_edit_entry.py`
- `edit_entry`: 76 (.query); 82 (.query); 94 (commit())
### `app/blueprints/ops/_dispatch_import_dispatch_data.py`
- `import_dispatch_data`: 62 (.query); 72 (.query); 96 (.query); 113 (commit()); 116 (rollback())
### `app/blueprints/ops/_dispatch_tracking.py`
- `tracking`: 26 (.query); 38 (outerjoin()); 76 (.query); 86 (.query); 99 (.query); 99 (query()); 126 (.query); 177 (.query); 177 (query()); 189 (outerjoin()); 225 (group_by()); 234 (.query); 242 (.query); 243 (.query)
### `app/blueprints/ops/delivery.py`
- `_delivery_rent_currency_symbol`: 22 (.query)
- `delivery_rents_page`: 79 (.query)
- `pay_delivery_person_rent`: 236 (commit()); 248 (rollback()); 251 (rollback())
- `pay_delivery_rent`: 188 (commit()); 194 (rollback()); 197 (rollback())
- `void_delivery_rent`: 151 (.query); 154 (commit())
### `app/blueprints/ops/grn.py`
- `grn`: 241 (rollback()); 281 (rollback()); 290 (rollback()); 301 (.query); 333 (commit()); 338 (rollback()); 352 (join()); 365 (SQL-like string); 369 (SQL-like string); 378 (commit()); 383 (rollback()); 386 (rollback()); 387 (SQL-like string); 388 (SQL-like string); 401 (.query); 441 (.query); 444 (.query); 445 (.query); 447 (.query); 450 (.query); 503 (.query)
### `app/blueprints/reports/_profit_financial_details.py`
- `_client_key`: 109 (.query); 114 (.query)
- `financial_details`: 24 (.query); 32 (.query); 54 (.query); 73 (.query); 124 (.query); 143 (.query); 160 (.query); 193 (.query); 194 (.query)
### `app/blueprints/reports/_profit_unpaid_transactions_page.py`
- `unpaid_transactions_page`: 89 (.query)
### `app/blueprints/reports/cash.py`
- `_dr_posting_summary`: 1209 (.query)
- `_dr_resolution_accounts`: 1728 (.query)
- `_dr_resolve_difference`: 1764 (commit()); 1771 (rollback()); 1774 (rollback())
- `_ft_build_context`: 1861 (join()); 1866 (join()); 1873 (join())
- `cash_flow`: 317 (commit()); 320 (rollback()); 323 (rollback()); 331 (commit()); 334 (rollback()); 337 (rollback()); 345 (commit()); 348 (rollback()); 351 (rollback()); 364 (commit()); 371 (rollback()); 374 (rollback()); 387 (commit()); 394 (rollback()); 397 (rollback()); 410 (commit()); 417 (rollback()); 420 (rollback()); 428 (commit()); 431 (rollback()); 438 (commit()); 441 (rollback()); 448 (commit()); 451 (rollback()); 458 (commit()); 461 (rollback()); 473 (commit()); 476 (rollback()); 483 (commit()); 486 (rollback()); 493 (commit()); 496 (rollback()); 508 (commit()); 511 (rollback()); 522 (commit()); 525 (rollback()); 540 (commit()); 550 (rollback()); 553 (rollback()); 554 (SQL-like string); 561 (commit()); 564 (rollback()); 567 (rollback()); 568 (SQL-like string); 569 (SQL-like string); 587 (commit()); 596 (rollback()); 599 (rollback()); 600 (SQL-like string); 607 (commit()); 610 (rollback()); 613 (rollback()); 614 (SQL-like string); 615 (SQL-like string); 621 (commit()); 624 (rollback()); 627 (rollback()); 628 (SQL-like string); 629 (SQL-like string); 634 (.query); 639 (commit()); 643 (rollback()); 646 (rollback()); 675 (.query); 679 (commit()); 685 (commit()); 692 (rollback()); 695 (rollback()); 800 (.query); 801 (SQL-like string); 806 (SQL-like string); 823 (commit()); 877 (commit()); 885 (.query); 941 (.query); 942 (.query); 943 (.query); 944 (.query); 964 (.query)
- `cash_flow_categories_meta`: 115 (commit()); 127 (rollback()); 130 (rollback())
- `cash_flow_differences`: 1078 (.query); 1096 (.query); 1097 (.query); 1098 (.query); 1099 (.query)
- `cash_flow_entry_json`: 237 (.query)
- `cash_flow_parties_meta`: 207 (commit()); 219 (rollback()); 222 (rollback()); 225 (.query)
- `cash_flow_reconciliation_detail`: 1961 (.query); 1962 (.query)
- `cash_flow_subcategories_meta`: 155 (.query); 165 (commit()); 177 (rollback()); 180 (rollback())
- `daily_reconciliation`: 1308 (join()); 1338 (join()); 1348 (SQL-like string); 1359 (rollback()); 1365 (SQL-like string); 1369 (rollback())
- `daily_reconciliation_differences`: 1430 (rollback()); 1621 (group_by()); 1640 (.query); 1640 (query())
- `filtered`: 1528 (.query)
### `app/blueprints/sales/_bills_delete_bill.py`
- `delete_bill`: 14 (commit()); 19 (rollback()); 20 (SQL-like string)
### `app/blueprints/sales/_bills_download_invoice.py`
- `_direct_sale_bill_items`: 150 (.query); 160 (.query); 193 (.query)
- `_find_receipt_account_tx`: 248 (.query)
- `_material_urdu_names`: 57 (.query)
- `_urdu_bill_response`: 968 (.query)
- `_urdu_driver_name`: 657 (.query)
- `bill_document_source`: 308 (.query); 309 (.query); 341 (.query); 458 (.query); 488 (join()); 492 (join()); 554 (join())
- `download_invoice`: 809 (join())
- `urdu_bill_data`: 685 (.query)
- `urdu_bill_document`: 731 (.query)
### `app/blueprints/sales/_bills_edit_ledger_transaction.py`
- `edit_ledger_transaction`: 13 (.query); 80 (commit()); 90 (.query); 118 (commit()); 128 (.query); 139 (.query); 168 (commit())
### `app/blueprints/sales/_bills_pending_bills.py`
- `pending_bill_modals`: 86 (.query); 87 (.query)
- `pending_bills`: 20 (.query); 63 (join()); 71 (.query); 72 (.query)
### `app/blueprints/sales/_bills_view_bill.py`
- `view_bill`: 8 (.query); 9 (.query); 66 (.query); 67 (.query); 99 (.query); 183 (.query); 215 (join()); 219 (join()); 304 (.query); 313 (.query)
### `app/blueprints/sales/_bills_view_bill_detail.py`
- `view_bill_detail`: 11 (.query); 14 (.query); 16 (.query); 22 (.query); 27 (.query); 28 (.query)
### `app/blueprints/sales/_bills_void_transaction.py`
- `delete_transaction`: 91 (SQL-like string); 93 (SQL-like string); 104 (SQL-like string); 107 (commit()); 112 (rollback()); 113 (SQL-like string); 114 (SQL-like string)
- `void_transaction`: 65 (commit()); 71 (rollback())
### `app/blueprints/sales/_direct_sales_add_direct_sale.py`
- `add_direct_sale`: 130 (.query); 218 (.query); 238 (.query); 248 (.query); 282 (.query); 289 (.query); 296 (.query); 314 (.query); 481 (join()); 508 (.query); 526 (.query); 526 (group_by()); 526 (join()); 526 (query()); 539 (.query); 539 (group_by()); 539 (query()); 557 (.query); 557 (group_by()); 557 (query()); 588 (SQL-like string); 722 (.query); 727 (.query); 879 (commit()); 884 (rollback()); 886 (.query); 894 (.query); 897 (commit()); 899 (rollback()); 907 (rollback()); 912 (rollback())
### `app/blueprints/sales/_direct_sales_delete_direct_sale_draft.py`
- `delete_direct_sale_draft`: 4 (SQL-like string); 7 (.query); 10 (commit())
### `app/blueprints/sales/_direct_sales_direct_sales_edit_modal.py`
- `direct_sale_edit_modal`: 8 (.query); 12 (.query); 13 (.query); 14 (.query); 15 (.query); 18 (.query); 22 (.query); 27 (.query); 56 (.query); 74 (.query); 78 (.query); 82 (.query)
### `app/blueprints/sales/_direct_sales_direct_sales_page.py`
- `direct_sales_page`: 136 (.query); 216 (.query); 217 (.query); 218 (.query); 224 (.query); 233 (.query); 250 (.query); 252 (.query); 263 (.query); 290 (.query); 290 (group_by()); 290 (join()); 290 (query()); 310 (.query); 310 (group_by()); 310 (query()); 364 (.query); 379 (.query); 382 (.query)
### `app/blueprints/sales/_direct_sales_edit_direct_sale.py`
- `edit_direct_sale`: 41 (.query); 44 (.query); 75 (SQL-like string); 91 (.query); 191 (.query); 198 (.query); 204 (.query); 227 (.query); 263 (.query); 263 (query()); 549 (.query); 555 (.query); 556 (.query); 605 (commit()); 617 (rollback())
### `app/blueprints/sales/_direct_sales_hold_direct_sale.py`
- `hold_direct_sale`: 13 (.query); 33 (commit())
### `app/blueprints/sales/_direct_sales_resume_direct_sale_draft.py`
- `resume_direct_sale_draft`: 7 (.query)
### `app/blueprints/sales/bookings.py`
- `_apply_booking_item_updates`: 178 (SQL-like string); 184 (.query); 191 (.query); 191 (query())
- `_restore_booking_line_discounts`: 63 (.query)
- `_sync_booking_paid_into_account`: 102 (.query); 118 (SQL-like string); 131 (join())
- `add_booking`: 446 (rollback()); 475 (rollback()); 479 (commit())
- `booking_edit_modal`: 322 (.query); 327 (.query); 328 (.query); 332 (.query); 333 (.query); 337 (.query); 341 (.query)
- `bookings_page`: 259 (.query); 293 (.query); 294 (.query); 295 (.query); 304 (.query)
- `edit_booking`: 502 (.query); 507 (.query); 543 (rollback()); 583 (rollback()); 587 (.query); 610 (commit()); 612 (rollback()); 616 (rollback())
### `app/blueprints/sales/payments.py`
- `add_payment`: 159 (commit()); 163 (rollback()); 166 (rollback())
- `edit_payment`: 179 (.query); 201 (commit()); 204 (rollback()); 207 (rollback()); 209 (SQL-like string)
- `payments_page`: 41 (.query); 79 (.query); 96 (.query); 97 (.query); 98 (.query)
### `app/blueprints/sales/returns.py`
- `_find_return_source_sale`: 44 (.query)
- `_open_sale_pending_bill`: 25 (.query)
- `_walk_in_client_for_bill`: 82 (.query); 94 (.query); 99 (join()); 102 (.query)
- `add_material_return`: 239 (SQL-like string); 427 (.query); 440 (commit()); 444 (rollback())
- `edit_material_return`: 458 (.query); 479 (SQL-like string); 596 (.query); 598 (.query); 644 (.query); 663 (commit()); 667 (rollback())
- `material_returns_page`: 128 (.query); 169 (.query); 170 (.query); 175 (.query); 183 (.query); 187 (.query); 191 (.query); 196 (.query)
### `app/blueprints/system/daily_backup.py`
- `daily_backup_settings`: 36 (.query)
- `daily_backup_settings_save`: 68 (join()); 104 (commit()); 106 (SQL-like string)
### `app/blueprints/system/logs.py`
- `<module/class>`: 1 (SQL-like string)
- `logs_page`: 333 (.query); 335 (.query)
### `app/blueprints/system/notifications.py`
- `notifications_add_email`: 95 (.query); 98 (commit())
- `notifications_bill_detail`: 246 (.query); 255 (.query); 266 (.query); 270 (.query); 273 (.query); 282 (.query)
- `notifications_delete_email`: 121 (commit())
- `notifications_log_contact`: 185 (commit())
- `notifications_mark_paid`: 351 (commit())
- `notifications_page`: 13 (.query); 13 (join()); 18 (.query); 24 (.query); 29 (.query); 53 (.query)
- `notifications_resolve_due`: 387 (.query); 424 (commit())
- `notifications_set_reminder`: 140 (.query); 148 (commit())
- `notifications_set_severity`: 229 (commit())
- `notifications_toggle_email`: 111 (commit())
- `notifications_upcoming`: 79 (.query); 79 (join())
### `app/blueprints/system/settings.py`
- `settings`: 30 (.query); 33 (.query); 37 (.query); 48 (.query)
### `app/blueprints/system/sidebar.py`
- `sidebar_settings_reset`: 92 (rollback()); 95 (SQL-like string)
- `sidebar_settings_save`: 66 (rollback()); 73 (SQL-like string)
### `app/blueprints/system/tenants.py`
- `tenants_backup_history`: 244 (.query)
- `tenants_backup_history_restore`: 306 (rollback())
- `tenants_create`: 72 (.query); 89 (.query); 99 (commit())
- `tenants_dashboard`: 11 (.query); 21 (.query); 24 (.query); 25 (.query); 26 (.query); 27 (.query); 33 (.query)
- `tenants_delete`: 312 (SQL-like string); 321 (SQL-like string); 324 (SQL-like string)
- `tenants_reset_admin`: 117 (.query); 133 (commit())
- `tenants_reset_missing_passwords`: 151 (.query); 161 (commit())
- `tenants_update`: 189 (SQL-like string); 210 (.query); 230 (commit()); 231 (SQL-like string)
- `tenants_update_status`: 183 (commit())
### `app/hooks.py`
- `_enforce_read_only_access_mode`: 484 (SQL-like string)
- `_no_access_response`: 114 (join())
- `_protect_against_csrf`: 384 (SQL-like string)
- `_stamp_actor_on_crud`: 277 (SQL-like string)
- `allow_iframe_and_cors`: 184 (SQL-like string)
- `inject_dropdown_data`: 530 (.query); 531 (.query); 532 (.query); 533 (.query); 534 (.query); 540 (rollback())
### `app/services/accounting.py`
- `_sync_delivery_person_payment_accounting`: 604 (join()); 621 (join())
- `_sync_direct_sale_accounting`: 566 (join())
- `_sync_linked_client_refund_tx`: 362 (.query)
- `_sync_linked_driver_payment_tx`: 422 (.query)
- `_sync_linked_grn_payment_tx`: 285 (.query); 316 (join())
- `_sync_linked_loss_tx`: 476 (.query)
- `_sync_linked_receipt_tx`: 171 (.query)
- `_sync_linked_supplier_payment_tx`: 224 (.query)
- `_sync_payment_accounting`: 524 (join()); 538 (join()); 554 (join())
- `_sync_supplier_payment_accounting`: 635 (.query); 642 (join())
### `app/services/activity_capture.py`
- `_finalize_inner`: 402 (SQL-like string)
- `_stage_inner`: 276 (SQL-like string); 280 (SQL-like string)
- `_stage_one`: 308 (SQL-like string); 353 (SQL-like string); 361 (SQL-like string)
- `_summary`: 437 (SQL-like string); 447 (SQL-like string); 448 (join()); 456 (join())
- `_upsert_bucket`: 658 (SQL-like string); 686 (SQL-like string); 686 (execute()); 687 (execute()); 689 (SQL-like string); 695 (execute()); 696 (SQL-like string); 700 (execute()); 701 (commit())
- `_write_rows`: 463 (SQL-like string); 481 (SQL-like string); 481 (execute()); 486 (commit())
- `purge`: 708 (SQL-like string); 716 (execute()); 717 (SQL-like string); 721 (execute()); 722 (SQL-like string); 726 (execute()); 727 (SQL-like string); 731 (commit())
### `app/services/activity_queries.py`
- `<module/class>`: 29 (SQL-like string); 30 (SQL-like string); 42 (SQL-like string)
- `all_query`: 275 (.query)
- `coverage`: 371 (.query); 371 (query()); 377 (rollback())
- `describe`: 191 (join())
- `distinct_values`: 307 (.query); 307 (query())
- `legacy_counts`: 393 (SQL-like string); 393 (execute()); 395 (rollback())
- `per_day`: 422 (.query); 427 (group_by())
- `tab_counts`: 286 (.query); 295 (.query)
- `tab_query`: 263 (.query)
- `top_pages`: 403 (group_by())
### `app/services/allocation_integrity.py`
- `_get_snapshot_parent`: 213 (.query); 213 (query())
- `_load_integrity_context`: 57 (.query); 57 (query()); 64 (.query); 64 (query()); 70 (.query); 70 (query()); 76 (.query); 76 (query()); 83 (.query); 83 (query())
- `repair_dangling_booking_allocations`: 291 (join()); 311 (join())
### `app/services/auto_migrate.py`
- `<module/class>`: 1 (SQL-like string); 58 (SQL-like string)
- `_applied_history`: 106 (execute()); 107 (SQL-like string); 112 (SQL-like string); 112 (execute())
- `_open_db`: 99 (connect()); 100 (SQL-like string); 100 (execute())
- `_rerun_ignoring_present`: 160 (execute())
- `_split_statements`: 174 (join())
- `_stamp_version`: 127 (execute()); 128 (SQL-like string); 131 (execute()); 132 (SQL-like string)
- `run_sql_migrations`: 244 (executescript()); 245 (execute()); 246 (SQL-like string); 271 (execute()); 272 (SQL-like string)
### `app/services/backup.py`
- `_build_root_backup_zip`: 212 (join())
- `_cleanup_root_backup_history`: 219 (.query); 230 (commit())
- `_get_or_create_root_backup_settings`: 178 (.query); 189 (.query); 193 (commit())
- `_log_root_backup_history`: 237 (join()); 247 (commit())
- `_root_backup_dir`: 168 (join())
- `_run_reconciliation`: 361 (.query); 372 (.query); 383 (.query); 394 (.query); 405 (.query); 416 (.query); 423 (.query); 433 (.query); 455 (.query); 494 (.query); 497 (.query); 502 (.query); 507 (.query); 520 (.query); 524 (.query); 527 (.query); 531 (.query); 534 (.query); 557 (.query); 564 (.query); 576 (.query)
- `_send_hourly_all_tenants_backup_email`: 292 (rollback())
### `app/services/backup_crypto.py`
- `prepare_attachment`: 127 (SQL-like string)
### `app/services/bilingual.py`
- `<module/class>`: 34 (join()); 36 (join()); 1020 (join())
- `_font_cache_dir`: 113 (join())
- `_is_transparent`: 496 (SQL-like string)
- `_join_shaped`: 212 (join())
- `_shape_with_fonttools`: 606 (join()); 610 (join())
- `_shaped_font_path`: 126 (join())
- `inject_urdu_labels`: 1071 (SQL-like string); 1102 (join())
### `app/services/bill_urdu.py`
- `_detail_rows`: 210 (join())
- `_qr_line`: 411 (join())
- `_qr_payload`: 538 (join())
- `assemble`: 487 (join())
- `build_document`: 672 (join())
### `app/services/bill_verify.py`
- `_clean_bill_no`: 202 (join())
- `_item_name_urdu`: 346 (.query)
- `_lan_address`: 144 (connect())
- `load_bill`: 424 (.query); 426 (.query)
### `app/services/billing.py`
- `_get_or_create_bill_counter`: 200 (.query)
- `_latest_entry_for_bill_refs`: 681 (.query)
- `_lookup_bill`: 800 (.query); 805 (.query); 810 (.query); 817 (.query); 822 (.query); 827 (.query)
- `_max_used_auto_bill_seq`: 310 (.query); 310 (query())
- `_peek_next_bill_seq`: 244 (.query)
- `find_bill_conflict`: 459 (rollback()); 474 (.query); 493 (.query); 509 (.query); 525 (.query); 541 (.query); 557 (.query); 567 (.query)
- `get_next_bill_no`: 255 (SQL-like string); 269 (execute()); 270 (SQL-like string); 273 (execute()); 274 (SQL-like string); 287 (execute()); 288 (SQL-like string)
### `app/services/booking_cancel_plan.py`
- `_booking_allocations`: 70 (.query); 70 (join()); 70 (query())
- `_material_key`: 47 (join())
- `_return_sources`: 158 (.query)
- `_void_sale_entries`: 107 (.query)
- `build_client_booking_cancel_plan`: 267 (.query); 267 (join()); 274 (.query); 284 (.query)
### `app/services/cash_day_recon.py`
- `_movement_minor`: 285 (.query); 285 (query())
- `_refresh_lock_totals`: 116 (.query)
- `_resync_forward_days`: 744 (.query); 744 (query()); 748 (.query); 748 (query()); 753 (.query); 753 (query())
- `_resync_locked_day`: 715 (SQL-like string)
- `_sync_difference`: 649 (.query); 662 (.query)
- `account_positions_for_date`: 424 (rollback()); 432 (.query); 436 (.query); 460 (.query)
- `clear_account_reconciliation_state`: 219 (.query); 219 (query()); 224 (.query); 232 (.query); 240 (.query); 240 (query()); 244 (.query); 254 (commit()); 256 (rollback())
- `close_shift`: 564 (join()); 634 (commit())
- `delete_count`: 1002 (rollback()); 1007 (SQL-like string); 1009 (.query); 1025 (commit())
- `get_day_lock`: 531 (.query)
- `import_saved_differences`: 796 (.query); 796 (query()); 806 (.query); 813 (commit())
- `lock_day`: 893 (rollback()); 902 (.query); 951 (commit())
- `position_belongs_to_account`: 91 (SQL-like string)
- `purge_stale_reconciliation_state`: 128 (SQL-like string); 141 (.query); 145 (.query); 160 (.query); 175 (.query); 179 (.query); 179 (query()); 197 (commit()); 199 (rollback())
- `refresh_differences`: 786 (commit())
- `save_count`: 827 (rollback()); 832 (SQL-like string); 835 (.query); 870 (commit())
- `shift_closes_for_date`: 536 (.query)
- `unlock_day`: 990 (.query); 994 (commit())
### `app/services/cash_flow_svc.py`
- `_automatic_cash_opening_balance`: 189 (.query)
- `_blob`: 2089 (join())
- `_cash_flow_in_out_between`: 146 (.query); 153 (.query)
- `_cash_flow_net_between`: 105 (.query); 111 (.query)
- `_cf_build_tx_fields`: 1465 (join())
- `_cf_category_entry_rows`: 1168 (.query)
- `_cf_category_is_used`: 1100 (.query); 1103 (.query); 1103 (query()); 1107 (.query)
- `_cf_category_sub_ids`: 1152 (.query); 1152 (query())
- `_cf_company_accounts`: 549 (.query)
- `_cf_creator_lookup`: 458 (.query); 481 (.query)
- `_cf_ensure_indexes`: 613 (SQL-like string); 618 (execute()); 622 (commit()); 629 (rollback())
- `_cf_find_category`: 699 (.query)
- `_cf_find_party`: 734 (.query)
- `_cf_find_subcategory`: 716 (.query)
- `_cf_party_reference_counts`: 1084 (.query); 1090 (.query)
- `_legacy_adjustments_total`: 120 (.query)
- `categories_for_direction`: 2191 (.query)
- `cf_category_entry_counts`: 1172 (SQL-like string)
- `cf_used_category_ids`: 1006 (SQL-like string); 1013 (.query); 1013 (query()); 1017 (.query); 1017 (query()); 1019 (.query); 1019 (query())
- `cf_used_party_ids`: 1036 (SQL-like string); 1042 (.query); 1042 (query()); 1051 (.query); 1051 (query()); 1055 (.query); 1055 (query())
- `cf_used_subcategory_ids`: 1029 (.query); 1029 (query())
- `collect_cash_flow_rows`: 1844 (.query); 1850 (.query); 1863 (.query); 1878 (.query); 1878 (query())
- `delete_cf_category`: 1113 (SQL-like string); 1125 (join()); 1128 (SQL-like string); 1138 (.query)
- `delete_cf_party`: 1324 (SQL-like string); 1337 (.query); 1343 (join()); 1344 (SQL-like string)
- `delete_cf_subcategory`: 1305 (SQL-like string); 1309 (.query); 1312 (SQL-like string)
- `purge_cf_category_entries`: 1197 (SQL-like string); 1232 (.query); 1232 (query()); 1239 (.query); 1271 (.query); 1290 (.query)
- `rename_cf_category`: 967 (.query)
- `rename_cf_subcategory`: 990 (.query)
- `save_cf_category`: 774 (.query)
- `save_cf_subcategory`: 823 (.query)
- `save_manual_cash_flow_entry`: 1559 (.query); 1577 (SQL-like string); 1581 (SQL-like string); 1584 (SQL-like string)
- `subcategories_for_category`: 2201 (.query)
- `update_manual_cash_flow_entry`: 1688 (SQL-like string)
- `validate_manual_cash_flow`: 1510 (SQL-like string); 1520 (SQL-like string)
- `void_manual_cash_flow_entry`: 1735 (SQL-like string)
### `app/services/cement_conversion.py`
- `allocate_source_lots`: 153 (join())
- `conversion_detail`: 592 (.query); 601 (.query)
- `conversion_history`: 539 (.query)
- `conversion_layer_remaining`: 414 (.query)
- `create_conversion`: 235 (.query)
- `reverse_conversion`: 445 (.query)
### `app/services/codes.py`
- `_material_category_code_segment`: 129 (join())
- `_next_material_code_for_category`: 149 (.query)
- `generate_client_code`: 87 (.query)
- `generate_material_code`: 101 (.query)
### `app/services/constants.py`
- `<module/class>`: 615 (SQL-like string); 629 (join()); 630 (join()); 632 (join()); 633 (join()); 635 (join())
### `app/services/daily_backup.py`
- `<module/class>`: 1 (SQL-like string)
- `_email_body`: 562 (join()); 582 (join())
- `_record`: 694 (commit())
- `_seal_rollback_journal`: 294 (SQL-like string); 304 (connect()); 306 (SQL-like string); 306 (execute()); 307 (SQL-like string); 307 (execute()); 308 (commit()); 309 (SQL-like string)
- `_smtp_send`: 496 (.query); 502 (join())
- `_validate_database`: 348 (connect()); 350 (SQL-like string); 350 (execute()); 355 (execute()); 356 (SQL-like string); 362 (SQL-like string); 362 (execute())
- `create_daily_backup`: 398 (connect()); 399 (connect())
- `get_settings`: 127 (commit())
- `run_daily_backup`: 613 (commit()); 615 (rollback()); 667 (commit())
### `app/services/db_busy.py`
- `<module/class>`: 1 (SQL-like string); 64 (SQL-like string)
- `_reset_session`: 141 (rollback())
### `app/services/decision_ledger.py`
- `build_category_summary`: 246 (.query); 250 (.query); 256 (.query)
### `app/services/delivery_rent_groups.py`
- `_allocation_rows`: 264 (.query); 264 (join()); 279 (join())
- `_entry_payload`: 184 (join())
- `_legacy_rows`: 297 (.query); 297 (outerjoin())
- `_norm`: 78 (join())
- `_payment_payload`: 149 (join())
- `_payment_rows`: 343 (.query)
- `_recompute`: 252 (join())
- `_sale_ids_with_allocations`: 287 (.query); 287 (query())
- `build_delivery_rent_groups`: 395 (.query)
### `app/services/drafts.py`
- `_client_booked_material_returnable_qty_map`: 279 (.query); 279 (group_by()); 279 (query()); 292 (.query); 292 (group_by()); 292 (query())
- `_client_material_returnable_qty_map`: 225 (.query); 225 (group_by()); 225 (query()); 243 (.query); 243 (group_by()); 243 (query())
- `_infer_driver_name_from_refs`: 375 (.query)
- `_parse_transaction_return_type`: 368 (SQL-like string)
### `app/services/drawer.py`
- `_drawer_filtered_queries`: 120 (.query); 124 (.query); 133 (.query)
- `_drawer_upsert_category`: 104 (.query)
### `app/services/driver_payments.py`
- `_allocation_due_minor`: 171 (.query)
- `_normalise_method`: 73 (SQL-like string)
- `_pick_allocation`: 182 (.query); 182 (join())
- `_validate_account_for_method`: 88 (SQL-like string)
- `delete_driver_payment`: 377 (SQL-like string); 393 (.query); 406 (SQL-like string)
- `driver_outstanding_minor`: 133 (.query); 133 (join()); 143 (join()); 144 (.query); 152 (.query)
- `reconcile_driver_payments`: 542 (.query); 544 (.query); 579 (.query); 590 (.query)
- `save_driver_payment`: 210 (.query); 250 (SQL-like string); 268 (SQL-like string)
- `settle_driver_fifo`: 428 (.query); 450 (.query); 450 (join()); 496 (join()); 497 (.query); 507 (.query)
### `app/services/edit_policy.py`
- `<module/class>`: 1 (SQL-like string)
- `resolve_payment_account`: 234 (.query); 245 (.query)
### `app/services/entries_register.py`
- `_account_maps`: 294 (.query)
- `_deleted_audit_rows`: 2025 (.query); 2026 (SQL-like string); 2108 (.query)
- `_party_maps`: 306 (.query); 307 (.query)
- `collect_entries`: 485 (.query); 486 (.query); 487 (.query); 488 (.query); 489 (.query); 494 (.query); 495 (.query); 496 (.query); 497 (.query); 498 (.query); 499 (.query); 500 (.query); 505 (.query); 745 (.query); 786 (.query); 1567 (.query); 1602 (.query); 1645 (.query); 1673 (.query); 1870 (.query); 1899 (.query); 1930 (.query); 1960 (.query)
- `register_csv_rows`: 2420 (join())
- `search_blob`: 178 (join())
### `app/services/entry_seq.py`
- `<module/class>`: 1 (SQL-like string)
- `_db_high`: 62 (execute()); 68 (execute())
- `highest_seq`: 158 (execute()); 159 (SQL-like string)
- `install_listeners`: 151 (join())
### `app/services/errors.py`
- `_trim_log`: 277 (join())
- `_write_lock_free`: 126 (SQL-like string); 137 (connect()); 141 (SQL-like string); 141 (execute()); 142 (execute())
- `begin_write_transaction`: 154 (SQL-like string); 199 (rollback()); 200 (SQL-like string)
- `error_text`: 97 (join())
- `install_error_handling`: 591 (connect())
- `record_exception`: 342 (rollback())
### `app/services/files_pdf.py`
- `_disable_response_cache`: 403 (SQL-like string)
- `_human_doc_title`: 353 (join())
- `save_photo`: 431 (join()); 433 (join())
### `app/services/finance_clients.py`
- `_client_balance_as_of`: 465 (.query); 469 (.query); 474 (.query)
- `_compute_client_financial_summary`: 116 (.query); 116 (query()); 120 (.query); 120 (query()); 128 (.query); 128 (query()); 131 (.query); 131 (query()); 134 (.query); 134 (query()); 138 (.query); 138 (query()); 145 (.query); 145 (query()); 161 (.query); 161 (query())
- `_pending_cancel_credit_for_client`: 336 (.query)
- `_resolve_cancel_display_amount`: 259 (.query); 264 (.query); 272 (.query); 277 (.query)
### `app/services/financial_ledgers.py`
- `_booking_undelivered_by_booking`: 1252 (.query)
- `_booking_undelivered_value`: 1229 (.query)
- `_cancel_rate_lookup`: 294 (.query); 314 (.query)
- `_client_maps`: 245 (.query)
- `_client_of`: 1293 (.query); 1296 (.query)
- `_client_snapshot`: 389 (.query); 391 (.query); 393 (.query); 395 (.query); 397 (.query); 407 (.query)
- `_client_snapshot_for`: 482 (.query); 490 (.query); 503 (.query); 513 (.query); 526 (.query); 543 (.query)
- `_delivery_person_rows`: 1900 (.query); 1900 (join()); 1937 (.query); 1960 (.query)
- `_norm`: 111 (join())
- `_supplier_rows`: 1548 (.query); 1558 (.query); 1632 (join())
- `account_ok`: 1462 (join())
- `build_party_financial_ledger`: 2248 (.query); 2292 (.query)
- `build_purchase_payables`: 2339 (.query); 2352 (.query); 2360 (.query)
- `build_supplier_payable_overview`: 1762 (.query); 1768 (.query); 1772 (.query)
- `cash_receipt_components`: 1186 (.query); 1186 (query()); 1194 (.query); 1194 (query()); 1198 (.query); 1198 (query())
- `due_on_delivered_goods`: 1303 (.query); 1312 (.query); 1332 (.query)
- `financial_integrity_audit`: 2153 (.query); 2185 (.query); 2186 (.query); 2188 (.query); 2189 (.query); 2191 (.query); 2192 (.query); 2194 (.query); 2196 (.query); 2197 (.query)
- `group_ledger_rows_by_day`: 2128 (join())
- `name_clause`: 468 (join())
- `text_ok`: 1453 (join())
### `app/services/full_wipe.py`
- `<module/class>`: 1 (SQL-like string)
- `_active_import_jobs`: 147 (execute()); 148 (SQL-like string)
- `_null_out_foreign_keys`: 156 (SQL-like string); 182 (execute()); 183 (SQL-like string)
- `_wipe_once`: 203 (SQL-like string); 243 (SQL-like string); 243 (execute()); 249 (execute()); 262 (SQL-like string); 262 (execute()); 268 (join()); 272 (execute())
- `wipe_all_business_data`: 286 (SQL-like string); 315 (rollback())
### `app/services/grn_cancel.py`
- `<module/class>`: 1 (SQL-like string)
- `grn_linked_payments`: 16 (.query)
### `app/services/grn_consumption.py`
- `_booking_context`: 306 (.query); 310 (.query)
- `_client_canonical`: 282 (.query)
- `_entry_looks_booked`: 328 (join())
- `_load_allocations`: 243 (.query); 243 (join()); 243 (query())
- `_load_issues`: 361 (.query); 370 (.query); 370 (join()); 370 (query()); 431 (.query); 431 (query()); 443 (.query); 443 (query()); 483 (.query)
- `_load_lots`: 196 (.query); 202 (.query)
- `_norm`: 118 (join())
- `_service_names`: 152 (.query)
- `build_grn_consumption`: 804 (.query)
- `material_key`: 93 (join())
### `app/services/grn_costing.py`
- `_bulk_cash_paid`: 887 (.query)
- `_bulk_charge_recipient_paid`: 321 (.query)
- `_bulk_charges`: 153 (.query)
- `_bulk_grn_payments`: 280 (.query); 292 (.query)
- `_bulk_items`: 131 (.query)
- `_cash_paid_minor`: 906 (.query)
- `_legacy_marked_payments`: 256 (.query); 264 (.query)
- `_paid_minor_for`: 1554 (.query)
- `_payment_rows`: 924 (.query)
- `active_charges`: 394 (.query)
- `active_items`: 370 (.query)
- `charge_recipient_paid_minor`: 601 (.query)
- `get_or_create_party`: 515 (.query)
- `supplier_level_applied_minor`: 770 (.query); 796 (.query)
- `sync_charges_from_form`: 1543 (.query)
### `app/services/grn_costs.py`
- `_grns_in_scope`: 120 (.query)
- `grn_cost_supplier_options`: 106 (.query)
### `app/services/grn_edit.py`
- `_material`: 207 (.query)
- `_stock_entry_rows`: 99 (.query)
- `recost_consuming_sales`: 316 (.query); 316 (join())
### `app/services/grn_payments.py`
- `grn_payment_integrity`: 369 (.query); 374 (.query)
- `open_supplier_obligations`: 410 (.query)
- `post_supplier_payment`: 508 (SQL-like string); 588 (join())
- `save_grn_payment`: 124 (.query); 137 (SQL-like string); 252 (.query); 292 (join())
- `void_grn_payment`: 331 (SQL-like string); 343 (.query); 356 (SQL-like string)
### `app/services/grn_svc.py`
- `_find_grn_auto_supplier_payment`: 116 (.query)
- `_grn_parse_time`: 265 (join())
- `_sync_grn_auto_supplier_payment`: 146 (.query)
- `sync_grn_entry_timestamps`: 325 (.query)
### `app/services/health.py`
- `_collect_health_counts`: 269 (.query); 269 (query()); 270 (.query); 270 (query()); 271 (.query); 271 (query()); 272 (.query); 272 (query()); 273 (.query); 273 (query()); 274 (.query); 274 (query())
- `_db_debug_counts`: 92 (SQL-like string); 92 (execute()); 96 (SQL-like string); 96 (execute()); 101 (SQL-like string); 101 (execute())
- `_db_health_check_after_bootstrap`: 410 (join())
- `_guard_db_integrity`: 233 (SQL-like string); 248 (connect()); 250 (SQL-like string); 250 (execute()); 260 (join())
- `_health_counts_raw`: 289 (connect()); 293 (execute()); 294 (SQL-like string)
- `note_db_shrink`: 421 (SQL-like string)
- `rebaseline_after_full_import`: 173 (connect()); 179 (execute()); 180 (SQL-like string); 198 (SQL-like string)
### `app/services/import_artifacts.py`
- `purge_expired_failed_artifacts`: 97 (SQL-like string)
- `verify_post_import_integrity`: 53 (SQL-like string); 53 (execute()); 56 (SQL-like string); 56 (execute())
### `app/services/import_jobs.py`
- `import_browse_history`: 293 (.query)
- `import_cancel_job`: 324 (commit())
- `import_delete_upload`: 157 (.query); 161 (SQL-like string); 166 (commit())
- `import_get_upload`: 149 (.query)
- `import_list_uploads`: 141 (.query)
- `import_start_job`: 172 (.query); 195 (commit()); 211 (commit())
- `import_upload_file`: 131 (commit())
### `app/services/instance_files.py`
- `<module/class>`: 32 (SQL-like string)
- `_create_empty_sqlite`: 99 (connect()); 101 (SQL-like string); 101 (execute()); 102 (SQL-like string); 102 (execute()); 103 (SQL-like string); 103 (execute()); 104 (commit())
- `_normalise_journal_mode`: 91 (SQL-like string); 93 (SQL-like string)
- `ensure_instance_runtime`: 113 (SQL-like string)
### `app/services/ledgers.py`
- `_build_client_ledger_rows`: 241 (.query); 249 (.query); 252 (.query); 256 (.query); 263 (.query); 337 (.query); 363 (join()); 515 (.query); 599 (.query); 608 (.query)
- `_build_supplier_ledger_rows`: 724 (.query); 730 (.query)
- `_client_all_active_bills`: 1008 (.query)
- `_client_history_receipts`: 963 (.query); 969 (.query); 976 (.query); 982 (.query)
- `_client_history_summary`: 1023 (.query); 1023 (query()); 1027 (.query); 1027 (query()); 1031 (.query); 1031 (query()); 1036 (.query); 1036 (query()); 1040 (.query); 1040 (query()); 1044 (.query); 1044 (query()); 1050 (.query); 1050 (join()); 1050 (query())
- `_extract_receipt_block`: 830 (join())
- `_line_items_text`: 237 (join()); 239 (join())
- `_payment_receipt_pending_bill_rows`: 1085 (.query)
- `_render_client_history_receipt`: 876 (.query); 877 (.query); 910 (.query)
- `client_material_summary`: 119 (.query); 119 (group_by()); 119 (query())
- `client_movement_rows`: 141 (.query)
### `app/services/legacy_migration.py`
- `import_run`: 105 (.query); 113 (.query); 125 (commit())
- `template_workbook`: 49 (join()); 52 (.query)
- `validate_upload`: 85 (.query); 95 (commit())
### `app/services/loan_register.py`
- `_party_movement_totals`: 234 (.query); 234 (query()); 239 (.query); 239 (query())
- `_sync_party_movement_descriptions`: 148 (.query)
- `_validate_cash_account`: 214 (SQL-like string)
- `annotate_party_movements`: 177 (.query)
- `create_loan_party`: 277 (.query)
- `delete_loan_party`: 438 (SQL-like string); 443 (.query); 446 (SQL-like string); 454 (SQL-like string)
- `delete_principal_movement`: 732 (SQL-like string); 744 (.query); 769 (SQL-like string); 785 (.query); 796 (SQL-like string)
- `record_principal_movement`: 479 (SQL-like string); 491 (.query)
- `update_loan_party`: 353 (.query); 369 (.query); 369 (query())
- `update_principal_movement`: 594 (SQL-like string); 596 (SQL-like string)
### `app/services/locks.py`
- `acquire_system_lock`: 89 (SQL-like string); 104 (.query); 104 (query()); 124 (commit()); 133 (commit()); 147 (commit())
- `release_system_lock`: 163 (.query); 163 (query()); 170 (commit())
### `app/services/lookups.py`
- `<module/class>`: 162 (SQL-like string)
- `_service_cache`: 271 (.query); 271 (query())
- `ensure_client_master_for_name`: 131 (join()); 134 (.query); 143 (.query)
- `get_client_by_input`: 89 (.query); 93 (.query); 100 (.query); 104 (.query)
- `get_material_by_input`: 176 (.query); 179 (.query)
- `get_or_create_delivery_person`: 521 (.query); 533 (execute()); 534 (SQL-like string); 547 (execute()); 549 (SQL-like string); 555 (execute()); 556 (SQL-like string)
- `get_service_by_input`: 306 (.query); 311 (.query)
- `get_supplier_by_input`: 512 (.query)
### `app/services/maintenance.py`
- `_validate_sqlite`: 128 (connect()); 130 (SQL-like string); 130 (execute()); 134 (execute()); 135 (SQL-like string)
- `cleanup_owned_temp`: 340 (SQL-like string)
- `create_backup`: 254 (connect()); 255 (connect())
- `restore_backup`: 396 (connect()); 397 (connect()); 426 (connect()); 427 (connect())
### `app/services/notify.py`
- `_build_notification_rows`: 92 (.query); 93 (.query); 93 (group_by()); 93 (query())
- `_mark_pending_bill_paid_and_stop_reminders`: 166 (.query)
- `_resolve_reminder_with_contact`: 209 (commit())
### `app/services/open_cement.py`
- `linked_open_materials`: 124 (.query)
- `material_by_name`: 76 (.query); 80 (.query); 88 (.query)
- `open_cement_category`: 38 (.query)
- `open_cement_materials`: 104 (.query)
- `source_materials_for_conversion`: 147 (.query)
- `sources_with_open_cement_links`: 175 (.query); 175 (query()); 188 (.query)
### `app/services/payments_crud.py`
- `_client_payment_source`: 245 (.query)
- `_latest_reconciliation`: 148 (.query)
- `_locked_day_end`: 178 (.query)
- `_normalise_method`: 108 (SQL-like string)
- `_payment_payload_hash`: 89 (join())
- `_resolve_client`: 229 (.query); 233 (.query)
- `_transaction_sums`: 900 (.query)
- `_transaction_sums_sql`: 825 (.query); 825 (query()); 838 (group_by())
- `_validate_account_for_method`: 134 (SQL-like string)
- `active_cash_bank_accounts`: 219 (.query)
- `active_clients`: 211 (.query)
- `active_suppliers`: 215 (.query)
- `delete_client_payment`: 573 (SQL-like string); 580 (SQL-like string); 593 (SQL-like string)
- `delete_supplier_payment`: 762 (SQL-like string); 769 (SQL-like string); 780 (.query); 793 (SQL-like string)
- `ledger_balances_bulk`: 881 (.query)
- `reconcile_account`: 971 (.query)
- `save_client_payment`: 327 (SQL-like string); 345 (.query); 390 (SQL-like string); 430 (SQL-like string)
- `save_supplier_payment`: 609 (SQL-like string); 616 (.query); 667 (SQL-like string); 677 (SQL-like string)
### `app/services/pdf_layout.py`
- `_border_colour`: 374 (join())
- `_build_table`: 776 (join())
- `_column_widths`: 1257 (join()); 1258 (join())
- `_fallback_flowables`: 1000 (join()); 1003 (join())
- `_inline_text`: 603 (join())
- `_paragraph`: 895 (join())
- `_rl_colour`: 830 (join())
- `layout`: 657 (join())
- `raw_text`: 312 (join())
- `resolve`: 513 (join())
### `app/services/permissions.py`
- `load_user`: 148 (rollback())
### `app/services/presence.py`
- `_mirror_to_login_session`: 129 (SQL-like string); 138 (SQL-like string); 138 (execute()); 139 (execute()); 140 (commit())
- `close_presence`: 177 (execute()); 178 (SQL-like string); 181 (commit())
- `live_sessions`: 191 (.query)
- `record_heartbeat`: 88 (SQL-like string); 88 (execute()); 91 (.query); 91 (query()); 115 (commit())
- `user_presence_summary`: 244 (.query)
### `app/services/pricing.py`
- `resolve_line_discounts`: 334 (join())
### `app/services/profit_loss.py`
- `__init__`: 509 (.query); 512 (.query); 529 (.query); 541 (.query); 551 (.query); 566 (.query); 570 (.query); 584 (.query); 587 (.query); 591 (.query); 607 (.query); 608 (.query); 609 (.query); 610 (.query); 623 (.query); 624 (.query)
- `_audit_for`: 3710 (.query); 3717 (.query)
- `_clean_display_note`: 347 (join())
- `_explorer_rows`: 3233 (join())
- `_filter_options`: 3426 (join()); 3442 (.query); 3443 (.query)
- `_financial_position`: 3365 (.query)
- `_norm`: 121 (join())
- `_recover_bill_candidates`: 2371 (join())
- `_registered_service_keys`: 437 (.query)
- `_service_classifier`: 446 (.query)
- `add_other_events`: 2534 (.query); 2541 (.query); 2638 (.query); 2662 (.query); 2693 (.query); 2727 (.query)
- `add_standalone_dispatch`: 2039 (join())
- `build_profit_loss_report`: 3485 (SQL-like string)
- `build_transaction_detail`: 3823 (.query); 3827 (.query)
- `entry_looks_booked`: 1428 (join())
- `material_cost`: 1739 (join())
- `plan_event`: 1374 (join())
### `app/services/profit_loss_breakdown.py`
- `_norm`: 116 (join())
### `app/services/profit_loss_exports.py`
- `build_profit_loss_excel`: 87 (join())
- `cost_layer_text`: 40 (join())
- `source_grn_text`: 49 (join())
### `app/services/public_url.py`
- `normalize_public_origin`: 33 (.query)
- `resolve_public_base_url`: 70 (.query)
### `app/services/qr_code.py`
- `_data_codewords`: 308 (join())
### `app/services/recon_counter.py`
- `_find_existing`: 194 (.query)
- `_find_leg`: 235 (.query)
- `_refresh_forward_lock_openings`: 786 (.query); 786 (query()); 795 (.query); 816 (.query)
- `_settings`: 111 (.query)
- `counter_accounts`: 202 (.query)
- `counter_drift`: 689 (.query)
- `counter_invariants`: 716 (.query)
- `day_posted_abs_total`: 845 (.query)
- `difference_summary`: 855 (.query)
- `ensure_counter_accounts`: 185 (commit())
- `open_differences`: 622 (.query)
- `post_difference`: 443 (commit())
- `postable_differences`: 829 (.query)
- `posted_differences`: 629 (.query)
- `resolve_difference`: 545 (SQL-like string); 612 (commit())
- `reverse_posting`: 490 (commit())
### `app/services/recovery.py`
- `_consume_root_recovery_code`: 117 (.query)
- `_create_root_recovery_codes`: 99 (.query)
- `_generate_root_recovery_codes_plain`: 92 (join()); 93 (join())
### `app/services/return_discounts.py`
- `_candidates`: 70 (.query); 70 (join()); 70 (query()); 90 (.query); 90 (join()); 90 (query())
- `_returned_before`: 118 (.query); 118 (join()); 118 (query())
### `app/services/risk.py`
- `_material_ledger_recent`: 98 (.query); 120 (.query)
### `app/services/sales_core.py`
- `_allocate_booking_quantities_for_sale_item`: 704 (.query); 704 (join()); 718 (.query); 723 (.query); 723 (query())
- `_booking_allocated_qty_map`: 686 (.query); 686 (group_by()); 686 (join()); 686 (query())
- `_client_booking_unit_price_map`: 877 (.query); 881 (.query); 886 (.query); 908 (.query)
- `_cost_rate_for_grn_item`: 172 (.query)
- `_cost_rate_for_material`: 112 (.query); 112 (join()); 112 (query()); 147 (.query)
- `_delete_sale_grn_allocations`: 410 (.query); 412 (.query)
- `_direct_sale_payload_hash`: 504 (join()); 505 (join()); 506 (join()); 507 (join()); 508 (join()); 509 (join()); 510 (join()); 523 (join())
- `_grn_consumed_qty_map`: 199 (.query); 199 (join()); 199 (query()); 209 (group_by())
- `_grn_fifo_lots_for_material`: 246 (.query); 246 (join()); 246 (query())
- `_refresh_grn_item_locks`: 377 (.query)
- `_sync_delivery_rent_for_sale`: 1046 (.query)
- `_void_sale_booking_allocations`: 802 (.query)
- `_void_sale_grn_allocations`: 397 (.query)
### `app/services/schema.py`
- `_accounting_backfill_needed`: 598 (SQL-like string); 600 (SQL-like string); 602 (SQL-like string); 603 (SQL-like string); 608 (execute()); 612 (rollback())
- `_backfill_accounting_integrity_columns`: 634 (execute()); 635 (SQL-like string); 637 (commit()); 643 (.query); 645 (.query); 666 (.query); 683 (.query); 695 (.query); 717 (execute()); 721 (execute()); 725 (commit()); 727 (rollback())
- `_backfill_legacy_payment_discounts_to_waive_off`: 513 (.query); 519 (.query); 541 (commit()); 543 (rollback())
- `_backfill_line_discounts`: 311 (execute()); 312 (SQL-like string); 316 (rollback()); 324 (execute()); 325 (SQL-like string); 330 (execute()); 331 (SQL-like string); 334 (execute()); 335 (SQL-like string); 353 (execute()); 354 (SQL-like string); 360 (execute()); 361 (SQL-like string); 368 (commit()); 370 (rollback())
- `_backfill_sale_delivery_persons_from_legacy`: 550 (.query); 550 (query()); 553 (.query); 568 (commit()); 570 (rollback())
- `_bootstrap_database`: 1344 (rollback()); 1363 (rollback()); 1455 (.query); 1461 (commit()); 1463 (rollback())
- `_ensure_account_classification_columns`: 1209 (SQL-like string); 1209 (execute()); 1232 (execute()); 1233 (SQL-like string); 1236 (rollback()); 1237 (commit()); 1239 (rollback()); 1242 (SQL-like string); 1242 (execute()); 1249 (execute()); 1250 (SQL-like string); 1253 (rollback()); 1256 (execute()); 1260 (commit()); 1262 (rollback()); 1268 (.query); 1282 (commit()); 1284 (rollback())
- `_ensure_account_type_compat`: 758 (SQL-like string); 758 (execute()); 762 (execute()); 763 (SQL-like string); 766 (execute()); 767 (SQL-like string); 770 (commit()); 772 (rollback())
- `_ensure_audit_log_retention`: 869 (SQL-like string); 869 (execute()); 871 (commit()); 875 (rollback())
- `_ensure_auto_bill_unique_indexes`: 815 (execute()); 816 (SQL-like string); 831 (execute()); 832 (SQL-like string); 837 (execute()); 838 (execute()); 843 (commit()); 845 (rollback())
- `_ensure_bill_counter_namespace_defaults`: 376 (SQL-like string); 376 (execute()); 380 (execute()); 381 (SQL-like string); 384 (commit()); 386 (rollback())
- `_ensure_client_code_unique_index`: 916 (SQL-like string); 930 (execute()); 931 (SQL-like string); 941 (execute()); 945 (commit()); 947 (rollback())
- `_ensure_daydiff_posting_index`: 1084 (execute()); 1089 (commit()); 1091 (rollback())
- `_ensure_default_admin`: 1290 (.query); 1309 (commit())
- `_ensure_delivery_person_payment_accounting_columns`: 464 (SQL-like string); 464 (execute()); 472 (execute()); 473 (SQL-like string); 476 (rollback()); 477 (execute()); 478 (SQL-like string); 482 (execute()); 483 (SQL-like string); 487 (execute()); 488 (SQL-like string); 490 (execute()); 491 (SQL-like string); 493 (execute()); 497 (execute()); 501 (commit()); 503 (rollback())
- `_ensure_delivery_person_payments_table`: 414 (SQL-like string); 414 (execute()); 428 (execute()); 431 (execute()); 434 (execute()); 437 (commit()); 439 (rollback())
- `_ensure_direct_sale_idempotency_index`: 777 (SQL-like string); 785 (execute()); 789 (commit()); 791 (rollback())
- `_ensure_discount_columns`: 198 (SQL-like string); 198 (execute()); 203 (SQL-like string); 203 (execute()); 204 (commit()); 206 (rollback())
- `_ensure_document_archive_columns`: 210 (SQL-like string); 227 (SQL-like string); 227 (execute()); 233 (SQL-like string); 233 (execute()); 234 (commit()); 236 (rollback())
- `_ensure_line_discount_columns`: 240 (SQL-like string); 276 (SQL-like string); 276 (execute()); 283 (SQL-like string); 283 (execute()); 284 (commit()); 286 (rollback())
- `_ensure_loan_party_two_way_schema`: 1095 (SQL-like string); 1102 (execute()); 1103 (SQL-like string); 1115 (connect()); 1117 (SQL-like string); 1117 (execute()); 1135 (join()); 1136 (join()); 1138 (SQL-like string); 1138 (execute()); 1139 (SQL-like string); 1139 (execute()); 1141 (execute()); 1142 (execute()); 1143 (SQL-like string); 1156 (execute()); 1157 (SQL-like string); 1159 (execute()); 1160 (SQL-like string); 1160 (execute()); 1161 (execute()); 1162 (execute()); 1163 (execute()); 1164 (execute()); 1167 (execute()); 1173 (SQL-like string); 1173 (execute()); 1176 (SQL-like string); 1176 (execute())
- `_ensure_material_categories`: 181 (.query); 184 (commit()); 186 (rollback())
- `_ensure_model_columns`: 159 (execute()); 160 (commit()); 160 (rollback()); 163 (commit()); 173 (rollback())
- `_ensure_on`: 136 (SQL-like string); 144 (SQL-like string)
- `_ensure_password_plain_purged`: 892 (execute()); 893 (SQL-like string); 906 (SQL-like string); 906 (execute()); 907 (commit()); 912 (rollback())
- `_ensure_performance_indexes`: 1187 (execute()); 1188 (commit()); 1190 (rollback())
- `_ensure_recon_counter_classification`: 741 (execute()); 742 (SQL-like string); 746 (commit()); 748 (rollback())
- `_ensure_user_password_column`: 98 (SQL-like string); 98 (execute()); 101 (SQL-like string); 101 (execute()); 103 (SQL-like string); 103 (execute()); 104 (commit()); 106 (rollback())
- `_ensure_user_permission_defaults`: 576 (SQL-like string); 576 (execute()); 580 (execute()); 581 (SQL-like string); 584 (commit()); 586 (rollback())
- `_ensure_waive_off_table`: 392 (SQL-like string); 392 (execute()); 407 (commit()); 409 (rollback())
- `_exec`: 170 (execute())
- `_release_stale_system_locks`: 1316 (execute()); 1317 (SQL-like string); 1321 (commit()); 1323 (rollback())
- `ensure_open_khata_client`: 965 (.query); 982 (rollback())
### `app/services/sidebar_nav.py`
- `_new_category_key`: 801 (join())
- `effective_layout`: 619 (.query); 624 (.query); 631 (rollback())
- `reset_layout`: 937 (.query); 938 (.query); 939 (commit()); 941 (rollback())
- `save_layout`: 918 (.query); 919 (.query); 926 (commit()); 928 (rollback())
### `app/services/stock_adjustments.py`
- `build_material_cost_map`: 246 (.query)
- `estimate_adjustment_cost`: 174 (join()); 184 (.query)
- `hard_delete_stock_adjustment`: 611 (SQL-like string)
- `system_stock_as_of`: 100 (.query); 100 (query())
- `update_stock_adjustment`: 519 (SQL-like string)
### `app/services/supplier_ledger_shift.py`
- `_cash_flow_entry_query`: 193 (.query)
- `_cash_flow_party_query`: 174 (.query)
- `_cash_flow_party_used`: 1019 (.query)
- `_latest_shift_payload`: 804 (.query)
- `_legacy_entry_query`: 198 (.query)
- `_source_grn_query`: 121 (.query)
- `_source_payment_query`: 137 (.query)
- `_swap_name`: 1014 (join())
- `create_target_supplier`: 360 (.query)
- `preview_supplier_ledger_shift`: 247 (.query); 256 (.query); 266 (.query)
- `reclaim_supplier_ledger`: 845 (.query); 856 (.query); 899 (.query); 905 (.query); 916 (.query); 930 (.query)
- `shift_supplier_ledger`: 505 (.query); 510 (.query); 539 (.query); 563 (.query)
### `app/services/terms.py`
- `get_active_terms`: 16 (.query)
- `get_selected_terms`: 37 (.query)
### `app/services/time_money.py`
- `_norm_text`: 189 (join())
### `app/services/tracking_db.py`
- `<module/class>`: 1 (SQL-like string)
- `ensure_tracking_runtime`: 95 (connect()); 97 (SQL-like string); 97 (execute()); 100 (SQL-like string); 100 (execute()); 103 (SQL-like string); 103 (execute()); 104 (commit())
- `migrate_embedded_tracking_tables`: 131 (connect()); 135 (execute()); 136 (SQL-like string); 137 (join())
- `wipe_tracking_rows`: 163 (SQL-like string); 176 (.query); 176 (query())
### `app/services/urdu_names.py`
- `word`: 210 (join()); 223 (join())
### `app/services/urdu_receipt.py`
- `<module/class>`: 147 (join())
- `_font_path`: 210 (join())
- `_html_text`: 1868 (join())
- `_html_urdu_markup`: 1892 (join())
- `_rl_colour`: 1473 (join())
- `_style_text`: 1750 (join())
- `register_latin_fonts`: 222 (join())
- `render_html`: 1741 (join())
### `app/services/urdu_text.py`
- `_rl_color`: 196 (join())
- `flush`: 820 (join())
- `pua_text`: 115 (join())
- `text`: 657 (join())
### `app/services/v44_schema.py`
- `has_any_table`: 69 (execute()); 70 (SQL-like string)
- `initialize_v44_database`: 94 (connect()); 96 (SQL-like string); 96 (execute()); 117 (executescript()); 121 (execute()); 122 (SQL-like string); 128 (commit()); 131 (rollback())
- `is_v44_database`: 52 (execute()); 53 (SQL-like string); 56 (execute()); 57 (SQL-like string)
### `app/services/void_purge.py`
- `<module/class>`: 1 (SQL-like string)
- `all_ids`: 99 (SQL-like string); 99 (execute())
- `cols`: 94 (SQL-like string); 94 (execute())
- `count_voided_rows`: 218 (connect()); 221 (execute()); 222 (SQL-like string); 224 (SQL-like string); 224 (execute()); 227 (execute()); 228 (SQL-like string); 232 (execute()); 233 (SQL-like string)
- `purge_voided_rows`: 74 (SQL-like string); 85 (connect()); 86 (SQL-like string); 86 (execute()); 88 (execute()); 89 (SQL-like string); 113 (execute()); 114 (SQL-like string); 124 (execute()); 125 (SQL-like string); 145 (SQL-like string); 146 (join()); 149 (execute()); 161 (execute()); 162 (SQL-like string); 174 (SQL-like string); 174 (execute()); 179 (SQL-like string); 179 (executemany()); 181 (execute()); 182 (SQL-like string); 196 (commit()); 198 (rollback())
### `app/services/void_rebuild.py`
- `_active_direct_sale_items_generate_entries`: 1501 (.query); 1544 (.query)
- `_apply_settlement_to_pending_bills_for_client`: 1808 (.query)
- `_atomic_restore_direct_sale_with_tracking`: 1339 (.query); 1349 (.query); 1350 (.query)
- `_atomic_void_direct_sale_with_tracking`: 1287 (.query); 1293 (.query); 1294 (.query)
- `_auto_repair_orphaned_entries`: 180 (rollback())
- `_cascade_sale_returns`: 1439 (.query)
- `_detect_orphaned_void_entries`: 129 (.query); 143 (.query)
- `_get_bill_consistency_status`: 203 (.query); 225 (.query)
- `_payment_generated_pending_bills`: 647 (.query)
- `_rebuild_direct_sale_pending_bills`: 1781 (.query); 1786 (.query)
- `_rebuild_material_totals`: 2183 (SQL-like string); 2191 (.query); 2191 (group_by()); 2191 (query()); 2197 (.query); 2197 (group_by()); 2197 (query()); 2213 (.query)
- `_reopen_bills_settled_by_payment`: 445 (.query); 458 (.query); 465 (.query)
- `_set_booking_void_state`: 408 (.query)
- `_set_direct_sale_void_state`: 1479 (.query); 1480 (.query)
- `_set_entry_void_state`: 368 (.query); 383 (.query)
- `_set_grn_void_state`: 289 (.query); 300 (.query)
- `_set_material_return_void_state`: 258 (.query); 264 (.query)
- `_set_payment_receipt_pending_bill_void_state`: 352 (.query)
- `_set_payment_void_state`: 1234 (.query)
- `_sync_booking_pending_bill`: 1615 (.query)
- `_sync_direct_sale_pending_bill`: 1707 (.query); 1729 (.query); 1740 (.query)
- `_track_entry_ids_for_sale`: 1260 (.query)
- `_unvoid_direct_sale_entries_and_apply_stock`: 1408 (.query); 1418 (.query)
- `_void_direct_sale_entries_and_restore_stock`: 1382 (.query); 1396 (.query)
- `hard_delete_payment`: 505 (SQL-like string); 553 (.query); 559 (.query); 565 (.query)
- `hard_delete_pending_bill`: 588 (SQL-like string); 604 (.query); 606 (.query)
- `hard_delete_supplier`: 834 (SQL-like string); 857 (.query); 866 (.query); 875 (SQL-like string); 881 (.query); 899 (SQL-like string); 900 (join()); 910 (.query); 916 (.query); 919 (.query); 919 (query()); 921 (.query); 922 (.query); 927 (.query); 933 (.query); 947 (.query); 964 (.query)
- `hard_delete_transaction`: 652 (SQL-like string); 661 (.query); 665 (.query); 670 (.query); 672 (.query); 672 (query()); 675 (.query); 685 (.query); 707 (.query); 708 (.query); 709 (.query); 710 (.query); 712 (.query); 726 (.query); 737 (.query); 751 (.query); 752 (.query); 765 (.query); 786 (SQL-like string); 792 (SQL-like string); 800 (.query); 804 (.query); 806 (.query); 806 (query()); 809 (.query); 812 (.query)
- `rebuild_direct_sale_effects`: 1913 (.query)
- `rebuild_invoice_orphan_effects`: 2031 (.query); 2033 (.query); 2044 (.query); 2050 (.query); 2059 (.query)
- `rebuild_material_ledger`: 2012 (.query); 2014 (.query)
- `rebuild_pending_bills`: 1857 (.query); 1858 (.query); 1859 (.query); 1865 (.query); 1866 (.query); 1867 (.query); 1869 (.query); 1894 (.query)
- `repair_transaction_by_bill_no`: 2158 (.query); 2165 (.query); 2172 (.query); 2174 (.query)
- `shift_grn_to_supplier`: 1065 (.query)
- `transfer_supplier`: 1118 (.query); 1139 (.query); 1147 (.query); 1157 (.query)
- `validate_transaction_consistency`: 2115 (.query); 2125 (.query)
### `app/services/waive.py`
- `_client_waive_off_total`: 100 (.query); 125 (.query)
- `_sync_direct_sale_waive_off`: 203 (.query)
- `_sync_payment_waive_off`: 148 (.query)
### `app/services/wipe.py`
- `_enforce_tenant_wipe_backup_retention`: 453 (.query); 465 (commit())
- `_null_self_references`: 235 (SQL-like string); 253 (.query); 253 (query())
- `_wipe_dataset_preview_map`: 478 (.query); 479 (.query); 480 (.query); 505 (.query); 506 (.query)
- `accounts_domain_post_reset`: 340 (.query); 340 (query()); 348 (.query); 348 (query()); 357 (.query); 357 (query())
- `execute_domain_wipe`: 278 (SQL-like string); 305 (SQL-like string); 309 (.query); 309 (query())
- `purge_daily_reconciliation_state`: 123 (.query); 123 (query()); 124 (.query); 124 (query()); 130 (.query); 130 (query()); 136 (.query); 136 (query()); 149 (.query); 149 (query()); 158 (.query); 158 (query())
- `q`: 470 (.query)
- `rebuild_account_balances_from_ledger`: 191 (.query); 191 (group_by()); 191 (query()); 198 (.query); 198 (group_by()); 198 (query()); 213 (.query); 213 (query())
- `verify_accounts_domain_wipe_integrity`: 391 (.query); 391 (query()); 400 (.query); 400 (query()); 404 (.query); 404 (query()); 405 (.query); 405 (query()); 406 (.query); 406 (query()); 407 (.query); 407 (query()); 408 (.query); 408 (query()); 416 (.query); 416 (query())
### `blueprints/accounts/account_form.py`
- `_resolve_linked_entity`: 82 (.query); 86 (SQL-like string); 97 (.query); 101 (SQL-like string)
- `validate_account_form`: 166 (SQL-like string); 168 (SQL-like string); 170 (SQL-like string); 214 (SQL-like string); 223 (.query)
### `blueprints/accounts/accounts_crud.py`
- `_apply_balance_adjustment`: 563 (.query)
- `account_data`: 283 (.query)
- `account_ledger`: 193 (.query); 215 (.query); 234 (.query)
- `add_account`: 166 (commit()); 170 (rollback()); 174 (rollback())
- `add_account_category`: 70 (.query); 79 (commit())
- `api_add_account_category`: 914 (.query); 920 (commit()); 926 (commit())
- `delete_account`: 622 (SQL-like string); 626 (SQL-like string); 632 (.query); 643 (.query); 643 (query()); 651 (SQL-like string); 658 (commit()); 662 (SQL-like string); 674 (commit()); 677 (rollback()); 678 (SQL-like string); 679 (SQL-like string)
- `delete_account_category_route`: 882 (SQL-like string); 886 (.query); 888 (.query); 897 (commit()); 898 (SQL-like string)
- `edit_account`: 332 (.query); 411 (commit()); 415 (rollback()); 418 (rollback()); 420 (SQL-like string)
- `edit_account_category_route`: 838 (.query); 846 (.query); 859 (.query); 863 (commit()); 864 (SQL-like string)
- `manage_accounts`: 31 (.query)
- `manage_categories`: 790 (.query); 796 (commit()); 803 (commit()); 808 (.query); 811 (.query); 811 (group_by()); 811 (query())
- `reconcile_account`: 728 (.query); 731 (.query); 756 (commit()); 765 (rollback()); 768 (rollback())
- `reconciliations`: 696 (.query); 711 (.query)
- `toggle_account`: 600 (.query); 617 (commit())
- `toggle_account_category_route`: 873 (.query); 875 (commit())
### `blueprints/accounts/dashboard.py`
- `dashboard`: 26 (.query); 26 (query()); 37 (.query); 37 (query()); 42 (.query); 53 (.query); 53 (query()); 62 (.query); 62 (query()); 73 (.query); 73 (query()); 80 (.query); 80 (query()); 86 (.query); 86 (query()); 134 (.query); 135 (.query); 139 (.query); 153 (.query); 175 (.query); 179 (.query); 179 (join()); 186 (.query)
### `blueprints/accounts/extra.py`
- `audit_trail`: 34 (.query); 63 (.query); 66 (.query)
### `blueprints/accounts/grn_payments.py`
- `_supplier_grn_rows`: 486 (.query)
- `grn_expenses_pay_from_modal`: 395 (SQL-like string); 421 (SQL-like string); 439 (commit()); 441 (join()); 446 (rollback()); 449 (rollback())
- `grn_payment_save`: 258 (SQL-like string); 283 (commit()); 285 (join()); 288 (rollback()); 291 (rollback())
- `grn_payment_void`: 310 (commit()); 315 (rollback())
- `grn_payments`: 136 (SQL-like string); 145 (.query); 214 (.query)
- `pay_grn_save`: 595 (commit()); 597 (rollback()); 601 (rollback()); 615 (join())
### `blueprints/accounts/helpers.py`
- `_account_categories`: 240 (.query)
- `_active_accounts`: 244 (.query)
- `_active_clients`: 162 (.query)
- `_active_suppliers`: 167 (.query)
- `_apply_payment_to_pending_bills`: 326 (.query)
- `_backfill_legacy_account_groups`: 289 (.query); 304 (commit())
- `_company_accounts`: 228 (.query); 234 (.query)
- `_ensure_default_account_categories`: 275 (.query); 284 (commit())
- `_get_or_create_bill_counter`: 66 (.query)
- `_grn_has_active_auto_payment`: 21 (.query)
- `_max_existing_seq_for_namespace`: 78 (.query)
- `_resolve_client`: 124 (.query)
- `_resolve_supplier`: 142 (.query); 145 (.query)
- `_reverse_balance_effect`: 370 (.query); 374 (.query)
- `_supplier_payable_summary`: 195 (.query)
### `blueprints/accounts/kpis.py`
- `api_client_payments_today`: 10 (.query)
- `api_expenditures_today`: 108 (.query); 124 (.query); 136 (.query); 138 (.query); 153 (join())
- `api_receipts_today`: 167 (.query); 183 (.query); 199 (.query)
- `api_supplier_payments_today`: 34 (.query); 34 (join()); 51 (.query); 63 (.query); 75 (.query)
- `kpi_bank_accounts`: 685 (.query)
- `kpi_cash_accounts`: 663 (.query)
- `kpi_cash_money`: 635 (.query); 640 (.query)
- `kpi_client_payments`: 246 (.query); 259 (.query); 273 (.query)
- `kpi_expenditures`: 427 (.query); 448 (.query); 461 (.query); 463 (.query); 474 (join())
- `kpi_receipts`: 525 (.query); 531 (.query); 542 (.query)
- `kpi_supplier_payments`: 328 (.query); 328 (join()); 342 (.query); 377 (.query)
### `blueprints/accounts/loans.py`
- `add_loan_movement`: 242 (commit()); 246 (rollback()); 249 (rollback())
- `add_loan_party`: 121 (commit()); 123 (rollback()); 127 (rollback())
- `delete_loan_movement`: 297 (SQL-like string); 307 (commit()); 310 (SQL-like string); 316 (rollback()); 317 (SQL-like string); 319 (rollback()); 320 (SQL-like string); 321 (SQL-like string)
- `delete_loan_party_route`: 204 (SQL-like string); 210 (commit()); 211 (SQL-like string); 216 (rollback()); 217 (SQL-like string); 219 (rollback()); 220 (SQL-like string); 221 (SQL-like string)
- `edit_loan_movement`: 279 (commit()); 282 (SQL-like string); 288 (rollback()); 289 (SQL-like string); 291 (rollback()); 293 (SQL-like string)
- `edit_loan_party`: 167 (commit()); 170 (SQL-like string); 175 (rollback()); 176 (SQL-like string); 178 (rollback()); 179 (SQL-like string); 180 (SQL-like string)
- `loan_register`: 46 (.query); 51 (.query)
- `toggle_loan_party_route`: 190 (commit()); 195 (rollback()); 196 (SQL-like string); 198 (rollback())
### `blueprints/accounts/payments.py`
- `client_payment_data`: 567 (.query)
- `client_payment_save`: 518 (SQL-like string); 548 (commit()); 554 (rollback()); 557 (rollback())
- `client_payment_void`: 254 (.query); 258 (commit()); 263 (rollback()); 266 (rollback()); 267 (SQL-like string); 268 (SQL-like string)
- `client_payments`: 71 (.query); 79 (outerjoin()); 131 (.query); 133 (.query)
- `expenditures`: 285 (.query); 300 (.query); 312 (join()); 317 (.query); 331 (.query); 341 (join()); 357 (join()); 383 (.query); 383 (query()); 390 (.query); 390 (query()); 397 (.query); 397 (query()); 405 (.query); 405 (query()); 412 (.query); 412 (query()); 427 (.query); 434 (.query)
- `receipts`: 483 (.query); 489 (.query)
- `supplier_payment_data`: 680 (.query)
- `supplier_payment_delete`: 709 (SQL-like string); 712 (SQL-like string); 716 (.query); 720 (commit()); 725 (rollback()); 728 (rollback()); 729 (SQL-like string); 730 (SQL-like string)
- `supplier_payment_save`: 609 (SQL-like string); 657 (commit()); 662 (join()); 667 (rollback()); 670 (rollback())
- `supplier_payments`: 169 (.query); 177 (outerjoin()); 207 (.query); 209 (.query)
### `blueprints/accounts/register.py`
- `all_entries_register`: 88 (.query); 89 (.query); 90 (.query)
### `blueprints/accounts/transactions.py`
- `add_transaction`: 285 (.query); 288 (SQL-like string); 294 (SQL-like string); 329 (.query); 334 (SQL-like string); 338 (.query); 340 (SQL-like string); 366 (commit()); 379 (rollback()); 390 (.query); 392 (SQL-like string); 399 (.query); 401 (SQL-like string); 422 (.query); 426 (SQL-like string); 447 (.query); 451 (SQL-like string); 472 (.query); 476 (SQL-like string); 491 (.query); 493 (SQL-like string); 524 (SQL-like string); 579 (commit()); 584 (rollback()); 587 (rollback())
- `add_transfer`: 610 (SQL-like string); 637 (commit()); 640 (rollback()); 643 (rollback())
- `delete_account_transaction`: 60 (SQL-like string); 63 (SQL-like string); 64 (.query); 101 (.query); 125 (SQL-like string); 132 (commit()); 135 (rollback()); 138 (rollback()); 139 (SQL-like string); 140 (SQL-like string)
- `edit_account_transaction`: 147 (.query); 180 (.query); 198 (commit()); 233 (commit()); 236 (rollback())
- `transfers`: 34 (.query)
- `void_transaction`: 56 (SQL-like string)
### `blueprints/client_followup/__init__.py`
- `<module/class>`: 1 (SQL-like string)
### `blueprints/client_followup/_common.py`
- `ensure_tabs`: 276 (.query); 288 (commit())
- `next_note_no`: 126 (SQL-like string); 127 (.query); 127 (query()); 128 (.query); 128 (query())
- `ordered_tabs`: 242 (.query)
- `search_clients`: 366 (.query)
- `sync_alarm`: 160 (commit())
- `tab_counts_map`: 321 (.query); 321 (group_by()); 321 (query())
- `unique_tab_slug`: 231 (.query)
### `blueprints/client_followup/api.py`
- `<module/class>`: 1 (SQL-like string)
- `api_alarm_state`: 370 (commit()); 373 (.query); 391 (commit())
- `api_board`: 280 (commit()); 284 (.query); 315 (join()); 327 (commit()); 339 (.query)
- `api_create`: 463 (commit())
- `api_delete`: 553 (SQL-like string); 567 (commit())
- `api_done`: 523 (commit())
- `api_missed`: 604 (commit())
- `api_reopen`: 546 (commit())
- `api_snooze`: 497 (commit())
- `api_tabs_create`: 130 (.query); 147 (commit()); 149 (rollback())
- `api_tabs_delete`: 217 (SQL-like string); 229 (SQL-like string); 233 (.query); 247 (commit())
- `api_tabs_update`: 161 (SQL-like string); 181 (.query); 203 (commit()); 205 (rollback())
### `blueprints/data_lab.py`
- `correct_bill`: 233 (.query); 238 (.query); 239 (.query); 241 (.query); 242 (commit())
- `legacy_import`: 255 (.query); 260 (.query); 261 (.query); 262 (commit())
- `upload`: 176 (.query); 210 (commit())
- `view_basket`: 222 (.query); 224 (.query)
### `blueprints/import_export/_pages_email_file.py`
- `email_file`: 38 (.query); 43 (.query); 52 (.query); 61 (.query)
### `blueprints/import_export/_pages_execute_import.py`
- `execute_import`: 76 (SQL-like string); 120 (commit()); 132 (rollback())
### `blueprints/import_export/_pages_export_data.py`
- `export_data`: 19 (.query); 26 (.query); 37 (.query); 56 (.query); 101 (join()); 119 (.query); 147 (.query); 147 (query()); 150 (.query)
### `blueprints/import_export/_pages_full_db.py`
- `full_db_import`: 378 (.query); 378 (query()); 382 (.query); 382 (query()); 510 (SQL-like string); 519 (join()); 535 (join())
### `blueprints/import_export/_pages_full_raw_import.py`
- `full_raw_import`: 112 (rollback())
### `blueprints/import_export/_pages_full_raw_import_history.py`
- `full_raw_import_history`: 19 (join()); 36 (join())
### `blueprints/import_export/_pages_transfer_import.py`
- `transfer_import`: 167 (join()); 184 (join()); 194 (rollback()); 213 (SQL-like string); 239 (join()); 246 (rollback())
### `blueprints/import_export/engine.py`
- `_restore_users_from_excel`: 147 (SQL-like string); 205 (.query); 258 (join())
- `_run_full_raw_import_bytes`: 374 (SQL-like string); 485 (execute()); 487 (execute()); 492 (execute()); 494 (execute()); 496 (rollback()); 585 (join()); 629 (execute()); 632 (execute()); 640 (join()); 658 (join()); 669 (join()); 707 (rollback()); 712 (commit())
- `_run_master_import_bytes`: 839 (SQL-like string); 850 (SQL-like string); 863 (SQL-like string); 866 (SQL-like string); 869 (SQL-like string); 939 (.query); 950 (SQL-like string); 953 (SQL-like string); 956 (SQL-like string); 959 (SQL-like string); 962 (SQL-like string); 970 (.query); 1009 (.query); 1017 (.query); 1019 (.query); 1061 (join()); 1072 (rollback()); 1074 (join()); 1080 (commit())
- `_short_import_error`: 82 (join())
- `_tables_in_fk_order`: 270 (SQL-like string)
- `_upsert_pending_bill_from_booking`: 12 (.query); 21 (.query)
- `_write_full_import_report`: 310 (join()); 333 (join())
### `blueprints/import_export/export_build.py`
- `_build_full_raw_export_bytes`: 291 (execute()); 312 (join())
- `_build_master_export_bytes`: 70 (outerjoin()); 253 (.query)
### `blueprints/import_export/hash_io.py`
- `_create_full_raw_backup`: 283 (join()); 287 (join())
- `_list_data_upgrade_excels`: 217 (join())
- `_normalize_excel_cell`: 104 (SQL-like string)
- `_snapshot_sqlite_db`: 250 (join()); 252 (join())
### `blueprints/import_export/misc_helpers.py`
- `_flatten_single_root_folder`: 157 (join()); 161 (join())
- `_master_import_worker`: 268 (rollback())
- `generate_client_code`: 72 (.query)
- `import_master`: 367 (rollback())
- `transfer_export`: 194 (SQL-like string); 207 (join())
### `blueprints/import_export/scope.py`
- `_capture_guard_counts`: 87 (.query); 88 (.query); 89 (.query); 90 (.query); 91 (.query); 92 (.query); 93 (.query)
- `_scoped_model_query`: 81 (.query)
### `blueprints/import_export/sheets_master_party.py`
- `_process_clients`: 12 (.query); 15 (SQL-like string)
- `_process_material_categories`: 120 (.query)
- `_process_materials`: 143 (.query); 152 (.query); 154 (.query)
- `_process_pending_bills`: 72 (.query); 88 (.query); 91 (SQL-like string)
### `blueprints/import_export/sheets_master_supply.py`
- `_process_grn`: 15 (.query); 17 (.query); 20 (SQL-like string)
- `_process_grn_charges`: 111 (.query); 113 (.query); 140 (.query)
- `_process_grn_items`: 57 (.query); 59 (.query); 69 (.query); 75 (.query)
### `blueprints/import_export/sheets_master_tx.py`
- `_process_booking_items`: 223 (.query); 225 (.query); 234 (.query); 240 (.query)
- `_process_bookings`: 182 (.query); 186 (SQL-like string)
- `_process_dispatch`: 68 (.query); 72 (.query); 77 (.query); 107 (.query); 136 (.query)
- `_process_payments`: 273 (.query); 275 (SQL-like string)
- `_process_sale_items`: 361 (.query); 366 (.query); 375 (.query); 381 (.query)
- `_process_sales`: 316 (.query); 318 (.query); 321 (SQL-like string)
### `blueprints/import_export/triage.py`
- `_build_report_label`: 76 (join())
- `_list_full_raw_reports`: 107 (join()); 108 (join())
- `full_raw_import_report`: 88 (join())
### `blueprints/inventory/cement_conversion.py`
- `_resolve_material_input`: 54 (SQL-like string)
- `cement_conversion_reverse`: 345 (commit()); 349 (SQL-like string); 354 (commit()); 362 (rollback()); 365 (rollback())
- `cement_conversion_save`: 232 (SQL-like string); 235 (SQL-like string); 272 (commit()); 281 (commit()); 290 (rollback()); 293 (rollback())
### `blueprints/inventory/daily.py`
- `daily_transactions`: 23 (.query); 33 (.query); 33 (query()); 36 (.query); 36 (query()); 43 (.query); 43 (query()); 50 (.query); 50 (query()); 71 (.query); 72 (.query); 84 (.query); 92 (.query); 98 (.query); 106 (.query); 111 (.query); 142 (.query); 156 (.query); 165 (.query); 165 (query()); 170 (.query); 170 (query()); 176 (.query); 176 (query()); 189 (.query); 243 (.query); 267 (.query); 269 (.query); 272 (.query); 277 (.query); 280 (.query); 280 (query())
- `populate_meta`: 298 (.query)
### `blueprints/inventory/lost_ledger.py`
- `_apply_lost_ledger_filters`: 78 (.query)
- `lost_ledger`: 137 (.query); 163 (.query); 262 (.query); 264 (.query); 264 (query())
- `lost_ledger_add`: 411 (commit()); 420 (commit()); 428 (rollback()); 431 (rollback())
- `lost_ledger_delete`: 512 (SQL-like string); 526 (SQL-like string); 537 (commit()); 541 (SQL-like string); 546 (commit())
- `lost_ledger_edit`: 491 (commit()); 500 (commit()); 503 (rollback()); 506 (rollback()); 507 (SQL-like string)
- `lost_ledger_export`: 557 (.query)
### `blueprints/inventory/stock.py`
- `_grn_receipt_history`: 325 (.query); 347 (.query)
- `stock_summary`: 32 (.query); 41 (.query); 45 (.query); 51 (.query); 55 (.query); 60 (.query); 64 (.query); 64 (query()); 78 (group_by()); 81 (.query); 81 (query()); 91 (group_by()); 94 (.query); 98 (.query); 111 (.query); 149 (.query); 165 (.query); 165 (group_by()); 165 (query()); 180 (.query); 180 (group_by()); 180 (query()); 212 (.query); 213 (.query)
- `stock_summary_save_physical`: 286 (commit()); 296 (commit()); 297 (join()); 309 (rollback()); 312 (rollback())
### `blueprints/module_template.py`
- `<module/class>`: 1 (SQL-like string); 204 (SQL-like string)
- `delete_item`: 110 (SQL-like string); 113 (SQL-like string)
### `blueprints/payment_promises.py`
- `_pending_promise_totals`: 104 (.query)
- `alarm_state`: 195 (.query)
- `api_board`: 75 (.query)
- `complete`: 230 (.query); 237 (commit())
- `create`: 223 (commit())
- `delete`: 265 (SQL-like string); 270 (SQL-like string); 272 (.query); 274 (commit())
- `parties_search`: 142 (.query); 165 (.query)
- `reset`: 246 (.query); 261 (commit())
### `blueprints/tasker/__init__.py`
- `<module/class>`: 1 (SQL-like string)
### `blueprints/tasker/_common.py`
- `_format_timing_duration`: 414 (join())
- `_resolve_client_code`: 161 (.query)
- `get_or_create_settings`: 646 (.query)
- `next_task_no`: 601 (SQL-like string); 612 (.query); 612 (query()); 613 (.query); 613 (query()); 618 (.query); 618 (query()); 625 (rollback())
- `run_auto_clean`: 702 (SQL-like string); 709 (.query); 727 (.query); 741 (commit()); 743 (rollback())
- `search_clients`: 753 (.query)
- `search_materials`: 769 (.query)
- `sync_alarms`: 371 (commit())
### `blueprints/tasker/api.py`
- `_board_query`: 68 (.query)
- `_confirm_delete`: 544 (SQL-like string)
- `_match`: 106 (join())
- `_task_for_request`: 316 (.query); 321 (.query)
- `api_alarm_state`: 260 (rollback()); 262 (.query)
- `api_board`: 86 (rollback()); 122 (.query); 122 (group_by()); 122 (query()); 134 (.query); 134 (join()); 134 (query()); 164 (commit())
- `api_cleanup`: 666 (SQL-like string); 698 (SQL-like string); 703 (.query); 724 (commit())
- `api_create_task`: 394 (rollback()); 405 (commit())
- `api_get_settings`: 553 (.query); 555 (.query)
- `api_save_settings`: 592 (commit())
- `api_task_action`: 415 (.query); 474 (commit())
- `api_task_delete`: 599 (SQL-like string); 602 (SQL-like string); 609 (SQL-like string); 611 (.query); 617 (commit())
- `api_task_detail`: 288 (.query)
- `api_task_open_sale`: 207 (.query); 224 (rollback()); 232 (commit())
- `api_task_reset_deadline`: 488 (.query); 527 (commit())
- `api_tasks_bulk_delete`: 624 (SQL-like string); 631 (SQL-like string); 647 (SQL-like string); 649 (.query); 654 (commit())
### `cash_flow_reconciliation_helpers.py`
- `_has_table`: 55 (execute()); 56 (SQL-like string); 61 (rollback())
- `_table_columns`: 89 (SQL-like string); 89 (execute()); 91 (rollback())
- `create_reconciliation`: 155 (join()); 156 (join()); 157 (SQL-like string); 159 (execute()); 160 (commit()); 163 (rollback()); 169 (execute()); 171 (SQL-like string); 186 (commit()); 188 (rollback()); 216 (join()); 217 (SQL-like string); 217 (join()); 219 (execute()); 220 (commit()); 223 (rollback())
- `delete_reconciliation`: 360 (SQL-like string); 365 (execute()); 367 (SQL-like string); 373 (rollback()); 378 (execute()); 379 (SQL-like string); 382 (commit()); 384 (rollback()); 388 (execute()); 390 (SQL-like string); 405 (commit()); 407 (rollback()); 413 (execute()); 414 (SQL-like string); 417 (commit()); 420 (rollback())
- `get_reconciliation_history`: 442 (SQL-like string); 457 (SQL-like string); 465 (execute()); 467 (rollback())
- `migrate_legacy_record`: 493 (execute()); 495 (SQL-like string); 501 (rollback()); 516 (SQL-like string); 516 (join()); 517 (join()); 520 (execute()); 521 (commit()); 524 (rollback()); 547 (SQL-like string); 547 (join()); 548 (join()); 551 (execute()); 552 (commit()); 555 (rollback())
- `update_reconciliation`: 244 (SQL-like string); 267 (execute()); 269 (SQL-like string); 275 (rollback()); 282 (join()); 288 (execute()); 290 (SQL-like string); 295 (commit()); 297 (rollback()); 303 (execute()); 305 (SQL-like string); 324 (commit()); 326 (rollback()); 340 (join()); 342 (execute()); 343 (SQL-like string); 346 (commit()); 349 (rollback())
### `full_db_sync/__init__.py`
- `<module/class>`: 1 (SQL-like string)
### `full_db_sync/cli.py`
- `_summarize`: 84 (join())
- `main`: 193 (SQL-like string); 198 (SQL-like string)
### `full_db_sync/engine.py`
- `_delete_one`: 202 (SQL-like string); 202 (execute())
- `_fk_dependency_order`: 180 (SQL-like string); 180 (execute())
- `_fk_violations`: 142 (SQL-like string); 142 (execute())
- `_integrity_detail`: 135 (SQL-like string); 135 (execute())
- `_open`: 91 (connect()); 92 (SQL-like string); 92 (execute())
- `_read_meta`: 154 (execute()); 155 (SQL-like string); 160 (SQL-like string); 160 (execute())
- `_unique_index_plan`: 228 (SQL-like string); 228 (execute()); 233 (SQL-like string); 233 (execute()); 239 (execute()); 240 (SQL-like string); 248 (join()); 249 (join()); 251 (SQL-like string); 255 (execute())
- `backup_database`: 292 (connect())
- `clean_all_data`: 487 (SQL-like string); 508 (SQL-like string); 508 (execute()); 509 (SQL-like string); 509 (execute()); 510 (SQL-like string); 510 (execute()); 513 (SQL-like string); 513 (execute()); 514 (SQL-like string); 514 (execute()); 519 (SQL-like string); 519 (execute()); 526 (execute()); 527 (SQL-like string); 527 (execute()); 528 (SQL-like string); 528 (execute()); 533 (execute()); 535 (SQL-like string); 535 (execute()); 536 (SQL-like string); 536 (execute()); 539 (SQL-like string); 539 (execute()); 541 (execute()); 542 (SQL-like string); 542 (execute())
- `export_snapshot`: 338 (connect()); 377 (SQL-like string); 377 (execute()); 379 (execute()); 380 (SQL-like string); 393 (execute()); 394 (SQL-like string); 397 (executemany()); 398 (SQL-like string); 404 (SQL-like string); 404 (execute()); 405 (SQL-like string); 405 (execute())
- `import_snapshot`: 645 (SQL-like string); 645 (execute()); 695 (SQL-like string); 695 (execute()); 731 (join()); 732 (join()); 757 (SQL-like string); 757 (execute()); 764 (SQL-like string); 764 (execute()); 765 (SQL-like string); 765 (execute()); 766 (SQL-like string); 766 (execute()); 775 (SQL-like string); 775 (execute()); 778 (execute()); 786 (SQL-like string); 786 (execute()); 787 (SQL-like string); 787 (executemany()); 795 (join()); 796 (join()); 797 (SQL-like string); 798 (SQL-like string); 798 (join()); 802 (execute()); 803 (SQL-like string); 805 (SQL-like string); 805 (execute()); 809 (execute()); 810 (SQL-like string); 810 (join()); 813 (execute()); 824 (executemany()); 858 (join()); 866 (execute()); 870 (join()); 874 (execute()); 893 (execute()); 900 (execute()); 908 (execute()); 915 (SQL-like string); 915 (execute()); 916 (SQL-like string); 916 (execute()); 917 (SQL-like string); 917 (execute()); 925 (join())
- `list_user_tables`: 102 (execute()); 103 (SQL-like string)
- `table_columns`: 110 (SQL-like string); 110 (execute())
- `table_rows`: 123 (SQL-like string); 123 (execute())
### `full_db_sync/tracking.py`
- `<module/class>`: 1 (SQL-like string)
- `_connect`: 84 (connect()); 86 (connect()); 87 (SQL-like string); 87 (execute())
- `_replace_table`: 137 (execute()); 139 (execute()); 140 (SQL-like string); 140 (execute()); 142 (join()); 143 (SQL-like string); 146 (executemany())
- `_table_ddl`: 120 (execute()); 121 (SQL-like string)
- `append_tracking_tables`: 246 (SQL-like string); 246 (execute()); 247 (SQL-like string); 247 (execute()); 252 (execute()); 253 (SQL-like string); 257 (execute()); 259 (SQL-like string); 259 (execute()); 261 (SQL-like string); 261 (execute()); 262 (join()); 263 (SQL-like string); 265 (executemany()); 267 (SQL-like string); 267 (execute()); 270 (commit()); 272 (rollback())
- `drop_tracking_tables`: 290 (SQL-like string); 290 (execute()); 291 (SQL-like string); 291 (execute()); 295 (execute()); 297 (commit()); 299 (rollback())
- `merge_tracking_tables`: 166 (SQL-like string); 166 (execute()); 167 (SQL-like string); 167 (execute()); 172 (commit()); 174 (rollback())
- `split_tracking_tables`: 205 (SQL-like string); 205 (execute()); 206 (SQL-like string); 206 (execute()); 212 (execute()); 213 (commit()); 215 (rollback())
- `tables_present`: 95 (execute()); 96 (SQL-like string); 100 (SQL-like string); 100 (execute())
- `wipe_tracking_tables`: 307 (SQL-like string); 319 (SQL-like string); 319 (execute()); 320 (SQL-like string); 320 (execute()); 322 (execute()); 323 (SQL-like string); 327 (SQL-like string); 327 (execute()); 330 (execute()); 331 (SQL-like string); 332 (join()); 337 (commit()); 339 (rollback())
### `models/activity.py`
- `<module/class>`: 1 (SQL-like string)
### `models/cash.py`
- `<module/class>`: 427 (SQL-like string)
### `models/followup.py`
- `<module/class>`: 1 (SQL-like string); 53 (SQL-like string); 54 (SQL-like string); 108 (SQL-like string); 109 (SQL-like string)
### `models/helpers.py`
- `get_or_create_material_category`: 97 (.query)
### `models/imports.py`
- `<module/class>`: 39 (SQL-like string)
### `models/migration.py`
- `<module/class>`: 18 (SQL-like string)
### `models/ops_meta.py`
- `<module/class>`: 116 (SQL-like string); 131 (SQL-like string)
### `models/payment_promise.py`
- `<module/class>`: 19 (SQL-like string); 20 (SQL-like string)
### `models/sales.py`
- `<module/class>`: 46 (SQL-like string); 224 (SQL-like string); 331 (SQL-like string)
### `models/sidebar.py`
- `<module/class>`: 1 (SQL-like string)
### `models/stock.py`
- `<module/class>`: 79 (SQL-like string); 80 (SQL-like string); 183 (SQL-like string); 295 (SQL-like string)
### `models/tasker.py`
- `<module/class>`: 77 (SQL-like string); 78 (SQL-like string); 81 (SQL-like string); 82 (SQL-like string); 85 (SQL-like string); 86 (SQL-like string)
### `tests/test_account_payment_edit_time.py`
- `_linked_tx`: 76 (.query)
- `desk`: 62 (commit())
- `test_client_payment_edit_preserves_time_via_api_and_date_only`: 115 (commit())
- `test_client_payment_today_date_only_edit_and_day_lock_note_edit`: 223 (commit()); 248 (commit())
- `test_driver_grn_and_account_tx_edit_preserve_time`: 356 (commit()); 382 (commit()); 417 (commit()); 431 (commit()); 443 (commit())
- `test_supplier_payment_edit_preserves_time_via_api_and_date_only`: 267 (commit())
### `tests/test_booking_cancellation.py`
- `_post`: 90 (join())
- `test_cancel_revert_fallback_bill_and_exact_rate_for_duplicate_material`: 258 (commit()); 261 (.query); 266 (commit()); 272 (.query)
- `test_genuine_active_sale_is_not_offered_and_guard_is_atomic`: 179 (commit()); 192 (.query); 193 (.query)
- `test_legacy_dispatch_is_added_once_and_returns_net_legacy_before_known`: 245 (commit())
- `test_provided_snapshot_mirza_cancellation`: 302 (.query); 310 (.query); 313 (.query); 321 (.query); 322 (.query); 323 (.query); 324 (.query)
- `test_return_restores_backdated_allocation_lot_not_oldest_unallocated_lot`: 225 (commit()); 232 (.query)
- `test_returned_split_allocation_can_cancel_and_revert_exact_lots`: 108 (commit()); 133 (.query); 134 (.query); 135 (.query)
- `test_selection_flash_reports_only_selected_lines`: 162 (commit())
- `test_tiny_float_remainder_is_not_a_cancellable_row`: 282 (commit())
- `test_voided_sale_or_allocation_does_not_block_full_cancellation`: 206 (commit()); 212 (.query); 213 (.query)
### `tests/test_booking_rate_maintenance.py`
- `test_booking_status_and_internal_lookup_use_fifo_next_remaining_rate`: 71 (commit())
### `tests/test_booking_status_exclude_sale.py`
- `desk`: 77 (commit())
- `test_booking_status_excludes_the_edited_sale`: 156 (.query); 159 (.query); 237 (.query); 242 (.query); 246 (.query)
### `tests/test_cash_flow_master_data.py`
- `<module/class>`: 1 (SQL-like string)
- `_expense_option_values`: 1045 (SQL-like string); 1046 (SQL-like string)
- `test_a_suspended_category_is_never_silently_revived_by_an_entry`: 475 (commit()); 485 (.query)
- `test_a_suspended_subcategory_is_not_silently_revived_by_an_entry`: 495 (commit()); 503 (.query)
- `test_accounts_expense_form_reflects_category_edits_suspends_and_deletes_in_real_time`: 1071 (commit()); 1118 (.query)
- `test_accounts_expense_path_refuses_a_suspended_category`: 884 (commit()); 891 (.query)
- `test_accounts_expense_with_active_masters_still_posts_normally`: 1229 (commit()); 1245 (.query)
- `test_accounts_refuses_a_suspended_category_submitted_by_a_stale_tab`: 1146 (commit()); 1160 (.query)
- `test_accounts_refuses_a_suspended_party_submitted_by_a_stale_tab`: 1201 (commit()); 1215 (.query)
- `test_accounts_refuses_a_suspended_subcategory_submitted_by_a_stale_tab`: 1174 (commit()); 1189 (.query)
- `test_add_category_is_case_insensitive_and_trims`: 194 (.query); 195 (.query)
- `test_add_category_reports_instead_of_silently_overwriting_an_existing_one`: 726 (commit())
- `test_add_category_then_add_subcategory_under_it`: 166 (.query); 176 (.query)
- `test_add_category_with_a_suspended_name_asks_before_reviving_it`: 743 (commit())
- `test_add_subcategory_under_a_suspended_parent_is_refused`: 759 (commit()); 765 (.query)
- `test_an_old_expense_cannot_be_moved_to_a_different_suspended_category`: 1314 (commit()); 1321 (.query); 1328 (.query)
- `test_an_old_expense_stays_editable_after_its_category_is_suspended`: 1272 (commit()); 1285 (.query)
- `test_blank_category_name_is_refused`: 203 (.query)
- `test_delete_a_category_used_directly_is_refused`: 605 (commit()); 609 (SQL-like string); 613 (.query)
- `test_delete_a_category_used_only_by_a_voided_row_is_refused`: 644 (commit()); 647 (SQL-like string)
- `test_delete_a_category_used_only_through_a_subcategory_is_refused`: 625 (commit())
- `test_delete_a_used_subcategory_is_refused`: 701 (commit()); 704 (SQL-like string)
- `test_delete_an_unused_category_and_its_unused_subcategories`: 566 (commit()); 572 (.query)
- `test_delete_an_unused_subcategory`: 684 (commit())
- `test_deleting_a_category_whose_subcategories_are_already_loaded_works`: 576 (SQL-like string); 587 (commit()); 595 (.query)
- `test_every_master_data_route_needs_can_view_cash_flow`: 955 (commit()); 973 (.query); 974 (.query); 975 (.query)
- `test_invalid_category_direction_is_refused`: 211 (.query)
- `test_master_data_actions_redirect_back_to_the_master_panel`: 1007 (commit())
- `test_meta_categories_lists_only_active_rows_and_validates_input`: 826 (commit())
- `test_meta_categories_quick_add_never_revives_a_suspended_category`: 776 (commit()); 794 (commit())
- `test_meta_subcategories_quick_add_refuses_a_suspended_parent`: 811 (commit()); 817 (.query)
- `test_page_renders_master_panel_with_expected_controls`: 982 (commit())
- `test_party_edit_suspend_and_delete_follow_the_same_rules`: 909 (commit()); 925 (SQL-like string)
- `test_remove_entries_and_delete_empties_a_subcategory`: 1465 (commit()); 1468 (SQL-like string); 1476 (.query)
- `test_remove_entries_and_delete_empties_the_category_in_one_step`: 1372 (commit()); 1382 (commit()); 1405 (.query); 1407 (.query); 1412 (.query)
- `test_remove_entries_and_delete_is_not_the_data_error_flash_on_a_grn_party`: 1420 (SQL-like string); 1445 (commit()); 1450 (SQL-like string)
- `test_rename_can_change_the_direction_and_both_forms_are_accepted`: 248 (commit())
- `test_rename_refuses_a_name_another_category_already_uses`: 263 (commit())
- `test_rename_refuses_a_name_held_by_a_disabled_category`: 279 (commit())
- `test_rename_subcategory_updates_in_place_and_keeps_history`: 346 (commit())
- `test_rename_to_its_own_name_or_a_case_variant_is_allowed`: 292 (commit())
- `test_rename_updates_the_row_and_keeps_every_history_entry_linked`: 224 (commit())
- `test_rename_with_a_blank_name_is_refused_and_changes_nothing`: 307 (commit())
- `test_rename_with_an_unknown_direction_keeps_the_stored_one`: 322 (commit())
- `test_resolver_rejects_a_suspended_category_instead_of_reviving_it`: 843 (commit()); 847 (.query)
- `test_service_helpers_cover_the_same_rules`: 858 (commit())
- `test_source_labels_still_cover_the_manual_bucket`: 1030 (SQL-like string)
- `test_subcategory_names_are_unique_per_category_not_globally`: 367 (commit()); 379 (.query); 384 (.query); 386 (commit())
- `test_subcategory_needs_an_existing_parent`: 185 (.query)
- `test_suspend_and_restore_a_category`: 410 (commit())
- `test_suspended_category_is_not_offered_for_new_entries`: 454 (commit())
- `test_suspending_a_subcategory_keeps_its_category_untouched`: 512 (commit())
- `test_suspending_a_used_category_keeps_the_history_visible`: 432 (commit())
- `test_the_page_offers_delete_only_for_unused_categories`: 664 (commit())
- `test_the_used_category_row_offers_the_emptying_action`: 1489 (commit()); 1493 (SQL-like string)
- `test_unused_party_can_be_deleted`: 935 (commit())
- `test_voiding_a_categories_transactions_does_not_make_it_deletable`: 1341 (SQL-like string); 1349 (commit()); 1357 (SQL-like string)
### `tests/test_cement_conversion.py`
- `_add_unlinked_bagged_item`: 1286 (commit())
- `_convert`: 139 (commit())
- `_driver_id`: 1039 (.query); 1041 (commit()); 1042 (.query)
- `_form_source_options`: 1277 (SQL-like string); 1278 (SQL-like string)
- `_make_world`: 120 (commit())
- `_sell`: 334 (.query); 336 (.query); 338 (commit()); 339 (.query)
- `test_a_open_cement_category_is_idempotent_and_reserved`: 167 (.query)
- `test_b_grn_post_rejects_open_cement`: 211 (.query); 212 (.query)
- `test_b_historical_grn_rows_are_untouched`: 235 (.query); 244 (commit()); 245 (.query)
- `test_c_conversion_1_bag_leaves_99_bags_and_50_kg`: 267 (.query); 274 (.query)
- `test_c_rejects_cross_brand_and_unlinked_destination`: 314 (commit())
- `test_c_rejects_over_stock`: 295 (.query)
- `test_d_edit_modal_offers_keg_helper_for_saved_open_cement_sale`: 1262 (.query)
- `test_d_edit_sale_keg_helper_derives_kg`: 1226 (.query); 1228 (.query); 1249 (.query)
- `test_d_keg_helper_defaults_to_50kg_per_keg`: 1103 (.query)
- `test_d_keg_helper_derives_kg_from_kegs_and_kg_per_keg`: 1071 (.query); 1072 (.query)
- `test_d_keg_helper_ignores_bagged_rows`: 1133 (.query); 1144 (commit()); 1168 (.query)
- `test_d_sale_of_45kg_leaves_5kg`: 365 (.query); 366 (.query)
- `test_e_loss_of_5kg_empties_stock_and_posts_pnl_once`: 403 (commit()); 407 (.query)
- `test_f_reconciliation_sold_plus_loss_plus_remaining`: 449 (commit())
- `test_full_wipe_classifies_cement_conversion_tables`: 551 (commit()); 554 (commit()); 558 (.query); 559 (.query)
- `test_g_multiple_grn_rates_keep_layer_traceability`: 483 (commit()); 488 (.query)
- `test_h_brands_are_independent`: 588 (commit()); 598 (.query)
- `test_history_and_detail_and_reversal`: 629 (.query); 630 (.query)
- `test_j_backdate_restricted_user_cannot_convert_old_date`: 1180 (commit()); 1195 (.query); 1213 (.query)
- `test_j_concurrent_conversions_are_serialised`: 775 (join()); 779 (.query)
- `test_j_csrf_token_required`: 931 (.query); 945 (.query)
- `test_j_duplicate_submit_is_idempotent`: 669 (.query)
- `test_j_insufficient_stock_is_refused_and_atomic`: 718 (.query); 719 (.query)
- `test_j_permission_denied_for_unauthorized_role`: 789 (commit())
- `test_j_rollback_on_invalid_destination_leaves_no_partial_conversion`: 729 (commit()); 745 (.query); 746 (.query)
- `test_j_save_rejects_unlinked_destination`: 681 (commit()); 699 (.query)
- `test_k_materials_form_link_is_visible_on_the_conversion_screen`: 858 (commit()); 874 (.query); 889 (.query)
- `test_l_non_open_cement_row_link_does_not_count`: 1339 (commit())
- `test_l_service_items_are_never_conversion_sources`: 1372 (commit())
- `test_l_source_dropdown_drops_inactive_source_item`: 1322 (commit())
- `test_l_source_dropdown_drops_source_when_open_cement_link_is_inactive`: 1309 (commit())
- `test_material_brands_page_repairs_and_shows_open_cement_category`: 518 (commit())
- `test_migration_0018_upgrades_an_existing_database_copy`: 973 (commit()); 975 (connect()); 976 (SQL-like string); 976 (execute()); 978 (execute()); 982 (SQL-like string); 982 (execute()); 985 (commit()); 986 (SQL-like string); 986 (execute()); 998 (connect()); 999 (SQL-like string); 999 (execute()); 1001 (SQL-like string); 1001 (execute()); 1003 (execute()); 1004 (SQL-like string); 1007 (connect()); 1008 (SQL-like string); 1008 (execute())
### `tests/test_client_followup.py`
- `desk`: 56 (commit())
- `test_client_search_is_read_only_and_free_text_allowed`: 252 (commit()); 263 (.query)
- `test_default_tabs_seeded_and_custom_tab_crud`: 308 (SQL-like string); 310 (SQL-like string); 315 (SQL-like string); 324 (SQL-like string); 337 (SQL-like string); 339 (SQL-like string); 344 (SQL-like string); 346 (SQL-like string)
- `test_legacy_database_without_tabs_upgrades_safely`: 510 (connect()); 512 (execute()); 513 (execute()); 514 (execute()); 515 (SQL-like string); 515 (execute()); 536 (SQL-like string); 536 (execute()); 546 (SQL-like string); 546 (execute()); 554 (SQL-like string); 554 (execute()); 558 (commit())
- `test_lifecycle_snooze_done_and_full_isolation`: 175 (execute()); 195 (commit()); 234 (SQL-like string); 239 (execute())
- `test_missed_flag_analysis_and_lifecycle`: 736 (.query)
- `test_note_saved_into_brand_new_tab_then_rename_and_delete`: 617 (SQL-like string); 626 (SQL-like string)
- `test_only_adnan_sees_page_sidebar_and_api`: 126 (SQL-like string); 127 (SQL-like string); 132 (SQL-like string)
- `test_tabs_are_strictly_isolated_end_to_end`: 359 (execute()); 396 (commit()); 450 (SQL-like string); 461 (SQL-like string); 466 (SQL-like string); 471 (SQL-like string); 478 (.query); 483 (execute())
### `tests/test_client_ledger_booking_due.py`
- `test_current_payables_matches_rendered_ledger_including_undelivered`: 110 (commit())
- `test_full_booking_and_pending_amount_include_opening_credit`: 84 (commit())
- `test_payables_status_and_exports_follow_ledger_balance`: 148 (commit())
### `tests/test_client_ledger_row_order.py`
- `test_rendered_client_ledger_lists_booking_above_undelivered_note`: 245 (commit())
- `test_rendered_ledger_opening_first_then_oldest_to_newest`: 308 (commit())
### `tests/test_client_material_analysis_print.py`
- `_client_with_billed_lines`: 54 (commit())
- `test_urdu_sheet_paginates_a_long_material_list`: 127 (commit())
### `tests/test_client_record_visibility.py`
- `test_edit_preserves_linked_history_and_does_not_claim_other_clients_rows`: 94 (commit()); 102 (.query); 116 (commit())
- `test_ledgers_show_coded_rows_with_an_old_name_only_for_the_owner`: 62 (commit())
- `test_suspend_keeps_history_and_old_transfer_links_cannot_move_it`: 140 (commit()); 146 (.query); 162 (commit()); 167 (.query); 169 (.query)
### `tests/test_decision_ledger_categories.py`
- `_seed`: 134 (commit())
- `test_dropdown_markup_search_and_cards_contract`: 228 (SQL-like string)
### `tests/test_decision_ledger_returns.py`
- `test_over_return_keeps_full_booked_obligation`: 128 (commit())
- `test_returned_qty_is_credited_so_remaining_is_not_negative`: 89 (commit())
### `tests/test_decision_ledger_time_filter.py`
- `_seed`: 125 (commit())
### `tests/test_direct_sale_booked_due_flow.py`
- `<module/class>`: 1 (SQL-like string)
- `_flash_text`: 139 (join())
- `_sale_rows`: 151 (.query); 152 (.query); 159 (.query)
- `desk`: 102 (commit())
- `test_booked_due_sale_create_then_edit`: 223 (.query)
### `tests/test_edit_manual_bill_field.py`
- `_sale_ids`: 171 (.query)
- `desk`: 97 (commit())
### `tests/test_entries_register.py`
- `test_register_exposes_unposted_orphans_and_voided_rows`: 179 (commit()); 192 (commit())
- `test_register_grn_auto_payment_and_unrepresented_legacy_paid`: 255 (commit())
- `test_register_html_csv_filters_and_pagination`: 279 (commit())
- `test_register_links_auto_recon_and_cash_flow_projections`: 332 (commit())
- `test_register_preserves_deleted_account_names_and_tombstones`: 227 (commit())
- `test_register_projection_links_and_recon_counter_money`: 411 (commit())
- `test_register_screen_and_export_are_chronological`: 478 (commit())
- `test_register_separates_sources_parties_postings_and_projections`: 136 (commit())
- `test_sidebar_exposes_register_to_accounts_users`: 460 (.query)
### `tests/test_full_db_import_progress.py`
- `_shifted_snapshot`: 34 (connect()); 35 (SQL-like string); 35 (execute()); 36 (SQL-like string); 36 (execute()); 37 (SQL-like string); 37 (execute()); 39 (SQL-like string); 39 (execute()); 41 (commit())
- `test_json_upload_keeps_session_and_returns_report`: 129 (connect()); 130 (SQL-like string); 130 (execute())
### `tests/test_full_db_snapshot_import.py`
- `_project_rows`: 30 (join()); 31 (SQL-like string); 31 (execute())
- `_read_only`: 26 (connect())
- `databases`: 202 (SQL-like string); 208 (connect()); 209 (SQL-like string); 209 (executescript()); 213 (connect()); 214 (SQL-like string); 214 (executescript())
- `test_current_snapshot_preserves_existing_numbers`: 233 (connect()); 234 (SQL-like string); 234 (execute()); 235 (SQL-like string); 235 (execute()); 239 (SQL-like string); 239 (execute())
- `test_incompatible_snapshot_never_changes_target`: 245 (SQL-like string); 246 (SQL-like string); 247 (SQL-like string); 248 (SQL-like string); 253 (connect()); 254 (executescript())
- `test_legacy_append_numbers_only_new_rows`: 226 (SQL-like string); 226 (execute())
- `test_production_snapshot_upload`: 70 (SQL-like string); 70 (execute()); 71 (SQL-like string); 71 (execute()); 72 (SQL-like string); 72 (execute()); 73 (SQL-like string); 73 (execute()); 97 (SQL-like string); 97 (execute()); 98 (SQL-like string); 98 (execute()); 99 (SQL-like string); 99 (execute()); 102 (SQL-like string); 102 (execute()); 103 (SQL-like string); 103 (execute()); 104 (SQL-like string); 104 (execute()); 105 (SQL-like string); 105 (execute()); 106 (SQL-like string); 106 (execute()); 110 (SQL-like string); 110 (execute()); 113 (SQL-like string); 113 (execute()); 129 (SQL-like string); 129 (execute()); 132 (SQL-like string); 132 (execute()); 133 (SQL-like string); 133 (execute()); 143 (SQL-like string); 143 (execute()); 144 (SQL-like string); 144 (execute()); 155 (SQL-like string); 155 (execute()); 163 (SQL-like string); 163 (execute()); 171 (SQL-like string); 171 (execute()); 174 (SQL-like string); 174 (execute()); 180 (SQL-like string); 180 (execute())
- `test_snapshot_row_count_tampering_is_rejected`: 264 (connect()); 265 (SQL-like string); 265 (execute())
### `tests/test_notifications_client_search.py`
- `desk`: 64 (commit())
### `tests/test_payment_promises.py`
- `desk`: 25 (commit())
- `test_lifecycle_and_isolation`: 45 (execute()); 53 (commit()); 64 (SQL-like string); 65 (SQL-like string); 67 (execute())
- `test_overdue_completion_and_existing_sidebar`: 137 (commit()); 144 (SQL-like string)
- `test_party_search_with_running_balances`: 101 (commit()); 126 (execute())
### `tests/test_sales_date_filter.py`
- `sales_page`: 44 (commit())
- `test_sales_date_range_includes_whole_days_and_survives_navigation`: 81 (.query)
### `tests/test_tasker.py`
- `_backdate`: 361 (.query); 363 (commit())
- `clerk`: 62 (commit())
- `test_admin_can_delete_a_delivered_task_and_plain_user_cannot`: 373 (SQL-like string); 376 (.query); 379 (SQL-like string); 382 (SQL-like string); 383 (SQL-like string); 388 (.query); 389 (.query); 390 (.query); 391 (.query); 392 (.query)
- `test_auto_clean_can_exclude_cancelled`: 564 (.query); 565 (.query)
- `test_auto_clean_removes_only_old_closed_tasks`: 541 (.query); 542 (.query); 543 (.query)
- `test_auto_clean_settings_validation_and_history`: 587 (SQL-like string)
- `test_bulk_delete_and_cleanup_are_admin_only`: 466 (SQL-like string); 469 (SQL-like string); 473 (SQL-like string); 478 (.query); 479 (.query)
- `test_combo_lookups_read_only`: 279 (commit()); 280 (.query); 281 (.query); 289 (.query); 290 (.query)
- `test_create_survives_deleting_the_newest_tasks`: 410 (SQL-like string); 421 (SQL-like string); 422 (SQL-like string); 433 (.query)
- `test_delivered_task_stops_timer_and_exposes_before_and_after_deadline`: 932 (.query); 935 (commit()); 962 (.query); 965 (commit())
- `test_full_lifecycle_touches_no_other_domain_table`: 324 (commit()); 326 (.query); 337 (.query); 340 (.query); 341 (.query); 342 (.query)
- `test_manual_cleanup_only_removes_old_closed_tasks`: 500 (.query); 509 (SQL-like string); 514 (.query); 515 (.query); 516 (.query)
- `test_note_deadline_missed_raises_alarm_until_admin_resets`: 213 (.query); 218 (.query)
- `test_open_in_sale_builds_a_prefilled_link_for_every_sale_type`: 668 (commit()); 671 (.query); 684 (.query); 692 (.query)
- `test_open_in_sale_follows_the_sales_permission`: 753 (.query); 755 (commit()); 766 (.query)
- `test_open_in_sale_writes_no_sales_data`: 705 (commit()); 706 (.query); 707 (.query); 715 (.query); 716 (.query); 718 (.query)
- `test_page_renders_selection_chrome_for_admin`: 127 (SQL-like string)
- `test_plan_freezes_each_stage_against_its_own_planned_time`: 1054 (.query); 1059 (commit()); 1083 (.query)
- `test_same_request_id_creates_one_task`: 607 (.query); 608 (.query)
- `test_task_number_is_never_reused_after_a_delete`: 403 (SQL-like string); 404 (SQL-like string)
### `tests/test_tracking_db.py`
- `_count`: 52 (connect()); 54 (SQL-like string); 54 (execute())
- `_seed`: 104 (commit())
- `_table_names`: 42 (connect()); 44 (execute()); 45 (SQL-like string)
- `test_backup_carries_tracking_and_restore_brings_it_back`: 286 (commit()); 302 (.query)
- `test_boot_migrates_embedded_tables_into_tracking_file`: 174 (connect()); 175 (execute()); 176 (SQL-like string); 180 (commit()); 205 (.query)
- `test_data_lives_in_a_separate_database_file`: 144 (.query); 145 (.query); 146 (.query); 147 (.query)
- `test_full_wipe_clears_tracking_and_granular_target_works`: 377 (SQL-like string); 394 (commit())
- `test_migration_archives_a_populated_tracking_file`: 217 (connect()); 218 (execute()); 219 (SQL-like string); 223 (commit()); 231 (connect()); 232 (execute()); 233 (SQL-like string); 237 (commit()); 256 (connect()); 257 (SQL-like string); 257 (execute())
- `test_normal_boot_never_touches_tracking_data`: 157 (.query)
- `test_snapshot_roundtrip_restores_tracking_separately`: 364 (.query); 365 (.query)
### `tests/test_transaction_chronology.py`
- `desk`: 55 (commit())
- `test_entry_lists_paginate_by_entry_seq_desc_and_nulls_last`: 113 (.query); 117 (SQL-like string); 117 (execute()); 118 (commit())
- `test_entry_seq_batched_commit_assigns_unique_series`: 63 (.query); 68 (.query); 72 (commit()); 80 (rollback()); 84 (commit())
- `test_grn_list_and_edit_share_entry_seq_desc_order`: 138 (.query)
- `test_material_and_tracking_lists_and_print_share_chronological_order`: 191 (.query); 201 (commit())
### `tests/test_urdu_receipt_print.py`
- `receipt_request`: 35 (commit())
### `tools/_probe1.py`
- `<module/class>`: 26 (SQL-like string); 27 (SQL-like string)
- `fields`: 14 (SQL-like string); 19 (join())
### `tools/_reset_wipe.py`
- `<module/class>`: 33 (SQL-like string)
### `tools/data_status.py`
- `count`: 96 (SQL-like string); 96 (execute())
- `main`: 110 (connect())
- `table_names`: 88 (execute()); 89 (SQL-like string)
### `tools/e2e_client.py`
- `db_rows`: 135 (connect()); 138 (execute())
- `post`: 117 (.query)
### `tools/e2e_part_a.py`
- `<module/class>`: 73 (SQL-like string); 74 (SQL-like string); 75 (SQL-like string); 76 (SQL-like string)
### `tools/e2e_part_q2.py`
- `<module/class>`: 73 (SQL-like string); 82 (SQL-like string)
### `tools/e2e_run2.py`
- `<module/class>`: 36 (SQL-like string); 107 (SQL-like string); 108 (SQL-like string); 110 (SQL-like string); 112 (SQL-like string)
### `tools/e2e_run_funded.py`
- `<module/class>`: 293 (SQL-like string); 296 (SQL-like string); 297 (SQL-like string)
### `tools/e2e_variant_probe.py`
- `<module/class>`: 106 (SQL-like string); 107 (SQL-like string); 108 (SQL-like string)
### `tools/logs_selfcheck.py`
- `<module/class>`: 1 (SQL-like string)
- `_inner`: 58 (.query); 60 (.query); 63 (commit()); 72 (SQL-like string); 78 (.query); 91 (.query); 92 (SQL-like string); 95 (.query); 96 (SQL-like string); 108 (.query); 118 (SQL-like string); 119 (SQL-like string); 120 (SQL-like string); 123 (SQL-like string)
### `tools/maintenance.py`
- `main`: 57 (SQL-like string); 64 (SQL-like string); 67 (SQL-like string)
### `tools/recon_cleanup.py`
- `<module/class>`: 2 (SQL-like string)
- `_provable_rows`: 38 (.query)
- `audit`: 58 (SQL-like string); 83 (SQL-like string); 96 (commit())
### `tools/reset_wipe.py`
- `<module/class>`: 56 (SQL-like string)
### `tools/restore_drill.py`
- `main`: 37 (SQL-like string); 67 (connect()); 69 (SQL-like string); 69 (execute()); 70 (SQL-like string); 70 (execute()); 76 (SQL-like string); 76 (execute()); 79 (SQL-like string); 79 (execute())
### `tools/sdlc_append.py`
- `main`: 52 (join()); 64 (join())
### `tools/supabase_audit.py`
- `<module/class>`: 11 (SQL-like string); 12 (SQL-like string)
- `audit_source`: 45 (join()); 49 (join())
- `main`: 57 (connect()); 58 (SQL-like string); 58 (execute()); 65 (SQL-like string); 65 (execute()); 68 (SQL-like string); 68 (execute()); 71 (SQL-like string); 75 (join())
### `utils/audit.py`
- `audit_log`: 28 (join()); 61 (SQL-like string); 61 (execute()); 63 (commit())
### `utils/reconciliation.py`
- `_account_expected_minor`: 141 (SQL-like string)
- `_cleanup_reconcile_backups`: 82 (join())
- `_direct_sale_out_entries`: 311 (.query)
- `_safe_copy_db`: 53 (join()); 54 (connect()); 56 (connect())
- `reconcile_account_balances`: 186 (.query); 202 (.query)
- `reconcile_direct_sale_item_names`: 279 (SQL-like string); 279 (execute()); 292 (.query); 296 (.query); 296 (join())
- `reconcile_material_totals`: 107 (.query); 107 (group_by()); 107 (query()); 125 (.query)
- `run_auto_reconcile`: 463 (join()); 470 (commit()); 474 (rollback())
### `utils/sessions.py`
- `_write_heartbeat_sqlite`: 91 (connect()); 93 (execute()); 94 (SQL-like string); 98 (commit())
- `close_login_session`: 142 (.query); 142 (query()); 145 (commit())
- `list_active_sessions`: 154 (.query)
- `open_login_session`: 53 (commit()); 57 (commit()); 59 (rollback())
- `touch_login_session`: 125 (.query); 125 (query()); 129 (commit())
### `wsgi.py`
- `<module/class>`: 14 (join()); 37 (SQL-like string)
