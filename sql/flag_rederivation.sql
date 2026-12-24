-- Re-derives the Phase 2 rules from raw.transactions in SQL alone, then counts disagreements
-- with the loaded flags. Every column of the result should be 0.
-- cancel_evidence is NOT re-derived (one-to-one matching is done in Python).
WITH sheet_line AS (          -- occurrences of each distinct line per sheet
    SELECT invoice, stock_code, description, quantity, invoice_ts, price, customer_id, country,
           COUNT(*) FILTER (WHERE source_sheet = 'Year 2009-2010') AS n1,
           COUNT(*) FILTER (WHERE source_sheet = 'Year 2010-2011') AS n2
    FROM raw.transactions
    GROUP BY invoice, stock_code, description, quantity, invoice_ts, price, customer_id, country
), overlap_invoice AS (       -- in both sheets, every line with the same count
    SELECT invoice FROM sheet_line GROUP BY invoice
    HAVING SUM(n1) > 0 AND SUM(n2) > 0 AND bool_and(n1 = n2)
), r AS (
    SELECT t.*, (t.source_sheet = 'Year 2009-2010' AND o.invoice IS NOT NULL) AS overlap
    FROM raw.transactions t LEFT JOIN overlap_invoice o USING (invoice)
), d AS (
    SELECT r.*, NOT overlap AND ROW_NUMBER() OVER (
               PARTITION BY overlap, invoice, stock_code, description, quantity, invoice_ts, price, customer_id, country
               ORDER BY raw_row) > 1 AS repeat,
           CASE WHEN upper(invoice) LIKE 'A%' THEN 'accounting_adjustment'
                WHEN upper(invoice) LIKE 'C%' AND quantity < 0 THEN 'cancellation'
                WHEN upper(invoice) LIKE 'C%' AND quantity > 0 THEN 'credit_note_positive_qty'
                WHEN quantity < 0 AND price = 0 THEN 'stock_adjustment'
                WHEN quantity > 0 AND price = 0 THEN 'zero_price'
                WHEN quantity > 0 AND price > 0 THEN 'sale' END AS type
    FROM r
)
SELECT COUNT(*) FILTER (WHERE f.is_overlap_copy <> d.overlap) AS overlap_mismatch,
       COUNT(*) FILTER (WHERE f.is_repeat_line <> d.repeat)   AS repeat_mismatch,
       COUNT(*) FILTER (WHERE f.txn_type IS DISTINCT FROM d.type) AS type_mismatch,
       COUNT(*) FILTER (WHERE f.is_merch_sale <> (NOT d.overlap AND p.item_class='merchandise' AND d.type='sale')) AS sale_flag_mismatch,
       COUNT(*) FILTER (WHERE f.is_merch_cancel <> (NOT d.overlap AND p.item_class='merchandise' AND d.type='cancellation' AND d.price>0)) AS cancel_flag_mismatch,
       COUNT(*) FILTER (WHERE f.is_extreme_reversed <> (NOT d.overlap AND p.item_class='merchandise' AND abs(d.quantity)>=70000 AND d.type IN ('sale','cancellation'))) AS extreme_flag_mismatch
FROM d JOIN analytics.fact_transaction_line f USING (raw_row)
JOIN analytics.dim_product p ON p.stock_code = f.stock_code;
