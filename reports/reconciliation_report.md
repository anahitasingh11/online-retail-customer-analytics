# Python vs SQL reconciliation

PostgreSQL 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1). Run 2026-12-24 10:05. Money tolerance GBP 0.005; counts must be exact.

**Result: 42 of 42 checks pass.**

Source data is the mirror copy. Verification against the official UCI file is **pending**.

| Area | Check | Python | SQL | Result |
|---|---|---|---|---|
| Rows | raw rows | 1,067,371 | 1,067,371 | PASS |
| Rows | fact table rows (includes flagged overlap copies) | 1,067,371 | 1,067,371 | PASS |
| Rows | overlap copies | 22,523 | 22,523 | PASS |
| Rows | rows used for analysis | 1,044,848 | 1,044,848 | PASS |
| Rows | flagged repeated lines | 11,812 | 11,812 | PASS |
| Invoices | distinct invoices | 53,628 | 53,628 | PASS |
| Invoices | merchandise sale orders | 39,516 | 39,516 | PASS |
| Customers | distinct customer IDs | 5,942 | 5,942 | PASS |
| Customers | buying customers (merchandise) | 5,852 | 5,852 | PASS |
| Customers | customers with merchandise sales or cancellations | 5,875 | 5,875 | PASS |
| Missing values | invoice | 0 | 0 | PASS |
| Missing values | stock_code | 0 | 0 | PASS |
| Missing values | description | 4,382 | 4,382 | PASS |
| Missing values | quantity | 0 | 0 | PASS |
| Missing values | invoice_ts | 0 | 0 | PASS |
| Missing values | price | 0 | 0 | PASS |
| Missing values | customer_id | 243,007 | 243,007 | PASS |
| Missing values | country | 0 | 0 | PASS |
| Duplicates | exact duplicate extra rows in raw | 34,335 | 34,335 | PASS |
| Dates | first timestamp | 2009-12-01 07:45:00 | 2009-12-01 07:45:00 | PASS |
| Dates | last timestamp | 2011-12-09 12:50:00 | 2011-12-09 12:50:00 | PASS |
| Sales (all) | gross sales | 19,700,954.46 | 19,700,954.46 | PASS |
| Sales (all) | cancellations | -719,692.94 | -719,692.94 | PASS |
| Sales (all) | net sales | 18,981,261.52 | 18,981,261.52 | PASS |
| Sales (without two large orders) | gross sales | 19,455,301.26 | 19,455,301.26 | PASS |
| Sales (without two large orders) | cancellations | -474,039.74 | -474,039.74 | PASS |
| Sales (without two large orders) | net sales | 18,981,261.52 | 18,981,261.52 | PASS |
| Sales (without repeated lines) | gross sales | 19,643,861.64 | 19,643,861.64 | PASS |
| Sales (without repeated lines) | cancellations | -716,462.57 | -716,462.57 | PASS |
| Sales (without repeated lines) | net sales | 18,927,399.07 | 18,927,399.07 | PASS |
| Views: net sales | month (25 groups), largest difference | 0.00 | 0.000000 | PASS |
| Views: net sales | country (43 groups), largest difference | 0.00 | 0.000000 | PASS |
| Views: net sales | product (4,739 groups), largest difference | 0.00 | 0.000000 | PASS |
| Views: net sales | customer (5,852 buyers), largest difference | 0.00 | 0.000000 | PASS |
| Views: cohorts | cohort-month cells that differ | 0 | 0 | PASS |
| Round trip | 25 columns x 1,067,371 rows: columns that differ | 0 | 0 | PASS |
| Rules re-derived in SQL | overlap_mismatch | 0 | 0 | PASS |
| Rules re-derived in SQL | repeat_mismatch | 0 | 0 | PASS |
| Rules re-derived in SQL | type_mismatch | 0 | 0 | PASS |
| Rules re-derived in SQL | sale_flag_mismatch | 0 | 0 | PASS |
| Rules re-derived in SQL | cancel_flag_mismatch | 0 | 0 | PASS |
| Rules re-derived in SQL | extreme_flag_mismatch | 0 | 0 | PASS |
