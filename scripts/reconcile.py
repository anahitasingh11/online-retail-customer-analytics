"""Compare PostgreSQL with pandas calculations on the Phase 2 file and write the report.
Exit code 1 if anything fails."""
import os, sys
from datetime import datetime
from pathlib import Path
import numpy as np, pandas as pd, psycopg
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PGDATABASE", "retail_intel")
TOL = 0.005   # GBP; pandas uses binary floats, PostgreSQL exact decimals

p = pd.read_parquet(ROOT / "data/processed/transactions_flagged.parquet")
con = psycopg.connect()
def q(sql):
    cur = con.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])

rows, fails = [], []
def check(group, name, py, db, money=False):
    ok = abs(float(py) - float(db)) <= (TOL if money else 0)
    fmt = (lambda v: f"{float(v):,.2f}") if money else (lambda v: f"{int(v):,}")
    rows.append((group, name, fmt(py), fmt(db), "PASS" if ok else "FAIL"))
    if not ok: fails.append(name)

u = p[~p.is_overlap_copy]; s = p[p.is_merch_sale]; c = p[p.is_merch_cancel]; m = p[p.is_merch_sale | p.is_merch_cancel]
a = q("""SELECT COUNT(*) n, COUNT(DISTINCT invoice) inv, COUNT(DISTINCT customer_id) cust,
  COUNT(*) FILTER (WHERE is_overlap_copy) ov, COUNT(*) FILTER (WHERE is_repeat_line) rep,
  COUNT(DISTINCT invoice) FILTER (WHERE is_merch_sale) orders,
  COUNT(DISTINCT customer_id) FILTER (WHERE is_merch_sale) buyers,
  COUNT(DISTINCT customer_id) FILTER (WHERE is_merch_sale OR is_merch_cancel) active
  FROM analytics.fact_transaction_line""").iloc[0]
check("Rows", "raw rows", len(p), q("SELECT COUNT(*) n FROM raw.transactions").n[0])
check("Rows", "fact table rows (includes flagged overlap copies)", len(p), a.n)
check("Rows", "overlap copies", p.is_overlap_copy.sum(), a.ov)
check("Rows", "rows used for analysis", len(u), a.n - a.ov)
check("Rows", "flagged repeated lines", p.is_repeat_line.sum(), a.rep)
check("Invoices", "distinct invoices", p.Invoice.nunique(), a.inv)
check("Invoices", "merchandise sale orders", s.Invoice.nunique(), a.orders)
check("Customers", "distinct customer IDs", p.CustomerID.nunique(), a.cust)
check("Customers", "buying customers (merchandise)", s.CustomerID.nunique(), a.buyers)
check("Customers", "customers with merchandise sales or cancellations", m.CustomerID.nunique(), a.active)

cols = dict(zip(["Invoice","StockCode","Description","Quantity","InvoiceDate","Price","CustomerID","Country"],
                ["invoice","stock_code","description","quantity","invoice_ts","price","customer_id","country"]))
nulls = q("SELECT " + ",".join(f"COUNT(*)-COUNT({v}) AS {v}" for v in cols.values()) + " FROM raw.transactions").iloc[0]
for k, v in cols.items():
    check("Missing values", v, p[k].isna().sum(), nulls[v])
dup = q("""SELECT SUM(n-1) d FROM (SELECT COUNT(*) n FROM raw.transactions GROUP BY invoice,stock_code,description,
           quantity,invoice_ts,price,customer_id,country) g""").d[0]
check("Duplicates", "exact duplicate extra rows in raw", p.duplicated(list(cols)).sum(), dup)
dr = q("SELECT MIN(invoice_ts) a, MAX(invoice_ts) b FROM raw.transactions").iloc[0]
for name, py, db in [("first timestamp", p.InvoiceDate.min(), dr.a), ("last timestamp", p.InvoiceDate.max(), dr.b)]:
    ok = py == pd.Timestamp(db); rows.append(("Dates", name, str(py), str(db), "PASS" if ok else "FAIL"))
    if not ok: fails.append(name)

for label, keep in [("all", p.raw_row >= 0), ("without two large orders", ~p.is_extreme_reversed),
                    ("without repeated lines", ~p.is_repeat_line)]:
    where = {"all": "TRUE", "without two large orders": "NOT is_extreme_reversed",
             "without repeated lines": "NOT is_repeat_line"}[label]
    t = q(f"""SELECT SUM(line_value) FILTER (WHERE is_merch_sale) g, SUM(line_value) FILTER (WHERE is_merch_cancel) c,
              SUM(line_value) FILTER (WHERE is_merch_sale OR is_merch_cancel) n
              FROM analytics.fact_transaction_line WHERE {where}""").iloc[0]
    k = p[keep]
    check(f"Sales ({label})", "gross sales", k[k.is_merch_sale].line_value.sum(), t.g, True)
    check(f"Sales ({label})", "cancellations", k[k.is_merch_cancel].line_value.sum(), t.c, True)
    check(f"Sales ({label})", "net sales", k[k.is_merch_sale|k.is_merch_cancel].line_value.sum(), t.n, True)

# Every group of every breakdown, through the module views.
def groups(name, view, key, pkey, frame):
    db = q(f"SELECT {key} k, net_sales v FROM analytics.{view}").set_index("k").v.astype(float)
    py = frame.groupby(pkey).line_value.sum()
    db.index = db.index.astype(py.index.dtype)
    same = set(db.index) == set(py.index)
    diff = (py - db.reindex(py.index)).abs().max()
    ok = same and diff <= TOL
    rows.append(("Views: net sales", f"{name} ({len(py):,} groups), largest difference", "0.00", f"{diff:.6f}", "PASS" if ok else "FAIL"))
    if not ok: fails.append(name)
groups("month", "v_monthly_revenue", "month", "month", m)
groups("country", "v_country_performance", "country", "Country", m)
groups("product", "v_product_performance", "stock_code", "stock_code", m)
buyers = m[m.CustomerID.isin(s.CustomerID.dropna())].assign(cid=lambda d: d.CustomerID.astype("int64"))
db = q("SELECT customer_id k, monetary_net v, frequency f FROM analytics.v_customer_rfm_base").set_index("k")
py = buyers.groupby("cid").line_value.sum()
diff = (py - db.v.astype(float).reindex(py.index)).abs().max()
freq_bad = (s.dropna(subset=["CustomerID"]).groupby(s.CustomerID.dropna().astype("int64")).Invoice.nunique()
            - db.f.reindex(py.index)).abs().sum()
ok = len(db) == len(py) and diff <= TOL and freq_bad == 0
rows.append(("Views: net sales", f"customer ({len(py):,} buyers), largest difference", "0.00", f"{diff:.6f}", "PASS" if ok else "FAIL"))
if not ok: fails.append("customer")
# Cohorts
sc = s.dropna(subset=["CustomerID"]).assign(mo=lambda d: d.InvoiceDate.dt.to_period("M"))
first = sc.groupby("CustomerID").mo.min()
py = sc.assign(cohort=sc.CustomerID.map(first)).groupby(["cohort","mo"]).CustomerID.nunique()
py.index = pd.MultiIndex.from_tuples([(str(a), str(b)) for a, b in py.index])
db = q("SELECT to_char(cohort_month,'YYYY-MM') a, to_char(activity_month,'YYYY-MM') b, active_customers n FROM analytics.v_cohort_activity")
db = db.set_index(["a","b"]).n
ok = len(db) == len(py) and (py - db.reindex(py.index)).abs().sum() == 0
rows.append(("Views: cohorts", "cohort-month cells that differ", "0", "0" if ok else "see log", "PASS" if ok else "FAIL"))
if not ok: fails.append("cohorts")

# Column-by-column round trip of the whole cleaned file
flat_cols = list(p.columns)
with con.cursor(name="flat") as cur:
    cur.execute("SELECT " + ",".join(f'"{x}"' for x in flat_cols) + " FROM analytics.v_transactions_flat ORDER BY raw_row")
    back = pd.DataFrame(cur.fetchall(), columns=flat_cols)
bad = []
for col in flat_cols:
    x, y = p[col], back[col]
    if col in ("Price", "line_value", "Quantity", "CustomerID", "raw_row"):
        x, y = x.astype(float).to_numpy(), pd.to_numeric(y).astype(float).to_numpy()
        same = np.isclose(x, y, rtol=0, atol=1e-6, equal_nan=True).all()
    elif col == "InvoiceDate":
        same = (x.to_numpy().astype("datetime64[s]") == pd.to_datetime(y).to_numpy().astype("datetime64[s]")).all()
    else:
        same = x.astype(object).where(x.notna(), None).tolist() == y.astype(object).where(y.notna(), None).tolist()
    if not same: bad.append(col)
rows.append(("Round trip", f"{len(flat_cols)} columns x {len(p):,} rows: columns that differ", "0", str(len(bad)), "PASS" if not bad else "FAIL"))
if bad: fails.append(f"columns {bad}")

flags = q((ROOT / "sql/flag_rederivation.sql").read_text()).iloc[0]
for k, v in flags.items():
    rows.append(("Rules re-derived in SQL", k, "0", str(v), "PASS" if v == 0 else "FAIL"))
    if v: fails.append(k)

version = q("SHOW server_version").iloc[0, 0]
out = ["# Python vs SQL reconciliation", "",
       f"PostgreSQL {version}. Run {datetime.now():%Y-%m-%d %H:%M}. Money tolerance GBP {TOL}; counts must be exact.", "",
       f"**Result: {len(rows)-sum(r[4]=='FAIL' for r in rows)} of {len(rows)} checks pass.**", "",
       "Source data is the mirror copy. Verification against the official UCI file is **pending**.", "",
       "| Area | Check | Python | SQL | Result |", "|---|---|---|---|---|"]
out += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
(ROOT / "reports/reconciliation_report.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
if fails: sys.exit(f"FAILED: {fails}")
