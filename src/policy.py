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
    if not 0<=budget_pct<=100 or cost<0 or not 0<=margin<=1 or not 0<=save_rate<=1:
        raise ValueError("Invalid scenario")
    d=frame.copy()
    assert d.CustomerID.is_unique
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

def write_policy(frame,out):
    from pathlib import Path
    out=Path(out)
    result,details=compare(frame)
    result.to_csv(out/"policy_comparison.csv",index=False)
    details[["CustomerID","spend_usd","expected_net_usd","test_net_usd","target_A","target_B","target_C"]].to_csv(out/"policy_decisions.csv",index=False)
    winner=result.loc[result.test_profit_usd.idxmax()]
    recommendation=(f"Choose policy {winner.policy}, which has the highest simulated out-of-time net profit at the default 10% targeting cap. "
                    f"It targets {winner.targets} customers and yields ${winner.test_profit_usd:,.2f} in simulated net profit after ${winner.offer_spend_usd:,.2f} in offers. "
                    "The biggest risk is that the assumed 25% save rate and last-90-day-spend proxy may not reflect actual incremental retention or future spending; validate with a randomized campaign.")
    (out/"recommendation.txt").write_text(recommendation+"\n")
    print(result.to_string(index=False),flush=True)
    print(recommendation,flush=True)
    return result
