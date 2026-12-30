import numpy as np
import pandas as pd
import pytest
from src.features import features,label,reversal_links,prefix,late_cancellation_diagnostic
from src.backtest import validate_windows,baseline,design
from src.policy import compare,USD_PER_GBP
from src.quality_report import reconcile

def ledger():
    columns=["raw_row","Invoice","stock_code","InvoiceDate","CustomerID","Country","Quantity","Price","line_value","kind","is_repeat_line"]
    data=[
        (0,"1","X","2010-12-01",1,"United Kingdom",1,100,100,"sale",False),
        (1,"2","Y","2010-12-02",2,"France",1,200,200,"sale",False),
        (2,"3","Z","2010-12-03",3,"United Kingdom",1,300,300,"sale",False),
        (3,"C3","Z","2010-12-04",3,"United Kingdom",-1,300,-300,"credit",False),
        (4,"C1","X","2011-01-05",1,"France",-1,100,-100,"credit",False),
        (5,"4","Y","2011-01-06",2,"Germany",1,400,400,"sale",False),
        (6,"5","Q","2011-01-07",4,"Germany",1,500,500,"sale",False),
        (7,"6","Q","2011-04-01",1,"Germany",1,500,500,"sale",False),
    ]
    d=pd.DataFrame(data,columns=columns); d.InvoiceDate=pd.to_datetime(d.InvoiceDate)
    return d

def test_prefix_invariance_and_future_country_and_cancel():
    d=ledger(); cutoff="2011-01-01"
    a=features(d,cutoff)
    pd.testing.assert_frame_equal(a,features(prefix(d,cutoff),cutoff))
    # Future return of customer 1 and country change of 2 cannot alter their history.
    assert a.CustomerID.tolist()==[1,2]
    assert a.set_index("CustomerID").loc[1,"expected_spend_gbp"]==100
    assert a.set_index("CustomerID").loc[2,"country"]=="France"
    fake=d.iloc[[1]].copy(); fake["InvoiceDate"]=pd.Timestamp("2011-01-02"); fake["raw_row"]=99; fake["kind"]="credit"; fake["Quantity"]=-1; fake["line_value"]=-200
    pd.testing.assert_frame_equal(a,features(pd.concat([d,fake]),cutoff))
    assert late_cancellation_diagnostic(d,cutoff)["matched_sale_lines"]==1
    # The exact same credit is knowable after it occurs, removing a fully reversed sale.
    assert 1 not in features(d,"2011-01-06").CustomerID.tolist()

def test_half_open_label_horizon():
    d=ledger(); cutoff="2011-01-01"
    x=features(d,cutoff)
    y=label(d,cutoff,x)
    assert y.tolist()==[1,0]
    # Purchase on Apr 1 is just outside Jan 1 + 90 days; future data irrelevant.
    pd.testing.assert_series_equal(y,label(d.loc[d.InvoiceDate.lt("2011-04-01")],cutoff,x))

def test_horizons():
    validate_windows(pd.to_datetime(["2011-01-01","2011-04-01"]))
    with pytest.raises(AssertionError): validate_windows(pd.to_datetime(["2011-01-01","2011-03-31"]))

def test_policy_math_ties_and_caps():
    d=pd.DataFrame({"CustomerID":[12,11,13,14],"recency_days":[90,90,20,10],"expected_spend_gbp":[0,0,1000,10],"p_churn":[.9,.9,.8,.1],"churn":[1,0,1,1]})
    r,detail=compare(d,25,15,.30,.25)
    assert r.targets.tolist()==[1,1,1]
    assert detail.loc[detail.target_A,"CustomerID"].tolist()==[11]
    assert detail.loc[detail.target_C,"CustomerID"].tolist()==[13]
    assert np.isclose(r.iloc[2].test_profit_usd,1000*USD_PER_GBP*.25*.30-15)
    assert np.isclose(r.iloc[2].expected_profit_usd,1000*USD_PER_GBP*.8*.25*.30-15)
    r,_=compare(d,100,1000,.3,.25)
    assert r.iloc[2].targets==0
    assert np.isnan(r.iloc[2].roi_pct)
    assert compare(d,0)[0].targets.sum()==0
    with pytest.raises(ValueError): compare(d,101)

def test_reconciliation_no_double_count():
    d=ledger().rename(columns={"kind":"txn_type"})
    d["txn_type"]=d.txn_type.replace({"credit":"cancellation"})
    d["is_overlap_copy"]=False; d["item_class"]="merchandise"
    d.loc[0,"is_overlap_copy"]=True; d.loc[0,"item_class"]="other"
    d.loc[1,"item_class"]="other"
    l,w,b=reconcile(d)
    assert len(l)==len(d)-2
    assert w.rows.sum()==len(d) and b.rows.sum()==len(l)
    assert np.isclose(w.signed_gbp.sum(),d.line_value.sum())

def test_baseline_no_evaluation_labels():
    train=pd.DataFrame({"recency_days":[10,20,80,100],"churn":[0,0,1,1]})
    test=pd.DataFrame({"recency_days":[10,80,300],"churn":[1,0,0]})
    a=baseline(train,test)
    test.churn=1-test.churn
    np.testing.assert_array_equal(a,baseline(train,test))
