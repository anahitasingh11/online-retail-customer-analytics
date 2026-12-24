-- Phase 5A: RFM. Rules: reports/rfm_segment_rules.md. Queries start with "-- name:".

-- name: setup
CREATE OR REPLACE VIEW analytics.v_customer_lines AS
SELECT raw_row, customer_id, invoice, invoice_ts, invoice_ts::date AS day, line_value, is_merch_sale, is_merch_cancel
FROM analytics.fact_transaction_line WHERE (is_merch_sale OR is_merch_cancel) AND customer_id IS NOT NULL;

CREATE OR REPLACE FUNCTION analytics.rfm_at(snapshot date)
RETURNS TABLE (customer_id int, recency_days int, frequency bigint, monetary numeric, gross numeric,
               r int, f int, m int, segment text)
LANGUAGE sql STABLE AS $$
WITH c AS (
    SELECT l.customer_id, snapshot - MAX(day) FILTER (WHERE is_merch_sale) AS recency_days,
           COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) AS frequency,
           SUM(line_value) AS monetary, SUM(line_value) FILTER (WHERE is_merch_sale) AS gross
    FROM analytics.v_customer_lines l WHERE invoice_ts < snapshot
    GROUP BY l.customer_id HAVING bool_or(is_merch_sale)
), e AS (
    SELECT percentile_cont(ARRAY[0.2,0.4,0.6,0.8]) WITHIN GROUP (ORDER BY recency_days) AS re,
           percentile_cont(ARRAY[0.2,0.4,0.6,0.8]) WITHIN GROUP (ORDER BY monetary::float8) AS me
    FROM c
), s AS (
    SELECT c.*,
        6 - (1 + (recency_days > re[1])::int + (recency_days > re[2])::int + (recency_days > re[3])::int + (recency_days > re[4])::int) AS r,
        CASE WHEN frequency = 1 THEN 1 WHEN frequency = 2 THEN 2 WHEN frequency <= 4 THEN 3
             WHEN frequency <= 9 THEN 4 ELSE 5 END AS f,
        1 + (monetary > me[1])::int + (monetary > me[2])::int + (monetary > me[3])::int + (monetary > me[4])::int AS m
    FROM c, e
)
SELECT s.customer_id, recency_days, frequency, monetary, gross, r, f, m,
    CASE WHEN monetary <= 0 THEN 'No net spend'
         WHEN r >= 4 AND f >= 4 AND m >= 4 THEN 'Champions'
         WHEN r >= 3 AND f >= 3 THEN 'Loyal Customers'
         WHEN r >= 3 AND f = 2 THEN 'Potential Loyalists'
         WHEN r >= 4 AND f = 1 THEN 'New Customers'
         WHEN r = 3 AND f = 1 THEN 'Needs Attention'
         WHEN r <= 2 AND f >= 3 THEN 'At Risk'
         ELSE 'Hibernating' END
FROM s $$;

-- name: rfm_customers
SELECT * FROM analytics.rfm_at(DATE '2011-12-10') ORDER BY customer_id;

-- name: segments
SELECT segment, COUNT(*) AS customers, SUM(monetary) AS net_spend, AVG(monetary) AS mean_spend,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY monetary::float8) AS median_spend,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY frequency) AS median_orders, AVG(frequency) AS mean_orders,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY recency_days) AS median_recency_days,
  100.0*COUNT(*)/SUM(COUNT(*)) OVER () AS customer_share_pct, 100*SUM(monetary)/SUM(SUM(monetary)) OVER () AS spend_share_pct
FROM analytics.rfm_at(DATE '2011-12-10') GROUP BY segment ORDER BY segment;

-- name: gaps
WITH d AS (SELECT DISTINCT customer_id, day FROM analytics.v_customer_lines WHERE is_merch_sale),
g AS (SELECT day - LAG(day) OVER (PARTITION BY customer_id ORDER BY day) AS gap FROM d)
SELECT COUNT(gap) AS gaps, percentile_cont(0.25) WITHIN GROUP (ORDER BY gap) AS p25,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY gap) AS p50, percentile_cont(0.75) WITHIN GROUP (ORDER BY gap) AS p75,
  percentile_cont(0.9) WITHIN GROUP (ORDER BY gap) AS p90 FROM g WHERE gap IS NOT NULL;

-- name: overdue
WITH d AS (SELECT DISTINCT customer_id, day FROM analytics.v_customer_lines WHERE is_merch_sale),
g AS (SELECT customer_id, day - LAG(day) OVER (PARTITION BY customer_id ORDER BY day) AS gap FROM d),
u AS (SELECT customer_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY gap) AS usual_gap
      FROM g WHERE gap IS NOT NULL GROUP BY customer_id HAVING COUNT(*) >= 3)
SELECT r.customer_id, r.segment, r.monetary, r.recency_days, u.usual_gap, r.recency_days/u.usual_gap AS times_usual_gap
FROM u JOIN analytics.rfm_at(DATE '2011-12-10') r USING (customer_id)
WHERE r.recency_days/u.usual_gap > 3 ORDER BY r.monetary DESC;

-- name: forward
WITH s AS (SELECT * FROM analytics.rfm_at(DATE '2010-12-10')),
a AS (SELECT customer_id, bool_or(is_merch_sale) AS bought, SUM(line_value) AS net FROM analytics.v_customer_lines
      WHERE invoice_ts >= '2010-12-10' AND invoice_ts < '2011-12-10' GROUP BY customer_id)
SELECT s.segment, COUNT(*) AS customers, 100.0*AVG(COALESCE(a.bought,false)::int) AS bought_again_pct,
  SUM(COALESCE(a.net,0)) AS next_year_net, AVG(COALESCE(a.net,0)) AS next_year_net_per_customer,
  100*SUM(COALESCE(a.net,0))/SUM(SUM(COALESCE(a.net,0))) OVER () AS next_year_share_pct
FROM s LEFT JOIN a USING (customer_id) GROUP BY s.segment ORDER BY s.segment;

-- name: movement
WITH y AS (
  SELECT customer_id,
    COALESCE(SUM(line_value) FILTER (WHERE invoice_ts < '2010-12-01'),0) AS y1,
    COALESCE(SUM(line_value) FILTER (WHERE invoice_ts >= '2010-12-01'),0) AS y2,
    COALESCE(bool_or(is_merch_sale) FILTER (WHERE invoice_ts < '2010-12-01'),false) AS b1,
    COALESCE(bool_or(is_merch_sale) FILTER (WHERE invoice_ts >= '2010-12-01'),false) AS b2
  FROM analytics.v_customer_lines WHERE invoice_ts < '2011-12-01' GROUP BY customer_id)
SELECT CASE WHEN b1 AND b2 THEN 'bought in both' WHEN b1 THEN 'bought in Y1 only'
            WHEN b2 THEN 'bought in Y2 only' ELSE 'credits only' END AS "group",
  COUNT(*) AS customers, SUM(y1) AS y1_net, SUM(y2) AS y2_net, SUM(y2)-SUM(y1) AS change
FROM y GROUP BY 1 ORDER BY 1;
