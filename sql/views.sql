-- Reusable base views. Repeated lines are included (documented default);
-- the two large reversed orders are included and also reported separately where it matters.

-- Same columns as the Phase 2 parquet file, for round-trip checking.
CREATE VIEW analytics.v_transactions_flat AS
SELECT f.raw_row, f.invoice AS "Invoice", f.stock_code_original AS "StockCode", f.description AS "Description",
       f.quantity AS "Quantity", f.invoice_ts AS "InvoiceDate", f.price AS "Price", f.customer_id AS "CustomerID",
       f.country AS "Country", f.source_sheet, f.is_overlap_copy, f.is_repeat_line, f.stock_code, p.item_class,
       f.txn_type, f.cancel_evidence, f.line_value, d.month, d.is_partial_month,
       f.customer_id IS NOT NULL AS has_customer, f.is_merch_sale, f.is_merch_cancel, f.is_extreme_reversed,
       COALESCE(p.product_name, f.description) AS description_clean, c.customer_country
FROM analytics.fact_transaction_line f
JOIN analytics.dim_product p USING (stock_code)
JOIN analytics.dim_date d ON d.date_day = f.invoice_date
LEFT JOIN analytics.dim_customer c USING (customer_id);

CREATE VIEW analytics.v_merch_lines AS
SELECT * FROM analytics.v_transactions_flat WHERE is_merch_sale OR is_merch_cancel;

-- Module: revenue
CREATE VIEW analytics.v_monthly_revenue AS
SELECT month, bool_or(is_partial_month) AS is_partial_month,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_sale), 0)   AS gross_sales,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_cancel), 0) AS cancellations,
       SUM(line_value)                                             AS net_sales,
       COUNT(DISTINCT "Invoice") FILTER (WHERE is_merch_sale)      AS sale_orders,
       COUNT(DISTINCT "CustomerID") FILTER (WHERE is_merch_sale)   AS identified_customers,
       SUM(line_value) FILTER (WHERE is_merch_sale)
           / NULLIF(COUNT(DISTINCT "Invoice") FILTER (WHERE is_merch_sale), 0) AS aov_gross,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_cancel AND NOT is_extreme_reversed), 0)
           AS cancellations_excl_extreme
FROM analytics.v_merch_lines GROUP BY month;

-- Module: cohort retention (identified customers, months in which they bought)
CREATE VIEW analytics.v_customer_month AS
SELECT DISTINCT "CustomerID" AS customer_id, date_trunc('month', "InvoiceDate")::date AS activity_month
FROM analytics.v_merch_lines WHERE is_merch_sale AND has_customer;

CREATE VIEW analytics.v_cohort_activity AS
WITH m AS (
    SELECT customer_id, activity_month,
           MIN(activity_month) OVER (PARTITION BY customer_id) AS cohort_month
    FROM analytics.v_customer_month
), a AS (
    SELECT cohort_month, activity_month,
           ((EXTRACT(YEAR FROM activity_month) - EXTRACT(YEAR FROM cohort_month)) * 12
            + EXTRACT(MONTH FROM activity_month) - EXTRACT(MONTH FROM cohort_month))::int AS months_since_first,
           COUNT(*) AS active_customers
    FROM m GROUP BY cohort_month, activity_month
)
SELECT cohort_month, activity_month, months_since_first, active_customers,
       FIRST_VALUE(active_customers) OVER (PARTITION BY cohort_month ORDER BY months_since_first) AS cohort_size,
       cohort_month = DATE '2009-12-01' AS is_left_censored,
       activity_month = DATE '2011-12-01' AS is_partial_month
FROM a;

-- Module: RFM inputs (scores and segments are defined in the RFM phase)
CREATE VIEW analytics.v_customer_rfm_base AS
SELECT "CustomerID" AS customer_id, MIN(customer_country) AS customer_country,
       MIN("InvoiceDate") FILTER (WHERE is_merch_sale) AS first_purchase,
       MAX("InvoiceDate") FILTER (WHERE is_merch_sale) AS last_purchase,
       DATE '2011-12-10' - MAX("InvoiceDate") FILTER (WHERE is_merch_sale)::date AS recency_days,
       COUNT(DISTINCT "Invoice") FILTER (WHERE is_merch_sale)      AS frequency,
       SUM(line_value) FILTER (WHERE is_merch_sale)                AS gross_sales,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_cancel), 0) AS cancellations,
       SUM(line_value)                                             AS monetary_net
FROM analytics.v_merch_lines WHERE has_customer
GROUP BY "CustomerID"
HAVING bool_or(is_merch_sale);          -- customers with only cancellations are not buyers

-- Module: products
CREATE VIEW analytics.v_product_performance AS
SELECT stock_code, MIN(description_clean) AS product_name,
       COALESCE(SUM("Quantity") FILTER (WHERE is_merch_sale), 0)    AS units_sold,
       COALESCE(-SUM("Quantity") FILTER (WHERE is_merch_cancel), 0) AS units_cancelled,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_sale), 0)    AS gross_sales,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_cancel), 0)  AS cancellations,
       SUM(line_value)                                              AS net_sales,
       COUNT(DISTINCT "Invoice") FILTER (WHERE is_merch_sale)       AS sale_orders,
       COUNT(DISTINCT "CustomerID") FILTER (WHERE is_merch_sale)    AS identified_customers,
       bool_or(is_extreme_reversed)                                 AS has_extreme_order
FROM analytics.v_merch_lines GROUP BY stock_code;

-- Module: cancellations and leakage
CREATE VIEW analytics.v_cancellation_lines AS
SELECT raw_row, "Invoice", "InvoiceDate", month, stock_code, description_clean, "CustomerID", "Country",
       -"Quantity" AS units_cancelled, -line_value AS value_cancelled, cancel_evidence, is_extreme_reversed
FROM analytics.v_merch_lines WHERE is_merch_cancel;

CREATE VIEW analytics.v_non_revenue_and_adjustments AS
SELECT item_class, txn_type, COUNT(*) AS lines, SUM("Quantity") AS units, SUM(line_value) AS value
FROM analytics.v_transactions_flat
WHERE NOT is_overlap_copy AND NOT (is_merch_sale OR is_merch_cancel)
GROUP BY item_class, txn_type;

-- Module: geography (country recorded on the transaction)
CREATE VIEW analytics.v_country_performance AS
SELECT v."Country" AS country, c.is_specific_country,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_sale), 0)   AS gross_sales,
       COALESCE(SUM(line_value) FILTER (WHERE is_merch_cancel), 0) AS cancellations,
       SUM(line_value)                                             AS net_sales,
       COUNT(DISTINCT "Invoice") FILTER (WHERE is_merch_sale)      AS sale_orders,
       COUNT(DISTINCT "CustomerID") FILTER (WHERE is_merch_sale)   AS identified_customers,
       SUM(line_value) FILTER (WHERE is_merch_sale)
           / NULLIF(COUNT(DISTINCT "Invoice") FILTER (WHERE is_merch_sale), 0) AS aov_gross
FROM analytics.v_merch_lines v JOIN analytics.dim_country c ON c.country = v."Country"
GROUP BY v."Country", c.is_specific_country;
