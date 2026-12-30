"""Phase 6: cancellations and credit notes. SQL equivalents: sql/cancellation_analysis.sql.

No field links a credit note to a sale, so every match here is INFERRED. Cancellations are not confirmed returns.
Phase 2 flags (cancel_evidence etc.) are read, never changed.
"""
from bisect import bisect_left
import numpy as np
import pandas as pd
import customers as cu

SNAPSHOT_HIST = pd.Timestamp("2010-12-10")
END = pd.Timestamp("2011-12-09 12:50")
WINDOWS = (1, 7, 30)
PRODUCT_MIN = {"sale_lines": 50, "customers": 20}
COUNTRY_MIN = {"sale_lines": 100, "customers": 10}

def prepare(p):
    m = p[p.is_merch_sale | p.is_merch_cancel].copy()
    m["customer_id"] = m.CustomerID.astype("Int64")
    d = m.InvoiceDate
    m["period"] = np.select([d < "2010-12-01", d < "2011-12-01"], ["Y1", "Y2"], "Dec 2011 (1-9)")
    return m

# ---- Quantity-safe matching ----------------------------------------------------------------
def match(m):
    """Allocate each merchandise credit line to earlier sale lines of the same customer, item and price.

    Pass 1 'exact_line': the Phase 2 rule (same quantity; latest unused earlier sale).
    Pass 2 'partial_same_price': remaining units, latest earlier sale first, limited to units still free on each sale.
    Whatever is left is written as an 'unmatched' row with a reason. No sale unit is ever used twice.
    Returns one audit table; for every credit line the quantities add up to the credited quantity.
    """
    order = ["InvoiceDate", "raw_row"]
    sales = m[m.is_merch_sale & m.customer_id.notna()].sort_values(order)
    cred = m[m.is_merch_cancel].sort_values(order)
    free, ts, price_pool, qty_pool, first_item = {}, {}, {}, {}, {}
    for s in sales.itertuples():
        free[s.raw_row], ts[s.raw_row] = s.Quantity, s.InvoiceDate
        key = (s.customer_id, s.stock_code, s.Price)
        price_pool.setdefault(key, []).append(s.raw_row)
        qty_pool.setdefault(key + (s.Quantity,), []).append(s.raw_row)
        first_item.setdefault((s.customer_id, s.stock_code), s.InvoiceDate)

    rows, left = [], {}
    def add(c, sale_row, qty, method, confidence, reason=None):
        matched = qty if sale_row is not None else 0
        rows.append((c.raw_row, sale_row, c.Quantity * -1, matched, qty - matched, round(matched * c.Price, 3),
                     round((qty - matched) * c.Price, 3), method, confidence, reason))

    for c in cred.itertuples():                                    # pass 1
        need = -c.Quantity
        left[c.raw_row] = need
        if pd.isna(c.customer_id):
            continue
        pool = qty_pool.get((c.customer_id, c.stock_code, c.Price, need), [])
        hit = next((i for i in range(len(pool) - 1, -1, -1) if ts[pool[i]] <= c.InvoiceDate), None)
        if hit is not None:
            sale = pool.pop(hit)
            free[sale] = 0
            left[c.raw_row] = 0
            add(c, sale, need, "exact_line", "high")

    for c in cred.itertuples():                                    # pass 2 and residuals
        need = left[c.raw_row]
        if not need:
            continue
        if pd.isna(c.customer_id):
            add(c, None, need, "unmatched", "none", "no_customer_id")
            continue
        key = (c.customer_id, c.stock_code, c.Price)
        for sale in reversed(price_pool.get(key, [])):
            if need and ts[sale] <= c.InvoiceDate and free[sale] > 0:
                take = min(need, free[sale])
                free[sale] -= take
                need -= take
                add(c, sale, take, "partial_same_price", "medium")
        if need:
            first = first_item.get((c.customer_id, c.stock_code))
            if first is None or first > c.InvoiceDate:
                reason = "no_earlier_purchase"
            elif not any(ts[s] <= c.InvoiceDate for s in price_pool.get(key, [])):
                reason = "earlier_purchase_at_other_price_only"
            else:
                reason = "earlier_units_already_allocated"
            add(c, None, need, "unmatched", "none", reason)

    a = pd.DataFrame(rows, columns=["credit_row", "sale_row", "credit_quantity", "matched_quantity",
                                    "unmatched_quantity", "matched_value", "unmatched_value", "method",
                                    "confidence", "unmatched_reason"])
    a["sale_row"] = a.sale_row.astype("Int64")
    a = a.sort_values(["credit_row", "method", "sale_row"]).reset_index(drop=True)
    invoice = m.set_index("raw_row").Invoice.astype(str)
    a.insert(1, "credit_invoice", a.credit_row.map(invoice))
    a.insert(3, "sale_invoice", a.sale_row.map(invoice.to_dict()))
    check_allocation(m, a)
    return a

def check_allocation(m, a):
    q = m.set_index("raw_row").Quantity
    used = a.dropna(subset=["sale_row"]).groupby("sale_row").matched_quantity.sum()
    assert (used <= q.reindex(used.index.astype("int64")).to_numpy()).all(), "a sale line is over-allocated"
    per_credit = a.groupby("credit_row")[["matched_quantity", "unmatched_quantity"]].sum().sum(axis=1)
    credits = -q.reindex(m.raw_row[m.is_merch_cancel])
    assert per_credit.reindex(credits.index).eq(credits).all(), "credit quantity not fully accounted for"

def match_summary(a):
    t = a.groupby(["method", "unmatched_reason"], dropna=False).agg(
        allocation_rows=("credit_row", "size"), credit_lines=("credit_row", "nunique"),
        matched_quantity=("matched_quantity", "sum"), unmatched_quantity=("unmatched_quantity", "sum"),
        matched_value=("matched_value", "sum"), unmatched_value=("unmatched_value", "sum")).reset_index()
    t["unmatched_reason"] = t.unmatched_reason.fillna("-")
    total = t.matched_value.sum() + t.unmatched_value.sum()
    t["value_share_pct"] = 100 * (t.matched_value + t.unmatched_value) / total
    return t.set_index(["method", "unmatched_reason"])

# ---- Ratios and counts ---------------------------------------------------------------------
def ratios(m, key="period"):
    s, c = m[m.is_merch_sale], m[m.is_merch_cancel]
    gs, gc = s.groupby(key), c.groupby(key)
    t = pd.DataFrame({"gross_sales": gs.line_value.sum(), "credit_value": -gc.line_value.sum(),
                      "sale_lines": gs.size(), "credit_lines": gc.size(),
                      "units_sold": gs.Quantity.sum(), "units_credited": -gc.Quantity.sum(),
                      "sale_invoices": gs.Invoice.nunique(), "credit_invoices": gc.Invoice.nunique(),
                      "buyers": gs.customer_id.nunique()}).fillna(0)
    buyers = s.dropna(subset=["customer_id"])[[key, "customer_id"]].drop_duplicates()
    credited = c.dropna(subset=["customer_id"])[[key, "customer_id"]].drop_duplicates()
    t["buyers_with_credit"] = buyers.merge(credited).groupby(key).size().reindex(t.index, fill_value=0)
    t["net_value"] = t.gross_sales - t.credit_value
    t["merch_credit_ratio_pct"] = 100 * t.credit_value / t.gross_sales
    t["unit_rate_pct"] = 100 * t.units_credited / t.units_sold
    t["line_rate_pct"] = 100 * t.credit_lines / t.sale_lines
    t["credit_document_share_pct"] = 100 * t.credit_invoices / (t.sale_invoices + t.credit_invoices)
    t["customer_incidence_pct"] = 100 * t.buyers_with_credit / t.buyers.where(t.buyers > 0)
    return t

def scenarios():
    return {"all": lambda x: x, "excl_two_orders": lambda x: x[~x.is_extreme_reversed],
            "excl_repeated_lines": lambda x: x[~x.is_repeat_line]}

def scenario_ratios(m):
    return pd.concat({k: ratios(f(m)) for k, f in scenarios().items()}, names=["scenario", "period"])

def orders_touched(m, a):
    """Identified sale invoices with exactly matched lines. Partial matching is shown as a second column."""
    s = m[m.is_merch_sale & m.customer_id.notna()][["raw_row", "Invoice", "period", "Quantity"]].copy()
    exact = a[a.method == "exact_line"].groupby("sale_row").matched_quantity.sum()
    anym = a.dropna(subset=["sale_row"]).groupby("sale_row").matched_quantity.sum()
    s["ex"], s["al"] = s.raw_row.map(exact).fillna(0), s.raw_row.map(anym).fillna(0)
    s["ex_full"], s["al_full"] = s.ex >= s.Quantity, s.al >= s.Quantity
    i = s.groupby(["period", "Invoice"]).agg(ex=("ex", "sum"), al=("al", "sum"), ex_full=("ex_full", "all"), al_full=("al_full", "all"))
    g = i.groupby(level=0)
    return pd.DataFrame({"identified_sale_invoices": g.size(),
                         "touched_exact": g.ex.apply(lambda x: (x > 0).sum()), "fully_reversed_exact": g.ex_full.sum(),
                         "touched_any_match": g.al.apply(lambda x: (x > 0).sum()), "fully_reversed_any_match": g.al_full.sum()})

# ---- Time to credit and re-invoicing --------------------------------------------------------
def pairs(m, a):
    cols = ["raw_row", "InvoiceDate", "customer_id", "stock_code", "Quantity", "Price", "is_extreme_reversed"]
    x = a.dropna(subset=["sale_row"]).astype({"sale_row": "int64"})
    x = x.merge(m[cols].add_prefix("c_"), left_on="credit_row", right_on="c_raw_row")
    x = x.merge(m[cols].add_prefix("s_"), left_on="sale_row", right_on="s_raw_row")
    x["lag_days"] = (x.c_InvoiceDate - x.s_InvoiceDate).dt.total_seconds() / 86400
    return x

def lag_summary(x):
    e = x[x.method == "exact_line"]
    out = {}
    for name, g in [("all", e), ("excl_two_orders", e[~e.c_is_extreme_reversed])]:
        out[name] = {"matches": len(g), "p25_days": g.lag_days.quantile(.25), "median_days": g.lag_days.median(),
                     "p75_days": g.lag_days.quantile(.75), "p90_days": g.lag_days.quantile(.9),
                     "within_1_day_pct": 100 * (g.lag_days <= 1).mean()}
    return pd.DataFrame(out).T

def _next_sale_within(events, sales, excluded):
    """For each event (customer, item, time): is there a sale of the item to the customer at or after that time,
    within each window, other than the sale rows in `excluded[event_id]`?  Also: identical quantity and price."""
    pool = {}
    for s in sales.sort_values(["InvoiceDate", "raw_row"]).itertuples():
        pool.setdefault((s.customer_id, s.stock_code), []).append((s.InvoiceDate, s.raw_row, s.Quantity, s.Price))
    times = {k: [v[0] for v in lst] for k, lst in pool.items()}
    res = {w: np.zeros(len(events), bool) for w in WINDOWS}
    same = {w: np.zeros(len(events), bool) for w in WINDOWS}
    for i, e in enumerate(events.itertuples()):
        key = (e.customer_id, e.stock_code)
        if key not in pool:
            continue
        for j in range(bisect_left(times[key], e.time), len(times[key])):
            gap = (pool[key][j][0] - e.time).total_seconds() / 86400
            if gap > max(WINDOWS):
                break
            _, row, q, pr = pool[key][j]
            if row in excluded.get(e.event_id, ()):
                continue
            for w in WINDOWS:
                if gap <= w:
                    res[w][i] = True
                    if q == e.quantity and pr == e.price:
                        same[w][i] = True
    return res, same

def reinvoicing(m, a):
    """Potential pattern only. Population: matched credit lines, by match method.
    A window is scored only for credits with that many days of data after them.
    Baseline: sale lines with no credit allocated, followed by another sale of the item to the customer."""
    sales = m[m.is_merch_sale & m.customer_id.notna()]
    x = pairs(m, a)
    ev = x.groupby(["method", "credit_row"]).agg(customer_id=("c_customer_id", "first"), stock_code=("c_stock_code", "first"),
            time=("c_InvoiceDate", "first"), quantity=("matched_quantity", "sum"), price=("c_Price", "first"),
            value=("matched_value", "sum"), extreme=("c_is_extreme_reversed", "first")).reset_index()
    ev["event_id"] = ev.method + ":" + ev.credit_row.astype(str)
    ex = x.assign(event_id=x.method + ":" + x.credit_row.astype(str)).groupby("event_id").sale_row.agg(set).to_dict()
    res, same = _next_sale_within(ev, sales, ex)
    base = sales[~sales.raw_row.isin(x.sale_row)]
    b = base.rename(columns={"InvoiceDate": "time", "Quantity": "quantity", "Price": "price"})
    b = b[["raw_row", "customer_id", "stock_code", "time", "quantity", "price"]].rename(columns={"raw_row": "event_id"})
    # a sale is followed by "another" sale only if it is a different invoice
    inv = sales.set_index("raw_row").Invoice
    same_invoice = base.merge(sales[["raw_row", "Invoice", "customer_id", "stock_code"]], on=["Invoice", "customer_id", "stock_code"], suffixes=("", "_o"))
    bex = same_invoice.groupby("raw_row").raw_row_o.agg(set).to_dict()
    bres, _ = _next_sale_within(b.reset_index(drop=True), sales, bex)
    rows = []
    for w in WINDOWS:
        cutoff = END - pd.Timedelta(days=w)
        base_pct = 100 * bres[w][(b.time <= cutoff).to_numpy()].mean()
        for scen, keep in [("all", np.ones(len(ev), bool)), ("excl_two_orders", ~ev.extreme.to_numpy(bool))]:
            for method in ["exact_line", "partial_same_price"]:
                k = (ev.method == method).to_numpy() & (ev.time <= cutoff).to_numpy() & keep
                val = ev.value.to_numpy()
                rows.append({"scenario": scen, "method": method, "window_days": w, "matched_credits": int(k.sum()),
                             "followed_pct": 100 * res[w][k].mean(), "followed_value_pct": 100 * val[k & res[w]].sum() / val[k].sum(),
                             "identical_qty_price_pct": 100 * same[w][k].mean(), "baseline_uncredited_sales_pct": base_pct})
    return pd.DataFrame(rows).set_index(["scenario", "method", "window_days"])

# ---- Concentration, groups and intervals ----------------------------------------------------
def concentration(m):
    out = {}
    for name, f in [("all", lambda x: x), ("excl_two_orders", scenarios()["excl_two_orders"])]:
        k = f(m); c = k[k.is_merch_cancel]; total = -c.line_value.sum(); gross = k[k.is_merch_sale].line_value.sum()
        top = lambda col: (-c.dropna(subset=[col]).groupby(col).line_value.sum()).nlargest(10).sum()
        r = {"credit_value": total}
        for label, col in [("documents", "Invoice"), ("products", "stock_code"), ("customers", "customer_id")]:
            r[f"top10_{label}_share_pct"] = 100 * top(col) / total
        r["ratio_excl_top10_documents_pct"] = 100 * (total - top("Invoice")) / gross
        out[name] = r
    return pd.DataFrame(out).T

def group_table(m, key, minimum):
    """Every group is listed; `eligible` marks those meeting the minimum volume for ranking."""
    s, c = m[m.is_merch_sale], m[m.is_merch_cancel]
    t = pd.DataFrame({"sale_lines": s.groupby(key).size(), "customers": s.groupby(key).customer_id.nunique(),
                      "gross_sales": s.groupby(key).line_value.sum(), "credit_value": -c.groupby(key).line_value.sum(),
                      "credit_lines": c.groupby(key).size()}).fillna(0)
    t["merch_credit_ratio_pct"] = 100 * t.credit_value / t.gross_sales.where(t.gross_sales > 0)
    t["eligible"] = (t.sale_lines >= minimum["sale_lines"]) & (t.customers >= minimum["customers"])
    return t

def exclusions(t):
    g = t.groupby("eligible")[["gross_sales", "credit_value"]].sum()
    out = pd.DataFrame({"groups": t.groupby("eligible").size(), "gross_sales": g.gross_sales, "credit_value": g.credit_value})
    out["share_of_gross_pct"] = 100 * out.gross_sales / out.gross_sales.sum()
    out["share_of_credits_pct"] = 100 * out.credit_value / out.credit_value.sum()
    return out

def bootstrap_ratio(k, n=2000, seed=42):
    """95% interval of the credit ratio, resampling whole customers (unidentified lines: whole invoices)."""
    cl = k.customer_id.astype("string").fillna("inv" + k.Invoice.astype(str))
    g = pd.DataFrame({"g": k.line_value.where(k.is_merch_sale, 0), "c": -k.line_value.where(k.is_merch_cancel, 0),
                      "cl": cl}).groupby("cl")[["g", "c"]].sum().to_numpy()
    rng = np.random.default_rng(seed)
    out = np.empty(n)
    for i in range(n):
        s = g[rng.integers(0, len(g), len(g))].sum(0)
        out[i] = 100 * s[1] / s[0] if s[0] > 0 else np.nan
    return np.nanpercentile(out, [2.5, 97.5])

def segments_at_snapshot(p):
    """RFM segments using only rows dated before 10 Dec 2010 (cu.rfm filters on the snapshot)."""
    return cu.rfm(cu.lines(p), SNAPSHOT_HIST).segment

def segment_following_year(p, m):
    seg = segments_at_snapshot(p)
    k = m[(m.InvoiceDate >= SNAPSHOT_HIST) & (m.InvoiceDate < SNAPSHOT_HIST + pd.DateOffset(years=1))]
    group = k.customer_id.map(seg.to_dict()).astype("object")
    group = group.where(group.notna(), np.where(k.customer_id.isna(), "no customer ID", "not a buyer at snapshot"))
    k = k.assign(group=group)
    return pd.concat({s: ratios(scenarios()[s](k), "group") for s in ["all", "excl_two_orders"]}, names=["scenario", "group"]), k

def equal_followup(m, a, days=30):
    """Share of identified units sold that were credited within `days`, for sales of December to October in each
    year, so that every sale has the same follow-up time."""
    s = m[m.is_merch_sale & m.customer_id.notna()]
    x = pairs(m, a)
    x = x[x.lag_days <= days]
    out = {}
    for name, lo, hi in [("Y1 Dec-Oct", "2009-12-01", "2010-11-01"), ("Y2 Dec-Oct", "2010-12-01", "2011-11-01")]:
        k = s[(s.InvoiceDate >= lo) & (s.InvoiceDate < hi)]
        for scen, f in [("all", lambda z: z), ("excl_two_orders", scenarios()["excl_two_orders"])]:
            g = f(k)
            y = x[x.sale_row.isin(g.raw_row)]
            out[(scen, name)] = {"units_sold": g.Quantity.sum(),
                                 "exact_pct": 100 * y[y.method == "exact_line"].matched_quantity.sum() / g.Quantity.sum(),
                                 "any_match_pct": 100 * y.matched_quantity.sum() / g.Quantity.sum()}
    return pd.DataFrame(out).T

def bootstrap_change(k, n=2000, seed=42):
    """95% interval of the Y2 minus Y1 credit ratio (points), resampling customers across both years together."""
    k = k[k.period.isin(["Y1", "Y2"])]
    cl = k.customer_id.astype("string").fillna("inv" + k.Invoice.astype(str))
    sale, cred = k.line_value.where(k.is_merch_sale, 0), -k.line_value.where(k.is_merch_cancel, 0)
    one = k.period == "Y1"
    g = pd.DataFrame({"g1": sale.where(one, 0), "c1": cred.where(one, 0), "g2": sale.where(~one, 0),
                      "c2": cred.where(~one, 0), "cl": cl}).groupby("cl").sum().to_numpy()
    rng = np.random.default_rng(seed)
    out = np.empty(n)
    for i in range(n):
        t = g[rng.integers(0, len(g), len(g))].sum(0)
        out[i] = 100 * (t[3] / t[2] - t[1] / t[0])
    return np.percentile(out, [2.5, 97.5])

# ---- Country and CustomerID comparisons -----------------------------------------------------
def group_comparisons(m):
    """Credit ratio for UK / non-UK and with / without CustomerID, by period and scenario, with denominators.
    'Y1+Y2' is the two full years together; December 2011 stays separate."""
    frames = {}
    for comparison, labels in [("country", np.where(m.Country == "United Kingdom", "UK", "non-UK")),
                               ("customer_id", np.where(m.customer_id.isna(), "without ID", "with ID"))]:
        k = m.assign(grp=labels)
        k = pd.concat([k, k[k.period.isin(["Y1", "Y2"])].assign(period="Y1+Y2")])
        for scenario, f in scenarios().items():
            x = f(k)
            s, c = x[x.is_merch_sale].groupby(["grp", "period"]), x[x.is_merch_cancel].groupby(["grp", "period"])
            t = pd.DataFrame({"gross_sales": s.line_value.sum(), "credit_value": -c.line_value.sum(),
                              "sale_lines": s.size(), "credit_lines": c.size(),
                              "sale_invoices": s.Invoice.nunique(), "buyers": s.customer_id.nunique()}).fillna(0)
            t["merch_credit_ratio_pct"] = 100 * t.credit_value / t.gross_sales.where(t.gross_sales > 0)
            frames[(comparison, scenario)] = t
    return pd.concat(frames, names=["comparison", "scenario", "grp", "period"])

# ---- Product sensitivity to repeated lines ---------------------------------------------------
def product_sensitivity(m):
    """Product tables with and without repeated lines (Phase 2 flag), each with and without the two large orders.
    Ranks: by ratio among eligible products, and by credited value among products with credits."""
    base = {"all": m, "excl_two_orders": m[~m.is_extreme_reversed]}
    frames = {}
    for name, x in base.items():
        for repeats, y in [("with_repeats", x), ("without_repeats", x[~x.is_repeat_line])]:
            t = group_table(y, "stock_code", PRODUCT_MIN)
            t["ratio_rank"] = t.merch_credit_ratio_pct.round(6).where(t.eligible).rank(method="min", ascending=False)
            t["value_rank"] = t.credit_value.round(3).where(t.credit_value > 0).rank(method="min", ascending=False)
            frames[(name, repeats)] = t
    return pd.concat(frames, names=["scenario", "repeats", "stock_code"])

def sensitivity_changes(ps, scenario, material_points=1.0, top=10):
    """Counts of what changes when repeated lines are removed. 'Material' ratio change: at least 1 point."""
    a, b = ps.loc[(scenario, "with_repeats")], ps.loc[(scenario, "without_repeats")]
    b = b.reindex(a.index)
    el_a, el_b = a.eligible, b.eligible.eq(True)
    diff = (b.merch_credit_ratio_pct - a.merch_credit_ratio_pct).abs()
    changed = lambda c: int(((a[c] - b[c].fillna(0)).abs() > 0.0005).sum())
    names = lambda t, col: set(t.index[t[col] <= top])
    return pd.Series({
        "products": len(a), "with_fewer_sale_lines": changed("sale_lines"), "with_changed_credit_value": changed("credit_value"),
        "with_changed_gross_sales": changed("gross_sales"),
        "ratio_moves_1_point_or_more": int((diff >= material_points - 1e-9).sum()),
        "eligible_before": int(el_a.sum()), "eligible_after": int(el_b.sum()),
        "lose_eligibility": int((el_a & ~el_b).sum()), "gain_eligibility": int((~el_a & el_b).sum()),
        "eligible_both_moving_1_point_or_more": int((el_a & el_b & (diff >= material_points - 1e-9)).sum()),
        "largest_move_among_eligible_points": float(diff[el_a & el_b].max()),
        "top10_ratio_members_retained": len(names(a, "ratio_rank") & names(b, "ratio_rank")),
        "top10_value_members_retained": len(names(a, "value_rank") & names(b, "value_rank"))})

# ---- Outside merchandise --------------------------------------------------------------------
def non_merchandise_credits(p):
    """Negative-value lines outside merchandise sales. Not lost revenue and not part of merchandise net."""
    x = p[~p.is_overlap_copy & (p.item_class != "merchandise") & (p.line_value < 0)].copy()
    d = x.InvoiceDate
    x["period"] = np.select([d < "2010-12-01", d < "2011-12-01"], ["Y1", "Y2"], "Dec 2011 (1-9)")
    g = x.groupby(["item_class", "txn_type", "period"])
    return pd.DataFrame({"lines": g.size(), "value": g.line_value.sum()})

def stock_adjustments(p):
    x = p[~p.is_overlap_copy & (p.txn_type == "stock_adjustment")].copy()
    d = x.InvoiceDate
    x["period"] = np.select([d < "2010-12-01", d < "2011-12-01"], ["Y1", "Y2"], "Dec 2011 (1-9)")
    g = x.groupby("period")
    t = pd.DataFrame({"lines": g.size(), "units": -g.Quantity.sum(), "lines_without_note": g.Description.apply(lambda s: s.isna().sum())})
    notes = x.Description.str.strip().str.lower().value_counts().head(10)
    return t, notes
