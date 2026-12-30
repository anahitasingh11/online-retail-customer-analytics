import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import geography as ge
import products as pr
from test_products import frame

def test_largest_customer_is_removed_within_each_country():
    d = frame([("A", 100, 1.0, "2010-01-01", 1, "1"), ("A", 1, 1.0, "2010-01-01", 2, "2"), ("A", 50, 1.0, "2011-01-01", 3, "3"),
               ("A", 2, 1.0, "2011-01-01", 2, "4")])
    d["Country"] = ["France", "France", "Spain", "France"]
    w = ge.growth_without_largest(pr.prepare(d))
    assert (w.loc["France", "Y1"], w.loc["France", "Y2"]) == (1, 2)   # France drops customer 1 only
    assert "Spain" not in w.index                                    # its only customer was removed

def test_non_specific_countries_are_not_ranked():
    d = frame([("A", 1, 1.0, "2010-01-01", i, str(i)) for i in range(120)])
    d["Country"] = "Unspecified"
    t = ge.intelligence_all(pr.prepare(pd.concat([d, d.assign(InvoiceDate=pd.Timestamp("2011-01-01"), Invoice="x" + d.Invoice)])))
    assert not t.loc["all"].rank_eligible.any() and not t.loc["all"].meaningful.any()
