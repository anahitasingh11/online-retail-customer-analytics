"""Phase 8 statistical analysis, as approved in reports/phase8_plan.md. SQL inputs: sql/statistical_analysis.sql.

Y1 = Dec 2009 to Nov 2010, Y2 = Dec 2010 to Nov 2011. December 2011 is excluded, except as follow-up time in A4.
Cleaning rules, merchandise definitions and scenarios are those of earlier phases, imported unchanged.
Resampling never draws single transaction lines: the unit is a customer, or one invoice without a CustomerID.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import customers as cu
import geography as ge
import products as pr

SEED, SECOND_SEED, DRAWS = 42, 2027, 5000
THRESHOLD = {"spend_pct": 10.0, "repeat_pts": 5.0, "rank_corr": 0.3, "change_pct": 10.0}
END_FOLLOW_UP = pd.Timestamp("2011-12-09")
SCENARIOS = ["all", "excl_two_orders", "excl_repeated_lines"]


def label(low, high, threshold):
    """The four labels of the plan's section 3."""
    if low > threshold or high < -threshold:
        return "clear and material"
    if -threshold < low and high < threshold:
        return "clear but small" if (low > 0 or high < 0) else "no detectable material difference"
    return "uncertain"


def interval(draws):
    d = np.asarray(draws, float)
    return tuple(np.percentile(d[~np.isnan(d)], [2.5, 97.5]))


def apply(lines, scenario):
    return pr.scenarios()[scenario](lines)


# ---- customer-year inputs (A1, A3, O2) -----------------------------------------------------
def customer_years(m):
    """One row per identified customer with any merchandise line in Y1 or Y2."""
    k = m[m.customer_id.notna()]
    net = k.pivot_table(index="customer_id", columns="year", values="line_value", aggfunc="sum", fill_value=0)
    t = pd.DataFrame(index=net.index)
    orders = k[k.is_merch_sale].groupby(["customer_id", "year", "Invoice"]).line_value.sum()
    g = orders.groupby(level=["customer_id", "year"])
    for name, x in [("orders", g.size()), ("gross", g.sum()), ("median_order", g.median())]:
        w = x.unstack("year")
        for n, y in [(1, "Y1"), (2, "Y2")]:
            t[f"{name}{n}"] = w[y].reindex(t.index) if y in w else np.nan
    for n, y in [(1, "Y1"), (2, "Y2")]:
        t[f"net{n}"] = (net[y] if y in net else 0.0)
        t[f"net{n}"] = t[f"net{n}"].astype(float).round(3)
        t[f"orders{n}"] = t[f"orders{n}"].fillna(0).astype("int64")
        t[f"gross{n}"] = t[f"gross{n}"].fillna(0).round(3)
        t[f"buyer{n}"] = t[f"orders{n}"] > 0
    t.index = t.index.astype("int64")
    return t[["buyer1", "buyer2", "net1", "net2", "orders1", "orders2", "gross1", "gross2", "median_order1", "median_order2"]]


# ---- A1: customer spending changes ---------------------------------------------------------
CASES = ["Y1>0, Y2>0", "Y1>0, Y2=0", "Y1>0, Y2<0", "Y1<=0"]


def a1_table(cy):
    """All Y1 buyers (primary population). `continuing` marks the secondary population."""
    t = cy[cy.buyer1].copy()
    t["continuing"] = t.buyer2
    t["diff"] = (t.net2 - t.net1).round(3)
    pos = t.net1 > 0
    t["pct"] = (100 * t["diff"] / t.net1).where(pos)
    both = pos & (t.net2 > 0)
    t["log_ratio"] = np.log(t.net2.where(both) / t.net1.where(both))
    t["case"] = np.select([~pos, t.net2 > 0, t.net2 == 0], ["Y1<=0", "Y1>0, Y2>0", "Y1>0, Y2=0"], "Y1>0, Y2<0")
    t["direction"] = np.select([t["diff"] > 0, t["diff"] < 0], ["more", "less"], "same")
    return t


def a1_populations(t):
    return {"all Y1 buyers": t, "continuing buyers": t[t.continuing]}


def _boot_a1(x, seed, draws):
    d, p, less = x["diff"].to_numpy(), x.pct.to_numpy(), (x["diff"] < 0).to_numpy()
    rng, out = np.random.default_rng(seed), np.empty((draws, 3))
    for i in range(draws):
        j = rng.integers(0, len(d), len(d))
        q = p[j]
        out[i] = np.median(d[j]), np.median(q[~np.isnan(q)]), 100 * less[j].mean()
    return out


def a1_summary(x, seed=SEED, draws=DRAWS):
    less, more = int((x["diff"] < 0).sum()), int((x["diff"] > 0).sum())
    b = _boot_a1(x, seed, draws)
    mover = x["diff"].abs().sort_values(ascending=False, kind="stable")
    total = x["diff"].sum()
    r = {"customers": len(x), "customers_y1_positive": int(x.pct.notna().sum()),
         "spent_less": less, "spent_more": more, "same": len(x) - less - more,
         "median_change_gbp": x["diff"].median(), "median_change_gbp_low": interval(b[:, 0])[0],
         "median_change_gbp_high": interval(b[:, 0])[1],
         "median_change_pct": x.pct.median(), "median_change_pct_low": interval(b[:, 1])[0],
         "median_change_pct_high": interval(b[:, 1])[1],
         "share_spent_less_pct": 100 * less / len(x), "share_low": interval(b[:, 2])[0], "share_high": interval(b[:, 2])[1],
         "sign_test_p": stats.binomtest(less, less + more, 0.5).pvalue,
         "median_log_ratio_both_positive": x.log_ratio.median(), "both_positive": int(x.log_ratio.notna().sum()),
         "total_net_y1": x.net1.sum(), "total_net_y2": x.net2.sum(), "total_change": total,
         "total_change_without_10_movers": total - x["diff"].reindex(mover.index[:10]).sum(),
         "total_change_without_1pct_movers": total - x["diff"].reindex(mover.index[:int(np.ceil(len(x) / 100))]).sum(),
         "median_orders_y1": x.orders1.median(), "median_orders_y2": x.orders2.median(),
         "median_order_value_y1": x.median_order1.median(), "median_order_value_y2": x.median_order2.median()}
    r["label"] = label(r["median_change_pct_low"], r["median_change_pct_high"], THRESHOLD["spend_pct"])
    return r


def a1_cases(t):
    rows = []
    for name, x in a1_populations(t).items():
        g = x.groupby("case")
        c = pd.DataFrame({"customers": g.size(), "y1_net": g.net1.sum(), "y2_net": g.net2.sum()}).reindex(CASES, fill_value=0)
        rows.append(c.assign(population=name))
    return pd.concat(rows).rename_axis("case").reset_index().set_index(["population", "case"])


# ---- A2: robustness ------------------------------------------------------------------------
A2_SCENARIOS = ["all", "excl_two_orders", "excl_repeated_lines", "excl_top10_customers", "identified_only"]
A2_MEASURES = ["net_growth_pct", "order_change_pct", "aov_change_pct", "identified_net_change_pct",
               "international_growth_pct", "top1pct_share_y2_pct"]


def top10_customers(m):
    """One ranking on combined Y1+Y2 net merchandise spend; ties by lowest ID."""
    v = m[m.customer_id.notna()].groupby("customer_id").line_value.sum().round(3).reset_index()
    return [int(i) for i in v.sort_values(["line_value", "customer_id"], ascending=[False, True]).customer_id.head(10)]


def a2_lines(m, scenario, top):
    if scenario == "excl_top10_customers":
        return m[~m.customer_id.isin(top).fillna(False)]
    if scenario == "identified_only":
        return m[m.customer_id.notna()]
    return apply(m, scenario)


def unit_ids(k):
    """'c<id>' for identified customers, 'i<invoice>' for each invoice without a CustomerID."""
    return pd.Series(np.where(k.customer_id.notna(), "c" + k.customer_id.astype("string"),
                              "i" + k.Invoice.astype(str)), index=k.index)


def a2_units(k):
    k = k.assign(unit=unit_ids(k), intl=ge.group_of(k.Country) == "International")
    t = pd.DataFrame(index=pd.Index(sorted(k.unit.unique()), name="unit"))
    t["identified"] = t.index.str.startswith("c")
    for n, y in [(1, "Y1"), (2, "Y2")]:
        x = k[k.year == y]
        s = x[x.is_merch_sale]
        t[f"net{n}"] = x.groupby("unit").line_value.sum()
        t[f"gross{n}"] = s.groupby("unit").line_value.sum()
        t[f"orders{n}"] = s.groupby("unit").Invoice.nunique()
        t[f"intl_net{n}"] = x[x.intl].groupby("unit").line_value.sum()
        t[f"lines{n}"] = x.groupby("unit").size()
    return t.fillna({c: 0 for c in t.columns if c != "identified"})


def _a2_point(u, w, rank):
    """Six measures from unit totals and unit weights. `rank` = (order, values) of identified units with Y2 lines."""
    s = {c: float(w @ u[c]) for c in u}
    pct = lambda a, b: 100 * (b / a - 1) if a > 0 else np.nan
    order, v = rank
    ww = w[order]
    k = int(ww.sum()) // 100
    before = np.cumsum(ww) - ww
    share = 100 * float(v @ np.clip(k - before, 0, ww)) / float(v @ ww)
    return [pct(s["net1"], s["net2"]), pct(s["orders1"], s["orders2"]),
            pct(s["gross1"] / s["orders1"], s["gross2"] / s["orders2"]),
            pct(s["id_net1"], s["id_net2"]), pct(s["intl_net1"], s["intl_net2"]), share]


def a2(m, seed=SEED, draws=DRAWS):
    top, rows = top10_customers(m), []
    for scenario in A2_SCENARIOS:
        t = a2_units(a2_lines(m, scenario, top))
        u = {c: t[c].to_numpy(float) for c in ["net1", "net2", "gross1", "gross2", "orders1", "orders2", "intl_net1", "intl_net2"]}
        u["id_net1"], u["id_net2"] = u["net1"] * t.identified.to_numpy(), u["net2"] * t.identified.to_numpy()
        i = np.flatnonzero((t.identified & (t.lines2 > 0)).to_numpy())
        order = i[np.argsort(-u["net2"][i], kind="stable")]
        rank = (order, u["net2"][order])
        n = len(t)
        point = _a2_point(u, np.ones(n), rank)
        rng, b = np.random.default_rng(seed), np.empty((draws, len(A2_MEASURES)))
        for d in range(draws):
            b[d] = _a2_point(u, np.bincount(rng.integers(0, n, n), minlength=n).astype(float), rank)
        for j, measure in enumerate(A2_MEASURES):
            # identified-only cannot differ from "all" for the two identified measures
            if scenario == "identified_only" and measure in ("identified_net_change_pct", "top1pct_share_y2_pct"):
                continue
            low, high = interval(b[:, j])
            is_change = measure != "top1pct_share_y2_pct"
            rows.append({"scenario": scenario, "measure": measure, "units": n, "estimate": point[j], "low": low, "high": high,
                         "label": label(low, high, THRESHOLD["change_pct"]) if is_change else ""})
    return pd.DataFrame(rows), top


def a2_conclusions(t):
    rows = []
    for measure, g in t[t.label != ""].groupby("measure", sort=False):
        direction, labels = np.sign(g.estimate).unique(), g.label.unique()
        rows.append({"measure": measure, "scenarios": len(g), "lowest": g.estimate.min(), "highest": g.estimate.max(),
                     "labels": "; ".join(labels),
                     "status": "robust" if len(direction) == 1 and len(labels) == 1 else "conditional"})
    return pd.DataFrame(rows).set_index("measure")


# ---- A3: spending variation ----------------------------------------------------------------
def a3_table(cy):
    t = cy[cy.buyer2]
    return pd.DataFrame({"orders": t.orders2, "gross": t.gross2, "mean_order": t.gross2 / t.orders2,
                         "median_order": t.median_order2, "net": t.net2})


def variance_shares(orders, mean_order):
    """Shares of var(log gross) = var(log F) + var(log A) + 2 cov, with the covariance split equally."""
    c = np.cov(np.log(orders), np.log(mean_order))
    total = c.sum()
    return (c[0, 0] + c[0, 1]) / total, (c[1, 1] + c[0, 1]) / total


def a3_summary(t, seed=SEED, draws=DRAWS):
    f, a, med = t.orders.to_numpy(float), t.mean_order.to_numpy(float), t.median_order.to_numpy(float)
    rng, b = np.random.default_rng(seed), np.empty((draws, 2))
    for d in range(draws):
        j = rng.integers(0, len(t), len(t))
        b[d] = variance_shares(f[j], a[j])[0], stats.spearmanr(f[j], med[j]).statistic
    freq, size = variance_shares(f, a)
    rho = stats.spearmanr(f, med)
    r = {"buyers": len(t), "buyers_net_zero_or_less": int((t.net <= 0).sum()),
         "frequency_share_pct": 100 * freq, "frequency_low": 100 * interval(b[:, 0])[0], "frequency_high": 100 * interval(b[:, 0])[1],
         "size_share_pct": 100 * size, "size_low": 100 * (1 - interval(b[:, 0])[1]), "size_high": 100 * (1 - interval(b[:, 0])[0]),
         "spearman": rho.statistic, "spearman_low": interval(b[:, 1])[0], "spearman_high": interval(b[:, 1])[1],
         "spearman_p": rho.pvalue}
    r["label"] = label(r["spearman_low"], r["spearman_high"], THRESHOLD["rank_corr"])
    return r


def a3_binned(t):
    """Median of customers' median order values by order-count band (monotonicity check)."""
    band = pd.cut(t.orders, [0, 1, 2, 3, 4, 6, 9, 14, 24, np.inf],
                  labels=["1", "2", "3", "4", "5-6", "7-9", "10-14", "15-24", "25+"])
    g = t.groupby(band, observed=True)
    return pd.DataFrame({"buyers": g.size(), "median_order": g.median_order.median()})


# ---- A4: repeat purchase -------------------------------------------------------------------
def a4_table(lines):
    """One row per customer first observed from January 2010. `lines` = customers.lines(p), scenario applied."""
    s = lines[lines.is_merch_sale]
    cf = cu.customer_first(lines)
    cf = cf[cf.cohort > pd.Period("2009-12", "M")].copy()
    first = s.merge(cf.first_day.rename("first_day"), left_on="customer_id", right_index=True)
    first = first[first.day == first.first_day].sort_values(["customer_id", "InvoiceDate", "Invoice"])
    country = first.drop_duplicates("customer_id").set_index("customer_id").Country
    cf["country"] = country.astype(str)
    cf["group"] = ge.group_of(cf.country)
    cf["cohort"] = cf.cohort.astype(str)
    return cf[["first_day", "cohort", "country", "group", "repeated", "duration", "follow_up_days"]]


def logrank(duration, event, group, strata=None):
    """Two-group log-rank test, optionally stratified. `group` is boolean. Returns observed, expected, variance, chi2, p."""
    duration, event, group = np.asarray(duration), np.asarray(event, bool), np.asarray(group, bool)
    strata = np.zeros(len(duration)) if strata is None else np.asarray(strata)
    obs = exp = var = 0.0
    for s in np.unique(strata):
        k = strata == s
        for t in np.unique(duration[k & event]):
            risk = k & (duration >= t)
            n, n1 = risk.sum(), (risk & group).sum()
            dead = k & event & (duration == t)
            d = dead.sum()
            obs += (dead & group).sum()
            exp += n1 * d / n
            if n > 1:
                var += n1 * (n - n1) * d * (n - d) / (n * n * (n - 1))
    chi2 = (obs - exp) ** 2 / var
    return {"observed": obs, "expected": exp, "variance": var, "chi2": chi2, "p": stats.chi2.sf(chi2, 1)}


def _rates(w, cell, hit, months):
    """cell = month*2 + international. Returns crude difference and month-standardised difference (points)."""
    n = np.bincount(cell, w, 2 * months).reshape(months, 2)
    h = np.bincount(cell, w * hit, 2 * months).reshape(months, 2)
    crude = 100 * (h[:, 1].sum() / n[:, 1].sum() - h[:, 0].sum() / n[:, 0].sum())
    ok = (n > 0).all(1)
    d = h[ok, 1] / n[ok, 1] - h[ok, 0] / n[ok, 0]
    return crude, 100 * float((d * n[ok, 1]).sum() / n[ok, 1].sum())


def a4_summary(t, seed=SEED, draws=DRAWS):
    k = t[t.group.isin(["UK", "International"])]
    e = k[k.follow_up_days >= 90]
    month, names = pd.factorize(e.cohort, sort=True)
    intl = (e.group == "International").to_numpy()
    cell, hit = month * 2 + intl, (e.repeated & (e.duration <= 90)).to_numpy(float)
    crude, std = _rates(np.ones(len(e)), cell, hit, len(names))
    rng, b = np.random.default_rng(seed), np.empty((draws, 2))
    for d in range(draws):
        b[d] = _rates(np.bincount(rng.integers(0, len(e), len(e)), minlength=len(e)).astype(float), cell, hit, len(names))
    g = k.group == "International"
    plain, strat = logrank(k.duration, k.repeated, g), logrank(k.duration, k.repeated, g, k.cohort)
    mix = pd.crosstab(e.cohort, e.group)
    r = {"uk_customers": int((~g).sum()), "international_customers": int(g.sum()),
         "non_specific_excluded": int(len(t) - len(k)), "zero_follow_up": int((k.follow_up_days == 0).sum()),
         "uk_90day_n": int((~intl).sum()), "international_90day_n": int(intl.sum()),
         "uk_90day_pct": 100 * hit[~intl].mean(), "international_90day_pct": 100 * hit[intl].mean(),
         "crude_diff_pts": crude, "crude_low": interval(b[:, 0])[0], "crude_high": interval(b[:, 0])[1],
         "standardised_diff_pts": std, "standardised_low": interval(b[:, 1])[0], "standardised_high": interval(b[:, 1])[1],
         "months_left_out": int((mix.reindex(columns=["UK", "International"], fill_value=0) == 0).any(axis=1).sum()),
         "logrank_chi2": plain["chi2"], "logrank_p": plain["p"], "stratified_chi2": strat["chi2"], "stratified_p": strat["p"],
         "stratified_observed_international": strat["observed"], "stratified_expected_international": strat["expected"]}
    r["label"] = label(r["standardised_low"], r["standardised_high"], THRESHOLD["repeat_pts"])
    return r


def a4_curves(t):
    return {g: cu.kaplan_meier(t[t.group == g]) for g in ["UK", "International"]}


# ---- A5: country change intervals ----------------------------------------------------------
def a5_countries(m):
    t = ge.intelligence(m)
    return sorted(t.index[t.trend_eligible].astype(str))


def a5_units(m, countries):
    k = m[m.Country.isin(countries)]
    k = k.assign(unit=unit_ids(k), Country=k.Country.astype(str))
    t = k.pivot_table(index=["Country", "unit"], columns="year", values="line_value", aggfunc="sum", fill_value=0)
    t = t.reindex(columns=["Y1", "Y2"], fill_value=0).round(3)
    t.columns = ["net1", "net2"]
    return t


def a5(m, countries, seed=SEED, draws=DRAWS):
    units, info, rows, dist = a5_units(m, countries), ge.intelligence(m), [], {}
    for c in countries:
        u = units.loc[c]
        a, b = u.net1.to_numpy(), u.net2.to_numpy()
        n = len(u)
        rng, d = np.random.default_rng(seed), np.full(draws, np.nan)
        for i in range(draws):
            w = np.bincount(rng.integers(0, n, n), minlength=n)
            y1 = w @ a
            if y1 > 0:
                d[i] = 100 * (w @ b / y1 - 1)
        ident = u.index.str.startswith("c")
        loo_y1, loo_y2 = a.sum() - a[ident], b.sum() - b[ident]
        loo = 100 * (loo_y2[loo_y1 > 0] / loo_y1[loo_y1 > 0] - 1)
        low, high = interval(d)
        x = info.loc[c]
        why = []
        if min(x.customers_Y1, x.customers_Y2) < 30:
            why.append("under 30 identified customers in a year")
        if x.top1_share_pct > 50:
            why.append("one customer over 50%")
        rows.append({"country": c, "units": n, "customers_y1": int(x.customers_Y1), "customers_y2": int(x.customers_Y2),
                     "top_customer_share_pct": x.top1_share_pct, "net_y1": a.sum(), "net_y2": b.sum(),
                     "change_pct": 100 * (b.sum() / a.sum() - 1), "low": low, "high": high,
                     "leave_one_out_low": loo.min(), "leave_one_out_high": loo.max(),
                     "draws_y1_not_positive": int(np.isnan(d).sum()), "reliable": not why, "why_unreliable": "; ".join(why),
                     "label": label(low, high, THRESHOLD["change_pct"])})
        dist[c] = d
    return pd.DataFrame(rows).set_index("country"), dist


# ---- O2: spend-decile transitions ----------------------------------------------------------
def deciles(cy):
    """Decile of net spend among each year's buyers: 1 = top 10%; ties by lowest ID."""
    out = {}
    for n in (1, 2):
        x = cy[cy[f"buyer{n}"]][[f"net{n}"]].rename_axis("customer_id").reset_index()
        x = x.sort_values([f"net{n}", "customer_id"], ascending=[False, True])
        rank = np.arange(1, len(x) + 1)
        out[n] = pd.Series((10 * rank + len(x) - 1) // len(x), index=x.customer_id.to_numpy())
    t = pd.DataFrame({"decile1": out[1], "decile2": out[2]}).astype("Int64")
    return t.sort_index().rename_axis("customer_id")


def o2(cy):
    t = deciles(cy)
    cols = list(range(1, 11)) + ["no Y2 purchase"]
    y1 = t[t.decile1.notna()]
    m = pd.crosstab(y1.decile1.astype(int), y1.decile2.astype("object").fillna("no Y2 purchase"))
    m = m.reindex(index=range(1, 11), columns=cols, fill_value=0)
    entrants = t[t.decile1.isna()].decile2.astype(int).value_counts().reindex(range(1, 11), fill_value=0)
    m.loc["not a Y1 buyer"] = list(entrants) + [0]
    top = y1[y1.decile1 == 1]
    stay, still = int((top.decile2 == 1).sum()), int(top.decile2.notna().sum())
    low, high = cu.wilson(stay, len(top))
    both = cy[cy.buyer1 & cy.buyer2]
    r = {"y1_top_decile": len(top), "still_top_decile": stay, "retained_pct": 100 * stay / len(top),
         "retained_low": 100 * low, "retained_high": 100 * high, "still_buying_pct": 100 * still / len(top),
         "continuing_buyers": len(both), "rank_correlation_continuing": stats.spearmanr(both.net1, both.net2).statistic,
         "zero_or_negative_net_y1": int((cy[cy.buyer1].net1 <= 0).sum()),
         "zero_or_negative_net_y2": int((cy[cy.buyer2].net2 <= 0).sum())}
    return r, m.rename_axis("y1_decile")


# ---- everything ----------------------------------------------------------------------------
def run_all(p, seed=SEED, draws=DRAWS):
    m = pr.prepare(p)
    lines = cu.lines(p)
    out = {"m": m}
    cy = {s: customer_years(apply(m, s)) for s in SCENARIOS}
    out["customer_years"] = cy
    out["a1_table"] = a1_table(cy["all"])
    out["a1"] = pd.DataFrame([{"scenario": s, "population": name, **a1_summary(x, seed, draws)}
                              for s in SCENARIOS for name, x in a1_populations(a1_table(cy[s])).items()]
                             ).set_index(["scenario", "population"])
    cont = out["a1_table"][out["a1_table"].continuing]
    out["a1_wilcoxon_p"] = stats.wilcoxon(cont["diff"]).pvalue
    out["a2"], out["top10"] = a2(m, seed, draws)
    out["a2_conclusions"] = a2_conclusions(out["a2"])
    out["a3"] = pd.DataFrame({s: a3_summary(a3_table(cy[s]), seed, draws) for s in SCENARIOS}).T.rename_axis("scenario")
    a4t = {s: a4_table(apply(lines, s)) for s in SCENARIOS}
    out["a4_table"] = a4t["all"]
    out["a4"] = pd.DataFrame({s: a4_summary(a4t[s], seed, draws) for s in SCENARIOS}).T.rename_axis("scenario")
    countries = a5_countries(m)
    parts, dist = {}, None
    for s in SCENARIOS:
        parts[s], d = a5(apply(m, s), countries, seed, draws)
        dist = d if s == "all" else dist
    out["a5"], out["a5_dist"] = pd.concat(parts, names=["scenario", "country"]), dist
    o = {s: o2(cy[s]) for s in SCENARIOS}
    out["o2"] = pd.DataFrame({s: v[0] for s, v in o.items()}).T.rename_axis("scenario")
    out["o2_matrix"] = pd.concat({s: v[1] for s, v in o.items()}, names=["scenario"])
    out["primary"] = primary_tests(out)
    out["results"] = results_table(out)
    return out


def primary_tests(out):
    """The plan's three primary tests, adjusted together by Benjamini-Hochberg."""
    t = pd.DataFrame([("A1", "sign test, all Y1 buyers", out["a1"].loc[("all", "all Y1 buyers"), "sign_test_p"]),
                      ("A3", "Spearman correlation, order count and median order value", out["a3"].loc["all", "spearman_p"]),
                      ("A4", "log-rank stratified by first-purchase month", out["a4"].loc["all", "stratified_p"])],
                     columns=["analysis", "test", "p_value"]).set_index("analysis")
    t["p_adjusted"] = stats.false_discovery_control(t.p_value.astype(float).to_numpy(), method="bh")
    return t


def results_table(out):
    rows = []
    def add(analysis, scenario, population, measure, n, est, low=np.nan, high=np.nan, role="descriptive", p=np.nan, lab=""):
        adj = out["primary"].p_adjusted[analysis] if role == "primary" else np.nan
        rows.append({"analysis": analysis, "scenario": scenario, "population": population, "measure": measure, "n": n,
                     "estimate": est, "low": low, "high": high, "role": role, "p_value": p, "p_adjusted": adj, "label": lab})
    for (s, pop), r in out["a1"].iterrows():
        role = ("primary" if pop == "all Y1 buyers" else "secondary") if s == "all" else "sensitivity"
        add("A1", s, pop, "median change, %", r.customers_y1_positive, r.median_change_pct, r.median_change_pct_low,
            r.median_change_pct_high, role, r.sign_test_p, r.label)
        add("A1", s, pop, "median change, GBP", r.customers, r.median_change_gbp, r.median_change_gbp_low, r.median_change_gbp_high)
        add("A1", s, pop, "share who spent less, %", r.customers, r.share_spent_less_pct, r.share_low, r.share_high)
    add("A1", "all", "continuing buyers", "Wilcoxon signed-rank (secondary check)", int(out["a1_table"].continuing.sum()),
        np.nan, role="secondary", p=out["a1_wilcoxon_p"])
    for r in out["a2"].itertuples():
        add("A2", r.scenario, "resampling units", r.measure, r.units, r.estimate, r.low, r.high, lab=r.label)
    for s, r in out["a3"].iterrows():
        role = "primary" if s == "all" else "sensitivity"
        add("A3", s, "Y2 buyers", "rank correlation, orders and median order value", r.buyers, r.spearman,
            r.spearman_low, r.spearman_high, role, r.spearman_p, r.label)
        add("A3", s, "Y2 buyers", "frequency share of log spend variation, %", r.buyers, r.frequency_share_pct,
            r.frequency_low, r.frequency_high)
        add("A3", s, "Y2 buyers", "order-size share of log spend variation, %", r.buyers, r.size_share_pct, r.size_low, r.size_high)
    for s, r in out["a4"].iterrows():
        role = "primary" if s == "all" else "sensitivity"
        n = r.uk_90day_n + r.international_90day_n
        add("A4", s, "first observed from Jan 2010", "90-day repeat difference, month-standardised, points (intl - UK)", n,
            r.standardised_diff_pts, r.standardised_low, r.standardised_high, "main estimate" if s == "all" else role, lab=r.label)
        add("A4", s, "first observed from Jan 2010", "90-day repeat difference, unadjusted, points (intl - UK)", n,
            r.crude_diff_pts, r.crude_low, r.crude_high)
        add("A4", s, "first observed from Jan 2010", "stratified log-rank", r.uk_customers + r.international_customers,
            np.nan, role=role, p=r.stratified_p)
        add("A4", s, "first observed from Jan 2010", "unstratified log-rank", r.uk_customers + r.international_customers,
            np.nan, role="secondary", p=r.logrank_p)
    for (s, c), r in out["a5"].iterrows():
        add("A5", s, c, "net revenue change, %" + ("" if r.reliable else " (interval unreliable)"), r.units, r.change_pct,
            r.low, r.high, lab=r.label)
    for s, r in out["o2"].iterrows():
        add("O2", s, "Y1 top decile", "still top decile in Y2, %", r.y1_top_decile, r.retained_pct, r.retained_low, r.retained_high)
        add("O2", s, "continuing buyers", "rank correlation of spend", r.continuing_buyers, r.rank_correlation_continuing)
    return pd.DataFrame(rows)


def control_totals(p, out):
    """Plan section 8. Returns rows (check, expected, got, ok)."""
    m, cy, t = out["m"], out["customer_years"]["all"], out["a1_table"]
    ident = m[m.customer_id.notna()].groupby("year").line_value.sum()
    cont = t[t.continuing]
    totals = m.groupby("year").line_value.sum()
    orders = m[m.is_merch_sale].groupby("year").Invoice.nunique()
    point = out["a2"][out["a2"].scenario == "all"].set_index("measure").estimate
    checks = [("identified net Y1", 8125231, ident.Y1, 1), ("identified net Y2", 7947544, ident.Y2, 1),
              ("all Y1 buyers", 4239, len(t), 0), ("Y1 buyers net Y1", 8127045, t.net1.sum(), 1),
              ("Y1 buyers net Y2", 6540175, t.net2.sum(), 1), ("continuing buyers", 2708, len(cont), 0),
              ("continuing net Y1", 7103909, cont.net1.sum(), 1), ("continuing net Y2", 6544094, cont.net2.sum(), 1),
              ("Y1 buyers with no Y2 purchase", 1531, len(t) - len(cont), 0), ("Y2 buyers", 4293, int(cy.buyer2.sum()), 0),
              ("Phase 4 net Y1", 9188553, totals.Y1, 1), ("Phase 4 net Y2", 9351342, totals.Y2, 1),
              ("Phase 4 orders Y1", 19743, orders.Y1, 0), ("Phase 4 orders Y2", 18957, orders.Y2, 0),
              ("Phase 4 identified net change %", -2.2, point.identified_net_change_pct, 0.05),
              ("Phase 4 top 1% share Y2 %", 30.1, point.top1pct_share_y2_pct, 0.05),
              ("Phase 7 international growth %", 14.3, point.international_growth_pct, 0.05)]
    # A5 units must add back to the saved Phase 7 country totals
    saved = pd.read_csv(Path(__file__).resolve().parents[1] / "reports/country_intelligence.csv")
    saved = saved[saved.scenario == "all"].set_index("Country")
    a5 = out["a5"].loc["all"]
    gap = max((a5.net_y1 - saved.net_Y1.reindex(a5.index)).abs().max(), (a5.net_y2 - saved.net_Y2.reindex(a5.index)).abs().max())
    checks.append(("largest gap, A5 country totals against Phase 7 file", 0, gap, 0.005))
    return [(name, want, float(got), abs(float(got) - want) <= tol + 1e-9) for name, want, got, tol in checks]
