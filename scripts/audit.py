"""Phase 1 data audit. Read-only: nothing is cleaned or written back to raw.
Usage: python audit.py <path to onlineretail2.rda>"""
import sys, pandas as pd, numpy as np, pyreadr

df = pyreadr.read_r(sys.argv[1])["onlineretail2"]
def h(t): print(f"\n=== {t} ===")

h("STRUCTURE"); print(df.shape); print(df.dtypes); print(df.head(3).to_string())
h("DATES"); d = pd.to_datetime(df.InvoiceDate); print(d.min(), d.max())
print(d.dt.year.value_counts().sort_index())
print(d.dt.to_period("M").value_counts().sort_index().to_string())
h("MISSING"); print(df.isna().sum())
for c in ["Invoice","StockCode","Description","Country"]:
    print(c, "blank strings:", int((df[c].astype("string").str.strip()=="").sum()))
h("UNIQUE"); print(df.nunique())

h("DUPLICATES")
full = df.duplicated(); print("exact duplicate extra rows:", int(full.sum()), f"{full.mean():.2%}")
print("rows in any duplicate group:", int(df.duplicated(keep=False).sum()))
print("value of extra rows:", round((df.Quantity*df.Price)[full].sum(),2))
# overlap of the two source sheets (1-9 Dec 2010)
ov = df[(d>="2010-12-01")&(d<"2010-12-10")]
print("rows 1-9 Dec 2010:", len(ov), "exact dup extras there:", int(ov.duplicated().sum()))
print("dup extras outside that window:", int(full.sum()-ov.duplicated().sum()))

inv = df.Invoice.astype(str); sc = df.StockCode.astype(str); q=df.Quantity; p=df.Price
h("INVOICE PREFIXES"); print(inv.str.replace(r"\d+","",regex=True).value_counts())
c = inv.str.upper().str.startswith("C"); a = inv.str.upper().str.startswith("A")
h("SIGN CROSS-TAB")
print(pd.crosstab(np.where(c,"C",np.where(a,"A","normal")), [np.sign(q).rename("qty"), np.sign(p).rename("price")]))
h("C invoices with positive qty"); print(df[c&(q>0)].to_string())
h("A invoices"); print(df[a].to_string())
neg = df[(~c)&(q<0)]
h("NEGATIVE QTY, NOT C"); print(len(neg), "price==0:", int((neg.Price==0).sum()), "no customer:", int(neg.CustomerID.isna().sum()))
print(neg.Description.value_counts(dropna=False).head(20).to_string())
h("ZERO PRICE"); z=df[p==0]; print(len(z), "no customer:", int(z.CustomerID.isna().sum()), "qty>0:", int((z.Quantity>0).sum()))
h("NON-PRODUCT-LIKE STOCKCODES (not 5 digits + optional letters)")
odd = df[~sc.str.match(r"^\d{5}[A-Za-z]*$")]
print(odd.assign(v=odd.Quantity*odd.Price).groupby("StockCode").agg(rows=("v","size"),value=("v","sum"),desc=("Description","first")).sort_values("rows",ascending=False).to_string())
h("EXTREMES"); print(df[["Quantity","Price"]].describe(percentiles=[.001,.01,.5,.99,.999]).T.to_string())
v=q*p
print(df.assign(v=v).loc[v.abs().sort_values(ascending=False).head(12).index].to_string())

h("MISSING CUSTOMER ID"); m=df.CustomerID.isna(); sale=(~c)&(~a)&(q>0)&(p>0)
print("rows", int(m.sum()), f"{m.mean():.2%}")
print("share of positive-sale rows:", f"{m[sale].mean():.2%}", "share of positive-sale value:", f"{v[sale&m].sum()/v[sale].sum():.2%}")
print(pd.DataFrame({"m":m[sale],"v":v[sale],"mo":d[sale].dt.to_period('M').astype(str)}).groupby("mo").apply(lambda g: g.v[g.m].sum()/g.v.sum()).round(3).to_string())
print("invoices mixing missing and present ID:", int((df.assign(m=m).groupby("Invoice").m.nunique()>1).sum()))

h("CONSISTENCY")
print("customers with >1 country:", int((df.groupby("CustomerID").Country.nunique()>1).sum()))
print("invoices with >1 customer:", int((df.groupby("Invoice").CustomerID.nunique()>1).sum()))
print("stockcodes with >1 description:", int((df.groupby("StockCode").Description.nunique()>1).sum()))
print("case-variant stockcodes:", int(sc.nunique()-sc.str.upper().nunique()))
h("COUNTRY"); print(df.Country.value_counts().to_string())

h("HEADLINE VALUES (raw, before any cleaning)")
print("positive sales", round(v[sale].sum(),2), "C-invoice value", round(v[c].sum(),2), "A-invoice value", round(v[a].sum(),2))
print("UK share of positive sales", f"{v[sale&(df.Country=='United Kingdom')].sum()/v[sale].sum():.2%}")

h("CANCELLATION MATCHING (after exact dedup)")
u=df.drop_duplicates(); ui=u.Invoice.astype(str)
cn=u[ui.str.startswith("C")&(u.Quantity<0)&u.CustomerID.notna()]
s=u[~ui.str.startswith("C")&(u.Quantity>0)&u.CustomerID.notna()]
first=s.groupby(["CustomerID","StockCode"]).InvoiceDate.min()
j=cn.join(first.rename("first_buy"),on=["CustomerID","StockCode"])
has=j.first_buy.notna()&(j.first_buy<=j.InvoiceDate)
print("identified cancel lines", len(cn), "with an earlier purchase of same item by same customer:", f"{has.mean():.1%}")
