"""Independent re-check using SQLite, plus sheet-overlap and proposed-rule checks."""
import sys, sqlite3, pandas as pd, pyreadr, re
df = pyreadr.read_r(sys.argv[1])["onlineretail2"]
df["InvoiceDate"]=df.InvoiceDate.astype(str)
# sheet boundary: where the date order jumps backwards
d=pd.to_datetime(df.InvoiceDate); jumps=df.index[d.diff()<pd.Timedelta(0)]
print("backward date jumps at rows:", list(jumps[:10]), "count", len(jumps))
k=525461
a,b=df.iloc[:k],df.iloc[k:]
print("block A", len(a), a.InvoiceDate.min(), a.InvoiceDate.max()); print("block B", len(b), b.InvoiceDate.min(), b.InvoiceDate.max())
wa=a[a.InvoiceDate>="2010-12-01"]; wb=b[b.InvoiceDate<"2010-12-10"]
cnt=lambda x:x.fillna("<NA>").value_counts(sort=False)
ca,cb=cnt(wa),cnt(wb)
print("overlap rows A/B:", len(wa), len(wb), "identical multisets:", ca.sort_index().equals(cb.sort_index()))
dd=pd.concat([a[a.InvoiceDate<"2010-12-01"],b])
print("after removing overlap copy:", len(dd), "remaining within-sheet exact dup extras:", int(dd.duplicated().sum()), "value", round((dd.Quantity*dd.Price)[dd.duplicated()].sum(),2))

con=sqlite3.connect(":memory:"); df.to_sql("t",con,index=False)
q=lambda s:print(s.split("--")[1].strip(), con.execute(s).fetchall())
q("SELECT COUNT(*), SUM(CustomerID IS NULL), SUM(Description IS NULL) FROM t --rows, null id, null desc")
q("SELECT COUNT(*)-(SELECT COUNT(*) FROM (SELECT DISTINCT * FROM t)) FROM t --exact dup extras")
q("SELECT COUNT(*) FROM t WHERE Invoice LIKE 'C%' --C rows")
q("SELECT COUNT(*) FROM t WHERE Invoice NOT LIKE 'C%' AND Quantity<0 --neg non-C")
q("SELECT ROUND(SUM(Quantity*Price),2) FROM t WHERE Invoice NOT LIKE 'C%' AND Invoice NOT LIKE 'A%' AND Quantity>0 AND Price>0 --positive sales")

# proposed rules, on overlap-removed data (within-sheet repeats kept)
x=dd.copy(); x["v"]=x.Quantity*x.Price
prod=x.StockCode.str.match(r"^\d{5}[A-Za-z]*$")
sale=prod&~x.Invoice.str.startswith(("C","A"))&(x.Quantity>0)&(x.Price>0)
canc=prod&x.Invoice.str.startswith("C")&(x.Quantity<0)&(x.Price>0)
G,C=x.v[sale].sum(),x.v[canc].sum()
print(f"PROVISIONAL gross {G:,.0f}  cancellations {C:,.0f} ({-C/G:.2%})  net {G+C:,.0f}")
big=x.Quantity.abs()>=70000
print(f"two largest reversed orders: share of cancellation value {x.v[canc&big].sum()/C:.1%}")
s=x[sale&x.CustomerID.notna()]
o=s.groupby("CustomerID").Invoice.nunique(); m=s.groupby("CustomerID").v.sum().sort_values(ascending=False)
print("identified buyers", len(o), "with 2+ orders", f"{(o>1).mean():.1%}", "top 20% share of identified sales", f"{m.head(int(.2*len(m))).sum()/m.sum():.1%}")
print("buyers first seen Dec 2009:", int((s.groupby('CustomerID').InvoiceDate.min()<'2010-01-01').sum()))
