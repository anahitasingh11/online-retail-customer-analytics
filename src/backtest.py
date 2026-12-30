"""Expanding-window validation; no random splits and no tuning on final window."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.features import features,label,late_cancellation_diagnostic

CUTOFFS=pd.to_datetime(["2010-09-10","2010-12-10","2011-03-10","2011-06-10","2011-09-10"])
BANDS=[-np.inf,30,60,90,180,270,np.inf]
MODEL_COLUMNS=["recency_days","tenure_days","orders_365","orders_90","net_gbp_365","net_gbp_90","gross_gbp_365","credit_gbp_365","unique_products_365","single_order","international","countries_so_far","wholesale","q4_horizon_fraction"]
LOG_COLS=MODEL_COLUMNS[:9]

def validate_windows(cutoffs):
    cutoffs=pd.DatetimeIndex(cutoffs)
    assert cutoffs.is_monotonic_increasing and cutoffs.is_unique
    assert all(a+pd.Timedelta(days=90)<=b for a,b in zip(cutoffs[:-1],cutoffs[1:]))
    return cutoffs

def baseline(train,test):
    # Smoothed empirical risk per recency band, only historical training labels.
    prior=train.churn.mean()
    buckets=pd.cut(train.recency_days,BANDS,labels=False)
    stats=train.groupby(buckets).churn.agg(["sum","count"])
    rates=(stats["sum"]+20*prior)/(stats["count"]+20)
    return pd.cut(test.recency_days,BANDS,labels=False).map(rates).fillna(prior).to_numpy(float)

def design(frame,wholesale_threshold):
    x=frame.copy()
    x["wholesale"]=x.net_gbp_365.ge(wholesale_threshold)
    x=x[MODEL_COLUMNS].astype(float)
    # Signed log for net money; positive log for other skewed values.
    x[LOG_COLS]=np.sign(x[LOG_COLS])*np.log1p(x[LOG_COLS].abs())
    assert np.isfinite(x.to_numpy()).all()
    return x

def score(y,p):
    return dict(pr_auc_ap=float(average_precision_score(y,p)),
                roc_auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else np.nan,
                brier=float(brier_score_loss(y,p)))

def fit_fold(train, test, cutoff):
    """Fit only mature historical rows; test labels are never read by fitting."""
    cutoff=pd.Timestamp(cutoff)
    assert len(train) and len(test)
    assert pd.to_datetime(test.cutoff).eq(cutoff).all()
    assert (pd.to_datetime(train.cutoff)+pd.Timedelta(days=90)<=cutoff).all()
    threshold=float(train.net_gbp_365.quantile(.95))
    model=make_pipeline(StandardScaler(),LogisticRegression(C=1.0,solver="lbfgs",max_iter=2000,random_state=42))
    model.fit(design(train,threshold),train.churn)
    return model,threshold

def reliability_bins(y,p,n_bins=10):
    """Uniform [left,right) bins, last closed at 1; same rows drive chart and CSV."""
    p=np.asarray(p,dtype=float); y=np.asarray(y)
    idx=np.minimum((p*n_bins).astype(int),n_bins-1)
    return pd.DataFrame([dict(bin=k,n=int(mask.sum()),mean_predicted=float(p[mask].mean()),
                              observed=float(y[mask].mean()))
                         for k in range(n_bins) if (mask:=idx==k).any()])

def run_backtest(ledger,out,app_data):
    out=Path(out); app_data=Path(app_data); out.mkdir(parents=True,exist_ok=True); app_data.mkdir(parents=True,exist_ok=True)
    cutoffs=validate_windows(CUTOFFS)
    assert ledger.InvoiceDate.max()>=cutoffs[-1]+pd.Timedelta(days=90)
    snapshots=[]; summaries=[]; metrics=[]; late=[]; proofs=[]
    # Freeze one deterministic choice before final evaluation (no hyperparameter search).
    for i,cutoff in enumerate(cutoffs):
        print("backtest cutoff",cutoff.date(),flush=True)
        s=features(ledger,cutoff)
        truncated=ledger.loc[ledger.InvoiceDate.lt(cutoff)]
        pd.testing.assert_frame_equal(s,features(truncated,cutoff))
        # Inject a future cancellation corresponding exactly to a real prior purchase.
        prior=truncated.loc[truncated.kind.eq("sale") & truncated.CustomerID.notna()].tail(1).copy()
        prior["raw_row"]=int(ledger.raw_row.max())+1
        prior["InvoiceDate"]=cutoff+pd.Timedelta(days=1)
        prior["kind"]="credit"; prior["Quantity"]=-prior.Quantity; prior["line_value"]=-prior.line_value
        pd.testing.assert_frame_equal(s,features(pd.concat([ledger,prior],ignore_index=True),cutoff))
        proofs.append(dict(cutoff=str(cutoff.date()),delete_future_equal=True,inject_future_credit_equal=True,rows=len(s)))
        s["churn"]=label(ledger,cutoff,s)
        # Label invariance as well: no data after horizon end can alter outcomes.
        horizon_end=cutoff+pd.Timedelta(days=90)
        pd.testing.assert_series_equal(s.churn,label(ledger.loc[ledger.InvoiceDate.lt(horizon_end)],cutoff,s))
        late.append(late_cancellation_diagnostic(ledger,cutoff))
        role=["initial_train","rolling_oof","rolling_oof","validation","final_test"][i]
        summ=dict(cutoff=str(cutoff.date()),end_exclusive=str(horizon_end.date()),role=role,eligible=len(s),
                  churn_rate=float(s.churn.mean()),one_order=int(s.single_order.sum()),
                  one_order_churn=float(s.loc[s.single_order,"churn"].mean()),
                  repeat_churn=float(s.loc[~s.single_order,"churn"].mean()),
                  q4_horizon_fraction=float(s.q4_horizon_fraction.iloc[0]))
        if i>0:
            train=pd.concat(snapshots,ignore_index=True)
            m,threshold=fit_fold(train,s,cutoff)
            s["p_churn"]=m.predict_proba(design(s,threshold))[:,1]
            s["p_baseline"]=baseline(train,s)
            s["wholesale"]=s.net_gbp_365.ge(threshold)
            summ.update(training_rows=len(train),wholesale_threshold_gbp=threshold,wholesale=int(s.wholesale.sum()))
            for name,col in [("recency_baseline","p_baseline"),("logistic_regression","p_churn")]:
                metrics.append(dict(cutoff=summ["cutoff"],role=role,method=name,n=len(s),**score(s.churn,s[col])))
            s.to_csv(out/f"predictions_{cutoff.date()}.csv",index=False)
        else:
            summ.update(training_rows=0,wholesale_threshold_gbp=np.nan,wholesale=np.nan)
        summaries.append(summ); snapshots.append(s)
    final=snapshots[-1]
    metrics_df=pd.DataFrame(metrics)
    metrics_df.to_csv(out/"backtest_metrics.csv",index=False)
    pd.DataFrame(summaries).to_csv(out/"backtest_windows.csv",index=False)
    pd.DataFrame(late).to_csv(out/"late_cancellation_diagnostic.csv",index=False)
    pd.DataFrame(proofs).to_csv(out/"leakage_checks.csv",index=False)
    # Final-test chart; bin counts documented; no calibration fit.
    fig,ax=plt.subplots(figsize=(7,5))
    ax.plot([0,1],[0,1],"--",color="gray",label="perfect reliability")
    calibration=[]
    for name,col in [("Recency baseline","p_baseline"),("Logistic regression","p_churn")]:
        p=final[col].to_numpy()
        bins=reliability_bins(final.churn,p)
        ax.plot(bins.mean_predicted,bins.observed,marker="o",label=name)
        calibration.extend(bins.assign(method=name)[["method","bin","n","mean_predicted","observed"]].to_dict("records"))
    pd.DataFrame(calibration).to_csv(out/"reliability_bins.csv",index=False)
    ax.set(xlabel="Mean predicted churn probability",ylabel="Observed churn rate",title="Out-of-time reliability | 10 Sep 2011",xlim=(0,1),ylim=(0,1))
    ax.legend(); ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(out/"reliability.png",dpi=150); plt.close(fig)
    # Part A/B requirement: retain volatile large buyers and show size segments.
    slices=[]
    for group,mask in [("wholesale",final.wholesale),("other",~final.wholesale),("single_order",final.single_order),("repeat",~final.single_order),("UK",~final.international),("international",final.international)]:
        sub=final.loc[mask]
        if len(sub):
            for name,col in [("recency_baseline","p_baseline"),("logistic_regression","p_churn")]:
                slices.append(dict(group=group,method=name,n=len(sub),churners=int(sub.churn.sum()),non_churners=int((1-sub.churn).sum()),churn_rate=sub.churn.mean(),mean_predicted=float(sub[col].mean()),**score(sub.churn,sub[col])))
    pd.DataFrame(slices).to_csv(out/"test_segments.csv",index=False)
    # Minimal precomputed app table. No raw transactions are deployed.
    cols=["CustomerID","recency_days","orders_365","expected_spend_gbp","p_churn","p_baseline","churn","single_order","wholesale","country"]
    final[cols].sort_values("CustomerID").to_csv(app_data/"test_customers.csv",index=False,float_format="%.12g")
    print(pd.DataFrame(summaries).to_string(index=False),flush=True)
    print(metrics_df.to_string(index=False),flush=True)
    return final
