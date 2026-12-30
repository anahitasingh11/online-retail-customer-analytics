"""Public, precomputed retention dashboard — no database, no training at runtime."""
from pathlib import Path
import runpy
import altair as alt
import pandas as pd
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]
# Community Cloud can hot-reload this script without evicting an older
# src.policy module from sys.modules. Load the repository's current shared
# policy source in a fresh namespace so the UI and engine stay in sync.
policy=runpy.run_path(str(ROOT/"src/policy.py"))
compare=policy["compare"]
recommend=policy["recommend"]
USD_PER_GBP=policy["USD_PER_GBP"]
FX_SOURCE=policy["FX_SOURCE"]
DEFAULT_BUDGET_PCT=policy["DEFAULT_BUDGET_PCT"]
DEFAULT_COST=policy["DEFAULT_COST"]
DEFAULT_MARGIN=policy["DEFAULT_MARGIN"]
DEFAULT_SAVE=policy["DEFAULT_SAVE"]

st.set_page_config(page_title="Retention decision lab",page_icon="🎯",layout="wide")
st.title("Find the customers worth saving")
st.caption("AntBox take-home | Out-of-time test: 10 Sep – 8 Dec 2011 inclusive")

@st.cache_data
def load():
    return (pd.read_csv(ROOT/"app/data/test_customers.csv"),
            pd.read_csv(ROOT/"reports/antbox/reliability_bins.csv"))

@st.cache_data(max_entries=32)
def evaluate(data,budget,cost,margin,save):
    return compare(data,budget,cost,margin,save)

defaults={"budget":DEFAULT_BUDGET_PCT,"cost":DEFAULT_COST,
          "margin":int(DEFAULT_MARGIN*100),"save":int(DEFAULT_SAVE*100)}
def reset():
    for key,value in defaults.items():
        st.session_state[key]=value
for key,value in defaults.items():
    st.session_state.setdefault(key,value)

d,bins=load()
st.sidebar.header("Campaign assumptions")
budget=st.sidebar.slider("Customer budget (% of eligible)",0,100,step=1,key="budget")
cost=st.sidebar.slider("Offer cost (USD)",1.,100.,step=1.,key="cost")
margin=st.sidebar.slider("Gross margin (%)",0,100,step=1,key="margin")/100
save=st.sidebar.slider("Save rate (%)",0,100,step=1,key="save")/100
st.sidebar.button("Reset to defaults",on_click=reset)
results,detail=evaluate(d,budget,cost,margin,save)
cap=int(results.budget_slots.iloc[0])
st.sidebar.caption(f"At most {cap:,} of {len(d):,} customers · up to ${cap*cost:,.0f} in offer spend")

best=results.loc[results.test_profit_usd.eq(results.test_profit_usd.max())]
a,b,c=st.columns(3)
a.metric("Eligible customers",f"{len(d):,}")
if not cap:
    b.metric("Best simulated policy","None")
    b.caption("No budget")
elif len(best)>1:
    b.metric("Best simulated policy","Tie")
    b.caption(" / ".join(best.policy))
else:
    name=best.policy.iloc[0]
    b.metric("Best simulated policy",name[0])
    b.caption(name.split(" · ",1)[1])
c.metric("Best simulated profit",f"${best.test_profit_usd.iloc[0]:,.0f}")

st.subheader("Policy comparison")
shown=results[["policy","targets","offer_spend_usd","expected_profit_usd","test_profit_usd","roi_pct"]].rename(columns={"policy":"Policy","targets":"Targets","offer_spend_usd":"Offer spend ($)","expected_profit_usd":"Expected profit ($)","test_profit_usd":"Simulated test profit ($)","roi_pct":"Test ROI (%)"})
st.dataframe(shown,hide_index=True,width="stretch",column_config={x:st.column_config.NumberColumn(format="%.2f") for x in shown.columns[2:]})
chart=shown.melt(id_vars="Policy",value_vars=["Expected profit ($)","Simulated test profit ($)"],var_name="Profit type",value_name="USD")
bars=alt.Chart(chart).mark_bar().encode(
    x=alt.X("USD:Q",title="Net profit (USD)"),
    y=alt.Y("Policy:N",sort=shown.Policy.tolist(),title=None),
    yOffset="Profit type:N",
    color=alt.Color("Profit type:N",sort=["Expected profit ($)","Simulated test profit ($)"],
                    scale=alt.Scale(range=["#126D69","#8CBDB7"]),legend=alt.Legend(title=None,orient="bottom")),
    tooltip=["Policy","Profit type",alt.Tooltip("USD:Q",format=",.2f")])
st.altair_chart(bars,width="stretch")
st.caption("Expected profit uses model probabilities. Simulated test profit substitutes observed churn, holding save rate, margin and spending proxy fixed. Neither is actual incremental campaign profit. Test ROI = simulated net profit / offer spend; undefined for zero spend.")

st.subheader("Recommendation for the business")
st.info(recommend(results))

st.subheader("Customer lookup")
cid=st.selectbox("Customer ID",options=sorted(detail.CustomerID.unique()))
row=detail.loc[detail.CustomerID.eq(cid)].iloc[0]
a,b,c=st.columns(3)
a.metric("Chance of leaving",f"{row.p_churn:.1%}")
b.metric("Last 90-day spend (USD)",f"${row.spend_usd:,.2f}")
c.metric("Expected net value",f"${row.expected_net_usd:,.2f}")
a,b=st.columns(2)
a.metric("Days since last purchase",f"{row.recency_days:,.1f}")
b.metric("Orders in last 365 days",f"{int(row.orders_365):,}")
for col,key,name in zip(st.columns(3),"ABC",["Recency","Churn-only","Expected value"]):
    col.markdown(f"**{key} · {name}**")
    (col.success if row[f"target_{key}"] else col.warning)("Target" if row[f"target_{key}"] else "Skip")
st.caption("High churn risk is not necessarily high value: zero recent spend yields a loss equal to offer cost. A positive expected-value customer can also be skipped if the budget is exhausted. Customer IDs are from the public final-test population.")

st.subheader("Probability reliability")
diag=alt.Chart(pd.DataFrame({"p":[0,1]})).mark_line(strokeDash=[5,4],color="#8a9797").encode(x="p:Q",y="p:Q")
line=alt.Chart(bins).mark_line(point=True).encode(
    x=alt.X("mean_predicted:Q",title="Mean predicted churn",scale=alt.Scale(domain=[0,1]),axis=alt.Axis(format="%")),
    y=alt.Y("observed:Q",title="Observed churn",scale=alt.Scale(domain=[0,1]),axis=alt.Axis(format="%")),
    color=alt.Color("method:N",title=None,scale=alt.Scale(range=["#126D69","#8CBDB7"])),
    tooltip=["method","n",alt.Tooltip("mean_predicted",format=".1%"),alt.Tooltip("observed",format=".1%")])
st.altair_chart((diag+line).properties(height=260),width="stretch")
st.caption("Dashed line = perfect agreement. Points above it underestimate churn; below it overestimate. Small bins are noisy. These are uncalibrated out-of-time probabilities.")
st.markdown("[Full evaluation and methodology](https://github.com/anahitasingh11/online-retail-customer-analytics/tree/main/reports/antbox)")

with st.expander("Methods and limitations"):
    st.markdown(f"""
- **Churn:** no surviving positive merchandise purchase in the 90-day horizon, 10 Sep–8 Dec 2011 (inclusive). Eligible customers have ≥1 surviving purchase in the prior 365 days; first-time buyers count.
- **Features:** historical recency, order frequency, monetary values, product diversity, country, wholesale and known calendar seasonality strictly before cutoff. Exact returns known then remove matched purchase lines; later returns never rewrite features. Signed spend includes known credits and is floored at zero for expected spending.
- **Ranking:** A ranks recency, B ranks predicted churn, C ranks strictly positive expected value, all under the same cap.
- **Expected net value:** P(churn) × save rate × margin × last-90-day spend − offer cost. GBP converted to USD at {USD_PER_GBP:.4f} ([Federal Reserve H.10]({FX_SOURCE})).
- **Simulation:** observed churn replaces predicted probability, not a measured campaign response. The assumed save rate has no experimental evidence. Wholesale skew, seasonality, reversal matching and the spend proxy limit inferential certainty.
""")
