"""Recompute the headline numbers in plain SQL, without using src/cleaning.py."""
import sqlite3, re, pandas as pd, pyreadr
d = pyreadr.read_r("data/raw/onlineretail2.rda")["onlineretail2"]
d["sheet"] = [1]*525461 + [2]*(len(d)-525461)
d["InvoiceDate"] = d.InvoiceDate.astype(str)
con = sqlite3.connect(":memory:")
con.create_function("merch", 1, lambda c: int(bool(re.match(r"^\d{5}[A-Z]*$", c) or re.match(r"^(DCGS.*|PADS|SP1002)$", c))))
d.to_sql("t", con, index=False)
base = "(SELECT *, upper(trim(StockCode)) code FROM t WHERE NOT (sheet=1 AND InvoiceDate>='2010-12-01'))"
sale = f"{base} WHERE merch(code) AND Invoice NOT LIKE 'C%' AND Invoice NOT LIKE 'A%' AND Quantity>0 AND Price>0"
canc = f"{base} WHERE merch(code) AND Invoice LIKE 'C%' AND Quantity<0 AND Price>0"
one = lambda s: con.execute(s).fetchone()
g, o = one(f"SELECT SUM(Quantity*Price), COUNT(DISTINCT Invoice) FROM {sale}")
c, = one(f"SELECT SUM(Quantity*Price) FROM {canc}")
m, = one(f"SELECT SUM(Quantity*Price) FROM {sale} AND CustomerID IS NULL")
p = pd.read_parquet("data/processed/transactions_flagged.parquet")
for name, a, b in [("gross", g, p[p.is_merch_sale].line_value.sum()), ("cancellations", c, p[p.is_merch_cancel].line_value.sum()),
                   ("orders", o, p[p.is_merch_sale].Invoice.nunique()),
                   ("sales without ID", m, p[p.is_merch_sale & ~p.has_customer].line_value.sum())]:
    print(f"{name:18s} SQL {a:,.2f}  pipeline {b:,.2f}  {'OK' if abs(a-b)<0.01 else 'MISMATCH'}")
