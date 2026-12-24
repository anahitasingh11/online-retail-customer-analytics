import sys
from pathlib import Path
import pandas as pd
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import cleaning as cl

def frame(rows):
    cols = ["source_sheet", "Invoice", "StockCode", "Quantity", "InvoiceDate", "Price", "CustomerID"]
    df = pd.DataFrame(rows, columns=cols)
    df["Description"], df["Country"] = "x", "UK"
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate)
    df["raw_row"] = range(len(df))
    return df

A, B = cl.SHEETS

def test_overlap_keeps_within_sheet_repeats():
    line = ["1", "10000", 2, "2010-12-02", 1.0, 5.0]
    df = cl.flag_repeats(cl.flag_overlap(frame([[s] + line for s in (A, A, B, B)])))
    assert df.is_overlap_copy.sum() == 2
    assert df.is_repeat_line.sum() == 1

def test_overlap_refuses_invoices_that_only_look_similar():
    df = frame([[A, "1", "10000", 2, "2010-12-02", 1.0, 5.0],
                [B, "1", "10000", 3, "2010-12-02", 1.0, 5.0]])
    with pytest.raises(AssertionError):
        cl.flag_overlap(df)

def test_classification_and_matching():
    df = frame([[A, "1", "10000", 5, "2010-01-01", 2.0, 7.0],
                [A, "C2", "10000", -5, "2010-01-02", 2.0, 7.0],
                [A, "C3", "10000", -5, "2010-01-03", 2.0, 7.0],
                [A, "4", "10000", -1, "2010-01-04", 0.0, None],
                [A, "5", "post", 1, "2010-01-04", 9.0, 7.0]])
    df = cl.classify(cl.flag_repeats(cl.flag_overlap(df)), ROOT / "config/stockcode_classes.csv")
    df = cl.match_cancellations(df)
    assert list(df.txn_type) == ["sale", "cancellation", "cancellation", "stock_adjustment", "sale"]
    assert list(df.cancel_evidence[1:3]) == ["exact_reversal", "item_bought_earlier"]
    assert df.item_class.iloc[4] == "service_charge"

def test_official_xlsx_layout_loads(tmp_path):
    cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
    row = pd.DataFrame([["C1", 10000, "x", -1, pd.Timestamp("2010-01-01"), 1.5, 7, "UK"]], columns=cols)
    path = tmp_path / "online_retail_II.xlsx"
    with pd.ExcelWriter(path) as w:
        for sheet in cl.SHEETS:
            row.to_excel(w, sheet_name=sheet, index=False)
    df = cl.load_raw(path)
    assert list(df.source_sheet) == cl.SHEETS
    assert "CustomerID" in df and df.StockCode.iloc[0] == "10000"
