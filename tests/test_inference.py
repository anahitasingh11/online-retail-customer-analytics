import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import inference as inf

def lines(rows):
    """rows: (invoice, date, customer or None, quantity, price[, country])"""
    d = pd.DataFrame([r if len(r) == 6 else (*r, "United Kingdom") for r in rows],
                     columns=["Invoice", "InvoiceDate", "CustomerID", "Quantity", "Price", "Country"])
    d["InvoiceDate"] = pd.to_datetime(d.InvoiceDate, format="mixed")
    d["stock_code"] = "X"
    d["line_value"] = d.Quantity * d.Price
    d["is_merch_sale"], d["is_merch_cancel"] = d.Quantity > 0, d.Quantity < 0
    d["is_extreme_reversed"] = d["is_repeat_line"] = False
    d["has_customer"] = d.CustomerID.notna()
    return d

def test_a1_keeps_no_return_credit_only_and_zero_net_customers():
    m = inf.pr.prepare(lines([
        ("1", "2010-01-05", 1, 10, 10.0),                                              # no Y2 lines
        ("2", "2010-01-05", 2, 10, 10.0), ("C3", "2011-01-05", 2, -2, 10.0),           # Y2 credit only
        ("4", "2010-01-05", 3, 1, 10.0), ("C5", "2010-02-05", 3, -1, 10.0), ("6", "2011-01-05", 3, 1, 10.0)]))  # Y1 net 0
    t = inf.a1_table(inf.customer_years(m))
    assert len(t) == 3 and list(t.case) == ["Y1>0, Y2=0", "Y1>0, Y2<0", "Y1<=0"]
    assert t.pct[1] == -100 and t.pct[2] == -120 and np.isnan(t.pct[3])
    assert list(t.direction) == ["less", "less", "more"] and t.continuing.tolist() == [False, False, True]
    assert t.log_ratio.isna().all()

def test_same_ten_customers_leave_both_years_and_reversal_leaves_together():
    rows = [(f"{c}a", "2010-01-05", c, c, 10.0) for c in range(1, 13)] + \
           [(f"{c}b", "2011-01-05", c, c, 10.0) for c in range(1, 13)]
    m = inf.pr.prepare(lines(rows))
    top = inf.top10_customers(m)
    assert sorted(top) == list(range(3, 13))
    assert sorted(inf.a2_lines(m, "excl_top10_customers", top).customer_id.unique()) == [1, 2]
    k = inf.pr.prepare(lines([("9", "2010-01-05", 1, 500, 1.0), ("C9", "2010-01-06", 1, -500, 1.0), ("8", "2010-01-05", 1, 1, 1.0)]))
    k.loc[k.Invoice.isin(["9", "C9"]), "is_extreme_reversed"] = True
    assert inf.apply(k, "excl_two_orders").line_value.tolist() == [1.0]

def test_variance_shares_add_to_one():
    f, a = inf.variance_shares(np.array([1, 2, 5, 9.]), np.array([10, 40, 20, 80.]))
    assert np.isclose(f + a, 1)
    assert np.isclose(inf.variance_shares(np.array([1, 2, 4.]), np.array([7, 7, 7.]))[0], 1)

def test_repeat_event_censoring_and_first_purchase_country():
    t = inf.a4_table(inf.cu.lines(lines([
        ("2", "2010-03-01 10:00", 1, 1, 1.0, "France"), ("3", "2010-03-01 11:00", 1, 1, 1.0),   # same day: one occasion
        ("4", "2010-03-11", 1, 1, 1.0),
        ("5", "2011-12-09", 2, 1, 1.0),                                                          # zero follow-up
        ("6", "2010-03-01", 3, 1, 1.0), ("7", "2010-03-01", 3, 1, 1.0),
        ("1", "2009-12-01", 4, 1, 1.0)])))                                                       # left-censored, left out
    assert t.index.tolist() == [1, 2, 3]
    assert t.repeated.tolist() == [True, False, False]
    assert t.duration.tolist() == [10, 0, 648] and t.follow_up_days[2] == 0
    assert t.group.tolist() == ["International", "UK", "UK"]

def test_logrank_with_one_stratum_matches_scipy():
    rng = np.random.default_rng(1)
    d, e, g = rng.integers(1, 30, 200), rng.random(200) < .7, rng.random(200) < .4
    sample = lambda k: stats.CensoredData(uncensored=d[k & e], right=d[k & ~e])
    want = stats.logrank(sample(g), sample(~g))
    got = inf.logrank(d, e, g)
    assert np.isclose(got["chi2"], want.statistic ** 2) and np.isclose(got["p"], want.pvalue)
    two = np.repeat([0, 1], 100)
    s = inf.logrank(d, e, g, two)
    parts = [inf.logrank(d[two == i], e[two == i], g[two == i]) for i in (0, 1)]
    assert np.isclose(s["variance"], sum(x["variance"] for x in parts))

def test_resampling_units_are_customers_and_whole_unidentified_invoices():
    m = inf.pr.prepare(lines([("1", "2010-01-05", 1, 1, 10.0), ("2", "2011-01-05", 1, 2, 10.0),
                              ("3", "2010-01-05", None, 1, 5.0), ("3", "2010-01-05", None, 1, 7.0),
                              ("4", "2011-01-05", None, 1, 3.0)]))
    u = inf.a5_units(m, ["United Kingdom"]).loc["United Kingdom"]
    assert u.index.tolist() == ["c1", "i3", "i4"]
    assert u.loc["c1"].tolist() == [10, 20] and u.loc["i3"].tolist() == [12, 0]

def test_decile_sizes_ties_and_transition_totals():
    rows = [(f"a{c}", "2010-01-05", c, 1, float(max(c, 2))) for c in range(1, 24)]      # customers 1 and 2 tie
    rows += [(f"b{c}", "2011-01-05", c, 1, float(c)) for c in range(5, 31)]
    cy = inf.customer_years(inf.pr.prepare(lines(rows)))
    d = inf.deciles(cy)
    assert d.decile1.value_counts().sum() == 23 and d.decile2.value_counts().sum() == 26
    assert d.decile1[1] == 10 and d.decile1[23] == 1
    r, t = inf.o2(cy)
    body = t.drop(index="not a Y1 buyer")
    assert body.sum(axis=1).tolist() == d.decile1.value_counts().sort_index().tolist()
    assert t.drop(columns="no Y2 purchase").sum().tolist() == d.decile2.value_counts().sort_index().tolist()
    assert body["no Y2 purchase"].sum() == 4

def test_labels_and_adjusted_p_values():
    assert inf.label(12, 20, 10) == "clear and material" and inf.label(-30, -11, 10) == "clear and material"
    assert inf.label(1, 5, 10) == "clear but small"
    assert inf.label(-4, 5, 10) == "no detectable material difference"
    assert inf.label(5, 15, 10) == "uncertain"
    assert np.allclose(stats.false_discovery_control([0.01, 0.04, 0.03], method="bh"), [0.03, 0.04, 0.04])
