# DB Remediation Baseline — captured 2026-12-16 (READ-ONLY)

- Source: `old data bases/AMS_FULL_20261216-080313.amsdb` (production full snapshot)
- Restored working copy: `/tmp/dbremediation/baseline_copy.db`
- MD5 source = `99dff95829946f48767934cd786b15aa` · MD5 copy = `99dff95829946f48767934cd786b15aa` · **identical = True**
- Connection: `mode=ro` + `PRAGMA query_only=ON`. No writes performed.
- Captured at: 2026-12-16T17:37:52

## 1. Integrity
- `PRAGMA quick_check` = **ok**
- `PRAGMA foreign_key_check` violations = **0**
- `PRAGMA page_size` = 4096, `page_count` = 6122, `freelist_count` = 0, `journal_mode` = delete

## 2. All table row counts

| Table | Rows |
|---|---:|
| `__ams_full_db_meta__` | 8 |
| `account` | 7 |
| `account_category` | 5 |
| `account_reconciliation` | 0 |
| `account_transaction` | 567 |
| `accounting_audit_log` | 416 |
| `activity_event` | 16,307 |
| `activity_session` | 25 |
| `audit_log` | 19,724 |
| `bill_counter` | 1,416 |
| `booking` | 182 |
| `booking_allocation` | 1,124 |
| `booking_allocation_repair_archive` | 103 |
| `booking_item` | 441 |
| `cash_day_account_position` | 0 |
| `cash_day_difference` | 1 |
| `cash_day_lock` | 0 |
| `cash_day_shift_close` | 0 |
| `cash_day_shift_close_position` | 0 |
| `cash_flow_category` | 12 |
| `cash_flow_difference_adjustment` | 0 |
| `cash_flow_entry` | 42 |
| `cash_flow_entry_audit` | 58 |
| `cash_flow_party` | 29 |
| `cash_flow_reconciliation_audit` | 0 |
| `cash_flow_subcategory` | 37 |
| `cement_conversion` | 0 |
| `cement_conversion_layer` | 0 |
| `client` | 210 |
| `client_category` | 3 |
| `client_followup_event` | 0 |
| `client_followup_note` | 0 |
| `client_followup_tab` | 0 |
| `daily_db_backup_history` | 0 |
| `daily_db_backup_settings` | 0 |
| `delivery` | 0 |
| `delivery_item` | 0 |
| `delivery_person` | 11 |
| `delivery_person_payment` | 43 |
| `delivery_rent` | 487 |
| `direct_sale` | 963 |
| `direct_sale_draft` | 1 |
| `direct_sale_item` | 1,966 |
| `entry` | 2,080 |
| `fbm_cash_drawer_category` | 0 |
| `fbm_cash_drawer_entry` | 0 |
| `fbm_client` | 0 |
| `fbm_rental` | 0 |
| `fbm_rental_item` | 0 |
| `follow_up_contact` | 5 |
| `follow_up_reminder` | 9 |
| `future_account_audit_log` | 0 |
| `grn` | 10 |
| `grn_allocation` | 59 |
| `grn_charge` | 2 |
| `grn_item` | 11 |
| `import_history_entry` | 0 |
| `import_job` | 0 |
| `import_upload` | 0 |
| `invoice` | 375 |
| `loan_movement` | 24 |
| `loan_party` | 4 |
| `material` | 50 |
| `material_category` | 14 |
| `material_return` | 18 |
| `material_return_item` | 24 |
| `migration_history` | 18 |
| `migration_mapping` | 0 |
| `migration_row` | 0 |
| `migration_run` | 0 |
| `payment` | 218 |
| `payment_promise` | 0 |
| `payment_promise_event` | 0 |
| `pending_bill` | 538 |
| `recon_basket` | 0 |
| `root_backup_email_history` | 0 |
| `root_backup_settings` | 0 |
| `root_recovery_code` | 0 |
| `sale_delivery_persons` | 1,030 |
| `schema_version` | 1 |
| `service` | 7 |
| `settings` | 1 |
| `sidebar_category` | 0 |
| `sidebar_item` | 0 |
| `staff_email` | 0 |
| `stock_adjustment` | 0 |
| `supplier` | 10 |
| `supplier_payment` | 8 |
| `system_lock` | 0 |
| `tasker_cleanup_log` | 5 |
| `tasker_deadline_reset` | 0 |
| `tasker_event` | 0 |
| `tasker_item` | 0 |
| `tasker_setting` | 0 |
| `tasker_task` | 0 |
| `tenant_wipe_backup_history` | 0 |
| `terms_and_conditions` | 10 |
| `user` | 7 |
| `user_login_session` | 36 |
| `waive_off` | 87 |

## 3. Customers & suppliers (opening balances; per-party id+code only, no names)
- clients: count = 210, active = 208, sum(opening_balance) = -29784433.04
- suppliers: count = 10, active = 10, sum(opening_balance) = 13455504.0

| client.id | code | opening_balance |
|---:|---|---:|
| 1 | OPEN-KHATA | 0.0 |
| 2 | FBMCL-00001 | 48368.0 |
| 3 | FBMCL-00002 | 1360.0 |
| 4 | FBMCL-00003 | 117960.0 |
| 5 | FBMCL-00004 | 0.0 |
| 6 | FBMCL-00005 | 54913.0 |
| 7 | FBMCL-00006 | -4020.0 |
| 8 | FBMCL-00007 | 7785.0 |
| 9 | FBMCL-00008 | 14790.0 |
| 10 | FBMCL-00009 | 0.0 |
| 11 | FBMCL-00010 | 0.0 |
| 12 | FBMCL-00011 | 0.0 |
| 13 | FBMCL-00012 | 13466.0 |
| 14 | FBMCL-00013 | 0.0 |
| 15 | FBMCL-00014 | 0.0 |
| 16 | FBMCL-00579 | 0.0 |
| 17 | FBMCL-00569 | -696361.02 |
| 18 | FBMCL-00513 | -12480.0 |
| 19 | FBMCL-00583 | 0.0 |
| 20 | FBMCL-00577 | -4200.0 |
| 21 | FBMCL-00542 | -202500.0 |
| 22 | FBMCL-00173 | -1761000.0 |
| 23 | FBMCL-00581 | 0.0 |
| 24 | FBMCL-00580 | -100000.0 |
| 25 | FBMCL-00572 | -292425.0 |
| 26 | FBMCL-00141 | -106900.0 |
| 27 | FBMCL-00567 | 18770.0 |
| 28 | FBMCL-00459 | -427.0 |
| 29 | FBMCL-00422 | -14369.0 |
| 30 | FBMCL-00555 | -69300.0 |
| 31 | FBMCL-00570 | 35339.0 |
| 32 | FBMCL-00380 | -7900.0 |
| 33 | FBMCL-00584 | -30798.0 |
| 34 | FBMCL-00451 | 28664.1 |
| 35 | FBMCL-00585 | -76108.0 |
| 36 | FBMCL-00479 | 21870.36 |
| 37 | FBMCL-00552 | -274720.0 |
| 38 | FBMCL-00306 | -750245.0 |
| 39 | FBMCL-00434 | -150000.0 |
| 40 | FBMCL-00412 | -185044.8 |
| 41 | FBMCL-00541 | -704849.8 |
| 42 | FBMCL-00553 | -213257.0 |
| 43 | FBMCL-00586 | 0.0 |
| 44 | FBMCL-00587 | 0.0 |
| 45 | FBMCL-00454 | -496605.0 |
| 46 | FBMCL-00588 | -31800.0 |
| 47 | FBMCL-00442 | 143395.0 |
| 48 | FBMCL-00153 | 0.0 |
| 49 | FBMCL-00443 | -1471500.0 |
| 50 | FBMCL-00510 | 18335.0 |
| 51 | FBMCL-00501 | -963954.4 |
| 52 | FBMCL-00589 | 16000.0 |
| 53 | FBMCL-00590 | -640.0 |
| 54 | FBMCL-00578 | 0.0 |
| 55 | FBMCL-00546 | -332843.0 |
| 56 | FBMCL-00032 | -459620.0 |
| 57 | FBMCL-00490 | -76540.0 |
| 58 | FBMCL-00537 | -184800.0 |
| 59 | FBMCL-00340 | -4900.0 |
| 60 | FBMCL-00568 | 54560.0 |
| 61 | FBMCL-00591 | 0.0 |
| 62 | FBMCL-00592 | -5800.0 |
| 63 | FBMCL-00540 | -1482345.0 |
| 64 | FBMCL-00076 | 0.0 |
| 65 | FBMCL-00357 | 438064.0 |
| 66 | FBMCL-00593 | 39750.0 |
| 67 | FBMCL-00554 | -1000000.0 |
| 68 | FBMCL-00363 | 0.0 |
| 69 | FBMCL-00053 | -59142.0 |
| 70 | FBMCL-00060 | -550704.36 |
| 71 | FBMCL-00371 | 36264.0 |
| 72 | FBMCL-00565 | 62391.0 |
| 73 | FBMCL-00483 | -144000.0 |
| 74 | FBMCL-00512 | 4.0 |
| 75 | FBMCL-00237 | 0.0 |
| 76 | FBMCL-00594 | 0.0 |
| 77 | FBMCL-00433 | -157586.0 |
| 78 | FBMCL-00529 | -200.0 |
| 79 | FBMCL-00438 | -1108250.0 |
| 80 | FBMCL-00494 | -323034.0 |
| 81 | FBMCL-00456 | -245197.0 |
| 82 | FBMCL-00365 | -286826.0 |
| 83 | FBMCL-00549 | -796131.5 |
| 84 | FBMCL-00523 | -4000000.0 |
| 85 | FBMCL-00595 | 0.0 |
| 86 | FBMCL-00596 | 0.0 |
| 87 | FBMCL-00486 | 172381.0 |
| 88 | FBMCL-00545 | -262350.0 |
| 89 | FBMCL-00496 | 62060.0 |
| 90 | FBMCL-00245 | 40453.0 |
| 91 | FBMCL-00516 | -47247.0 |
| 92 | FBMCL-00557 | -615441.6 |
| 93 | FBMCL-00597 | 0.0 |
| 94 | FBMCL-00548 | 35483.0 |
| 95 | FBMCL-00056 | 35361.0 |
| 96 | FBMCL-00195 | 28070.0 |
| 97 | FBMCL-00448 | 65269.0 |
| 98 | FBMCL-00452 | -216361.0 |
| 99 | FBMCL-00318 | -133601.9 |
| 100 | FBMCL-00528 | 47609.0 |
| 101 | FBMCL-00561 | -36500.0 |
| 102 | FBMCL-00230 | -349600.0 |
| 103 | FBMCL-00599 | 0.0 |
| 104 | FBMCL-00566 | -199825.0 |
| 105 | FBMCL-00600 | 24550.0 |
| 106 | FBMCL-00500 | -45000.0 |
| 107 | FBMCL-00408 | 20760.0 |
| 108 | FBMCL-00458 | -595000.0 |
| 109 | FBMCL-00314 | 0.0 |
| 110 | FBMCL-00601 | 0.0 |
| 111 | FBMCL-00347 | -15300.0 |
| 112 | FBMCL-00499 | 43740.0 |
| 113 | FBMCL-00602 | 0.0 |
| 114 | FBMCL-00603 | 0.0 |
| 115 | FBMCL-00320 | 13853.0 |
| 116 | FBMCL-00446 | 52110.0 |
| 117 | FBMCL-00604 | 0.0 |
| 118 | FBMCL-00488 | -234872.0 |
| 119 | FBMCL-00482 | -181694.0 |
| 120 | FBMCL-00605 | 0.0 |
| 121 | FBMCL-00493 | -500532.5 |
| 122 | FBMCL-00563 | 0.0 |
| 123 | FBMCL-00606 | 0.0 |
| 124 | FBMCL-00607 | 33200.0 |
| 125 | FBMCL-00608 | 0.0 |
| 126 | FBMCL-00324 | -160819.0 |
| 127 | FBMCL-00325 | -785943.92 |
| 128 | FBMCL-00112 | -1912146.6 |
| 129 | FBMCL-00609 | 0.0 |
| 130 | FBMCL-00574 | -400000.0 |
| 131 | FBMCL-00610 | 0.0 |
| 132 | FBMCL-00113 | -364420.0 |
| 133 | FBMCL-00611 | 0.0 |
| 134 | FBMCL-00436 | 10750.0 |
| 135 | FBMCL-00478 | -387568.0 |
| 136 | FBMCL-00612 | 0.0 |
| 137 | FBMCL-00613 | 0.0 |
| 138 | FBMCL-00374 | 146634.0 |
| 139 | FBMCL-00538 | 1082.0 |
| 140 | FBMCL-00614 | 2830.0 |
| 141 | FBMCL-00506 | 39000.0 |
| 142 | FBMCL-00615 | 0.0 |
| 143 | FBMCL-00531 | 449085.0 |
| 144 | FBMCL-00616 | 0.0 |
| 145 | FBMCL-00474 | -464657.0 |
| 146 | FBMCL-00617 | 0.0 |
| 147 | FBMCL-00511 | -101160.3 |
| 148 | FBMCL-00571 | 0.0 |
| 149 | FBMCL-00558 | 3373.0 |
| 150 | FBMCL-00284 | 32220.0 |
| 151 | FBMCL-00467 | -19766.0 |
| 152 | FBMCL-00386 | 7841.0 |
| 153 | FBMCL-00181 | 53834.0 |
| 154 | FBMCL-00618 | 0.0 |
| 155 | FBMCL-00342 | -1122156.5 |
| 156 | FBMCL-00330 | 0.0 |
| 157 | FBMCL-00619 | 0.0 |
| 158 | FBMCL-00498 | -16500.0 |
| 159 | FBMCL-00620 | 0.0 |
| 160 | FBMCL-00621 | 0.0 |
| 161 | FBMCL-00622 | 0.0 |
| 162 | FBMCL-00623 | 0.0 |
| 163 | FBMCL-00051 | 16450.0 |
| 164 | FBMCL-00624 | 0.0 |
| 165 | FBMCL-00231 | 80750.0 |
| 166 | FBMCL-00625 | 0.0 |
| 167 | FBMCL-00626 | 0.0 |
| 168 | FBMCL-00627 | 0.0 |
| 169 | FBMCL-00628 | 0.0 |
| 170 | FBMCL-00629 | 0.0 |
| 171 | FBMCL-00630 | 0.0 |
| 172 | FBMCL-00631 | 0.0 |
| 173 | FBMCL-00091 | 71447.0 |
| 174 | FBMCL-00632 | 0.0 |
| 175 | FBMCL-00398 | 32353.0 |
| 176 | FBMCL-00024 | -1200000.0 |
| 177 | FBMCL-00527 | -288800.0 |
| 178 | FBMCL-00633 | 0.0 |
| 179 | FBMCL-00634 | 0.0 |
| 180 | FBMCL-00635 | -2700.0 |
| 181 | FBMCL-00246 | 0.0 |
| 182 | FBMCL-00637 | 0.0 |
| 183 | FBMCL-00638 | 0.0 |
| 184 | FBMCL-00109 | 0.0 |
| 185 | FBMCL-00125 | 192836.0 |
| 186 | FBMCL-00393 | -160600.0 |
| 187 | FBMCL-00535 | -266093.1 |
| 188 | FBMCL-00472 | -73500.0 |
| 189 | FBMCL-00547 | -567759.2 |
| 190 | FBMCL-00639 | 0.0 |
| 191 | FBMCL-00640 | 0.0 |
| 192 | FBMCL-00140 | 14106.0 |
| 193 | FBMCL-00641 | 0.0 |
| 194 | FBMCL-00642 | -13650.0 |
| 195 | FBMCL-00643 | 0.0 |
| 196 | FBMCL-00644 | 0.0 |
| 197 | FBMCL-00645 | 0.0 |
| 198 | FBMCL-00646 | 0.0 |
| 199 | FBMCL-00559 | -383000.0 |
| 200 | FBMCL-00206 | 839.0 |
| 201 | FBMCL-00252 | 0.0 |
| 202 | FBMCL-00575 | -500000.0 |
| 203 | FBMCL-00349 | 243759.0 |
| 204 | FBMCL-00647 | 0.0 |
| 205 | FBMCL-00648 | 0.0 |
| 206 | FBMCL-00519 | -158000.0 |
| 207 | FBMCL-00649 | 0.0 |
| 208 | FBMCL-00650 | 0.0 |
| 209 | FBMCL-00533 | -408682.0 |
| 210 | FBMCL-00651 | 0.0 |

| supplier.id | opening_balance |
|---:|---:|
| 1 | 3419799.0 |
| 2 | 1524090.0 |
| 3 | 210220.0 |
| 5 | 0.0 |
| 6 | 1025600.0 |
| 7 | 939035.0 |
| 8 | 0.0 |
| 9 | 0.0 |
| 10 | 0.0 |
| 11 | 6336760.0 |

## 4. Total stock quantities by material
- materials: count = 50, sum(total) = -67779.5, sum(total*unit_price) value = 0.0

| id | code | name | total | unit_price |
|---:|---|---|---:|---:|
| 1 | FBMCEM-000001 | White Cement (Super Fine) | -2.0 | 0.0 |
| 2 | FBMCEM-000002 | Pak Cement | -1971.0 | 0.0 |
| 3 | FBMCEM-000003 | Lucky Supreme | -55.0 | 0.0 |
| 4 | FBMCEM-000004 | Kohat | -3524.0 | 0.0 |
| 5 | FBMCEM-000005 | DG | -3003.0 | 0.0 |
| 6 | FBMCEM-000006 | Fecto | -504.0 | 0.0 |
| 7 | FBMCEM-000007 | Fauji | -125.0 | 0.0 |
| 8 | FBMCEM-000008 | Shaheen | 0.0 | 0.0 |
| 9 | FBMCEM-000009 | Deevan | -373.0 | 0.0 |
| 10 | FBMCEM-000010 | Pioneer | -712.0 | 0.0 |
| 11 | FBMST-000001 | 12mm ISM Steel 10kg | -39765.4 | 0.0 |
| 12 | FBMST-000002 | 12mm ISM Steel 12KG | 0.0 | 0.0 |
| 13 | FBMST-000003 | 12mm Steel Capital 12kg | -833.1 | 0.0 |
| 14 | FBMST-000004 | 20mm Steel | -1570.5 | 0.0 |
| 15 | FBMST-000005 | 10mm Steel ISM | -892.8 | 0.0 |
| 16 | FBMST-000006 | 6mm Steel | -2491.2 | 0.0 |
| 17 | FBMST-000007 | No: 9 Wire | -53.2 | 0.0 |
| 18 | FBMST-000008 | Steel Wire | -319.2 | 0.0 |
| 19 | FBMRIN-000001 | Ring Samosa | -8.7 | 0.0 |
| 20 | FBMRIN-000002 | Ring 7x7 | -20.5 | 0.0 |
| 21 | FBMRIN-000003 | Ring 4x4 | -11.1 | 0.0 |
| 22 | FBMRIN-000004 | Ring 6x6 | -482.1 | 0.0 |
| 23 | FBMRIN-000005 | Ring 4x9 | 0.0 | 0.0 |
| 24 | FBMRIN-000006 | Ring 9x9 | -46.7 | 0.0 |
| 25 | FBMRIN-000007 | Ring 10x10 | -10.9 | 0.0 |
| 26 | FBMRIN-000008 | Ring 8x8 | 0.0 | 0.0 |
| 27 | FBMRIN-000009 | Ring 6x9 | 0.0 | 0.0 |
| 28 | FBMRIN-000010 | Ring 7x9 | 0.0 | 0.0 |
| 29 | FBMBON-000001 | Bond Red | -5.0 | 0.0 |
| 30 | FBMBON-000002 | Bond Blue | -7.0 | 0.0 |
| 31 | FBMCS-000001 | Concrete Spacer | -20.0 | 0.0 |
| 32 | FBMBAJ-000001 | Bajri Pan | -15.0 | 0.0 |
| 33 | FBMBAJ-000002 | Bajri Moti | 39.0 | 0.0 |
| 34 | FBMBAJ-000003 | Bajr | 0.0 | 0.0 |
| 35 | FBMCHI-000001 | Chips No: 9 | -20.0 | 0.0 |
| 36 | FBMCHI-000002 | Chips Zero | -58.0 | 0.0 |
| 37 | FBMCHI-000003 | Chips No: 8 | -4.0 | 0.0 |
| 38 | FBMCHI-000004 | Chips No: 8.5 | 0.0 | 0.0 |
| 39 | FBMCHI-000005 | Marble Pati Grey | 0.0 | 0.0 |
| 40 | FBMGOL-000001 | Gola Round | -465.0 | 0.0 |
| 41 | FBMGOL-000002 | Gola Kalam | 0.0 | 0.0 |
| 42 | FBMBRI-000001 | Bricks | -620.0 | 0.0 |
| 43 | FBMBRI-000002 | Tile 1st Jhang | -3885.0 | 0.0 |
| 44 | FBMBRI-000003 | Tile 2nd Jhang | -2116.0 | 0.0 |
| 45 | FBMBRI-000004 | Tile 1st Gaggo Mandi | 0.0 | 0.0 |
| 46 | FBMRIN-000011 | Ring 4x6 | -85.7 | 0.0 |
| 47 | FBMCHA-000001 | Chaugath | -3330.4 | 0.0 |
| 48 | FBMCEM-000011 | Paidar | -381.0 | 0.0 |
| 49 | FBMCEM-000012 | White Cement (Punjab) | -9.0 | 0.0 |
| 50 | FBMCEM-000013 | Best Way | -23.0 | 0.0 |

## 5. Outstanding bookings, deliveries, pending bills, invoices
- `booking` (non-void): count = 177 | Σamount = 63315679.76 | Σpaid_amount = 12914190.0 | Σdiscount = 6570.0
- `delivery_rent` (non-void): count = 430 | Σamount = 401689.16
- `pending_bill` (non-void): count = 449 | Σamount = 41163014.79
- `invoice` (non-void): count = 375 | Σtotal_amount = 7372156.55 | Σbalance = 7368139.75
  - invoice by status: OPEN=367, PAID=8
- booking by is_void: is_void=0:177, is_void=1:5

## 6. Cash & bank account balances
- accounts: count = 7, Σbalance = 30540053.4

| id | name | type | category | balance | is_active |
|---:|---|---|---|---:|---:|
| 1 | FBM Cash | company | cash | 23273172.4 | 1 |
| 2 | BAFL Fazal Building Material | company | bank | 6108608.0 | 1 |
| 3 | Counter Less Account | RECON | recon | 0.0 | 1 |
| 4 | Counter Excess Account | RECON | recon | 0.0 | 1 |
| 5 | MCB 7761--Adnan Ahmed | company | bank | 1088657.0 | 1 |
| 6 | JazzCash Account | company | bank | 39826.0 | 1 |
| 7 | BAHL 7019--Adnan Ahmed | company | bank | 29790.0 | 1 |

## 7. Business document totals (sales, purchases, payments, returns, expenses)
- **direct_sale** by is_void:
  - (0, 855, 7891018.25)
  - (1, 108, 1800260.8)
- **payment** by is_void:
  - (0, 205, 16410124.42)
  - (1, 13, 1267406.0)
- **material_return** by is_void:
  - (0, 18, 98764.52)
- **grn** by is_void:
  - (0, 10, 0.0)
- **supplier_payment** by is_void:
  - (0, 8, 1184010.0)
- **cash_flow_entry** by is_void, direction/txn:
  - (0, 'out', 26, 52120.0)
  - (1, 'out', 16, 237910.0)
- **entry** by is_void, direction/txn:
  - (0, None, 65, 6823.8)
  - (0, 'Booking Delivery', 952, 74671.3)
  - (0, 'Cash', 215, 5372.1)
  - (0, 'Credit Customer', 523, 23245.9)
  - (0, 'Open Khata', 5, 24.9)
  - (1, 'Cash', 1, 4.0)
  - (1, 'Direct Sale', 319, 27344.6)
- **account_transaction** by is_void, direction/txn:
  - (0, 'Driver Payment', 40, 38000.0)
  - (0, 'Expense', 26, 52120.0)
  - (0, 'GRN Payment', 2, 580.0)
  - (0, 'Loss', 50, 144045.6)
  - (0, 'Payment', 22, 294650.0)
  - (0, 'Receipt', 358, 32103218.5)
  - (0, 'Refund', 14, 195648.1)
  - (0, 'Supplier Payment', 6, 1183430.0)
  - (0, 'Transfer', 4, 692000.0)
  - (1, 'Driver Payment', 3, 5000.0)
  - (1, 'Expense', 16, 237910.0)
  - (1, 'Loss', 4, 2744.0)
  - (1, 'Receipt', 20, 2686986.0)
  - (1, 'Refund', 2, 17450.0)
- entry by type (all): [('CANCEL', 30, 2835.7), ('IN', 35, 3988.1), ('OUT', 2015, 130662.8)]

## 8. Bill-number counters (raw — duplicates are the known defect)

| namespace | rows | min(count) | max(count) | distinct(count) |
|---|---:|---:|---:|---:|
| BK | 182 | 1182 | 1182 | 1 |
| CP | 225 | 1225 | 1225 | 1 |
| GEN | 1 | 1000 | 1000 | 1 |
| GP | 2 | 1002 | 1002 | 1 |
| GRN | 10 | 1010 | 1010 | 1 |
| RTN | 18 | 1018 | 1018 | 1 |
| SL | 972 | 1972 | 1972 | 1 |
| SP | 6 | 1006 | 1006 | 1 |
- total bill_counter rows = 1,416

## 9. Database size, index sizes, telemetry counts
- file size = 25,075,712 B (23.91 MiB)
- index bytes (dbstat) = 11,894,784 · table bytes = 13,037,568 · objects = 100 tables / 484 indexes
- `activity_event` rows = 16,307 (view=6,494) · `audit_log` rows = 19,724 (heartbeat=16,480)
- `activity_session` rows = 25 · `user_login_session` rows = 36 · `bill_counter` rows = 1,416

### Top 20 indexes by size

| Index | Bytes |
|---|---:|
| `sqlite_autoindex_audit_log_1` | 987,136 |
| `ix_audit_log_timestamp` | 774,144 |
| `ix_activity_event_user_time` | 765,952 |
| `ix_activity_event_cat_time` | 729,088 |
| `ix_activity_event_occurred_at` | 643,072 |
| `ix_activity_event_sid` | 512,000 |
| `ix_activity_event_session_sid` | 512,000 |
| `ix_activity_event_ip` | 397,312 |
| `ix_activity_event_action` | 352,256 |
| `ix_audit_log_username` | 331,776 |
| `ix_activity_event_result` | 286,720 |
| `ix_activity_event_module` | 274,432 |
| `ix_activity_event_entity` | 274,432 |
| `ix_activity_event_username` | 270,336 |
| `ix_activity_event_category` | 245,760 |
| `ix_activity_event_entity_type` | 237,568 |
| `ix_activity_event_bucket_minute` | 237,568 |
| `ix_activity_event_bucket` | 237,568 |
| `ix_activity_event_entity_id` | 172,032 |
| `ix_activity_event_user_id` | 155,648 |

---
*Capture method: read-only SQLite connection (`mode=ro`, `query_only=ON`) against a MD5-verified copy. This file is the comparison baseline for every later phase.*
