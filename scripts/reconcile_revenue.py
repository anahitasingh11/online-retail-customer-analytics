"""Run sql/revenue_analysis.sql and compare every number with src/revenue.py."""
import os, re, sys
from datetime import datetime
from pathlib import Path
import numpy as np, pandas as pd, psycopg
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import revenue as rv
os.environ.setdefault("PGDATABASE", "retail_intel")

parts = re.split(r"^-- name: (\w+)\n", (ROOT / "sql/revenue_analysis.sql").read_text(), flags=re.M)
Q = dict(zip(parts[1::2], parts[2::2]))
con = psycopg.connect()
con.execute(Q["setup"]); con.commit()
def q(name):
    cur = con.execute(Q[name])
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])

p = pd.read_parquet(ROOT / "data/processed/transactions_flagged.parquet")
m, mx = rv.base(p), rv.base(p, include_extreme=False)
results = []
def compare(label, py, db, keys, tol=0.005):
    """py and db indexed by the same keys; compare all shared columns cell by cell."""
    db = db.set_index(keys)
    cols = [c for c in db.columns if c in py.columns]
    same_keys = len(py) == len(db) and set(py.index) == set(db.index)
    a = py[cols].astype(float)
    b = db.reindex(py.index)[cols].astype(float)
    nan_ok = (a.isna() == b.isna()).all().all()
    diff = float(np.nanmax(np.abs(a.to_numpy() - b.to_numpy())))
    ok = same_keys and nan_ok and diff <= tol
    results.append((label, len(py), len(cols), f"{diff:.2e}", "PASS" if ok else "FAIL"))

mon = rv.monthly(m)
x = rv.monthly(mx)
mon["gross_excl_extreme"], mon["cancellations_excl_extreme"] = x.gross, x.cancellations
compare("Monthly KPIs and growth", mon.assign(is_partial_month=mon.is_partial_month.astype(int)),
        q("monthly").assign(is_partial_month=lambda d: d.is_partial_month.astype(int)), "month")
compare("Quarterly", rv.quarterly(m), q("quarterly"), ["year_label", "quarter"])
ann = pd.concat({"all": rv.summary(m, "year_label"), "excl_two_orders": rv.summary(mx, "year_label")}, names=["scenario"])
compare("Annual, with and without two orders", ann.swaplevel(), q("annual"), ["year_label", "scenario"])
compare("December 1-9 like for like", rv.like_for_like_december(m), q("december_like_for_like"), "window")
compare("With / without customer ID", rv.by_identification(m), q("identification"), ["year_label", "identified"])
compare("Unit-value price index", rv.price_index(m), q("price_index"), "segment", 1e-6)
c = rv.countries(m).rename(columns={"Y1": "y1", "Y2": "y2", "share_Y2_pct": "share_y2_pct",
    "identified_customers_Y2": "identified_customers_y2", "top_customer_share_Y2_pct": "top_customer_share_y2_pct"})
compare("Countries", c, q("countries"), "country", 0.005)
compare("Customer concentration", rv.concentration(m).T, q("concentration"), "year_label", 1e-6)
d, h = rv.weekday_hour(m)
compare("Weekday", d, q("weekday").set_index("weekday").reset_index(), "weekday")
compare("Hour of day", h, q("hour"), "hour")
w = rv.weekly_anomalies(m).dropna(subset=["local_median"])
db = q("weekly_anomalies"); db["week"] = pd.to_datetime(db.week)
compare("Weekly unusual-period scores", w, db, "week", 1e-6)
compare("Dotcom-charge orders", rv.dotcom_orders(p, m), q("dotcom"), ["year_label", "identified", "dotcom"])
compare("Non-merchandise", rv.non_merchandise(p), q("non_merchandise"), ["item_class", "year_label"])

# No double counting: no invoice may contribute rows from both sheets.
n = con.execute("""SELECT COUNT(*) FROM (SELECT invoice FROM analytics.fact_transaction_line
  WHERE NOT is_overlap_copy GROUP BY invoice HAVING COUNT(DISTINCT source_sheet)>1) x""").fetchone()[0]
results.append(("Invoices counted from both sheets (expect 0)", n, 1, str(n), "PASS" if n == 0 else "FAIL"))
total = float(mon.net.sum()); sheet = float(con.execute("SELECT SUM(line_value) FROM analytics.v_revenue_base").fetchone()[0])
results.append(("Sum of monthly net = total net", 1, 1, f"{abs(total-sheet):.2e}", "PASS" if abs(total - sheet) <= 0.005 else "FAIL"))

passed = sum(r[-1] == "PASS" for r in results)
out = ["# Phase 4 validation: Python vs SQL", "", f"Run {datetime.now():%Y-%m-%d %H:%M}. **{passed} of {len(results)} comparisons pass.**",
       "Official UCI verification of the source file is **pending**.", "",
       "Money tolerance GBP 0.005; ratios and scores 1e-6.", "",
       "| Comparison | Rows | Columns | Largest difference | Result |", "|---|---|---|---|---|"]
out += ["| " + " | ".join(map(str, r)) + " |" for r in results]
out += ["", "The bootstrap intervals and hypothesis tests in notebook 02 are Python only."]
(ROOT / "reports/phase4_validation.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
if passed != len(results): sys.exit(1)
