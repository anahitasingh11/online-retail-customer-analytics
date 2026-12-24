"""Compare the working copy with two other redistributions, cell by cell.
These are corroborating copies, NOT the official UCI file."""
import sys
from pathlib import Path
import pandas as pd, numpy as np, pyreadr
raw = sys.argv[1]
a = pyreadr.read_r(f"{raw}/onlineretail2.rda")["onlineretail2"]
y1 = pyreadr.read_r(f"{raw}/online_retail2.RData")["online_retail2"].rename(columns={"Customer ID":"CustomerID"})
y2 = pyreadr.read_r(f"{raw}/online_retail.RData")["online_retail"].rename(columns={"InvoiceNo":"Invoice","UnitPrice":"Price"})
COLS = ["Invoice","StockCode","Description","Quantity","InvoiceDate","Price","CustomerID","Country"]

def norm(x):
    x = x[COLS].copy()
    for c in ["Invoice","StockCode","Description","Country"]:
        x[c] = x[c].astype("string").str.strip().replace("", pd.NA).fillna("<NA>")
    for c in ["Quantity","Price","CustomerID"]:
        x[c] = x[c].astype(float).round(4).fillna(-1)
    return x.reset_index(drop=True)

def compare(name, ours, other):
    print(f"\n{name}: ours {len(ours)} rows, other {len(other)} rows")
    o, t = norm(ours), norm(other)
    # time-zone conversion in a copy shows up as a whole-hour offset: report it, then compare minutes
    keys = [c for c in COLS if c != "InvoiceDate"]
    mo = o.groupby(COLS[:2]+["Quantity"]).InvoiceDate.first(); mt = t.groupby(COLS[:2]+["Quantity"]).InvoiceDate.first()
    off = (mo - mt).dropna().dt.total_seconds()/3600
    print("  timestamp offset in hours (value: count):", off.value_counts().head(4).to_dict())
    co = o.groupby(keys).size(); ct = t.groupby(keys).size()
    d = co.sub(ct, fill_value=0)
    print("  rows only in ours (ignoring time):", int(d[d>0].sum()), "| only in other:", int(-d[d<0].sum()))
    if d.abs().sum():
        print(d[d!=0].head(8).to_string())

compare("Year 1", a.iloc[:525461], y1)
compare("Year 2", a.iloc[525461:], y2)

# Optional: python -I scripts/cross_check_copies.py data/raw data/raw/online_retail_II.xlsx
if len(sys.argv) > 2:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    import cleaning as cl
    off = cl.load_raw(sys.argv[2])
    print("\nOFFICIAL FILE", sys.argv[2], "SHA-256", cl.sha256(sys.argv[2]))
    for i, sheet in enumerate(cl.SHEETS):
        ours = a.iloc[:525461] if i == 0 else a.iloc[525461:]
        compare(f"Official {sheet}", ours, off[off.source_sheet == sheet])
