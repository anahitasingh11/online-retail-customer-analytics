"""Phase 7 geographic market intelligence. SQL equivalents: sql/geographic_analysis.sql.
Country is the one recorded on the transaction. Periods and merchandise definitions as in src/products.py."""
import numpy as np
import pandas as pd
import products as pr

NON_SPECIFIC = ["Unspecified", "European Community"]
RANK_MIN = {"sale_lines": 100, "customers": 10}
TREND_MIN = {"orders": 20, "customers": 5}
MEANINGFUL_SHARE, GROWTH_PCT = 1.0, 10.0

def group_of(country):
    return np.select([country == "United Kingdom", country.isin(NON_SPECIFIC)], ["UK", "Non-specific"], "International")

def orders(k, keys):
    return k[k.is_merch_sale].groupby(keys + ["Invoice"]).agg(value=("line_value", "sum"), lines=("line_value", "size"),
                                                           units=("Quantity", "sum"))

def area_periods(m, key="Country"):
    """One row per area and period. Customer shares use identified customers with positive net revenue."""
    k = pr.with_periods(m)
    keys = [key, "period"]
    t = pr._agg(k, keys).drop(columns="months")
    o = orders(k, keys).groupby(level=[0, 1])
    t["aov"] = t.gross / t.orders.where(t.orders > 0)
    t["median_order_value"] = o.value.median()
    t["lines_per_order"], t["units_per_order"] = o.lines.mean(), o.units.mean()
    t["net_share_pct"] = 100 * t.net / t.net.groupby(level="period").transform("sum")
    idn = k[k.customer_id.notna()]
    t["identified_net"] = idn.groupby(keys).line_value.sum().reindex(t.index, fill_value=0)
    t["identified_share_pct"] = 100 * t.identified_net / t.net.where(t.net > 0)
    c = idn.groupby(keys + ["customer_id"]).line_value.sum().round(3)
    c = c[c > 0].reset_index(name="v").sort_values(keys + ["v", "customer_id"], ascending=[True, True, False, True])
    total = c.groupby(keys).v.transform("sum")
    c["share"] = c.v / total
    c["n"] = c.groupby(keys).cumcount() + 1
    t["top1_share_pct"] = 100 * c[c.n == 1].set_index(keys).share
    t["top5_share_pct"] = 100 * c[c.n <= 5].groupby(keys).share.sum()
    t["hhi"] = c.assign(sq=c.share ** 2).groupby(keys).sq.sum() * 10000
    return t

def largest_customers(m, by_year=False):
    """The largest identified customer of each country by net revenue (ties: lowest ID)."""
    keys = ["Country", "year"] if by_year else ["Country"]
    c = m.dropna(subset=["customer_id"]).groupby(keys + ["customer_id"]).line_value.sum().round(3).reset_index(name="v")
    c = c[c.v > 0].sort_values(keys + ["v", "customer_id"], ascending=[True] * len(keys) + [False, True])
    return c.drop_duplicates(keys)[keys + ["customer_id", "v"]]

def growth_without_largest(m, by_year=False):
    big = largest_customers(m, by_year)
    keys = [c for c in big.columns if c != "v"]
    mark = m.merge(big[keys].assign(big=True), on=keys, how="left")
    rest = mark[mark.big.isna()]
    net = rest.pivot_table(index="Country", columns="year", values="line_value", aggfunc="sum", fill_value=0)
    return net.reindex(columns=["Y1", "Y2"], fill_value=0)

def intelligence(m):
    ap = area_periods(m)
    t = ap.xs("Y1+Y2", level="period")[["gross", "credit_value", "net", "units", "sale_lines", "orders", "customers",
                                         "identified_share_pct", "top1_share_pct", "top5_share_pct", "hhi"]].copy()
    for y in ["Y1", "Y2"]:
        x = ap.xs(y, level="period")
        for c in ["net", "orders", "customers", "net_share_pct", "aov", "median_order_value", "top1_share_pct"]:
            t[f"{c}_{y}"] = x[c].reindex(t.index)
        for c in ["net", "orders", "customers", "net_share_pct"]:
            t[f"{c}_{y}"] = t[f"{c}_{y}"].fillna(0)
    t["specific"] = ~t.index.isin(NON_SPECIFIC)
    t["rank_eligible"] = t.specific & (t.sale_lines >= RANK_MIN["sale_lines"]) & (t.customers >= RANK_MIN["customers"])
    t["trend_eligible"] = (t.rank_eligible & (t.orders_Y1 >= TREND_MIN["orders"]) & (t.orders_Y2 >= TREND_MIN["orders"])
                           & (t.customers_Y1 >= TREND_MIN["customers"]) & (t.customers_Y2 >= TREND_MIN["customers"])
                           & (t.net_Y1.round(3) > 0))
    t["net_change_pct"] = 100 * (t.net_Y2 - t.net_Y1) / t.net_Y1.where(t.net_Y1.round(3) > 0)
    for suffix, by_year in [("", False), ("_by_year", True)]:
        w = growth_without_largest(m, by_year).reindex(t.index, fill_value=0)
        t[f"net_Y1_without_largest{suffix}"], t[f"net_Y2_without_largest{suffix}"] = w.Y1, w.Y2
        t[f"change_without_largest_pct{suffix}"] = 100 * (w.Y2 - w.Y1) / w.Y1.where(w.Y1.round(3) > 0)
    t["meaningful"] = t.specific & (t.net_share_pct_Y2.round(6) >= MEANINGFUL_SHARE)
    growth = t.trend_eligible & (t.net_change_pct.round(6) >= GROWTH_PCT) & (t.customers_Y2 >= t.customers_Y1)
    t["growth_signal"] = growth & (t.change_without_largest_pct.round(6) > 0)
    t["growth_signal_by_year_removal"] = growth & (t.change_without_largest_pct_by_year.round(6) > 0)
    t["worth_investigating"] = t.meaningful & t.growth_signal
    return t

def intelligence_all(m):
    return pd.concat({k: intelligence(f(m)) for k, f in pr.scenarios().items()}, names=["scenario", "Country"])

def area_monthly(m, key="Country"):
    return pr._agg(m, [key, "month"])[["gross", "credit_value", "net", "units", "orders"]]

def quarterly(m):
    k = m.assign(quarter="Q" + ((m.InvoiceDate.dt.month % 12) // 3 + 1).astype(str))
    return pr._agg(k, ["Country", "year", "quarter"])[["gross", "credit_value", "net", "orders"]]

def uk_vs_international(m):
    return area_periods(m.assign(grp=group_of(m.Country)), "grp")

def product_mix(m, tops=(20, 50, 100)):
    """How far UK and international best sellers (by net revenue) overlap."""
    k = m.assign(grp=group_of(m.Country))
    v = k.groupby(["grp", "stock_code"]).line_value.sum().round(3).reset_index()
    v = v.sort_values(["grp", "line_value", "stock_code"], ascending=[True, False, True])
    uk, intl = v[v.grp == "UK"], v[v.grp == "International"]
    total = intl.line_value.sum()
    out = {}
    for n in tops:
        a, b = set(uk.stock_code.head(n)), set(intl.stock_code.head(n))
        out[n] = {"products_in_both_top_lists": len(a & b),
                  "international_net_from_uk_top_pct": 100 * intl[intl.stock_code.isin(a)].line_value.sum() / total,
                  "international_net_from_own_top_pct": 100 * intl.head(n).line_value.sum() / total}
    return pd.DataFrame(out).T

def median_order_difference(m, n=2000, seed=42):
    """International minus UK median order value, Y1+Y2, with an interval from resampling whole customers. Python only."""
    k = m[m.is_merch_sale]
    o = k.groupby("Invoice").agg(v=("line_value", "sum"), c=("customer_id", "first"), country=("Country", "first"))
    o["grp"] = group_of(o.country)
    o = o[o.grp != "Non-specific"]
    codes, uniq = pd.factorize(o.c.astype("string").fillna("inv" + o.index.to_series().astype(str)))
    order = np.argsort(o.v.to_numpy())
    v, code, intl = o.v.to_numpy()[order], codes[order], (o.grp == "International").to_numpy()[order]
    def wmedian(w, mask):
        cum = np.cumsum(w[mask])
        return v[mask][np.searchsorted(cum, cum[-1] / 2)]
    rng, d = np.random.default_rng(seed), []
    for _ in range(n):
        w = np.bincount(rng.integers(0, len(uniq), len(uniq)), minlength=len(uniq))[code]
        d.append(wmedian(w, intl) - wmedian(w, ~intl))
    med = o.groupby("grp").v.median()
    return med, med["International"] - med["UK"], np.percentile(d, [2.5, 97.5])
