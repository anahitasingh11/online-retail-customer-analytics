"""Public, precomputed retention dashboard — no database, no training at runtime."""
from pathlib import Path
import sys
import pandas as pd
import streamlit as st
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from src.policy import compare,USD_PER_GBP,FX_SOURCE
st.set_page_config(page_title="Retention decision lab",page_icon="🎯",layout="wide")
st.title("Find the customers worth saving")
st.caption("AntBox take-home | Out-of-time test: 10 Sep – 8 Dec 2011 inclusive")
@st.cache_data
def load():
    return pd.read_csv(ROOT/"app/data/test_customers.csv")
d=load()
st.sidebar.header("Campaign assumptions")
budget=st.sidebar.slider("Customer budget (% of eligible)",0,100,10,1)
cost=st.sidebar.slider("Offer cost (USD)",1.,100.,15.,1.)
margin=st.sidebar.slider("Gross margin (%)",0,100,30,1)/100
save=st.sidebar.slider("Save rate (%)",0,100,25,1)/100
results,detail=compare(d,budget,cost,margin,save)
cap=int(results.budget_slots.iloc[0])
st.sidebar.caption(f"At most {cap:,} of {len(d):,} customers · up to ${cap*cost:,.0f} in offer spend")
winner=results.loc[results.test_profit_usd.idxmax()]
a,b,c=st.columns(3)
a.metric("Eligible customers",f"{len(d):,}")
b.metric("Best simulated policy",str(winner.policy))
c.metric("Best simulated profit",f"${winner.test_profit_usd:,.0f}")
st.subheader("Policy comparison")
shown=results[["policy","targets","offer_spend_usd","expected_profit_usd","test_profit_usd","roi_pct"]].rename(columns={"policy":"Policy","targets":"Targets","offer_spend_usd":"Offer spend ($)","expected_profit_usd":"Expected profit ($)","test_profit_usd":"Simulated test profit ($)","roi_pct":"Test ROI (%)"})
st.dataframe(shown,hide_index=True,use_container_width=True,column_config={x:st.column_config.NumberColumn(format="%.2f") for x in shown.columns[2:]})
st.bar_chart(results.set_index("policy")[["expected_profit_usd","test_profit_usd"]],horizontal=True,x_label="Profit (USD)")
st.caption("Test profit substitutes observed churn for model probability but assumes the selected save rate and historical spend proxy. It is not causal campaign revenue. ROI = test profit / offer spend; undefined for zero spend.")
st.subheader("Customer lookup")
cid=st.selectbox("Customer ID",options=sorted(detail.CustomerID.unique()))
row=detail.loc[detail.CustomerID.eq(cid)].iloc[0]
a,b,c=st.columns(3)
a.metric("Chance of leaving",f"{row.p_churn:.1%}")
b.metric("Last 90-day net spend",f"${row.spend_usd:,.2f}")
c.metric("Expected net value",f"${row.expected_net_usd:,.2f}")
st.write(f"**Policy C:** {'Target' if row.target_C else 'Skip'}")
st.write(f"Policy A: {'Target' if row.target_A else 'Skip'}  ·  Policy B: {'Target' if row.target_B else 'Skip'}")
st.caption("Customer IDs originate in the public dataset. The budget can leave positive-value customers untargeted.")
with st.expander("Methods and limitations"):
    st.markdown(f"Churn = no qualifying merchandise purchase in the next 90 days. Eligible = one surviving purchase in the previous 365 days. A ranks recency; B ranks logistic probability; C ranks strictly positive expected net value. Historical GBP converted at {USD_PER_GBP:.4f} USD/GBP ([Federal Reserve H.10]({FX_SOURCE})). The save rate is hypothetical, and wholesale spending can dominate profit. Returns known after cutoff do not retroactively change features.")
