"""Phase 7 product intelligence on the Phase 2 file. SQL equivalents: sql/product_analysis.sql.

Y1 = Dec 2009 to Nov 2010, Y2 = Dec 2010 to Nov 2011. December 2011 is excluded everywhere.
Net = gross sales + credits (dated by the credit note). Units are units sold.
"""
import numpy as np
import pandas as pd

END = pd.Timestamp("2011-12-01")
Y2_START = pd.Timestamp("2010-12-01")
PERIODS = ["Y1", "Y2", "Y1+Y2"]
RANK_MIN = {"sale_lines": 50, "customers": 20}
TREND_MIN = {"orders": 30, "months": 6}
TREND_PCT, TREND_VALUE = 25.0, 1000.0

def prepare(p):
    m = p[(p.is_merch_sale | p.is_merch_cancel) & (p.InvoiceDate < END)].copy()
    m["customer_id"] = m.CustomerID.astype("Int64")
    m["year"] = np.where(m.InvoiceDate < Y2_START, "Y1", "Y2")
    m["half"] = np.where(m.InvoiceDate.dt.month.isin([12, 1, 2, 3, 4, 5]), "H1", "H2")
    m["month"] = m.InvoiceDate.dt.strftime("%Y-%m")
    return m

def scenarios():
    return {"all": lambda x: x, "excl_two_orders": lambda x: x[~x.is_extreme_reversed],
            "excl_repeated_lines": lambda x: x[~x.is_repeat_line]}

def description_variants(m):
    s = m[m.is_merch_sale & m.Description.notna()]
    t = s.groupby(["stock_code", "Description"]).size().rename("sale_lines").reset_index()
    t["Description"] = t.Description.astype(str)
    t = t.sort_values(["stock_code", "sale_lines", "Description"], ascending=[True, False, True])
    t["chosen"] = ~t.stock_code.duplicated()
    t["descriptions_on_code"] = t.groupby("stock_code").Description.transform("size")
    return t

def names(m):
    v = description_variants(m)
    return v[v.chosen].set_index("stock_code").Description

def _agg(k, keys):
    s, c = k[k.is_merch_sale].groupby(keys), k[k.is_merch_cancel].groupby(keys)
    t = pd.DataFrame({"gross": s.line_value.sum(), "credit_value": -c.line_value.sum(), "units": s.Quantity.sum(),
                      "units_credited": -c.Quantity.sum(), "sale_lines": s.size(), "orders": s.Invoice.nunique(),
                      "customers": s.customer_id.nunique(), "months": s.month.nunique()}).fillna(0)
    t["net"] = t.gross - t.credit_value
    return t

def with_periods(m):
    return pd.concat([m.assign(period=m.year), m.assign(period="Y1+Y2")])

def product_periods(m):
    """One row per product and period."""
    t = _agg(with_periods(m), ["stock_code", "period"])
    t["credit_ratio_pct"] = 100 * t.credit_value / t.gross.where(t.gross > 0)
    return t

def pareto(m):
    """Products in order of gross revenue (ties by code). Integer thousandths keep the thresholds exact."""
    t = product_periods(m).reset_index()
    t = t[t.gross > 0].assign(mils=lambda d: (d.gross * 1000).round().astype("int64"))
    t = t.sort_values(["period", "mils", "stock_code"], ascending=[True, False, True])  # floats can split true ties
    g = t.groupby("period").mils
    t["rank"] = t.groupby("period").cumcount() + 1
    t["cum_mils"], t["total_mils"] = g.cumsum(), g.transform("sum")
    t["cum_share_pct"] = 100 * t.cum_mils / t.total_mils
    return t.set_index(["period", "rank"])[["stock_code", "gross", "cum_share_pct", "cum_mils", "total_mils"]]

def pareto_summary(pa):
    out = {}
    for period, g in pa.groupby(level=0):
        n = len(g)
        r = {"products": n}
        for share in (50, 80):
            k = int(np.argmax((g.cum_mils * 100 >= g.total_mils * share).to_numpy())) + 1
            r[f"products_for_{share}pct"], r[f"pct_of_products_for_{share}pct"] = k, 100 * k / n
        for q in (1, 5, 10, 20):
            r[f"top{q}pct_products_share"] = g.cum_share_pct.iloc[(n * q + 99) // 100 - 1]
        out[period] = r
    return pd.DataFrame(out)

def intelligence(m):
    """One row per product: eligibility, year change, consistency, credit ratios, customer share and flags."""
    pp = product_periods(m)
    both = pp.xs("Y1+Y2", level="period")
    t = both.copy()
    for y in ["Y1", "Y2"]:
        x = pp.xs(y, level="period") if y in pp.index.get_level_values("period") else pp.iloc[0:0]
        for c in ["net", "gross", "credit_value", "units", "orders", "months"]:
            t[f"{c}_{y}"] = x[c].reindex(t.index).fillna(0)
        t[f"credit_ratio_pct_{y}"] = x.credit_ratio_pct.reindex(t.index)
    t["rank_eligible"] = (t.sale_lines >= RANK_MIN["sale_lines"]) & (t.customers >= RANK_MIN["customers"])
    t["net_rank"] = t.net.round(3).rank(method="min", ascending=False)
    t["units_rank"] = t.units.rank(method="min", ascending=False)

    # year-on-year status
    t["trend_eligible"] = (t.rank_eligible & (t.orders_Y1 >= TREND_MIN["orders"]) & (t.orders_Y2 >= TREND_MIN["orders"])
                           & (t.months_Y1 >= TREND_MIN["months"]) & (t.months_Y2 >= TREND_MIN["months"])
                           & (t.net_Y1.round(3) > 0))
    change = (t.net_Y2 - t.net_Y1).round(3)
    t["net_change"] = change
    t["net_change_pct"] = 100 * change / t.net_Y1.round(3).where(t.net_Y1.round(3) > 0)
    units_change = t.units_Y2 - t.units_Y1
    up = (t.net_change_pct.round(6) >= TREND_PCT) & (change >= TREND_VALUE) & (units_change > 0)
    down = (t.net_change_pct.round(6) <= -TREND_PCT) & (change <= -TREND_VALUE) & (units_change < 0)
    t["trend"] = np.select([~t.trend_eligible, up, down], ["not assessed", "rising", "declining"], "no clear change")
    h = m.assign(v=m.line_value).pivot_table(index="stock_code", columns=["half", "year"], values="v", aggfunc="sum", fill_value=0)
    h = h.reindex(index=t.index, columns=pd.MultiIndex.from_product([["H1", "H2"], ["Y1", "Y2"]]), fill_value=0).fillna(0)
    d1, d2 = (h["H1"].Y2 - h["H1"].Y1).round(3), (h["H2"].Y2 - h["H2"].Y1).round(3)
    t["sustained"] = ((t.trend == "rising") & (d1 > 0) & (d2 > 0)) | ((t.trend == "declining") & (d1 < 0) & (d2 < 0))

    # consistency: months from first observed sale to November 2011, months without sales count as zero
    s = m[m.is_merch_sale]
    mu = s.groupby(["stock_code", "month"]).Quantity.sum().unstack(fill_value=0)
    months = [str(x) for x in pd.period_range("2009-12", "2011-11", freq="M")]
    mu = mu.reindex(columns=months, fill_value=0)
    first = s.groupby("stock_code").InvoiceDate.min()
    started = np.arange(24)[None, :] >= (mu.to_numpy() > 0).argmax(1)[:, None]
    v = np.where(started, mu.to_numpy(), np.nan)
    stats = pd.DataFrame({"months_observed": started.sum(1), "months_with_sales": (mu.to_numpy() > 0).sum(1),
                          "cv_monthly_units": np.nanstd(v, axis=1) / np.nanmean(v, axis=1)}, index=mu.index)
    stats["sep_nov_units_pct"] = 100 * mu[[x for x in months if x[5:] in ("09", "10", "11")]].sum(1) / mu.sum(1)
    t = t.join(stats)
    t["active_months_pct"] = 100 * t.months_with_sales / t.months_observed
    t["consistency_eligible"] = t.rank_eligible & (first.reindex(t.index) < Y2_START)

    # dependence on one customer
    c = m.dropna(subset=["customer_id"]).groupby(["stock_code", "customer_id"]).line_value.sum().round(3)
    c = c[c > 0].groupby(level=0)
    t["top_customer_share_pct"] = (100 * c.max() / c.sum()).reindex(t.index)

    e = t[t.rank_eligible]
    t["flag_high_volume_low_revenue"] = t.rank_eligible & (t.units >= e.units.quantile(.8)) & (t.net.round(3) < e.net.round(3).median())
    t["flag_large_decline"] = (t.trend == "declining") & t.sustained & (t.net_Y1.round(3) >= e.net_Y1.round(3).quantile(.8))
    t["flag_one_customer"] = t.rank_eligible & (t.top_customer_share_pct > 50)
    t["flag_high_credit"] = t.rank_eligible & (t.credit_ratio_pct.round(6) >= 10) & (t.credit_value.round(3) >= 500)
    return t

def intelligence_all(m):
    return pd.concat({k: intelligence(f(m)) for k, f in scenarios().items()}, names=["scenario", "stock_code"])

def monthly(m):
    t = _agg(m, "month")
    t["active_products"] = m[m.is_merch_sale].groupby("month").stock_code.nunique()
    return t[["gross", "credit_value", "net", "units", "orders", "active_products"]]

def top_monthly(m, codes):
    k = m[m.stock_code.isin(codes)]
    return _agg(k, ["stock_code", "month"])[["gross", "credit_value", "net", "units"]]
