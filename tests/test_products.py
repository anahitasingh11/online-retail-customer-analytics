import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import products as pr

def frame(rows):
    """rows: (stock_code, quantity, price, date, customer, invoice)"""
    d = pd.DataFrame(rows, columns=["stock_code", "Quantity", "Price", "InvoiceDate", "CustomerID", "Invoice"])
    d["InvoiceDate"] = pd.to_datetime(d.InvoiceDate)
    d["line_value"] = d.Quantity * d.Price
    d["is_merch_sale"], d["is_merch_cancel"] = d.Quantity > 0, d.Quantity < 0
    d["is_extreme_reversed"] = d["is_repeat_line"] = False
    d["Description"], d["Country"] = "THING", "United Kingdom"
    return d

def year_of_sales(code, year_start, orders, qty):
    days = [pd.Timestamp(year_start) + pd.DateOffset(months=i % 12) for i in range(orders)]
    return [(code, qty, 10.0, d, i % 25, f"{code}-{d.year}-{i}") for i, d in enumerate(days)]

def test_december_2011_is_excluded():
    m = pr.prepare(frame([("A", 1, 5.0, "2011-11-30", 1, "1"), ("A", 1, 5.0, "2011-12-01", 1, "2")]))
    assert m.line_value.sum() == 5

def test_trend_needs_value_percentage_and_units():
    rows = (year_of_sales("UP", "2009-12-05", 36, 10) + year_of_sales("UP", "2010-12-05", 36, 20)
            + year_of_sales("SMALL", "2009-12-05", 36, 1) + year_of_sales("SMALL", "2010-12-05", 36, 2))
    t = pr.intelligence(pr.prepare(frame(rows)))
    assert t.trend["UP"] == "rising" and t.sustained["UP"]
    assert t.trend["SMALL"] == "no clear change"            # +100% but under GBP 1,000

def test_pareto_boundary_and_ties():
    s = pr.pareto_summary(pr.pareto(pr.prepare(frame(
        [("B", 8, 10.0, "2010-01-01", 1, "1"), ("A", 1, 10.0, "2010-01-01", 1, "1"), ("C", 1, 10.0, "2010-01-01", 1, "1")]))))
    assert s.loc["products_for_80pct", "Y1"] == 1           # exactly 80% counts
