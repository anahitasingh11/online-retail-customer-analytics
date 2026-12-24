-- Run: psql -d retail_intel -f sql/data_validation.sql

-- 1. Row counts
SELECT (SELECT COUNT(*) FROM raw.transactions)                 AS raw_rows,
       (SELECT COUNT(*) FROM analytics.fact_transaction_line)  AS fact_rows,
       COUNT(*) FILTER (WHERE is_overlap_copy)                 AS overlap_copies,
       COUNT(*) FILTER (WHERE NOT is_overlap_copy)             AS analysis_rows,
       COUNT(*) FILTER (WHERE is_repeat_line)                  AS repeated_lines
FROM analytics.fact_transaction_line;

-- 2. Distinct invoices and customers
SELECT COUNT(DISTINCT invoice) AS invoices_all, COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) AS sale_orders,
       COUNT(DISTINCT customer_id) AS customers_all,
       COUNT(DISTINCT customer_id) FILTER (WHERE is_merch_sale) AS buying_customers,
       COUNT(DISTINCT customer_id) FILTER (WHERE is_merch_sale OR is_merch_cancel) AS customers_with_merch_activity
FROM analytics.fact_transaction_line;

-- 3. Missing values (raw)
SELECT COUNT(*) - COUNT(invoice) AS invoice, COUNT(*) - COUNT(stock_code) AS stock_code,
       COUNT(*) - COUNT(description) AS description, COUNT(*) - COUNT(quantity) AS quantity,
       COUNT(*) - COUNT(invoice_ts) AS invoice_ts, COUNT(*) - COUNT(price) AS price,
       COUNT(*) - COUNT(customer_id) AS customer_id, COUNT(*) - COUNT(country) AS country
FROM raw.transactions;

-- 4. Exact duplicate extra rows (raw, eight source fields)
SELECT SUM(n - 1) AS duplicate_extra_rows FROM (
    SELECT COUNT(*) AS n FROM raw.transactions
    GROUP BY invoice, stock_code, description, quantity, invoice_ts, price, customer_id, country) g;

-- 5. Date range
SELECT MIN(invoice_ts), MAX(invoice_ts) FROM raw.transactions;

-- 6. Gross sales, cancellations, net sales, with and without the two large orders
SELECT s.scenario,
       SUM(line_value) FILTER (WHERE is_merch_sale)   AS gross_sales,
       SUM(line_value) FILTER (WHERE is_merch_cancel) AS cancellations,
       SUM(line_value) FILTER (WHERE is_merch_sale OR is_merch_cancel) AS net_sales
FROM analytics.fact_transaction_line f
CROSS JOIN (VALUES ('all', true), ('without two large orders', false)) AS s(scenario, keep_extreme)
WHERE s.keep_extreme OR NOT f.is_extreme_reversed
GROUP BY s.scenario;
