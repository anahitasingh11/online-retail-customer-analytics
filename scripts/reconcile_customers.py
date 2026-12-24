"""Run the Phase 5 SQL and compare with src/customers.py."""
import os, re, sys
from datetime import datetime
from pathlib import Path
import numpy as np, pandas as pd, psycopg
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import customers as cu
os.environ.setdefault("PGDATABASE", "retail_intel")

def load(f):
    parts = re.split(r"^-- name: (\w+)\n", (ROOT / "sql" / f).read_text(), flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))
A, B = load("customer_analysis.sql"), load("retention_analysis.sql")
con = psycopg.connect()
con.execute(A["setup"]); con.execute(B["setup"]); con.commit()
def q(sql):
    cur = con.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])

m = cu.lines(pd.read_parquet(ROOT / "data/processed/transactions_flagged.parquet"))
results = []
def compare(label, py, db, keys, tol=1e-6):
    db = db.set_index(keys)
    cols = [c for c in db.columns if c in py.columns]
    same = len(py) == len(db) and set(py.index) == set(db.index)
    worst, text_bad = 0.0, 0
    for c in cols:
        x, y = py[c], db[c].reindex(py.index)
        if pd.api.types.is_numeric_dtype(x) or pd.api.types.is_bool_dtype(x):
            d = np.abs(x.astype(float).to_numpy() - y.astype(float).to_numpy())
            worst = max(worst, float(np.nanmax(d)) if same else np.inf)
        else:
            text_bad += int((x.astype(str) != y.astype(str)).sum())
    ok = same and worst <= tol and text_bad == 0
    results.append((label, len(py), len(cols), f"{worst:.2e}", text_bad, "PASS" if ok else "FAIL"))

t = cu.rfm(m)
compare("RFM per customer (values, scores, segment)", t, q(A["rfm_customers"]), "customer_id", 0.005)
compare("Segment summary", cu.segment_table(t), q(A["segments"]), "segment", 0.005)
gaps = cu.purchase_gaps(m).gap
compare("Purchase-gap percentiles", pd.DataFrame({"gaps": [len(gaps)], "p25": [gaps.quantile(.25)], "p50": [gaps.median()],
        "p75": [gaps.quantile(.75)], "p90": [gaps.quantile(.9)]}), q(A["gaps"]).assign(i=0), "i")
o = cu.overdue(m, t).rename(columns={"median": "usual_gap"})
compare("Overdue customers", o, q(A["overdue"]), "customer_id", 0.005)
_, fw = cu.forward_outcome(m)
compare("Forward test from 10 Dec 2010", fw, q(A["forward"]), "segment", 0.005)
compare("Year-to-year customer movement", cu.year_movement(m), q(A["movement"]), "group", 0.005)
c = cu.cohorts(m).assign(cohort=lambda d: d.cohort.astype(str))
compare("Cohort cells", c.set_index(["cohort", "k"]), q(B["cohorts"]), ["cohort", "k"])
compare("Pooled retention curve", cu.pooled_curve(cu.cohorts(m)), q(B["pooled_curve"]), "k")
cf = cu.customer_first(m)
cr = cu.cohort_repeat(cf); cr.index = cr.index.astype(str)
compare("90-day repeat by cohort", cr, q(B["cohort_repeat"]), "cohort")
compare("Kaplan-Meier curve", cu.kaplan_meier(cf[cf.cohort > pd.Period("2009-12", "M")]), q(B["kaplan_meier"]), "duration")
compare("Repeat by first-day value quartile", cu.first_value_quartiles(cf), q(B["first_value"]), "quartile", 0.005)
net = float(q("SELECT SUM(monetary) v FROM analytics.rfm_at(DATE '2011-12-10')").v[0])
all_net = float(q("""SELECT SUM(line_value) v FROM analytics.v_customer_lines WHERE customer_id IN
    (SELECT customer_id FROM analytics.v_customer_lines WHERE is_merch_sale)""").v[0])
results.append(("RFM monetary total = buyers' net lines", 1, 1, f"{abs(net-all_net):.2e}", 0, "PASS" if abs(net-all_net) <= 0.005 else "FAIL"))

passed = sum(r[-1] == "PASS" for r in results)
out = ["# Phase 5 validation: Python vs SQL", "", f"Run {datetime.now():%Y-%m-%d %H:%M}. **{passed} of {len(results)} comparisons pass.**",
       "Official UCI verification of the source file is **pending**.", "",
       "| Comparison | Rows | Columns | Largest numeric difference | Text mismatches | Result |", "|---|---|---|---|---|---|"]
out += ["| " + " | ".join(map(str, r)) + " |" for r in results]
out += ["", "Python only: the fully-reversed-invoice sensitivity and the chi-square tests."]
(ROOT / "reports/phase5_validation.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
if passed != len(results): sys.exit(1)
