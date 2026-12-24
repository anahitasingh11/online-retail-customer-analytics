"""Phase 4 revenue calculations on the Phase 2 file. SQL equivalents: sql/revenue_analysis.sql.

Y1 = Dec 2009 to Nov 2010, Y2 = Dec 2010 to Nov 2011 (12 full months each).
Cancellations are dated when the credit note was recorded, not when the original sale happened.
"""
import numpy as np
import pandas as pd

def year_label(d):
    return pd.Series(np.select([d < pd.Timestamp("2010-12-01"), d < pd.Timestamp("2011-12-01")],
                               ["Y1", "Y2"], "Dec 2011 (1-9)"), index=d.index)

def base(p, include_extreme=True):
    m = p[p.is_merch_sale | p.is_merch_cancel].copy()
    if not include_extreme:
        m = m[~m.is_extreme_reversed]
    m["year_label"] = year_label(m.InvoiceDate)
    m["gross"] = m.line_value.where(m.is_merch_sale, 0.0)
    m["cancel"] = m.line_value.where(m.is_merch_cancel, 0.0)
    m["day"] = m.InvoiceDate.dt.normalize()
    return m

def summary(m, key):
    s = m[m.is_merch_sale]
    t = m.groupby(key).agg(gross=("gross", "sum"), cancellations=("cancel", "sum"), net=("line_value", "sum"))
    t["orders"] = s.groupby(key).Invoice.nunique()
    t["customers"] = s.groupby(key).CustomerID.nunique()
    t["units"] = s.groupby(key).Quantity.sum()
    t["trading_days"] = s.groupby(key).day.nunique()
    t["aov"] = t.gross / t.orders
    t["cancel_rate_pct"] = -100 * t.cancellations / t.gross
    return t

def monthly(m):
    t = summary(m, "month")
    t["net_per_trading_day"] = t.net / t.trading_days
    partial = t.index == "2011-12"
    t["mom_growth_pct"] = (100 * t.net.pct_change()).mask(partial)
    t["yoy_growth_pct"] = (100 * t.net.pct_change(12)).mask(partial)
    t["is_partial_month"] = partial
    return t

def quarterly(m):
    """Quarters of the comparable years: Q1 Dec-Feb, Q2 Mar-May, Q3 Jun-Aug, Q4 Sep-Nov."""
    k = m[m.year_label.isin(["Y1", "Y2"])].copy()
    k["quarter"] = "Q" + ((k.InvoiceDate.dt.month % 12) // 3 + 1).astype(str)
    return summary(k, ["year_label", "quarter"])

def like_for_like_december(m):
    d = m.InvoiceDate
    k = m[((d >= "2010-12-01") & (d < "2010-12-10")) | (d >= "2011-12-01")]
    return summary(k.assign(window=k.InvoiceDate.dt.year.astype(str) + "-12-01..09"), "window")

def price_index(m):
    """Unit value (value/units) per product sold in both years. Not a list-price index."""
    s = m[m.is_merch_sale & m.year_label.isin(["Y1", "Y2"])]
    out = {}
    for name, x in [("all", s), ("identified", s[s.has_customer]), ("no_customer_id", s[~s.has_customer])]:
        g = x.groupby(["stock_code", "year_label"]).agg(v=("line_value", "sum"), q=("Quantity", "sum")).unstack().dropna()
        p1, p2 = g.v.Y1 / g.q.Y1, g.v.Y2 / g.q.Y2
        las = (p2 * g.q.Y1).sum() / g.v.Y1.sum()
        paa = g.v.Y2.sum() / (p1 * g.q.Y2).sum()
        out[name] = {"matched_products": len(g), "share_of_gross": g.v.sum().sum() / x.line_value.sum(),
                     "laspeyres": las, "paasche": paa, "fisher": np.sqrt(las * paa), "median_ratio": (p2 / p1).median()}
    return pd.DataFrame(out).T

def by_identification(m):
    k = m[m.year_label.isin(["Y1", "Y2"])]
    k = k.assign(identified=np.where(k.has_customer, "with ID", "no ID"))
    return summary(k, ["year_label", "identified"])

def countries(m):
    k = m[m.year_label.isin(["Y1", "Y2"])]
    t = k.pivot_table(index="Country", columns="year_label", values="line_value", aggfunc="sum", fill_value=0)
    t["change"] = t.Y2 - t.Y1
    t["share_Y2_pct"] = 100 * t.Y2 / t.Y2.sum()
    c = k[k.has_customer & (k.year_label == "Y2")].groupby(["Country", "CustomerID"]).line_value.sum()
    t["identified_customers_Y2"] = c.groupby(level=0).size().reindex(t.index, fill_value=0)
    t["top_customer_share_Y2_pct"] = (100 * c.groupby(level=0).max() / c.groupby(level=0).sum()).reindex(t.index)
    return t.sort_values("Y2", ascending=False)

def customer_values(m, year):
    k = m[(m.year_label == year) & m.has_customer]
    return k.groupby("CustomerID").line_value.sum().sort_values(ascending=False)

def concentration(m):
    out = {}
    for y in ["Y1", "Y2"]:
        v, total = customer_values(m, y), m[m.year_label == y].line_value.sum()
        r = {"identified_customers": len(v), "identified_share_of_net_pct": 100 * v.sum() / total,
             "top10_share_of_net_pct": 100 * v.head(10).sum() / total,
             "top100_share_of_net_pct": 100 * v.head(100).sum() / total}
        for q in (1, 10, 20):
            r[f"top{q}pct_share_of_identified_pct"] = 100 * v.head(len(v) * q // 100).sum() / v.sum()
        out[y] = r
    return pd.DataFrame(out)

def weekday_hour(m):
    s = m[m.is_merch_sale]
    d = s.groupby(s.InvoiceDate.dt.isocalendar().day.astype(int)).agg(
        gross=("line_value", "sum"), orders=("Invoice", "nunique"), trading_days=("day", "nunique"))
    h = s.groupby(s.InvoiceDate.dt.hour).agg(gross=("line_value", "sum"), orders=("Invoice", "nunique"))
    return d, h

def weekly_anomalies(m, window=9, threshold=3.5):
    """Weeks far from the median of the surrounding weeks (robust z on log ratio).
    First/last weeks and weeks with fewer than 4 trading days are not scored."""
    w = m.assign(week=m.day - pd.to_timedelta(m.InvoiceDate.dt.weekday, unit="D"))
    t = w.groupby("week").agg(net=("line_value", "sum"), days=("day", "nunique"))
    t = t[t.days >= 4].iloc[1:-1].copy()
    t["local_median"] = t.net.rolling(window, center=True, min_periods=5).median()
    r = np.log(t.net / t.local_median)
    mad = (r - r.median()).abs().median()
    t["robust_z"] = 0.6745 * (r - r.median()) / mad
    big = w[w.is_merch_sale].groupby(["week", "Invoice"]).line_value.sum().groupby(level=0).max()
    t["largest_order_share_pct"] = 100 * big.reindex(t.index) / w.groupby("week").gross.sum().reindex(t.index)
    t["flag"] = t.robust_z.abs() > threshold
    return t

def non_merchandise(p):
    x = p[~p.is_overlap_copy & (p.item_class != "merchandise")].copy()
    x["year_label"] = year_label(x.InvoiceDate)
    x["charged"] = x.line_value.clip(lower=0)
    x["credited"] = x.line_value.clip(upper=0)
    return x.groupby(["item_class", "year_label"])[["charged", "credited", "line_value"]].sum().rename(columns={"line_value": "net"})

# ---- Uncertainty and tests (Python only) ----------------------------------------------------
def yoy_bootstrap(mon, n=10_000, seed=42):
    """Resample the 12 month-of-year pairs (Dec..Nov) to show how much Y2/Y1-1 depends on single months."""
    y1, y2 = mon.net.iloc[0:12].to_numpy(), mon.net.iloc[12:24].to_numpy()
    i = np.random.default_rng(seed).integers(0, 12, (n, 12))
    g = 100 * (y2[i].sum(1) / y1[i].sum(1) - 1)
    return 100 * (y2.sum() / y1.sum() - 1), np.percentile(g, [2.5, 97.5])

def cliffs_delta(a, b):
    from scipy.stats import mannwhitneyu
    u, p = mannwhitneyu(a, b)
    return 2 * u / (len(a) * len(b)) - 1, p

def median_order_value_change(m, n=2000, seed=42):
    """Median order value Y2 minus Y1, resampling whole customers because one customer places many orders.
    Orders without an ID are each treated as their own customer."""
    s = m[m.is_merch_sale & m.year_label.isin(["Y1", "Y2"])]
    o = s.groupby(["year_label", "Invoice"]).agg(v=("line_value", "sum"), c=("CustomerID", "first")).reset_index()
    o["cluster"] = o.c.astype("string").fillna("inv" + o.Invoice.astype(str))
    codes, uniq = pd.factorize(o.cluster)
    order = np.argsort(o.v.to_numpy())
    v, code, y2 = o.v.to_numpy()[order], codes[order], (o.year_label == "Y2").to_numpy()[order]
    def wmedian(w, mask):
        cum = np.cumsum(w[mask])
        return v[mask][np.searchsorted(cum, cum[-1] / 2)]
    rng, diffs = np.random.default_rng(seed), []
    for _ in range(n):
        w = np.bincount(rng.integers(0, len(uniq), len(uniq)), minlength=len(uniq))[code]
        diffs.append(wmedian(w, y2) - wmedian(w, ~y2))
    med = o.groupby("year_label").v.median()
    delta, _ = cliffs_delta(o.v[o.year_label == "Y2"], o.v[o.year_label == "Y1"])
    return med, med.Y2 - med.Y1, np.percentile(diffs, [2.5, 97.5]), delta

def dotcom_orders(p, m):
    """Merchandise sales split by whether the same invoice also carries a DOT (dotcom postage) line."""
    dot = set(p.Invoice[~p.is_overlap_copy & (p.stock_code == "DOT")])
    s = m[m.is_merch_sale & m.year_label.isin(["Y1", "Y2"])]
    s = s.assign(dotcom=np.where(s.Invoice.isin(dot), "with DOT charge", "other"),
                 identified=np.where(s.has_customer, "with ID", "no ID"))
    g = s.groupby(["year_label", "identified", "dotcom"])
    return pd.DataFrame({"gross": g.line_value.sum(), "orders": g.Invoice.nunique()})
