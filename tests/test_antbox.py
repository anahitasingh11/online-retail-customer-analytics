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

def test_exact_label_start_and_end():
    d=ledger()
    x=features(d,"2011-01-01")
    # An order exactly at the start is included, exactly at the end excluded.
    start=d.iloc[[0]].copy();start["InvoiceDate"]=pd.Timestamp("2011-01-01");start["Invoice"]="start";start["raw_row"]=99
    start["Quantity"]=2;start["line_value"]=200
    assert label(pd.concat([d,start]),"2011-01-01",x).tolist()==[0,0]
    assert label(d,"2011-01-01",x).tolist()==[1,0]
    # Cancellation at exclusive end does not undo an in-horizon purchase.
    credit=start.copy();credit["InvoiceDate"]=pd.Timestamp("2011-04-01");credit["raw_row"]=100
    credit["Quantity"]=-2;credit["line_value"]=-200;credit["kind"]="credit"
    assert label(pd.concat([d,start,credit]),"2011-01-01",x).tolist()==[0,0]
    credit["InvoiceDate"]=pd.Timestamp("2011-03-31 23:59")
    assert label(pd.concat([d,start,credit]),"2011-01-01",x).tolist()==[1,0]

def test_window_order_and_duplicates():
    for dates in [["2011-04-01","2011-01-01"],["2011-01-01","2011-01-01"]]:
        with pytest.raises(AssertionError): validate_windows(pd.to_datetime(dates))

def test_training_only_scaler_and_whitelist():
    from src.backtest import fit_fold,MODEL_COLUMNS
    train=features(ledger(),"2011-01-01");train["churn"]=[0,1]
    test=train.assign(cutoff=pd.Timestamp("2011-04-01"),recency_days=10000,churn=[1,0])
    model,threshold=fit_fold(train,test,"2011-04-01")
    np.testing.assert_allclose(model[0].mean_,design(train,threshold).mean().to_numpy())
    assert threshold==train.net_gbp_365.quantile(.95)
    assert list(design(test.assign(churn=1-test.churn,CustomerID=999,oracle_future=123),threshold))==MODEL_COLUMNS
    np.testing.assert_array_equal(design(test,threshold),design(test.assign(churn=1-test.churn,CustomerID=999,oracle_future=123),threshold))
    model2,threshold2=fit_fold(train,test.assign(churn=1-test.churn,net_gbp_365=1e8),"2011-04-01")
    np.testing.assert_array_equal(model[0].mean_,model2[0].mean_)
    np.testing.assert_array_equal(model[1].coef_,model2[1].coef_)
    assert threshold2==threshold
    with pytest.raises(AssertionError): fit_fold(train.assign(cutoff=pd.Timestamp("2011-03-01")),test,"2011-04-01")

def test_bin_edges_and_counts():
    from src.backtest import reliability_bins
    b=reliability_bins([0,1,0,1],[0,.1,.9,1])
    assert b.bin.tolist()==[0,1,9] and b.n.tolist()==[1,1,2]

def policy_fixture():
    return pd.DataFrame({"CustomerID":[3,2,1,4],"recency_days":[90,90,10,5],
                         "expected_spend_gbp":[0,-20,1000,500],"p_churn":[.99,.99,.8,.7],
                         "churn":[1,0,1,0]})

def test_label_independent_targeting_and_order():
    d=policy_fixture()
    _,a=compare(d,50)
    _,b=compare(d.assign(churn=1-d.churn).sample(frac=1,random_state=7),50)
    cols=["target_A","target_B","target_C"]
    pd.testing.assert_frame_equal(a.set_index("CustomerID")[cols].sort_index(),b.set_index("CustomerID")[cols].sort_index())
    assert a.loc[a.CustomerID.eq(2),"spend_usd"].iloc[0]==0

def test_invalid_policy_inputs_and_no_campaign():
    from src.policy import recommend
    d=policy_fixture()
    for bad in [d.assign(CustomerID=1),d.assign(p_churn=1.01),d.assign(churn=2),d.assign(expected_spend_gbp=np.nan)]:
        with pytest.raises(ValueError): compare(bad)
    with pytest.raises(ValueError): compare(d,cost=np.nan)
    assert "Do not run" in recommend(compare(d,0)[0])
    assert "Do not run" in recommend(compare(d,100,15,0,.25)[0])
    tied=compare(d.assign(expected_spend_gbp=10000),100)[0]
    assert recommend(tied).startswith("Recommend C") and "shares the highest" in recommend(tied)

def test_stretch_determinism_and_signs():
    from src.stretch import bootstrap,heatmap,distribution_shift
    d=pd.concat([policy_fixture().assign(CustomerID=policy_fixture().CustomerID+4*i) for i in range(10)],ignore_index=True)
    a=bootstrap(d,30); pd.testing.assert_frame_equal(a,bootstrap(d,30))
    assert a.loc[a.policy.eq("C"),"estimate_usd"].gt(0).all()
    assert distribution_shift(np.arange(10),np.arange(10))["psi"]==0
    assert distribution_shift(np.arange(10),np.arange(10)+100)["ks"]==1
    # At zero margin C cannot target even with a full budget.
    h=heatmap(d,[0,1])
    assert h.loc[h.gross_margin.eq(0)&h.policy.str.startswith("C"),"targets"].eq(0).all()
