"""Post-evaluation scenario uncertainty and descriptive drift; never model inputs."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.patches import Patch
from src.policy import compare,DEFAULT_BUDGET_PCT,DEFAULT_COST,DEFAULT_MARGIN,DEFAULT_SAVE

def bootstrap(frame, reps=5000, seed=42):
    """Paired empirical customer bootstrap, conditional on the fixed fitted rank decisions."""
    if not len(frame) or reps<1:
        raise ValueError("Nonempty frame and positive replication count required")
    _,d=compare(frame)
    v=np.array([d[f"target_{k}"]*d[col] for col in ["expected_net_usd","test_net_usd"] for k in "ABC"]).T
    rng=np.random.default_rng(seed)
    # Resample within each joint targeting-membership stratum, preserving
    # all three observed target counts and spending exactly in every draw.
    membership=d[["target_A","target_B","target_C"]].to_numpy(dtype=int) @ np.array([1,2,4])
    samples=np.zeros((reps,6))
    for group in np.unique(membership):
        if group==0:
            continue  # no contribution under any policy
        vals=v[membership==group]; n=len(vals)
        for start in range(0,reps,128):
            counts=rng.multinomial(n,np.full(n,1/n),size=min(128,reps-start))
            samples[start:start+len(counts)]+=counts@vals
    rows=[]
    for mode,off in [("expected",0),("simulated_test",3)]:
        for label,j,k in [("A",0,None),("B",1,None),("C",2,None),("C minus A",2,0),("C minus B",2,1)]:
            vals=samples[:,off+j] if k is None else samples[:,off+j]-samples[:,off+k]
            estimate=v[:,off+j].sum() if k is None else (v[:,off+j]-v[:,off+k]).sum()
            lo,hi=np.quantile(vals,[.025,.975])
            rows.append(dict(profit_type=mode,policy=label,estimate_usd=estimate,
                             ci95_low_usd=lo,ci95_high_usd=hi,bootstrap_reps=reps,seed=seed,method="paired fixed-target-count stratified"))
    return pd.DataFrame(rows)

def heatmap(frame, grid=None):
    """Re-rank policy C on every scenario; same budget and cost for all."""
    grid=np.linspace(0,1,21) if grid is None else grid
    rows=[]
    for save in grid:
        for margin in grid:
            r,_=compare(frame,DEFAULT_BUDGET_PCT,DEFAULT_COST,float(margin),float(save))
            rows.extend(r.assign(save_rate=save,gross_margin=margin).to_dict("records"))
    return pd.DataFrame(rows)

def distribution_shift(reference,current):
    """Reference quantile edges, including infinite tails; 0.5 pseudocount per bin."""
    a=np.asarray(reference,dtype=float); b=np.asarray(current,dtype=float)
    if not len(a) or not len(b) or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Drift inputs must be nonempty and finite")
    internal=np.unique(np.quantile(a,np.arange(.1,1,.1)))
    edges=np.r_[-np.inf,internal,np.inf]
    x=np.histogram(a,bins=edges)[0]+.5; y=np.histogram(b,bins=edges)[0]+.5
    x=x/x.sum(); y=y/y.sum()
    return dict(psi=float(((y-x)*np.log(y/x)).sum()),ks=float(ks_2samp(a,b).statistic),
                bins=len(x),reference_n=len(a),current_n=len(b),reference_median=float(np.median(a)),
                current_median=float(np.median(b)))

def drift_report(windows):
    """Earliest scored fold reference; also compare dominant Q4 to entirely non-Q4 label horizons."""
    keys=sorted(windows)
    ref=windows[keys[0]]
    comparisons=[(keys[0],k,ref,windows[k]) for k in keys[1:]]
    non_q4=pd.concat([w for w in windows.values() if w.q4_horizon_fraction.iloc[0]==0],ignore_index=True)
    q4=pd.concat([w for w in windows.values() if w.q4_horizon_fraction.iloc[0]>=.5],ignore_index=True)
    if len(non_q4) and len(q4):
        comparisons.append(("Mar+Jun non-Q4","Sep Q4-dominant",non_q4,q4))
    rows=[]
    for refname,name,a,b in comparisons:
        for col in ["recency_days","orders_365","net_gbp_365","expected_spend_gbp","p_churn","p_baseline"]:
            rows.append(dict(reference=refname,comparison=name,variable=col,**distribution_shift(a[col],b[col])))
    return pd.DataFrame(rows)

def write_stretch(out):
    out=Path(out)
    windows={p.stem.removeprefix("predictions_"):pd.read_csv(p) for p in sorted(out.glob("predictions_*.csv"))}
    final=windows[max(windows)]
    ci=bootstrap(final)
    ci.to_csv(out/"policy_bootstrap.csv",index=False)
    h=heatmap(final); h.to_csv(out/"policy_sensitivity.csv",index=False)
    drift=drift_report(windows); drift.to_csv(out/"drift_statistics.csv",index=False)
    fig,axes=plt.subplots(1,3,figsize=(13,4.1),sharex=True,sharey=True,layout="constrained")
    # Categorical sign avoids making small losses visually disappear next to
    # very large gains. Exact USD amounts are in the companion CSV.
    colors=["#C66D55","#E4E8E6","#126D69"]
    cmap=ListedColormap(colors); norm=BoundaryNorm([-1.5,-.5,.5,1.5],3)
    for ax,(name,grp) in zip(axes,h.groupby("policy",sort=True)):
        mat=grp.pivot(index="gross_margin",columns="save_rate",values="test_profit_usd")
        ax.imshow(np.sign(mat.to_numpy()),origin="lower",extent=(-2.5,102.5,-2.5,102.5),aspect="equal",
                  cmap=cmap,norm=norm)
        if mat.min().min()<0<mat.max().max():
            ax.contour(mat.columns*100,mat.index*100,mat.to_numpy(),levels=[0],colors="#202020",linewidths=1.3)
        ax.scatter(25,30,marker="x",c="black",s=50,label="Defaults")
        ax.set(xlim=(0,100),ylim=(0,100),title=name,xlabel="Save rate (%)")
    axes[0].set_ylabel("Gross margin (%)")
    fig.legend(handles=[Patch(color=c,label=t) for c,t in zip(colors,["Loss (< $0)","Break-even ($0)","Profit (> $0)"])],
               loc="outside lower center",ncol=3,frameon=False)
    fig.suptitle("Simulated net profit | 10% customer cap, $15/offer; × = defaults")
    fig.savefig(out/"policy_break_even.png",dpi=150);plt.close(fig)
    print("Stretch reports generated",flush=True)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",default="reports/antbox")
    write_stretch(parser.parse_args().out)
