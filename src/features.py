"""Point-in-time features. Every value is computed from a strict event-time prefix."""
from collections import defaultdict
import numpy as np
import pandas as pd

def prefix(ledger, cutoff):
    return ledger.loc[ledger.InvoiceDate.lt(pd.Timestamp(cutoff)) & ledger.CustomerID.notna()].copy()

def reversal_links(history):
    """LIFO exact quantity/price/code/customer heuristic; no explicit return ID.
    Expects an event-time prefix. The match never consumes a later sale.
    Partial returns/unmatched credits remain in the monetary ledger.
    """
    pool=defaultdict(list)
    links=[]
    for r in history.sort_values(["InvoiceDate","raw_row"]).itertuples(index=False):
        # retail prices are decimal; compare exact raw values, consistent with legacy.
        key=(r.CustomerID,r.stock_code,abs(r.Quantity),r.Price)
        if r.kind=="sale":
            pool[key].append((r.raw_row,r.InvoiceDate,r.CustomerID,r.Invoice,r.line_value))
        elif pool[key]:
            sid,st,cid,inv,value=pool[key].pop()
            links.append((sid,st,r.raw_row,r.InvoiceDate,cid,inv,value))
    return pd.DataFrame(links,columns=["sale_row","sale_time","credit_row","credit_time","CustomerID","sale_invoice","sale_gbp"])

def surviving_sales(history):
    links=reversal_links(history)
    return history.loc[history.kind.eq("sale") & ~history.raw_row.isin(links.sale_row)]

def build_customer_table(ledger, cutoff):
    cutoff=pd.Timestamp(cutoff)
    h=prefix(ledger,cutoff)
    customers=pd.DataFrame(index=pd.Index(sorted(h.CustomerID.unique()),name="CustomerID"))
    s=surviving_sales(h)
    s365=s.loc[s.InvoiceDate.ge(cutoff-pd.Timedelta(days=365))]
    s90=s.loc[s.InvoiceDate.ge(cutoff-pd.Timedelta(days=90))]
    h365=h.loc[h.InvoiceDate.ge(cutoff-pd.Timedelta(days=365))]
    h90=h.loc[h.InvoiceDate.ge(cutoff-pd.Timedelta(days=90))]
    last=s.groupby("CustomerID").InvoiceDate.max()
    first=s.groupby("CustomerID").InvoiceDate.min()
    customers["recency_days"]=(cutoff-last).dt.total_seconds()/86400
    customers["tenure_days"]=(cutoff-first).dt.total_seconds()/86400
    customers["orders_lifetime"]=s.groupby("CustomerID").Invoice.nunique()
    customers["orders_365"]=s365.groupby("CustomerID").Invoice.nunique()
    customers["orders_90"]=s90.groupby("CustomerID").Invoice.nunique()
    customers["net_gbp_365"]=h365.groupby("CustomerID").line_value.sum()
    customers["net_gbp_90"]=h90.groupby("CustomerID").line_value.sum()
    customers["net_gbp_lifetime"]=h.groupby("CustomerID").line_value.sum()
    customers["gross_gbp_365"]=h365.loc[h365.kind.eq("sale")].groupby("CustomerID").line_value.sum()
    customers["credit_gbp_365"]=-h365.loc[h365.kind.eq("credit")].groupby("CustomerID").line_value.sum()
    customers["unique_products_365"]=s365.groupby("CustomerID").stock_code.nunique()
    # Latest known purchase country, with deterministic raw_row tie break.
    latest=s.sort_values(["InvoiceDate","raw_row"]).drop_duplicates("CustomerID",keep="last").set_index("CustomerID")
    customers["country"]=latest.Country
    customers["countries_so_far"]=s.groupby("CustomerID").Country.nunique()
    customers["last_purchase"]=last
    for c in ["orders_lifetime","orders_365","orders_90","net_gbp_365","net_gbp_90","net_gbp_lifetime","gross_gbp_365","credit_gbp_365","unique_products_365","countries_so_far"]:
        customers[c]=customers[c].fillna(0)
    customers["expected_spend_gbp"]=customers.net_gbp_90.clip(lower=0)
    customers["active"]=customers.orders_365.gt(0)
    customers["single_order"]=customers.orders_lifetime.eq(1)
    customers["international"]=customers.country.notna() & customers.country.ne("United Kingdom")
    # One calendar feature known at scoring time, not observed future sales.
    customers["q4_horizon_fraction"]=float(np.mean(pd.date_range(cutoff,periods=90,freq="D").month>=10))
    customers["cutoff"]=cutoff
    customers=customers.reset_index()
    customers["CustomerID"]=customers.CustomerID.astype(int)
    assert customers.CustomerID.is_unique
    return customers

def features(ledger, cutoff):
    t=build_customer_table(ledger,cutoff)
    return t.loc[t.active].reset_index(drop=True)

def label(ledger, cutoff, eligible):
    cutoff=pd.Timestamp(cutoff)
    end=cutoff+pd.Timedelta(days=90)
    # Purchase is a positive merchandise line not fully exactly reversed by horizon end.
    # No later events affect the label, either.
    s=surviving_sales(prefix(ledger,end))
    buyers=set(s.loc[s.InvoiceDate.ge(cutoff),"CustomerID"].astype(int))
    return pd.Series((~eligible.CustomerID.isin(buyers)).astype(int).to_numpy(), index=eligible.index,name="churn")

def late_cancellation_diagnostic(ledger,cutoff):
    """Oracle diagnostic only; never supplied to model or policy."""
    cutoff=pd.Timestamp(cutoff); end=cutoff+pd.Timedelta(days=90)
    links=reversal_links(prefix(ledger,end))
    x=links.loc[links.sale_time.lt(cutoff) & links.credit_time.ge(cutoff)]
    return dict(cutoff=str(cutoff.date()),matched_sale_lines=len(x),
                customers=x.CustomerID.nunique(),invoices=x.sale_invoice.nunique(),
                pre_cutoff_gross_gbp=float(x.sale_gbp.sum()))
