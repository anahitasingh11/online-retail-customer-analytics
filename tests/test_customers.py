import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import customers as cu

def test_december_only_buyers_are_their_own_group_and_tie_to_buyers():
    rows = [(1, "2010-01-01", 10), (1, "2011-01-01", 10), (2, "2010-01-01", 10), (3, "2011-01-01", 10),
            (4, "2011-12-02", 10),                              # December buyer only
            (5, "2010-01-01", -5), (5, "2011-12-02", 10),       # December buyer with an earlier credit
            (6, "2010-01-01", -5)]                              # never bought
    m = pd.DataFrame(rows, columns=["customer_id", "InvoiceDate", "line_value"])
    m["InvoiceDate"] = pd.to_datetime(m.InvoiceDate)
    m["is_merch_sale"], m["is_merch_cancel"] = m.line_value > 0, m.line_value < 0
    r = cu.movement_reconciliation(m)
    assert r.customers.tolist() == [1, 1, 1, 2, 1] and r.buyers.sum() == 5
    assert r.total_net.sum() == m.line_value.sum()
    y = cu.year_movement(m)
    assert y.customers["credits only"] == 1 and y.customers[cu.DECEMBER_ONLY] == 1   # customer 5 is not "credits only"
