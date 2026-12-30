"""Shared budget policy engine. USD scenarios; historical GBP converted explicitly."""
import math
import numpy as np
import pandas as pd
# Federal Reserve H.10, Sep 9 2011 spot quote in USD per GBP, published Sep 12.
# Used only to express the evaluation scenario in consistent USD; no model input.
USD_PER_GBP=1.5870
FX_SOURCE="https://www.federalreserve.gov/releases/h10/20110912/"
DEFAULT_BUDGET_PCT=10
DEFAULT_COST=15.0
DEFAULT_MARGIN=.30
DEFAULT_SAVE=.25

def compare(frame,budget_pct=DEFAULT_BUDGET_PCT,cost=DEFAULT_COST,margin=DEFAULT_MARGIN,save_rate=DEFAULT_SAVE):
    if not all(map(math.isfinite,[budget_pct,cost,margin,save_rate])) or not 0<=budget_pct<=100 or cost<0 or not 0<=margin<=1 or not 0<=save_rate<=1:
        raise ValueError("Invalid scenario")
    d=frame.copy()
    required=["CustomerID","recency_days","expected_spend_gbp","p_churn","churn"]
    if not set(required)<=set(d.columns):
        raise ValueError("Missing policy input columns")
    if not d.CustomerID.is_unique or d.CustomerID.isna().any():
        raise ValueError("Customer IDs must be unique and non-missing")
    numeric=d[["recency_days","expected_spend_gbp","p_churn","churn"]].to_numpy(dtype=float)
    if not np.isfinite(numeric).all() or not d.p_churn.between(0,1).all() or not d.churn.isin([0,1]).all() or d.recency_days.lt(0).any():
        raise ValueError("Invalid policy data")
    d["spend_usd"]=d.expected_spend_gbp.clip(lower=0)*USD_PER_GBP
    d["expected_net_usd"]=d.p_churn*save_rate*margin*d.spend_usd-cost
    d["test_net_usd"]=d.churn*save_rate*margin*d.spend_usd-cost
    n=math.floor(len(d)*budget_pct/100)
    definitions=[("A · Recency","recency_days",False),("B · Churn-only","p_churn",False),("C · Expected value","expected_net_usd",True)]
    results=[]
    for policy,rank,positive_only in definitions:
        eligible=d.loc[d.expected_net_usd.gt(0)] if positive_only else d
        chosen=eligible.sort_values([rank,"CustomerID"],ascending=[False,True]).head(n)
        key=policy[0]; d[f"target_{key}"]=d.CustomerID.isin(chosen.CustomerID)
        spend=len(chosen)*cost
        test_profit=float(chosen.test_net_usd.sum())
        results.append(dict(policy=policy,targets=len(chosen),budget_slots=n,offer_spend_usd=spend,
                            expected_profit_usd=float(chosen.expected_net_usd.sum()),
                            test_profit_usd=test_profit,roi_pct=(100*test_profit/spend if spend>0 else np.nan),
                            observed_churners=int(chosen.churn.sum())))
    return pd.DataFrame(results),d

def recommend(result):
    """Expected-value decision, with retrospective results reported separately."""
    highest=result.expected_profit_usd.max()
    top=result.loc[np.isclose(result.expected_profit_usd,highest,rtol=0,atol=1e-8)]
    # For equal expected value prefer the positive-only policy, rather than an
    # arbitrary first row or a retrospective outcome-based tie breaker.
    winner=top.loc[top.policy.str.startswith("C")].iloc[0] if top.policy.str.startswith("C").any() else top.iloc[0]
    if winner.expected_profit_usd<=0 or winner.targets==0:
        return ("Do not run a campaign under these assumptions: no policy offers strictly positive expected net profit. "
                "No offers means zero spend and zero expected campaign profit. "
                "The save rate and spend proxy are unvalidated; test them in a randomized campaign.")
    best=result.loc[result.test_profit_usd.idxmax()]
    why="it shares the highest expected net profit" if len(top)>1 else "it maximizes expected net profit"
    return (f"Recommend {winner.policy}: {why}, targeting {winner.targets:,} customers for ${winner.offer_spend_usd:,.2f} in offers. "
            f"Expected net profit is ${winner.expected_profit_usd:,.2f}; simulated test profit is ${winner.test_profit_usd:,.2f} (highest simulated result: {best.policy}, ${best.test_profit_usd:,.2f}). "
            "The biggest risk is the unvalidated save rate and historical spend proxy; validate incremental retention in a randomized campaign.")

def write_policy(frame,out):
    from pathlib import Path
    out=Path(out)
    result,details=compare(frame)
    result.to_csv(out/"policy_comparison.csv",index=False)
    details[["CustomerID","spend_usd","expected_net_usd","test_net_usd","target_A","target_B","target_C"]].to_csv(out/"policy_decisions.csv",index=False)
    recommendation=recommend(result)
    (out/"recommendation.txt").write_text(recommendation+"\n")
    print(result.to_string(index=False),flush=True)
    print(recommendation,flush=True)
    return result
