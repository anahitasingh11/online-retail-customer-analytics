# Processed data: `data/processed/transactions_flagged.parquet`
One row per raw row (1,067,371). Raw columns are unchanged, except that the sheet's `Customer ID` is named `CustomerID`.

| Column | Meaning |
|---|---|
| raw_row | Position in the raw file (0-based) |
| source_sheet | Year sheet the row came from (inferred for the mirror) |
| is_overlap_copy | First-sheet copy of an invoice exported in both sheets. Excluded from all analysis |
| is_repeat_line | Second or later identical line within the data kept. Included by default |
| stock_code | Upper-cased, trimmed code |
| item_class | merchandise, service_charge, manual_adjustment, fee, bad_debt, sample, gift_voucher, test (see config) |
| txn_type | sale, cancellation, stock_adjustment, zero_price, accounting_adjustment, credit_note_positive_qty |
| cancel_evidence | Merchandise cancellations only: exact_reversal, item_bought_earlier, no_earlier_purchase, no_customer_id. A heuristic |
| line_value | Quantity x Price, GBP |
| month, is_partial_month | Calendar month; 2011-12 is partial |
| has_customer | CustomerID present. Required for RFM and cohorts |
| is_merch_sale, is_merch_cancel | Rows that make up gross sales and cancellations |
| is_extreme_reversed | The four lines of the two very large reversed orders |
| description_clean | Most frequent sale description for the code |
| customer_country | Most frequent country for the customer |
