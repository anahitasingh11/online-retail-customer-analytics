import sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import cancellations as cx

def lines(rows):
    """rows: (quantity, price, day, customer)"""
    df = pd.DataFrame(rows, columns=["Quantity", "Price", "InvoiceDate", "CustomerID"])
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate)
    df["raw_row"], df["stock_code"], df["Invoice"] = range(len(df)), "10000", [str(i) for i in range(len(df))]
    df["is_merch_sale"], df["is_merch_cancel"] = df.Quantity > 0, df.Quantity < 0
    df["line_value"] = df.Quantity * df.Price
    df["is_extreme_reversed"] = df["is_repeat_line"] = False
    return cx.prepare(df)

def test_competing_credits_never_over_allocate():
    a = cx.match(lines([(10, 1.0, "2010-01-01", 1), (-6, 1.0, "2010-01-02", 1), (-7, 1.0, "2010-01-03", 1)]))
    assert a.matched_quantity.sum() == 10
    assert a.unmatched_quantity.sum() == 3
    assert list(a.unmatched_reason.dropna()) == ["earlier_units_already_allocated"]

def test_exact_first_then_partial_and_identical_sales():
    a = cx.match(lines([(5, 1.0, "2010-01-01", 1), (5, 1.0, "2010-01-02", 1), (-2, 1.0, "2010-01-03", 1),
                        (-5, 1.0, "2010-01-04", 1), (-5, 1.0, "2010-01-05", 1)]))
    exact = a[a.method == "exact_line"]
    assert list(exact.sale_row) == [1, 0]                       # each identical sale used once
    assert a[a.credit_row == 2].unmatched_quantity.sum() == 2   # nothing left after the exact matches

def test_reasons_for_unmatched():
    a = cx.match(lines([(-1, 1.0, "2010-01-01", 1), (5, 2.0, "2010-01-02", 1), (-1, 1.0, "2010-01-03", 1),
                        (-1, 1.0, "2010-01-03", None)]))
    assert dict(zip(a.credit_row, a.unmatched_reason)) == {
        0: "no_earlier_purchase", 2: "earlier_purchase_at_other_price_only", 3: "no_customer_id"}

def test_historical_segments_ignore_later_data():
    p = pd.DataFrame({"raw_row": range(4), "Invoice": list("abcd"), "stock_code": "10000", "Quantity": 1,
                      "Price": 1.0, "line_value": 1.0, "CustomerID": [1, 2, 1, 3],
                      "InvoiceDate": pd.to_datetime(["2010-03-01", "2010-12-01", "2011-05-01", "2011-06-01"]),
                      "is_merch_sale": True, "is_merch_cancel": False, "has_customer": True})
    pd.testing.assert_series_equal(cx.segments_at_snapshot(p), cx.segments_at_snapshot(p[p.InvoiceDate < "2010-12-10"]))

def test_group_comparisons_and_repeat_sensitivity():
    m = lines([(10, 1.0, "2010-01-01", 1), (10, 1.0, "2010-01-01", 1), (-5, 1.0, "2010-01-02", 1),
               (5, 1.0, "2010-01-03", None)])
    m["Country"] = ["United Kingdom"] * 3 + ["France"]
    m.loc[1, "is_repeat_line"] = True
    g = cx.group_comparisons(m)
    assert g.loc[("country", "all", "UK", "Y1"), "merch_credit_ratio_pct"] == 25
    assert g.loc[("country", "excl_repeated_lines", "UK", "Y1"), "merch_credit_ratio_pct"] == 50
    assert g.loc[("customer_id", "all", "without ID", "Y1+Y2"), "credit_value"] == 0
    ps = cx.product_sensitivity(m)
    assert ps.loc[("all", "without_repeats", "10000"), "gross_sales"] == 15
