"""Phase 5: RFM segmentation and cohort retention. SQL equivalents: sql/customer_analysis.sql, sql/retention_analysis.sql."""
import numpy as np
import pandas as pd

SNAPSHOT = pd.Timestamp("2011-12-10")
ORDER = ["Champions", "Loyal Customers", "Potential Loyalists", "New Customers",
         "Needs Attention", "At Risk", "Hibernating", "No net spend"]

def lines(p):
    """Merchandise sales and cancellations of identified customers."""
    m = p[(p.is_merch_sale | p.is_merch_cancel) & p.has_customer].copy()
    m["customer_id"] = m.CustomerID.astype("int64")
    m["day"] = m.InvoiceDate.dt.normalize()
    return m

def quintile_score(x, edges):
    return 1 + sum((x > e).astype(int) for e in edges)

def rfm(m, snapshot=SNAPSHOT):
    m = m[m.InvoiceDate < snapshot]
    s = m[m.is_merch_sale]
    t = s.groupby("customer_id").agg(first_purchase=("day", "min"), last_purchase=("day", "max"),
                                     frequency=("Invoice", "nunique"), gross=("line_value", "sum"))
    t["monetary"] = m.groupby("customer_id").line_value.sum().reindex(t.index).round(3)
    t["cancellations"] = (t.monetary - t.gross).round(3)
    t["recency_days"] = (snapshot - t.last_purchase).dt.days
    r_edges = t.recency_days.quantile([.2, .4, .6, .8]).to_numpy()
    m_edges = t.monetary.quantile([.2, .4, .6, .8]).to_numpy()
    t["r"] = 6 - quintile_score(t.recency_days, r_edges)
    t["f"] = pd.cut(t.frequency, [0, 1, 2, 4, 9, np.inf], labels=False).astype(int) + 1
    t["m"] = quintile_score(t.monetary, m_edges)
    r, f, mm = t.r, t.f, t.m
    t["segment"] = np.select(
        [t.monetary <= 0, (r >= 4) & (f >= 4) & (mm >= 4), (r >= 3) & (f >= 3), (r >= 3) & (f == 2),
         (r >= 4) & (f == 1), (r == 3) & (f == 1), (r <= 2) & (f >= 3), (r <= 2) & (f <= 2)],
        ["No net spend", "Champions", "Loyal Customers", "Potential Loyalists", "New Customers",
         "Needs Attention", "At Risk", "Hibernating"], default="unassigned")
    assert not (t.segment == "unassigned").any()
    t.attrs["r_edges"], t.attrs["m_edges"] = r_edges, m_edges
    return t

def segment_table(t):
    g = t.groupby("segment")
    s = pd.DataFrame({"customers": g.size(), "net_spend": g.monetary.sum(), "mean_spend": g.monetary.mean(),
                      "median_spend": g.monetary.median(), "median_orders": g.frequency.median(),
                      "mean_orders": g.frequency.mean(), "median_recency_days": g.recency_days.median()})
    s["customer_share_pct"] = 100 * s.customers / s.customers.sum()
    s["spend_share_pct"] = 100 * s.net_spend / s.net_spend.sum()
    s["spend_to_customer_ratio"] = s.spend_share_pct / s.customer_share_pct
    return s.reindex([x for x in ORDER if x in s.index])

def fully_reversed_invoices(m):
    """Sale invoices whose every line has a one-to-one exact reversal (customer, item, quantity, price, later time).
    Same greedy rule as cleaning.match_cancellations, keeping the matched sale row. Heuristic."""
    s = m[m.is_merch_sale].sort_values(["InvoiceDate", "raw_row"])
    pools, matched = {}, {}
    for r in s.itertuples():
        pools.setdefault((r.customer_id, r.stock_code, r.Quantity, r.Price), []).append((r.InvoiceDate, r.raw_row))
    for r in m[m.is_merch_cancel].sort_values(["InvoiceDate", "raw_row"]).itertuples():
        pool = pools.get((r.customer_id, r.stock_code, -r.Quantity, r.Price), [])
        hit = next((i for i in range(len(pool) - 1, -1, -1) if pool[i][0] <= r.InvoiceDate), None)
        if hit is not None:
            matched[r.raw_row] = pool.pop(hit)[1]          # credit row -> sale row
    all_matched = s.raw_row.isin(set(matched.values())).groupby(s.Invoice).all()
    invoices = set(all_matched[all_matched].index)
    sale_rows = set(s.raw_row[s.Invoice.isin(invoices)])
    credit_rows = {c for c, sale in matched.items() if sale in sale_rows}
    return invoices, sale_rows | credit_rows, len(matched)

def purchase_gaps(m):
    """Days between successive purchase days of the same customer."""
    d = m[m.is_merch_sale][["customer_id", "day"]].drop_duplicates().sort_values(["customer_id", "day"])
    d["gap"] = d.groupby("customer_id").day.diff().dt.days
    return d.dropna(subset=["gap"])

def overdue(m, t, factor=3, min_gaps=3):
    """Customers silent for more than `factor` times their own median gap (needs at least `min_gaps` gaps)."""
    g = purchase_gaps(m).groupby("customer_id").gap.agg(["median", "size"])
    x = t.join(g[g["size"] >= min_gaps], how="inner")
    x["times_usual_gap"] = x.recency_days / x["median"]
    return x[x.times_usual_gap > factor].sort_values("monetary", ascending=False)

def forward_outcome(m, snapshot=pd.Timestamp("2010-12-10")):
    """Segment with data before `snapshot`, then observe the following 12 months. Outcome is not used in the rules."""
    t = rfm(m, snapshot)
    after = m[(m.InvoiceDate >= snapshot) & (m.InvoiceDate < snapshot + pd.DateOffset(years=1))]
    t["bought_again"] = t.index.isin(after[after.is_merch_sale].customer_id)
    t["next_year_net"] = after.groupby("customer_id").line_value.sum().reindex(t.index, fill_value=0).round(3)
    g = t.groupby("segment")
    out = pd.DataFrame({"customers": g.size(), "bought_again_pct": 100 * g.bought_again.mean(),
                        "next_year_net": g.next_year_net.sum(), "next_year_net_per_customer": g.next_year_net.mean()})
    out["next_year_share_pct"] = 100 * out.next_year_net / out.next_year_net.sum()
    return t, out.reindex([x for x in ORDER if x in out.index])

def wilson(k, n, z=1.96):
    p = k / n
    mid = (p + z*z/(2*n)) / (1 + z*z/n)
    half = z * np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return mid - half, mid + half

# ---- Cohorts -------------------------------------------------------------------------------
def cohorts(m):
    s = m[m.is_merch_sale].assign(month=lambda d: d.InvoiceDate.dt.to_period("M"))
    a = s[["customer_id", "month"]].drop_duplicates()
    a["cohort"] = a.groupby("customer_id").month.transform("min")
    a["k"] = (a.month - a.cohort).apply(lambda o: o.n)
    n = a.groupby(["cohort", "k"]).size().rename("active").reset_index()
    size = n[n.k == 0].set_index("cohort").active
    n["size"] = n.cohort.map(size)
    n["retention_pct"] = 100 * n.active / n["size"]
    n["month"] = n.cohort + n.k
    return n

def matrix(c, include_partial=False):
    """Observable cells with no returning customer are 0; unobservable cells stay empty."""
    last = pd.Period("2011-12" if include_partial else "2011-11", "M")
    t = c.pivot(index="cohort", columns="k", values="retention_pct")
    seen = pd.DataFrame([[coh + k <= last for k in t.columns] for coh in t.index], index=t.index, columns=t.columns)
    return t.fillna(0).where(seen).dropna(axis=1, how="all")

def pooled_curve(c, exclude_first=True):
    """Customer-weighted retention at month k over cohorts that can be observed at k. Complete months only."""
    mat = matrix(c)
    size = c[c.k == 0].set_index("cohort")["size"].reindex(mat.index)
    if exclude_first:
        mat = mat[mat.index != pd.Period("2009-12", "M")]
    size = size.reindex(mat.index)
    w = mat.notna().mul(size, axis=0)
    out = pd.DataFrame({"retention_pct": (mat.fillna(0).mul(size, axis=0)).sum() / w.sum().replace(0, np.nan),
                        "cohorts": mat.notna().sum(), "customers": w.sum()})
    return out.dropna()

def customer_first(m):
    """One row per customer: first purchase day, days to the next purchase day, days observed."""
    s = m[m.is_merch_sale]
    days = s[["customer_id", "day"]].drop_duplicates().sort_values(["customer_id", "day"])
    first = days.groupby("customer_id").day.first()
    second = days.groupby("customer_id").day.nth(1)
    second.index = days.loc[second.index, "customer_id"]
    t = pd.DataFrame({"first_day": first})
    end = pd.Timestamp("2011-12-09")
    t["repeated"] = t.index.isin(second.index)
    t["duration"] = (second.reindex(t.index).fillna(end) - first).dt.days
    t["follow_up_days"] = (end - first).dt.days
    t["cohort"] = first.dt.to_period("M")
    fo = s.merge(first.rename("first_day"), left_on="customer_id", right_index=True)
    t["first_day_value"] = fo[fo.day == fo.first_day].groupby("customer_id").line_value.sum().round(3)
    return t

def repeat_within(cf, days):
    """Only customers who could be observed for the whole window."""
    x = cf[cf.follow_up_days >= days]
    return x.assign(hit=x.repeated & (x.duration <= days))

def kaplan_meier(cf):
    """Share with no second purchase day yet, by days since first purchase (handles unfinished observation)."""
    g = cf.groupby("duration").agg(events=("repeated", "sum"), leaving=("repeated", "size"))
    g["at_risk"] = g.leaving[::-1].cumsum()[::-1]
    g["survival"] = (1 - g.events / g.at_risk).cumprod()
    g["repeated_pct"] = 100 * (1 - g.survival)
    return g

DECEMBER_ONLY = "bought 1-9 Dec 2011 only"

def movement_reconciliation(m):
    """Every identified customer with a merchandise line, on any date, in exactly one group, so that the year-movement
    groups tie to the RFM buyers. Y1 and Y2 are unchanged; December 2011 is shown beside them."""
    window = np.select([m.InvoiceDate < "2010-12-01", m.InvoiceDate < "2011-12-01"], ["y1", "y2"], "dec")
    k = m.assign(window=window)
    ids = pd.Index(sorted(k.customer_id.unique()), name="customer_id")
    net = k.pivot_table(index="customer_id", columns="window", values="line_value", aggfunc="sum", fill_value=0)
    net = net.reindex(index=ids, columns=["y1", "y2", "dec"], fill_value=0)
    buy = (k[k.is_merch_sale].groupby(["customer_id", "window"]).size().unstack(fill_value=0)
           .reindex(index=ids, columns=["y1", "y2", "dec"], fill_value=0) > 0)
    order = ["bought in both", "bought in Y1 only", "bought in Y2 only", DECEMBER_ONLY, "credits only"]
    group = np.select([buy.y1 & buy.y2, buy.y1, buy.y2, buy.dec], order[:4], order[4])
    g = net.assign(group=group, buyer=buy.any(axis=1).astype(int)).groupby("group")
    t = pd.DataFrame({"customers": g.size(), "buyers": g.buyer.sum(), "y1_net": g.y1.sum(), "y2_net": g.y2.sum(),
                      "dec_net": g.dec.sum()}).reindex(order, fill_value=0)
    t["total_net"] = t.y1_net + t.y2_net + t.dec_net
    return t.rename_axis("group")

def year_movement(m):
    """Identified net sales in Y1 (Dec09-Nov10) and Y2 (Dec10-Nov11) by whether the customer bought in each."""
    k = m[m.InvoiceDate < "2011-12-01"].copy()
    k["y"] = np.where(k.InvoiceDate < "2010-12-01", "y1", "y2")
    net = k.pivot_table(index="customer_id", columns="y", values="line_value", aggfunc="sum", fill_value=0)
    buy = k[k.is_merch_sale].groupby(["customer_id", "y"]).size().unstack(fill_value=0).reindex(net.index, fill_value=0) > 0
    buyer = net.index.isin(m[m.is_merch_sale].customer_id)          # any date, including December 2011
    net["group"] = np.select([buy.y1 & buy.y2, buy.y1, buy.y2, buyer],
                             ["bought in both", "bought in Y1 only", "bought in Y2 only", DECEMBER_ONLY], "credits only")
    g = net.groupby("group")
    return pd.DataFrame({"customers": g.size(), "y1_net": g.y1.sum(), "y2_net": g.y2.sum(), "change": g.y2.sum() - g.y1.sum()})

def first_value_quartiles(cf, days=90):
    r = repeat_within(cf[cf.cohort > pd.Period("2009-12", "M")], days).copy()
    edges = r.first_day_value.quantile([.25, .5, .75]).to_numpy()
    r["quartile"] = quintile_score(r.first_day_value, edges)
    g = r.groupby("quartile")
    return pd.DataFrame({"customers": g.size(), "repeated": g.hit.sum(), "low": g.first_day_value.min(), "high": g.first_day_value.max()})

def cohort_repeat(cf, days=90, first="2010-01", last="2011-08"):
    """Cohorts whose every member can be followed for `days` days."""
    r = repeat_within(cf, days)
    r = r[(r.cohort >= pd.Period(first, "M")) & (r.cohort <= pd.Period(last, "M"))]
    g = r.groupby("cohort").hit
    t = pd.DataFrame({"customers": g.size(), "repeated": g.sum()})
    t["repeat_pct"] = 100 * t.repeated / t.customers
    lo, hi = wilson(t.repeated, t.customers)
    t["low_95"], t["high_95"] = 100 * lo, 100 * hi
    return t
