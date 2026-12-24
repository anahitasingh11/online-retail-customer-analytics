import nbformat as nbf
HEAD = """
import sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from scipy.stats import chi2_contingency
ROOT = Path.cwd() if (Path.cwd()/'src').exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT/'src')); import customers as cu
FIG = ROOT/'reports/figures'; FIG.mkdir(exist_ok=True)
pd.set_option('display.float_format', '{:,.2f}'.format); pd.set_option('display.width', 200)
BLUE, ORANGE = '#2a78d6', '#eb6834'
def finish(ax, title, name):
    ax.set_title(title, loc='left'); ax.spines[['top','right']].set_visible(False)
    plt.tight_layout(); plt.savefig(FIG/name, dpi=150); plt.show()
p = pd.read_parquet(ROOT/'data/processed/transactions_flagged.parquet'); m = cu.lines(p)
"""
def build(name, cells):
    nb = nbf.v4.new_notebook()
    nb.cells = [nbf.v4.new_markdown_cell(c[1].strip()) if c[0]=='md' else nbf.v4.new_code_cell(c[1].strip()) for c in cells]
    nb.metadata["kernelspec"] = {"name":"python3","display_name":"Python 3","language":"python"}
    nbf.write(nb, f"notebooks/{name}.ipynb")

build("03_RFM_Customer_Segmentation", [
('md', """
# 03. RFM customer segmentation
**Question:** which identified customers matter most, which have gone quiet, and who should be approached how?

Snapshot 10 Dec 2011. Identified buyers only. Monetary is **net** merchandise spend (credits deducted on the date recorded).
Rules were fixed first: `reports/rfm_segment_rules.md`. Source is a mirror copy; official verification is pending.
Written findings: `reports/customer_segmentation_report.md`.
"""),
('code', HEAD),
('md', "## 1. Customer values and the effect of credit notes"),
('code', """
t = cu.rfm(m)
print(f"buyers {len(t):,}; gross {t.gross.sum():,.0f}; credits {t.cancellations.sum():,.0f}; net {t.monetary.sum():,.0f}")
print(f"customers with any credit: {(t.cancellations<0).sum():,}; with net spend <= 0: {(t.monetary<=0).sum()}")
g_edges = t.gross.quantile([.2,.4,.6,.8]).to_numpy()
print('M score differs if gross were used:', int((cu.quintile_score(t.gross, g_edges) != t.m).sum()))
u = m[~m.customer_id.isin(t.index)]; print('identified customers with credits only (not buyers):', u.customer_id.nunique(), f"{u.line_value.sum():,.0f}")
print('recency cut points (days):', t.attrs['r_edges'], '| monetary cut points:', t.attrs['m_edges'].round(2))
t[['recency_days','frequency','monetary']].describe()
"""),
('md', "## 2. Segments"),
('code', "seg = cu.segment_table(t); seg"),
('code', """
s = seg.drop('No net spend'); y = np.arange(len(s))[::-1]
fig, ax = plt.subplots(figsize=(9,4.2))
ax.barh(y+.2, s.customer_share_pct, .38, color=BLUE, label='% of buyers'); ax.barh(y-.2, s.spend_share_pct, .38, color=ORANGE, label='% of identified net spend')
ax.set_yticks(y, s.index); ax.legend(frameon=False)
for yy, a, b in zip(y, s.customer_share_pct, s.spend_share_pct):
    ax.text(a+.6, yy+.2, f'{a:.0f}', va='center', fontsize=8); ax.text(b+.6, yy-.2, f'{b:.0f}', va='center', fontsize=8)
finish(ax, 'Champions are a fifth of buyers and most of the spend', 'rfm_segment_share.png')
rf = t.pivot_table(index='r', columns='f', values='monetary', aggfunc='size', fill_value=0).sort_index(ascending=False)
fig, ax = plt.subplots(figsize=(6.5,4.5)); ax.imshow(rf, cmap='Blues', aspect='auto')
ax.set_xticks(range(5), ['1','2','3-4','5-9','10+']); ax.set_yticks(range(5), rf.index); ax.set_xlabel('orders (F band)'); ax.set_ylabel('recency score (5 = recent)')
for i in range(5):
    for j in range(5): ax.text(j, i, f'{rf.iat[i,j]:,}', ha='center', va='center', color='white' if rf.iat[i,j] > rf.values.max()/2 else '#111', fontsize=9)
finish(ax, 'Customers by recency and order count', 'rfm_grid.png')
"""),
('md', "## 3. Dependence on high-value customers and repeat purchasing"),
('code', """
v = t.monetary.sort_values(ascending=False)
for share in (.01,.05,.10,.20): n = int(len(v)*share); print(f'top {share:.0%} ({n:,} customers): {100*v.head(n).sum()/v.sum():.1f}% of identified net spend')
rep = t.frequency > 1
print(f"buyers with 2+ orders {100*rep.mean():.1f}%; their share of net spend {100*t[rep].monetary.sum()/t.monetary.sum():.1f}%")
"""),
('md', """
## 4. Who is becoming inactive?
Gaps are days between a customer's successive purchase days. Observed gaps understate the true ones, because long gaps still in progress are not in them.
"""),
('code', """
g = cu.purchase_gaps(m).gap; print(g.quantile([.25,.5,.75,.9]))
quiet = t[t.recency_days > g.quantile(.9)]; print(f"silent longer than 90% of observed gaps: {len(quiet):,} customers, {quiet.monetary.sum():,.0f} past net spend")
o = cu.overdue(m, t); print(f"silent > 3x their own usual gap: {len(o):,} customers, {o.monetary.sum():,.0f} past net spend")
display(o.groupby('segment').agg(customers=('monetary','size'), past_net_spend=('monetary','sum')))
o.head(10)[['segment','monetary','frequency','recency_days','median','times_usual_gap']]
"""),
('md', """
## 5. Do the segments tell us anything about what happens next?
Segments are rebuilt with data **before 10 Dec 2010 only**, then the following 12 months are observed. Buying again and
later spend are not used in the rules, so this is a fair check (unlike comparing spend between segments). History here is one year, not two.
"""),
('code', """
ft, fw = cu.forward_outcome(m); display(fw)
x = pd.crosstab(ft.segment, ft.bought_again).drop('No net spend')
chi2, pv, dof, _ = chi2_contingency(x); print(f"chi-square {chi2:.0f}, df {dof}, p={pv:.1e}, Cramer's V {np.sqrt(chi2/x.values.sum()):.2f}")
k = ft.groupby('segment').bought_again.agg(['sum','size']); lo, hi = cu.wilson(k['sum'], k['size'])
ci = pd.DataFrame({'pct':100*k['sum']/k['size'], 'low_95':100*lo, 'high_95':100*hi, 'n':k['size']}).drop('No net spend').sort_values('pct'); display(ci)
fig, ax = plt.subplots(figsize=(9,3.8)); ax.barh(ci.index, ci.pct, color=BLUE, xerr=[ci.pct-ci.low_95, ci.high_95-ci.pct], capsize=3)
ax.set_xlabel('% who bought again in the next 12 months (95% interval)'); ax.set_xlim(0,100)
finish(ax, 'Segments at Dec 2010 and what happened next', 'rfm_forward.png')
"""),
('md', "## 6. Where did identified sales change between the two years?"),
('code', "mv = cu.year_movement(m); print(mv.sum()); mv"),
('md', "## 7. Sensitivity of segment assignment"),
('code', """
inv, rows, matched = cu.fully_reversed_invoices(m)
assert matched == (p.cancel_evidence == 'exact_reversal')[p.is_merch_cancel & p.has_customer].sum()
out = []
for name, alt in [('without repeated lines', m[~m.is_repeat_line]), ('without two large reversed orders', m[~m.is_extreme_reversed]),
                  (f'without {len(inv)} fully reversed invoices and their credits', m[~m.raw_row.isin(rows)])]:
    a = cu.rfm(alt); both = t.index.intersection(a.index)
    out.append({'scenario':name, 'buyers':len(a), 'segment_changed':int((t.segment[both] != a.segment[both]).sum()),
                'champion_spend_share_pct': cu.segment_table(a).spend_share_pct['Champions']})
pd.DataFrame(out)
"""),
('code', "t.to_csv(ROOT/'data/processed/customer_rfm.csv'); print('saved customer list to data/processed/customer_rfm.csv')"),
])

build("04_Cohort_Retention_Analysis", [
('md', """
# 04. Cohort retention
**Question:** after a first observed purchase, how many customers buy again, and when do they stop appearing?

- A cohort is the month of the first purchase **in this data**. The December 2009 cohort is mostly existing customers and is left out of pooled figures.
- Month *k* retention = share of the cohort with a purchase in that calendar month (not cumulative).
- December 2011 is partial and excluded from the matrix. Blank = not yet observable.
- Not buying in a month is not churn. Source is a mirror copy; official verification is pending.
"""),
('code', HEAD),
('code', """
c = cu.cohorts(m); mat = cu.matrix(c); size = c[c.k==0].set_index('cohort')['size']
pd.DataFrame({'size':size}).T
"""),
('md', "## 1. Retention matrix"),
('code', """
show = mat.drop(pd.Period('2011-12','M'), errors='ignore'); display(show.round(1))
body = show.drop(columns=0)
fig, ax = plt.subplots(figsize=(13,8)); im = ax.imshow(np.ma.masked_invalid(body.to_numpy()), cmap='Blues', vmin=0, vmax=50, aspect='auto')
ax.set_xticks(range(body.shape[1]), body.columns); ax.set_yticks(range(len(body)), [f"{x}{' *' if str(x)=='2009-12' else ''}  (n={size[x]})" for x in body.index])
for i in range(body.shape[0]):
    for j in range(body.shape[1]):
        v = body.iat[i,j]
        if not np.isnan(v): ax.text(j, i, f'{v:.0f}', ha='center', va='center', fontsize=7, color='white' if v>28 else '#111')
ax.set_xlabel('months since first purchase   (* existing customers likely; blank = not observable)'); fig.colorbar(im, ax=ax, label='% active (scale capped at 50)')
finish(ax, 'Share of each cohort buying in month k', 'cohort_heatmap.png')
"""),
('md', "## 2. Pooled curve and the largest drops"),
('code', """
pc = cu.pooled_curve(c); pc['step_change_points'] = pc.retention_pct.diff(); display(pc.head(13))
fig, ax = plt.subplots(figsize=(9,3.6)); q = pc[pc.cohorts>=6]; ax.plot(q.index, q.retention_pct, marker='o', color=BLUE); ax.set_ylim(0,105)
ax.set_xlabel('months since first purchase'); ax.set_ylabel('% active'); ax.grid(axis='y', alpha=.25)
finish(ax, 'The large drop is after the first month (cohorts from Jan 2010)', 'retention_curve.png')
"""),
('md', """
## 3. Time to the second purchase (handles unfinished observation)
Kaplan-Meier: customers not yet seen again count as "still waiting" for as long as they could be observed.
"""),
('code', """
cf = cu.customer_first(m); new = cf[cf.cohort > pd.Period('2009-12','M')]
km = cu.kaplan_meier(new)
for d in (30,60,90,180,365): print(f'second purchase day within {d:>3} days: {km.repeated_pct[km.index<=d].iloc[-1]:.1f}%')
fig, ax = plt.subplots(figsize=(9,3.6)); ax.step(km.index, km.repeated_pct, where='post', color=BLUE); ax.set_xlim(0,540); ax.set_ylim(0,100)
ax.set_xlabel('days since first purchase'); ax.set_ylabel('% with a second purchase day'); ax.grid(axis='y', alpha=.25)
finish(ax, 'Cumulative share buying a second time (first seen 2010 onward)', 'second_purchase_km.png')
"""),
('md', "## 4. Stronger and weaker cohorts (90-day repeat, equal follow-up for everyone)"),
('code', """
cr = cu.cohort_repeat(cf); display(cr)
x = np.c_[cr.repeated, cr.customers-cr.repeated]; chi2, pv, dof, _ = chi2_contingency(x)
print(f"cohorts differ: chi-square {chi2:.0f}, df {dof}, p={pv:.1e}, Cramer's V {np.sqrt(chi2/x.sum()):.2f}")
fig, ax = plt.subplots(figsize=(11,3.8)); xs = cr.index.astype(str)
ax.errorbar(xs, cr.repeat_pct, yerr=[cr.repeat_pct-cr.low_95, cr.high_95-cr.repeat_pct], fmt='o', color=BLUE, capsize=3)
ax.tick_params(axis='x', rotation=90); ax.set_ylim(0,70); ax.set_ylabel('% repeating within 90 days'); ax.grid(axis='y', alpha=.25)
finish(ax, '90-day repeat rate by cohort, with 95% intervals', 'cohort_repeat_90.png')
months = cr.index.month <= 8
for y in (2010, 2011):
    g = cr[months & (cr.index.year==y)]; n, k = g.customers.sum(), g.repeated.sum(); lo, hi = cu.wilson(k, n)
    print(f'Jan-Aug {y} cohorts: {n:,} customers, {100*k/n:.1f}% repeat within 90 days ({100*lo:.1f}-{100*hi:.1f})')
"""),
('md', "## 5. Calendar effect"),
('code', """
a = c[(c.cohort > pd.Period('2009-12','M')) & (c.k > 0) & (c.month < pd.Period('2011-12','M'))]
rows = []
for month, g in a.groupby('month'):
    older = size[(size.index > pd.Period('2009-12','M')) & (size.index < month)].sum()
    rows.append((str(month), 100*g.active.sum()/older, older))
cal = pd.DataFrame(rows, columns=['calendar_month','active_pct_of_earlier_cohorts','customers']).set_index('calendar_month'); cal
"""),
('md', "## 6. Does the first day's spend relate to coming back?"),
('code', """
fv = cu.first_value_quartiles(cf); fv['repeat_90d_pct'] = 100*fv.repeated/fv.customers; display(fv)
x = np.c_[fv.repeated, fv.customers-fv.repeated]; chi2, pv, dof, _ = chi2_contingency(x)
print(f"chi-square {chi2:.0f}, df {dof}, p={pv:.1e}, Cramer's V {np.sqrt(chi2/x.sum()):.2f}")
"""),
])
