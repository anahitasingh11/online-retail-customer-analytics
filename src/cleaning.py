"""Reproducible cleaning for Online Retail II.

Principle: no raw row is ever deleted. Every decision is a column, and analyses filter on it.
"""
from pathlib import Path
import hashlib
import re
import numpy as np
import pandas as pd

RAW_COLS = ["Invoice", "StockCode", "Description", "Quantity",
            "InvoiceDate", "Price", "CustomerID", "Country"]
SHEETS = ["Year 2009-2010", "Year 2010-2011"]
STANDARD_CODE = re.compile(r"^\d{5}[A-Z]*$")
EXTREME_QTY = 70_000          # sensitivity flag only; never removes a row from the file
PARTIAL_MONTH = "2011-12"     # data stops on 9 December 2011


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_raw(path):
    """Read the official .xlsx (two sheets) or the .rda mirror into one layout."""
    path = Path(path)
    if path.suffix.lower() == ".xlsx":
        book = pd.read_excel(path, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
        parts = [t.rename(columns={"Customer ID": "CustomerID"}).assign(source_sheet=s)
                 for s, t in book.items()]
        df = pd.concat(parts, ignore_index=True)
    else:
        import pyreadr
        df = pyreadr.read_r(str(path))["onlineretail2"]
        # The mirror stacks the two sheets. The only place time runs backwards is the boundary.
        back = np.flatnonzero(df.InvoiceDate.diff() < pd.Timedelta(0))
        assert len(back) == 1, f"expected one sheet boundary, found {len(back)}"
        df["source_sheet"] = np.where(np.arange(len(df)) < back[0], SHEETS[0], SHEETS[1])
    for c in ["Invoice", "StockCode", "Description", "Country"]:
        df[c] = df[c].astype("string")
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate)
    df.insert(0, "raw_row", np.arange(len(df)))
    return df


def flag_overlap(df):
    """Flag the first sheet's copy of invoices that were exported into BOTH sheets.

    A row is an overlap copy only if its whole invoice is in both sheets with the same lines,
    all eight fields equal, the same number of times each. Similar values are not enough.
    Repeats inside one sheet are untouched here.
    """
    first, second = SHEETS
    shared = set(df.Invoice[df.source_sheet == first]) & set(df.Invoice[df.source_sheet == second])
    both = df[df.Invoice.isin(shared)]
    counts = (both.groupby(RAW_COLS + ["source_sheet"], dropna=False).size()
                  .unstack("source_sheet", fill_value=0)
                  .reindex(columns=SHEETS, fill_value=0))
    differing = counts[counts[first] != counts[second]]
    assert differing.empty, f"shared invoices differ between sheets:\n{differing.head()}"
    df["is_overlap_copy"] = df.Invoice.isin(shared) & (df.source_sheet == first)
    return df


def flag_repeats(df):
    """Flag second and later identical lines, after the overlap copy is set aside."""
    base = df[~df.is_overlap_copy]
    df["is_repeat_line"] = False
    df.loc[base.index[base.duplicated(RAW_COLS)], "is_repeat_line"] = True
    return df


def classify(df, class_file):
    df["stock_code"] = df.StockCode.str.strip().str.upper()
    mapping = pd.read_csv(class_file).set_index("stock_code").item_class.to_dict()
    standard = df.stock_code.str.match(STANDARD_CODE.pattern)
    df["item_class"] = df.stock_code.map(mapping)
    df.loc[standard & df.item_class.isna(), "item_class"] = "merchandise"
    unknown = sorted(df.stock_code[df.item_class.isna()].unique())
    assert not unknown, f"add these codes to {class_file}: {unknown}"

    c = df.Invoice.str.upper().str.startswith("C")
    a = df.Invoice.str.upper().str.startswith("A")
    q, p = df.Quantity, df.Price
    df["txn_type"] = np.select(
        [a, c & (q < 0), c & (q > 0), ~c & (q < 0) & (p == 0), ~c & (q > 0) & (p == 0),
         ~c & (q > 0) & (p > 0)],
        ["accounting_adjustment", "cancellation", "credit_note_positive_qty",
         "stock_adjustment", "zero_price", "sale"], default="unclassified")
    assert not (df.txn_type == "unclassified").any(), "unclassified rows"
    return df


def match_cancellations(df):
    """Heuristic evidence for merchandise cancellations. It is NOT a link recorded in the data.

    exact_reversal: an earlier unused sale line with the same customer, item, quantity and price.
    """
    base = ~df.is_overlap_copy & (df.item_class == "merchandise")
    sales = df[base & (df.txn_type == "sale") & df.CustomerID.notna()]
    cancels = df[base & (df.txn_type == "cancellation")]
    df["cancel_evidence"] = pd.Series(pd.NA, index=df.index, dtype="string")

    pools = {}
    for r in sales.sort_values(["InvoiceDate", "raw_row"]).itertuples():
        pools.setdefault((r.CustomerID, r.stock_code, r.Quantity, r.Price), []).append(r.InvoiceDate)
    first_buy = sales.groupby(["CustomerID", "stock_code"]).InvoiceDate.min().to_dict()

    out = {}
    for r in cancels.sort_values(["InvoiceDate", "raw_row"]).itertuples():
        if pd.isna(r.CustomerID):
            out[r.Index] = "no_customer_id"
            continue
        pool = pools.get((r.CustomerID, r.stock_code, -r.Quantity, r.Price), [])
        hit = next((i for i in range(len(pool) - 1, -1, -1) if pool[i] <= r.InvoiceDate), None)
        if hit is not None:
            pool.pop(hit)
            out[r.Index] = "exact_reversal"
        elif first_buy.get((r.CustomerID, r.stock_code), pd.Timestamp.max) <= r.InvoiceDate:
            out[r.Index] = "item_bought_earlier"
        else:
            out[r.Index] = "no_earlier_purchase"
    df.loc[list(out), "cancel_evidence"] = list(out.values())
    return df


def add_helpers(df):
    df["line_value"] = df.Quantity * df.Price
    df["month"] = df.InvoiceDate.dt.strftime("%Y-%m")
    df["is_partial_month"] = df.month == PARTIAL_MONTH
    df["has_customer"] = df.CustomerID.notna()
    base = ~df.is_overlap_copy
    merch = base & (df.item_class == "merchandise")
    df["is_merch_sale"] = merch & (df.txn_type == "sale")
    df["is_merch_cancel"] = merch & (df.txn_type == "cancellation") & (df.Price > 0)
    df["is_extreme_reversed"] = (merch & (df.Quantity.abs() >= EXTREME_QTY)
                                 & df.txn_type.isin(["sale", "cancellation"]))
    # One description per code and one country per customer, without altering the raw columns.
    def mode_of(frame, key, val):
        n = frame.dropna(subset=[key, val]).groupby([key, val]).size().reset_index(name="n")
        return n.sort_values([key, "n", val], ascending=[True, False, True]).drop_duplicates(key).set_index(key)[val]
    names = mode_of(df[df.is_merch_sale], "stock_code", "Description")
    df["description_clean"] = df.stock_code.map(names).fillna(df.Description).astype("string")
    home = mode_of(df[base], "CustomerID", "Country")
    df["customer_country"] = df.CustomerID.map(home).astype("string")
    return df


def build(raw_path, class_file):
    df = load_raw(raw_path)
    df = flag_overlap(df)
    df = flag_repeats(df)
    df = classify(df, class_file)
    df = match_cancellations(df)
    return add_helpers(df)


def metrics(df, include_repeats=True, include_extreme=True):
    """Headline merchandise metrics under one sensitivity scenario."""
    keep = pd.Series(True, index=df.index)
    if not include_repeats:
        keep &= ~df.is_repeat_line
    if not include_extreme:
        keep &= ~df.is_extreme_reversed
    s, c = df[keep & df.is_merch_sale], df[keep & df.is_merch_cancel]
    gross, canc, orders = s.line_value.sum(), c.line_value.sum(), s.Invoice.nunique()
    return pd.Series({
        "gross_sales": gross, "cancellations": canc, "net_sales": gross + canc,
        "cancellation_rate_pct": -100 * canc / gross,
        "sale_orders": orders, "aov_gross": gross / orders,
        "units_sold": s.Quantity.sum(), "units_cancelled": -c.Quantity.sum(),
        "identified_customers": s.CustomerID.nunique()})
