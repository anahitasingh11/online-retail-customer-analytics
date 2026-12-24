# Database schema (PostgreSQL 16)

Database `retail_intel`, two schemas: `raw` (source rows as received) and `analytics` (Phase 2 data, flags, views).

```mermaid
erDiagram
    "raw.transactions" ||--|| fact_transaction_line : raw_row
    dim_product  ||--o{ fact_transaction_line : stock_code
    dim_customer |o--o{ fact_transaction_line : customer_id
    dim_country  ||--o{ fact_transaction_line : country
    dim_date     ||--o{ fact_transaction_line : invoice_date
```

## Keys
- **Line key:** `raw_row`, the line's position in the source file. No business key exists: 23,424 analysis rows
  repeat an earlier (invoice, stock code) pair, and some lines are identical in every field.
- `raw_row` is stable only for this source file. Another file (such as the official one) may order rows differently.
- **No invoice table:** 83 invoices carry more than one timestamp, so invoice attributes stay on the line.
- `customer_id` is nullable. Missing IDs are kept, not replaced by a placeholder customer.

## raw.transactions
| Column | Type | Note |
|---|---|---|
| raw_row | integer, PK | |
| source_sheet | text | Added at load: year sheet (inferred for this copy) |
| invoice, stock_code | text | Text because of prefixes and letter suffixes |
| description | text, nullable | |
| quantity | integer | |
| invoice_ts | timestamp | No time zone in the source |
| price | numeric(12,3) | Exact decimal; source has up to 3 places |
| customer_id | integer, nullable | |
| country | text | |

## analytics.fact_transaction_line (one row per raw row)
| Column | Type | Note |
|---|---|---|
| raw_row | integer, PK, FK to raw | |
| source_sheet, invoice | text | |
| stock_code_original | text | As received |
| stock_code | text, FK | Upper-cased and trimmed |
| description | text, nullable | As received |
| quantity | integer | |
| invoice_ts, invoice_date | timestamp, date FK | |
| price | numeric(12,3) | |
| customer_id | integer, FK, nullable | |
| country | text, FK | Country on the transaction |
| line_value | numeric(14,3), generated | quantity x price |
| txn_type | text, checked list | See the audit |
| cancel_evidence | text, nullable | Heuristic from Phase 2 |
| is_overlap_copy, is_repeat_line, is_merch_sale, is_merch_cancel, is_extreme_reversed | boolean | Phase 2 flags |

Check constraints stop an overlap copy being counted as a sale, or a sale with a non-positive quantity or price.

## Dimensions
| Table | Columns (types) |
|---|---|
| dim_product | stock_code text PK; product_name text nullable; item_class text |
| dim_customer | customer_id integer PK; customer_country text |
| dim_country | country text PK; is_specific_country boolean |
| dim_date | date_day date PK; year smallint; month text; is_partial_month boolean (only dates with transactions) |

`month` and `has_customer` from the parquet file are not repeated in the fact table; `v_transactions_flat`
returns all 25 original columns.

## Views
| View | Module | Content |
|---|---|---|
| v_transactions_flat | all | The cleaned file, rebuilt |
| v_merch_lines | all | Merchandise sales and cancellations |
| v_monthly_revenue | Revenue | Gross, cancellations, net, orders, customers, AOV |
| v_customer_month, v_cohort_activity | Retention | Activity and cohort counts; censoring and partial-month flags |
| v_customer_rfm_base | RFM | Recency (at 10 Dec 2011), frequency, gross and net value. No segments yet |
| v_product_performance | Product | Units, value, orders, buyers per code |
| v_cancellation_lines, v_non_revenue_and_adjustments | Cancellations | Credit lines; everything outside merchandise revenue |
| v_country_performance | Geography | Value, orders, buyers, AOV by transaction country |

Default in all views: repeated lines and the two large orders are included. Filter on the flags for sensitivity.
