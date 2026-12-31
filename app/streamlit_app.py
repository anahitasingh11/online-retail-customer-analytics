"""Public, precomputed retention dashboard — no database, no training at runtime."""
from pathlib import Path
import runpy
import altair as alt
import pandas as pd
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]
# Cloud hot reload may retain an earlier src.policy module. Read shared source
# into a fresh namespace; the UI never duplicates the policy calculations.
policy=runpy.run_path(str(ROOT/"src/policy.py"))
compare=policy["compare"]
recommend=policy["recommend"]
USD_PER_GBP=policy["USD_PER_GBP"]
FX_SOURCE=policy["FX_SOURCE"]
DEFAULT_BUDGET_PCT=policy["DEFAULT_BUDGET_PCT"]
DEFAULT_COST=policy["DEFAULT_COST"]
DEFAULT_MARGIN=policy["DEFAULT_MARGIN"]
DEFAULT_SAVE=policy["DEFAULT_SAVE"]

st.set_page_config(page_title="Retention Lab | Customer analytics",page_icon="📊",layout="wide")
st.markdown("<style>"+(ROOT/"app/dashboard.css").read_text()+"</style>",unsafe_allow_html=True)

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
with st.sidebar:
    st.markdown("""<div class="brand"><div class="brand-mark">R</div><div class="brand-name">Retention Lab<small>Customer analytics</small></div></div>
    <nav class="side-nav" aria-label="Dashboard sections">
        <a href="#overview"><span class="nav-icon">▦</span>Overview</a>
        <a href="#policy-results"><span class="nav-icon">▥</span>Policy results</a>
        <a href="#customer-lookup"><span class="nav-icon">◎</span>Customer lookup</a>
        <a href="#model-reliability"><span class="nav-icon">◇</span>Model reliability</a>
    </nav><div class="side-rule"></div>""",unsafe_allow_html=True)
    st.header("Campaign assumptions")
    budget=st.slider("Customer budget (% of eligible)",0,100,step=1,key="budget")
    cost=st.slider("Offer cost (USD)",1.,100.,step=1.,key="cost")
    margin=st.slider("Gross margin (%)",0,100,step=1,key="margin")/100
    save=st.slider("Save rate (%)",0,100,step=1,key="save")/100
    st.button("Reset to defaults",on_click=reset,width="stretch")

results,detail=evaluate(d,budget,cost,margin,save)
cap=int(results.budget_slots.iloc[0])
with st.sidebar:
    st.caption(f"At most {cap:,} of {len(d):,} customers · up to ${cap*cost:,.0f} in offer spend")

# Executive overview. The fourth KPI is the actual shared campaign cap, not
# an invented growth statistic. All financial values are scenario-dependent.
heading,period=st.columns([3,1.2],vertical_alignment="center")
with heading:
    st.title("Find the customers worth saving",anchor="overview")
    st.caption("AntBox · Customer retention and campaign decision analytics")
with period:
    st.markdown('<div class="period-pill">◷ &nbsp; 10 Sep – 8 Dec 2011</div>',unsafe_allow_html=True)
best=results.loc[results.test_profit_usd.eq(results.test_profit_usd.max())]
a,b,c,e=st.columns(4,gap="medium")
with a:
    with st.container(key="kpi_eligible"):
        st.metric("Eligible customers",f"{len(d):,}")
        st.caption("90-day test population")
with b:
    with st.container(key="kpi_policy"):
        if not cap:
            st.metric("Best simulated policy","None")
            st.caption("No budget")
        elif len(best)>1:
            st.metric("Best simulated policy","Tie")
            st.caption(" / ".join(best.policy))
        else:
            name=best.policy.iloc[0]
            st.metric("Best simulated policy",name[0])
            st.caption(name.split(" · ",1)[1])
with c:
    with st.container(key="kpi_profit"):
        st.metric("Best simulated profit",f"${best.test_profit_usd.iloc[0]:,.0f}")
        st.caption("Retrospective scenario")
with e:
    with st.container(key="kpi_budget"):
        st.metric("Offer budget cap",f"${cap*cost:,.0f}")
        st.caption(f"{cap:,} maximum offers")

# Analytical charts are intentionally based on the three scenario policies,
# not on fabricated monthly trend data.
shown=results[["policy","targets","offer_spend_usd","expected_profit_usd","test_profit_usd","roi_pct"]].rename(columns={"policy":"Policy","targets":"Targets","offer_spend_usd":"Offer spend ($)","expected_profit_usd":"Expected profit ($)","test_profit_usd":"Simulated test profit ($)","roi_pct":"Test ROI (%)"})
chart=shown.melt(id_vars="Policy",value_vars=["Expected profit ($)","Simulated test profit ($)"],var_name="Profit type",value_name="USD")
VIOLET="#7957D5"
PERIWINKLE="#B9A7F1"
INK="#48435F"
GRID="#EDEAF5"
def style_chart(chart):
    return (chart.configure(background="#FFFFFF").configure_view(stroke=None)
            .configure_axis(labelColor=INK,titleColor=INK,gridColor=GRID,
                            domain=False,tickColor=GRID,labelFontSize=11,titleFontSize=11)
            .configure_legend(labelColor=INK,labelFontSize=11)
            .configure_title(color=INK))

performance,allocation=st.columns([2.1,1],gap="medium")
with performance:
    with st.container(key="panel_performance"):
        st.subheader("Policy performance")
        st.caption("Expected vs. simulated net profit (USD)")
        bars=alt.Chart(chart).mark_bar(cornerRadiusEnd=5,size=19).encode(
            x=alt.X("USD:Q",title="Net profit (USD)",axis=alt.Axis(format="$,.0f")),
            y=alt.Y("Policy:N",sort=shown.Policy.tolist(),title=None,axis=alt.Axis(labelLimit=155)),
            yOffset=alt.YOffset("Profit type:N",sort=["Expected profit ($)","Simulated test profit ($)"]),
            color=alt.Color("Profit type:N",sort=["Expected profit ($)","Simulated test profit ($)"],
                            scale=alt.Scale(range=[VIOLET,PERIWINKLE]),legend=alt.Legend(title=None,orient="bottom")),
            tooltip=["Policy","Profit type",alt.Tooltip("USD:Q",format=",.2f")])
        zero=alt.Chart(pd.DataFrame({"zero":[0]})).mark_rule(color="#8f85ac",strokeWidth=1).encode(x="zero:Q")
        st.altair_chart(style_chart((bars+zero).properties(height=215)),width="stretch",theme=None)
with allocation:
    with st.container(key="panel_allocation"):
        st.subheader("Campaign allocation")
        st.caption("Policy C · Expected value")
        selected=int(results.loc[results.policy.str.startswith("C"),"targets"].iloc[0])
        alloc=pd.DataFrame({"Status":["Targeted","Not targeted"],"Customers":[selected,len(d)-selected]})
        arc=alt.Chart(alloc).mark_arc(innerRadius=61,outerRadius=88,cornerRadius=3).encode(
            theta=alt.Theta("Customers:Q",stack=True),
            color=alt.Color("Status:N",scale=alt.Scale(domain=["Targeted","Not targeted"],range=[VIOLET,"#E5DDF9"]),legend=None),
            order=alt.Order("Status:N",sort="descending"),
            tooltip=["Status","Customers"])
        center=alt.Chart(pd.DataFrame({"number":[f"{selected:,}"],"label":["targeted"]}))
        number=center.mark_text(fontSize=28,fontWeight=700,color="#24223c",dy=-7).encode(text="number:N")
        label=center.mark_text(fontSize=12,color="#77738e",dy=16).encode(text="label:N")
        st.altair_chart(style_chart((arc+number+label).properties(height=215)),width="stretch",theme=None)
        st.markdown(f'<div class="allocation-legend"><span><i style="background:{VIOLET}"></i>{selected:,} targeted</span><span><i style="background:#E5DDF9"></i>{len(d)-selected:,} not targeted</span></div>',unsafe_allow_html=True)

with st.container(key="panel_results"):
    st.subheader("Policy comparison",anchor="policy-results")
    st.dataframe(shown,hide_index=True,width="stretch",
                 column_config={
                     "Targets":st.column_config.NumberColumn(format="%d"),
                     "Offer spend ($)":st.column_config.NumberColumn(format="%.2f"),
                     "Expected profit ($)":st.column_config.NumberColumn(format="%.2f"),
                     "Simulated test profit ($)":st.column_config.NumberColumn(format="%.2f"),
                     "Test ROI (%)":st.column_config.NumberColumn(format="%.2f")})
    st.caption("Expected profit uses predicted churn; simulated test profit uses observed churn with assumed margin, save rate and spend proxy. Neither measures causal campaign impact. ROI is simulated net profit divided by offer spend; undefined for zero spend.")

customer,recomm=st.columns([1.65,1],gap="medium")
with customer:
    with st.container(key="panel_customer"):
        st.subheader("Customer lookup",anchor="customer-lookup")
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
        st.caption("High risk does not guarantee high value. Zero recent spend costs the offer amount; a positive-value customer can still be skipped when the budget is exhausted.")
with recomm:
    with st.container(key="panel_recommendation"):
        st.subheader("Business recommendation")
        st.info(recommend(results))
        st.caption("Policy A scores recency, B scores churn risk, and C ranks positive expected value. All share the same budget.")

with st.container(key="panel_reliability"):
    st.subheader("Probability reliability",anchor="model-reliability")
    st.caption("Observed churn versus mean predicted risk on the out-of-time test")
    diag=alt.Chart(pd.DataFrame({"p":[0,1]})).mark_line(strokeDash=[5,4],color="#9A92AC").encode(x="p:Q",y="p:Q")
    line=alt.Chart(bins).mark_line(point=alt.OverlayMarkDef(filled=True,size=48),strokeWidth=2.7).encode(
        x=alt.X("mean_predicted:Q",title="Mean predicted churn",scale=alt.Scale(domain=[0,1]),axis=alt.Axis(format="%")),
        y=alt.Y("observed:Q",title="Observed churn",scale=alt.Scale(domain=[0,1]),axis=alt.Axis(format="%")),
        color=alt.Color("method:N",title=None,scale=alt.Scale(domain=["Logistic regression","Recency baseline"],range=[VIOLET,PERIWINKLE]),legend=alt.Legend(orient="bottom")),
        tooltip=["method","n",alt.Tooltip("mean_predicted",format=".1%"),alt.Tooltip("observed",format=".1%")])
    st.altair_chart(style_chart((diag+line).properties(height=255)),width="stretch",theme=None)
    st.caption("Dashed line = perfect agreement. Points above it underestimate churn; below it overestimate. Small bins are noisy. Probabilities are not calibrated.")
    st.markdown("[Full evaluation and methodology](https://github.com/anahitasingh11/online-retail-customer-analytics/tree/main/reports/antbox)")

with st.expander("Methods and limitations"):
    st.markdown(f"""
- **Churn:** no surviving positive merchandise purchase in the 90-day horizon, 10 Sep–8 Dec 2011 (inclusive). Eligible customers have ≥1 surviving purchase in the prior 365 days; first-time buyers count. Customer IDs come from the public final-test population.
- **Features:** historical recency, order frequency, monetary values, product diversity, country, wholesale and known calendar seasonality strictly before cutoff. Exact returns known then remove matched purchase lines; later returns never rewrite features. Signed spend includes known credits and is floored at zero for expected spending.
- **Ranking:** A ranks recency; B ranks predicted churn; C ranks strictly positive expected value, all under the same cap.
- **Expected net value:** P(churn) × save rate × margin × last-90-day spend − offer cost. GBP converted to USD at {USD_PER_GBP:.4f} ([Federal Reserve H.10]({FX_SOURCE})).
- **Simulation:** observed churn replaces predicted probability, not a measured campaign response. The assumed save rate has no experimental evidence. Wholesale skew, seasonality, reversal matching and the spend proxy limit inferential certainty.
""")
