-- Phase 4 revenue queries. Each query starts with "-- name:" so scripts/reconcile_revenue.py can run it.
-- Y1 = Dec 2009-Nov 2010, Y2 = Dec 2010-Nov 2011. Cancellations are dated by the credit note.

-- name: setup
CREATE OR REPLACE VIEW analytics.v_revenue_base AS
SELECT raw_row, invoice, stock_code, quantity, invoice_ts, invoice_ts::date AS day,
       to_char(invoice_ts,'YYYY-MM') AS month, customer_id, country, line_value,
       is_merch_sale, is_merch_cancel, is_extreme_reversed,
       CASE WHEN invoice_ts < DATE '2010-12-01' THEN 'Y1'
            WHEN invoice_ts < DATE '2011-12-01' THEN 'Y2' ELSE 'Dec 2011 (1-9)' END AS year_label
FROM analytics.fact_transaction_line WHERE is_merch_sale OR is_merch_cancel;

-- name: monthly
WITH m AS (
  SELECT month,
    COALESCE(SUM(line_value) FILTER (WHERE is_merch_sale),0)   AS gross,
    COALESCE(SUM(line_value) FILTER (WHERE is_merch_cancel),0) AS cancellations,
    SUM(line_value) AS net,
    COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale)     AS orders,
    COUNT(DISTINCT customer_id) FILTER (WHERE is_merch_sale) AS customers,
    COUNT(DISTINCT day) FILTER (WHERE is_merch_sale)         AS trading_days,
    SUM(line_value) FILTER (WHERE NOT is_extreme_reversed AND is_merch_sale)   AS gross_excl_extreme,
    SUM(line_value) FILTER (WHERE NOT is_extreme_reversed AND is_merch_cancel) AS cancellations_excl_extreme
  FROM analytics.v_revenue_base GROUP BY month)
SELECT *, gross / orders AS aov, net / trading_days AS net_per_trading_day,
  CASE WHEN month <> '2011-12' THEN 100 * (net / LAG(net) OVER w - 1) END     AS mom_growth_pct,
  CASE WHEN month <> '2011-12' THEN 100 * (net / LAG(net,12) OVER w - 1) END AS yoy_growth_pct,
  month = '2011-12' AS is_partial_month
FROM m WINDOW w AS (ORDER BY month) ORDER BY month;

-- name: quarterly
SELECT year_label, 'Q' || ((EXTRACT(MONTH FROM invoice_ts)::int % 12) / 3 + 1) AS quarter,
  SUM(line_value) FILTER (WHERE is_merch_sale) AS gross, SUM(line_value) FILTER (WHERE is_merch_cancel) AS cancellations,
  SUM(line_value) AS net, COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) AS orders
FROM analytics.v_revenue_base WHERE year_label IN ('Y1','Y2') GROUP BY 1,2 ORDER BY 1,2;

-- name: annual
SELECT year_label, s.scenario,
  SUM(line_value) FILTER (WHERE is_merch_sale) AS gross, SUM(line_value) FILTER (WHERE is_merch_cancel) AS cancellations,
  SUM(line_value) AS net, COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) AS orders,
  SUM(quantity) FILTER (WHERE is_merch_sale) AS units,
  COUNT(DISTINCT customer_id) FILTER (WHERE is_merch_sale) AS customers
FROM analytics.v_revenue_base
CROSS JOIN (VALUES ('all', true), ('excl_two_orders', false)) AS s(scenario, keep)
WHERE s.keep OR NOT is_extreme_reversed
GROUP BY 1,2 ORDER BY 2,1;

-- name: december_like_for_like
SELECT EXTRACT(YEAR FROM invoice_ts)::int || '-12-01..09' AS "window", SUM(line_value) AS net,
  SUM(line_value) FILTER (WHERE is_merch_sale) AS gross, COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) AS orders
FROM analytics.v_revenue_base
WHERE (invoice_ts >= '2010-12-01' AND invoice_ts < '2010-12-10') OR invoice_ts >= '2011-12-01'
GROUP BY 1 ORDER BY 1;

-- name: identification
SELECT year_label, CASE WHEN customer_id IS NULL THEN 'no ID' ELSE 'with ID' END AS identified,
  SUM(line_value) FILTER (WHERE is_merch_sale) AS gross, SUM(line_value) AS net,
  COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) AS orders, SUM(quantity) FILTER (WHERE is_merch_sale) AS units
FROM analytics.v_revenue_base WHERE year_label IN ('Y1','Y2') GROUP BY 1,2 ORDER BY 1,2;

-- name: price_index
WITH s AS (
  SELECT g.segment, stock_code, year_label, SUM(line_value) AS v, SUM(quantity)::numeric AS q
  FROM analytics.v_revenue_base b
  CROSS JOIN LATERAL (VALUES ('all'), (CASE WHEN b.customer_id IS NULL THEN 'no_customer_id' ELSE 'identified' END)) g(segment)
  WHERE is_merch_sale AND year_label IN ('Y1','Y2') GROUP BY 1,2,3
), pair AS (
  SELECT a.segment, a.v AS v1, a.q AS q1, b.v AS v2, b.q AS q2, a.v/a.q AS p1, b.v/b.q AS p2
  FROM s a JOIN s b ON a.segment=b.segment AND a.stock_code=b.stock_code AND a.year_label='Y1' AND b.year_label='Y2'
)
SELECT segment, COUNT(*) AS matched_products,
  SUM(p2*q1)/SUM(v1) AS laspeyres, SUM(v2)/SUM(p1*q2) AS paasche,
  SQRT((SUM(p2*q1)/SUM(v1)) * (SUM(v2)/SUM(p1*q2))) AS fisher,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY (p2/p1)::float8) AS median_ratio
FROM pair GROUP BY segment ORDER BY segment;

-- name: countries
WITH c AS (
  SELECT country, COALESCE(SUM(line_value) FILTER (WHERE year_label='Y1'),0) AS y1,
         COALESCE(SUM(line_value) FILTER (WHERE year_label='Y2'),0) AS y2
  FROM analytics.v_revenue_base WHERE year_label IN ('Y1','Y2') GROUP BY country
), cust AS (
  SELECT country, customer_id, SUM(line_value) AS v FROM analytics.v_revenue_base
  WHERE year_label='Y2' AND customer_id IS NOT NULL GROUP BY 1,2
), top AS (
  SELECT country, COUNT(*) AS n, 100*MAX(v)/NULLIF(SUM(v),0) AS top_share FROM cust GROUP BY country
)
SELECT c.country, y1, y2, y2-y1 AS change, 100*y2/SUM(y2) OVER () AS share_y2_pct,
  COALESCE(top.n,0) AS identified_customers_y2, top.top_share AS top_customer_share_y2_pct
FROM c LEFT JOIN top USING (country) ORDER BY y2 DESC;

-- name: concentration
WITH v AS (
  SELECT year_label, customer_id, SUM(line_value) AS net FROM analytics.v_revenue_base
  WHERE customer_id IS NOT NULL AND year_label IN ('Y1','Y2') GROUP BY 1,2
), r AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY year_label ORDER BY net DESC) AS rn,
         COUNT(*) OVER (PARTITION BY year_label) AS n FROM v
), t AS (SELECT year_label, SUM(line_value) AS total FROM analytics.v_revenue_base GROUP BY 1)
SELECT r.year_label, MAX(n) AS identified_customers,
  100*SUM(net)/MAX(total) AS identified_share_of_net_pct,
  100*SUM(net) FILTER (WHERE rn<=10)/MAX(total)  AS top10_share_of_net_pct,
  100*SUM(net) FILTER (WHERE rn<=100)/MAX(total) AS top100_share_of_net_pct,
  100*SUM(net) FILTER (WHERE rn<=n*1/100)/SUM(net)  AS top1pct_share_of_identified_pct,
  100*SUM(net) FILTER (WHERE rn<=n*10/100)/SUM(net) AS top10pct_share_of_identified_pct,
  100*SUM(net) FILTER (WHERE rn<=n*20/100)/SUM(net) AS top20pct_share_of_identified_pct
FROM r JOIN t USING (year_label) GROUP BY r.year_label ORDER BY 1;

-- name: weekday
SELECT EXTRACT(ISODOW FROM invoice_ts)::int AS weekday, SUM(line_value) AS gross,
  COUNT(DISTINCT invoice) AS orders, COUNT(DISTINCT day) AS trading_days
FROM analytics.v_revenue_base WHERE is_merch_sale GROUP BY 1 ORDER BY 1;

-- name: hour
SELECT EXTRACT(HOUR FROM invoice_ts)::int AS hour, SUM(line_value) AS gross, COUNT(DISTINCT invoice) AS orders
FROM analytics.v_revenue_base WHERE is_merch_sale GROUP BY 1 ORDER BY 1;

-- name: weekly_anomalies
WITH w AS (
  SELECT date_trunc('week', invoice_ts)::date AS week, SUM(line_value) AS net, COUNT(DISTINCT day) AS days
  FROM analytics.v_revenue_base GROUP BY 1
), e AS (
  SELECT week, net FROM (SELECT *, ROW_NUMBER() OVER (ORDER BY week) rn, COUNT(*) OVER () n FROM w WHERE days>=4) x
  WHERE rn>1 AND rn<n
), o AS (SELECT week, net, ROW_NUMBER() OVER (ORDER BY week) AS i, COUNT(*) OVER () AS n FROM e
), l AS (
  SELECT a.week, a.net, percentile_cont(0.5) WITHIN GROUP (ORDER BY b.net::float8) AS local_median
  FROM o a JOIN o b ON b.i BETWEEN a.i-4 AND a.i+4 GROUP BY a.week, a.net HAVING COUNT(*)>=5
), r AS (SELECT *, ln(net::float8/local_median) AS r FROM l
), med AS (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY r) AS m FROM r
), mad AS (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(r-m)) AS d FROM r, med)
SELECT week, net, local_median, 0.6745*(r-m)/d AS robust_z FROM r, med, mad ORDER BY week;

-- name: non_merchandise
SELECT p.item_class,
  CASE WHEN invoice_ts < DATE '2010-12-01' THEN 'Y1' WHEN invoice_ts < DATE '2011-12-01' THEN 'Y2' ELSE 'Dec 2011 (1-9)' END AS year_label,
  SUM(GREATEST(line_value,0)) AS charged, SUM(LEAST(line_value,0)) AS credited, SUM(line_value) AS net
FROM analytics.fact_transaction_line f JOIN analytics.dim_product p USING (stock_code)
WHERE NOT is_overlap_copy AND p.item_class <> 'merchandise' GROUP BY 1,2 ORDER BY 1,2;

-- name: dotcom
WITH dot AS (
  SELECT DISTINCT invoice FROM analytics.fact_transaction_line WHERE NOT is_overlap_copy AND stock_code='DOT'
)
SELECT year_label, CASE WHEN customer_id IS NULL THEN 'no ID' ELSE 'with ID' END AS identified,
  CASE WHEN d.invoice IS NULL THEN 'other' ELSE 'with DOT charge' END AS dotcom,
  SUM(line_value) AS gross, COUNT(DISTINCT b.invoice) AS orders
FROM analytics.v_revenue_base b LEFT JOIN dot d ON d.invoice=b.invoice
WHERE is_merch_sale AND year_label IN ('Y1','Y2') GROUP BY 1,2,3 ORDER BY 1,2,3;
