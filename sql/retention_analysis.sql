-- Phase 5B: cohorts. Needs analytics.v_customer_lines (created by customer_analysis.sql).

-- name: setup
CREATE OR REPLACE VIEW analytics.v_customer_first AS
WITH d AS (SELECT DISTINCT customer_id, day FROM analytics.v_customer_lines WHERE is_merch_sale),
o AS (SELECT customer_id, day, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY day) AS n,
             LEAD(day) OVER (PARTITION BY customer_id ORDER BY day) AS next_day FROM d),
v AS (SELECT l.customer_id, SUM(l.line_value) AS first_day_value FROM analytics.v_customer_lines l
      JOIN o ON o.customer_id=l.customer_id AND o.day=l.day AND o.n=1 WHERE l.is_merch_sale GROUP BY l.customer_id)
SELECT o.customer_id, o.day AS first_day, to_char(o.day,'YYYY-MM') AS cohort, o.next_day IS NOT NULL AS repeated,
       COALESCE(o.next_day, DATE '2011-12-09') - o.day AS duration, DATE '2011-12-09' - o.day AS follow_up_days,
       v.first_day_value
FROM o JOIN v USING (customer_id) WHERE o.n=1;

-- name: cohorts
WITH a AS (SELECT DISTINCT customer_id, date_trunc('month',day)::date AS month
           FROM analytics.v_customer_lines WHERE is_merch_sale),
c AS (SELECT *, MIN(month) OVER (PARTITION BY customer_id) AS cohort FROM a),
n AS (SELECT cohort, ((EXTRACT(YEAR FROM month)-EXTRACT(YEAR FROM cohort))*12
             + EXTRACT(MONTH FROM month)-EXTRACT(MONTH FROM cohort))::int AS k, COUNT(*) AS active
      FROM c GROUP BY 1,2)
SELECT to_char(cohort,'YYYY-MM') AS cohort, k, active,
  FIRST_VALUE(active) OVER (PARTITION BY cohort ORDER BY k) AS size,
  100.0*active/FIRST_VALUE(active) OVER (PARTITION BY cohort ORDER BY k) AS retention_pct
FROM n ORDER BY 1,2;

-- name: pooled_curve
-- Cohorts Jan 2010 onward, complete months only (up to Nov 2011); empty observable cells count as zero.
WITH a AS (SELECT DISTINCT customer_id, date_trunc('month',day)::date AS month
           FROM analytics.v_customer_lines WHERE is_merch_sale),
c AS (SELECT *, MIN(month) OVER (PARTITION BY customer_id) AS cohort FROM a),
size AS (SELECT cohort, COUNT(DISTINCT customer_id) AS n FROM c GROUP BY cohort),
grid AS (SELECT cohort, n, k, (cohort + make_interval(months => k))::date AS month
         FROM size CROSS JOIN generate_series(0,23) k
         WHERE cohort >= DATE '2010-01-01' AND cohort + make_interval(months => k) <= DATE '2011-11-01')
SELECT g.k, 100.0*SUM(COALESCE(x.active,0))/SUM(g.n) AS retention_pct, COUNT(*) AS cohorts, SUM(g.n) AS customers
FROM grid g LEFT JOIN (SELECT cohort, month, COUNT(*) AS active FROM c GROUP BY 1,2) x USING (cohort, month)
GROUP BY g.k ORDER BY g.k;

-- name: cohort_repeat
SELECT cohort, COUNT(*) AS customers, COUNT(*) FILTER (WHERE repeated AND duration<=90) AS repeated,
  100.0*COUNT(*) FILTER (WHERE repeated AND duration<=90)/COUNT(*) AS repeat_pct
FROM analytics.v_customer_first
WHERE follow_up_days >= 90 AND cohort BETWEEN '2010-01' AND '2011-08' GROUP BY cohort ORDER BY cohort;

-- name: kaplan_meier
WITH g AS (SELECT duration, COUNT(*) FILTER (WHERE repeated) AS events, COUNT(*) AS leaving
           FROM analytics.v_customer_first WHERE cohort > '2009-12' GROUP BY duration),
r AS (SELECT *, SUM(leaving) OVER (ORDER BY duration DESC) AS at_risk FROM g)
SELECT duration, events, leaving, at_risk,
  100*(1 - CASE WHEN bool_or(events=at_risk) OVER w THEN 0
           ELSE EXP(SUM(LN(NULLIF(1 - events::float8/at_risk, 0))) OVER w) END) AS repeated_pct
FROM r WINDOW w AS (ORDER BY duration) ORDER BY duration;

-- name: first_value
WITH b AS (SELECT * FROM analytics.v_customer_first WHERE cohort > '2009-12' AND follow_up_days >= 90),
e AS (SELECT percentile_cont(ARRAY[0.25,0.5,0.75]) WITHIN GROUP (ORDER BY first_day_value::float8) AS q FROM b)
SELECT 1 + (first_day_value > q[1])::int + (first_day_value > q[2])::int + (first_day_value > q[3])::int AS quartile,
  COUNT(*) AS customers, COUNT(*) FILTER (WHERE repeated AND duration<=90) AS repeated,
  MIN(first_day_value) AS low, MAX(first_day_value) AS high
FROM b, e GROUP BY 1 ORDER BY 1;
