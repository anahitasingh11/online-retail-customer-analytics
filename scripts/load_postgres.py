"""Load raw and cleaned data into PostgreSQL.  Usage: python scripts/load_postgres.py [--replace]
Connection comes from the standard PG variables (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE).
--replace drops the 'raw' and 'analytics' schemas of that database first."""
import os, sys
from pathlib import Path
import pandas as pd
import psycopg
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import cleaning as cl

RAW_SHA = "be2480b1fcb1fa123f90d731f63ab3cf44f6c97cba0a38eabee93759d411c6f7"
os.environ.setdefault("PGDATABASE", "retail_intel")

def copy(cur, table, frame):
    cols = ",".join(frame.columns)
    values = frame.astype(object).where(frame.notna(), None)
    with cur.copy(f"COPY {table} ({cols}) FROM STDIN") as cp:
        for row in values.itertuples(index=False, name=None):
            cp.write_row(row)

raw_file = ROOT / "data/raw/onlineretail2.rda"
assert cl.sha256(raw_file) == RAW_SHA, "raw file differs from the audited one"
raw = cl.load_raw(raw_file)
p = pd.read_parquet(ROOT / "data/processed/transactions_flagged.parquet")   # the Phase 2 output

# Stop if the cleaned file and the raw file disagree on any source field.
for c in ["raw_row", "source_sheet"] + cl.RAW_COLS:
    pd.testing.assert_series_equal(p[c], raw[c], check_dtype=False, check_names=False)

for frame in (raw, p):
    frame["Quantity"] = frame.Quantity.astype("int64")
    frame["CustomerID"] = frame.CustomerID.astype("Int64")

base = ["raw_row", "source_sheet", "Invoice", "StockCode", "Description", "Quantity",
        "InvoiceDate", "Price", "CustomerID", "Country"]
names = ["raw_row", "source_sheet", "invoice", "stock_code", "description", "quantity",
         "invoice_ts", "price", "customer_id", "country"]

p["invoice_date"] = p.InvoiceDate.dt.date
product = p.groupby("stock_code").item_class.first().reset_index()
sold = p[p.is_merch_sale].dropna(subset=["Description"]).groupby("stock_code").description_clean.first()
product["product_name"] = product.stock_code.map(sold)
customer = (p.dropna(subset=["CustomerID"]).groupby("CustomerID").customer_country.first()
             .reset_index().rename(columns={"CustomerID": "customer_id"}))
country = pd.DataFrame({"country": sorted(p.Country.unique())})
country["is_specific_country"] = ~country.country.isin(["Unspecified", "European Community"])
date = p[["invoice_date", "month", "is_partial_month"]].drop_duplicates().rename(columns={"invoice_date": "date_day"})
date["year"] = date.month.str[:4].astype(int)

fact = p[["raw_row", "source_sheet", "Invoice", "StockCode", "stock_code", "Description", "Quantity",
          "InvoiceDate", "invoice_date", "Price", "CustomerID", "Country", "txn_type", "cancel_evidence",
          "is_overlap_copy", "is_repeat_line", "is_merch_sale", "is_merch_cancel", "is_extreme_reversed"]]
fact = fact.rename(columns={"Invoice": "invoice", "StockCode": "stock_code_original", "Description": "description",
                            "Quantity": "quantity", "InvoiceDate": "invoice_ts", "Price": "price",
                            "CustomerID": "customer_id", "Country": "country"})

with psycopg.connect() as con, con.cursor() as cur:      # one transaction: all or nothing
    if "--replace" in sys.argv:
        cur.execute("DROP SCHEMA IF EXISTS analytics CASCADE; DROP SCHEMA IF EXISTS raw CASCADE")
    cur.execute((ROOT / "sql/schema.sql").read_text())
    copy(cur, "raw.transactions", raw[base].set_axis(names, axis=1))
    copy(cur, "analytics.dim_product", product)
    copy(cur, "analytics.dim_customer", customer)
    copy(cur, "analytics.dim_country", country)
    copy(cur, "analytics.dim_date", date)
    copy(cur, "analytics.fact_transaction_line", fact)
    cur.execute((ROOT / "sql/views.sql").read_text())
    cur.execute("ANALYZE")
print(f"loaded {len(raw):,} raw rows and {len(fact):,} fact rows (including flagged overlap copies)")
