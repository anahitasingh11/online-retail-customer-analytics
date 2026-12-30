"""Assignment ledger and mutually exclusive row/value reconciliations."""
from pathlib import Path
import numpy as np
import pandas as pd
from src.cleaning import load_raw, flag_overlap, flag_repeats, classify, sha256

def classify_workbook(path, class_file):
    raw = load_raw(path)
    data = classify(flag_repeats(flag_overlap(raw)), class_file)
    data["line_value"] = data.Quantity * data.Price
    return data

def reconcile(data):
    # Order matters: each row belongs to exactly one bucket. Within-sheet identical
    # rows are retained: the source has no line IDs to distinguish genuine repeats.
    reason = np.select(
        [data.is_overlap_copy, data.item_class.ne("merchandise"),
         ~((data.txn_type.isin(["sale", "cancellation"])) & (data.Price > 0))],
        ["sheet_overlap_copy", "non_merchandise", "non_sale_or_credit"], 
        default="kept_merchandise")
    d = data.assign(disposition=reason)
    report = (d.groupby("disposition", sort=True)
              .agg(rows=("raw_row", "size"), signed_gbp=("line_value", "sum"))
              .reset_index())
    assert report.rows.sum() == len(data)
    assert np.isclose(report.signed_gbp.sum(), data.line_value.sum(), atol=1e-5, rtol=0)
    ledger = d.loc[d.disposition.eq("kept_merchandise")].copy()
    ledger["kind"] = np.where(ledger.txn_type.eq("sale"), "sale", "credit")
    assert len(ledger) == int(report.loc[report.disposition.eq("kept_merchandise"),"rows"].iloc[0])
    assert np.isclose(ledger.line_value.sum(), report.loc[report.disposition.eq("kept_merchandise"),"signed_gbp"].iloc[0], atol=1e-5, rtol=0)
    customer = ledger.CustomerID.notna()
    breakdown = ledger.assign(identity=np.where(customer,"identified","anonymous")).groupby(["identity","kind"]).agg(rows=("raw_row","size"),signed_gbp=("line_value","sum")).reset_index()
    assert breakdown.rows.sum() == len(ledger)
    assert np.isclose(breakdown.signed_gbp.sum(), ledger.line_value.sum(), atol=1e-5, rtol=0)
    # anonymous transactions count in revenue, not features.
    cols = ["raw_row","Invoice","stock_code","InvoiceDate","CustomerID","Country","Quantity","Price","line_value","kind","is_repeat_line"]
    return ledger[cols].sort_values(["InvoiceDate","raw_row"]), report, breakdown

def write_quality(data, ledger, waterfall, breakdown, raw_path, out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    waterfall.to_csv(out/"quality_waterfall.csv",index=False,float_format="%.6f")
    breakdown.to_csv(out/"quality_identity_bridge.csv",index=False,float_format="%.6f")
    sales=ledger[ledger.kind.eq("sale")]
    credits=ledger[ledger.kind.eq("credit")]
    country_counts=sales.dropna(subset=["CustomerID"]).groupby("CustomerID").Country.nunique()
    repeats=ledger[ledger.is_repeat_line]
    extremes=ledger[ledger.Quantity.abs().ge(70000)]
    monthly=(ledger.assign(month=ledger.InvoiceDate.dt.to_period("M").astype(str))
             .groupby(["month","kind"]).line_value.sum().unstack(fill_value=0))
    monthly["net_gbp"]=monthly.sum(axis=1)
    monthly.to_csv(out/"quality_monthly.csv",float_format="%.6f")
    # Diagnostics can overlap; only the waterfall is an additive removal bridge.
    flags = []
    c_prefix = data.Invoice.str.upper().str.startswith("C")
    for name, mask in [
        ("missing_customer_id", data.CustomerID.isna()),
        ("C_prefixed_invoice", c_prefix),
        ("negative_quantity", data.Quantity.lt(0)),
        ("accounting_adjustment", data.txn_type.eq("accounting_adjustment")),
        ("stock_adjustment", data.txn_type.eq("stock_adjustment")),
        ("positive_quantity_C_note", data.txn_type.eq("credit_note_positive_qty")),
        ("zero_price", data.Price.eq(0)),
        ("sheet_overlap_copy", data.is_overlap_copy),
        ("ambiguous_identical_line", data.is_repeat_line),
    ]:
        for scope, selected in [("raw", mask), ("deduplicated_export", mask & ~data.is_overlap_copy)]:
            sub = data.loc[selected]
            flags.append(dict(scope=scope, flag=name, rows=len(sub),
                              distinct_invoices=sub.Invoice.nunique(),
                              signed_gbp=sub.line_value.sum()))
    # Kept credit rows (not a removal reason).
    flags.append(dict(scope="ledger", flag="merchandise_credit", rows=len(credits),
                      distinct_invoices=credits.Invoice.nunique(), signed_gbp=credits.line_value.sum()))
    pd.DataFrame(flags).to_csv(out/"quality_flags.csv",index=False,float_format="%.6f")
    # All calendar quarters, with partial boundary quarters marked explicitly.
    q = monthly.copy()
    q["quarter"] = pd.PeriodIndex(q.index, freq="M").asfreq("Q")
    quarters = q.groupby("quarter")[["sale","credit","net_gbp"]].sum()
    quarters["months_observed"] = q.groupby("quarter").size()
    quarters["complete_quarter"] = (quarters.months_observed.eq(3) &
                                    ~quarters.index.isin([data.InvoiceDate.min().to_period("Q"),
                                                         data.InvoiceDate.max().to_period("Q")]))
    quarters.to_csv(out/"quality_quarterly.csv",float_format="%.6f")
    metadata={
        "workbook_sha256":sha256(raw_path), "rows_raw":int(len(data)),
        "raw_signed_gbp":float(data.line_value.sum()),"rows_ledger":int(len(ledger)),
        "net_merchandise_gbp":float(ledger.line_value.sum()),"gross_merchandise_gbp":float(sales.line_value.sum()),
        "credits_gbp":float(credits.line_value.sum()),"missing_id_raw":int(data.CustomerID.isna().sum()),
        "unknown_id_ledger_rows":int(ledger.CustomerID.isna().sum()),
        "unknown_id_signed_gbp":float(ledger.loc[ledger.CustomerID.isna(),"line_value"].sum()),
        "c_prefixed_invoices_raw":int(data.loc[c_prefix,"Invoice"].nunique()),
        "negative_quantity_rows_raw":int(data.Quantity.lt(0).sum()),
        "credit_invoices_ledger":int(credits.Invoice.nunique()),
        "overlap_rows":int(data.is_overlap_copy.sum()),"repeat_rows_flagged":int(data.is_repeat_line.sum()),
        "retained_repeat_rows":int(len(repeats)), "retained_repeat_signed_gbp":float(repeats.line_value.sum()),
        "absolute_quantity_70000_rows":int(len(extremes)), "extreme_signed_gbp":float(extremes.line_value.sum()),
        "identified_merchandise_customers":int(ledger.CustomerID.nunique()),
        "identified_sale_customers_multiple_countries":int(country_counts.gt(1).sum()),
        "first_event":str(data.InvoiceDate.min()),"last_event":str(data.InvoiceDate.max()),
        "source_sheet_counts":{str(k):int(v) for k,v in data.source_sheet.value_counts().items()},
    }
    import json
    (out/"quality_summary.json").write_text(json.dumps(metadata,indent=2)+"\n")
    return metadata

def verify_raw_prefixes(data,cutoffs,class_file,out):
    """Independently recompute raw-prefix cleaning, not just filtered clean rows."""
    from src.cleaning import RAW_COLS
    log=[]
    for cutoff in pd.to_datetime(cutoffs):
        prev=data.loc[data.InvoiceDate.lt(cutoff)]
        raw=prev[["raw_row"]+RAW_COLS+["source_sheet"]].copy()
        rebuilt=classify(flag_repeats(flag_overlap(raw)),class_file)
        rebuilt["line_value"]=rebuilt.Quantity*rebuilt.Price
        a,_,_=reconcile(prev)
        b,_,_=reconcile(rebuilt)
        pd.testing.assert_frame_equal(a.reset_index(drop=True),b.reset_index(drop=True))
        message=f"RAW-PREFIX CLEANING EQUAL {cutoff.date()} {len(a)}"
        log.append(message); print(message,flush=True)
    (Path(out)/"raw_prefix_check.log").write_text("\n".join(log)+"\n")
