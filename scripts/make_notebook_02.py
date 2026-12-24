import nbformat as nbf
nb = nbf.v4.new_notebook(); cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# 02. Revenue and sales trends
**Question:** how is revenue performing, what is driving the change, and where is it exposed?

**Definitions** (merchandise only): gross sales; cancellations/credit notes (negative); net = gross + cancellations.
**Cancellations are dated when the credit note was recorded**, because the data does not link it to the original sale.
So a month's net can include credits for earlier months' sales, and recent sales can still be cancelled after the data ends.

**Years:** Y1 = Dec 2009-Nov 2010, Y2 = Dec 2010-Nov 2011. **December 2011 covers 1-9 only.**
Source is a mirror copy; official UCI verification is pending. Findings are written up in `reports/revenue_findings.md`.
""")
code("""
import sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from scipy.stats import wilcoxon, spearmanr, kruskal
ROOT = Path.cwd() if (Path.cwd()/'src').exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT/'src')); import revenue as rv
FIG = ROOT/'reports/figures'; FIG.mkdir(exist_ok=True)
pd.set_option('display.float_format', '{:,.2f}'.format); pd.set_option('display.width', 180)
BLUE, ORANGE = '#2a78d6', '#eb6834'
def finish(ax, title, name):
    ax.set_title(title, loc='left'); ax.spines[['top','right']].set_visible(False); ax.grid(axis='y', alpha=.25)
    plt.tight_layout(); plt.savefig(FIG/name, dpi=150); plt.show()
p = pd.read_parquet(ROOT/'data/processed/transactions_flagged.parquet')
m, mx = rv.base(p), rv.base(p, include_extreme=False)
print(f"raw rows {len(p):,} | overlap copies excluded {p.is_overlap_copy.sum():,} | analytical rows {(~p.is_overlap_copy).sum():,} | merchandise revenue rows {len(m):,}")
""")
md("## 1. Monthly performance")
code("""
mon = rv.monthly(m); mon[['gross','cancellations','net','orders','aov','trading_days','net_per_trading_day','mom_growth_pct','yoy_growth_pct','is_partial_month']]
""")
code("""
mo = ['Dec','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov']; x = np.arange(12)
fig, ax = plt.subplots(figsize=(10,4))
ax.bar(x-.2, mon.net.iloc[:12]/1000, .38, color=BLUE, label='Y1 (Dec 09 - Nov 10)')
ax.bar(x+.2, mon.net.iloc[12:24]/1000, .38, color=ORANGE, label='Y2 (Dec 10 - Nov 11)')
ax.set_xticks(x, mo); ax.set_ylabel('net sales, GBP thousand'); ax.legend(frameon=False)
finish(ax, 'Net merchandise sales by month: the same autumn peak in both years', 'monthly_net_y1_y2.png')
fig, ax = plt.subplots(figsize=(10,3.6))
ax.plot(mo, mon.orders.iloc[:12], color=BLUE, marker='o', label='Y1'); ax.plot(mo, mon.orders.iloc[12:24], color=ORANGE, marker='o', label='Y2')
ax.set_ylim(0); ax.set_ylabel('sale orders'); ax.legend(frameon=False); finish(ax, 'Orders per month', 'monthly_orders.png')
fig, ax = plt.subplots(figsize=(10,3.6))
ax.plot(mo, mon.aov.iloc[:12], color=BLUE, marker='o', label='Y1'); ax.plot(mo, mon.aov.iloc[12:24], color=ORANGE, marker='o', label='Y2')
ax.set_ylim(0); ax.set_ylabel('GBP'); ax.legend(frameon=False); finish(ax, 'Average order value (gross)', 'monthly_aov.png')
""")
md("## 2. Full years, quarters and December like for like")
code("""
ann = rv.summary(m[m.year_label!='Dec 2011 (1-9)'], 'year_label'); annx = rv.summary(mx[mx.year_label!='Dec 2011 (1-9)'], 'year_label')
def change(t): 
    u = t.T; u['change_pct'] = 100*(u.Y2/u.Y1-1); return u
print('All transactions'); display(change(ann)); print('Without the two large reversed orders'); display(change(annx))
q = rv.quarterly(m); display(q[['net','orders','aov']].unstack(0))
rv.like_for_like_december(m)[['gross','cancellations','net','orders','trading_days','aov']]
""")
md("""
## 3. What drove the change?
Gross sales = units x average value per unit. A product-matched index asks whether the same product sold for more.
It uses *unit value* (value / units), which also moves when the customer mix or order size changes, so it is not a list-price index.
""")
code("""
display(rv.price_index(m))
ident = rv.by_identification(m); ident['value_per_unit'] = ident.gross/ident.units
ident[['gross','net','orders','units','value_per_unit','aov']]
""")
code("""
t = ident.net.unstack()/1e6
fig, ax = plt.subplots(figsize=(6.5,4))
ax.bar(['Y1','Y2'], t['with ID'], color=BLUE, label='with customer ID')
ax.bar(['Y1','Y2'], t['no ID'], bottom=t['with ID'], color=ORANGE, label='no customer ID', edgecolor='white', linewidth=2)
for i,y in enumerate(['Y1','Y2']):
    ax.text(i, t.loc[y,'with ID']/2, f"{t.loc[y,'with ID']:.2f}m", ha='center', color='white')
    ax.text(i, t.loc[y].sum()+.1, f"{t.loc[y].sum():.2f}m", ha='center')
ax.set_ylim(0,11.5); ax.legend(frameon=False, loc='upper center', ncol=2); ax.set_ylabel('net sales, GBP million')
finish(ax, 'All net growth is in sales without a customer ID', 'identified_vs_not.png')
""")
md("Orders carrying a dotcom postage charge (`DOT`) can be separated, which helps locate the orders without an ID.")
code("""
rv.dotcom_orders(p, m)
""")
md("""
## 4. How certain is the year-on-year change?
These 24 months are the whole record, not a random sample. The interval shows how sensitive the growth figure is to
which months happen to be strong. The Wilcoxon test asks whether months typically moved in one direction (12 pairs: low power).
""")
code("""
est, ci = rv.yoy_bootstrap(mon)
d = mon.net.iloc[12:24].to_numpy() - mon.net.iloc[:12].to_numpy()
w = wilcoxon(d); ranks = pd.Series(np.abs(d)).rank()
rbc = (ranks[d>0].sum() - ranks[d<0].sum())/ranks.sum()
print(f'net growth {est:.1f}%  95% bootstrap interval {ci[0]:.1f}% to {ci[1]:.1f}%')
print(f'months up {int((d>0).sum())}/12; median monthly change {np.median(100*d/mon.net.iloc[:12].to_numpy()):.1f}%; Wilcoxon p={w.pvalue:.3f}; rank-biserial {rbc:.2f}')
med, diff, ci2, delta = rv.median_order_value_change(m)
print(f"median order value Y1 {med.Y1:.2f}, Y2 {med.Y2:.2f}; difference {diff:.2f} (95% customer-bootstrap {ci2[0]:.2f} to {ci2[1]:.2f}); Cliff's delta {delta:.3f}")
""")
md("""
## 5. Seasonality and purchasing patterns
Daily sales are skewed, so rank tests with effect sizes are used. Neighbouring days are related, which makes p-values
optimistic; read the effect size first. Two years show a repeat, not a law.
""")
code("""
r = spearmanr(mon.net.iloc[:12], mon.net.iloc[12:24]); print(f'month-of-year rank correlation Y1 vs Y2: {r.statistic:.2f} (p={r.pvalue:.4f}, n=12)')
s = m[m.is_merch_sale & (m.year_label!='Dec 2011 (1-9)')]
daily = s.groupby(['year_label','day']).line_value.sum().reset_index()
daily['peak'] = daily.day.dt.month.isin([9,10,11])
for y, g in daily.groupby('year_label'):
    delta, pv = rv.cliffs_delta(g[g.peak].line_value, g[~g.peak].line_value)
    net = mon.net.iloc[:12] if y=='Y1' else mon.net.iloc[12:24]
    print(f"{y}: median day Sep-Nov {g[g.peak].line_value.median():,.0f} vs rest {g[~g.peak].line_value.median():,.0f}; Cliff's delta {delta:.2f}; p={pv:.1e}; Sep-Nov share of year net {100*net.iloc[9:].sum()/net.sum():.1f}%")
wd = daily[daily.day.dt.dayofweek!=5]
groups = [g.line_value.to_numpy() for _, g in wd.groupby(wd.day.dt.dayofweek)]
H, pv = kruskal(*groups); print(f'weekday differences (Saturday omitted): H={H:.1f}, p={pv:.1e}, epsilon-squared={H/(len(wd)-1):.3f}')
dow, hour = rv.weekday_hour(m); dow['gross_per_trading_day'] = dow.gross/dow.trading_days; dow.index = dow.index.map(dict(zip(range(1,8),['Mon','Tue','Wed','Thu','Fri','Sat','Sun'])))
display(dow); 
fig, ax = plt.subplots(figsize=(9,3.5)); ax.bar(hour.index, hour.gross/1e6, color=BLUE); ax.set_xlabel('hour of day'); ax.set_ylabel('GBP million')
finish(ax, 'Gross sales by hour of order (both years plus Dec 2011)', 'sales_by_hour.png')
print(f"share of gross between 10:00 and 15:59: {100*hour.gross.loc[10:15].sum()/hour.gross.sum():.1f}%")
""")
md("""
## 6. Unusually strong or weak periods
Each week is compared with the median of the nine weeks around it, so the autumn ramp is not itself flagged.
|robust z| > 3.5 is flagged. Holiday closures and weeks with fewer than 4 trading days are not scored.
""")
code("""
wk = rv.weekly_anomalies(m); wkx = rv.weekly_anomalies(mx)
print('Flagged weeks (all data)'); display(wk[wk.flag][['net','local_median','robust_z','days','largest_order_share_pct']])
print('Flagged weeks without the two large orders'); display(wkx[wkx.flag][['net','local_median','robust_z','days','largest_order_share_pct']])
fig, ax = plt.subplots(figsize=(11,3.8))
ax.plot(wk.index, wk.net/1000, color=BLUE, label='weekly net'); ax.plot(wk.index, wk.local_median/1000, color='#777', ls='--', label='local median')
f = wk[wk.flag]; ax.scatter(f.index, f.net/1000, color=ORANGE, zorder=3, s=60, label='flagged')
ax.set_ylabel('GBP thousand'); ax.legend(frameon=False); finish(ax, 'Weekly net sales and unusual weeks', 'weekly_unusual.png')
print('April per trading day'); mon.loc[['2010-04','2011-04','2010-05','2011-05'], ['net','trading_days','net_per_trading_day','orders']]
""")
md("## 7. Country contribution (overview only; the geographic deep-dive is a later phase)")
code("""
c = rv.countries(m); display(c.head(10))
uk = c.loc['United Kingdom']; rest = c.drop('United Kingdom')[['Y1','Y2']].sum()
print(f"UK change {100*(uk.Y2/uk.Y1-1):.1f}% | all other countries {100*(rest.Y2/rest.Y1-1):.1f}%")
top = c.head(8).iloc[::-1]; y = np.arange(len(top))
fig, ax = plt.subplots(figsize=(9,4)); ax.barh(y, top.change/1000, color=np.where(top.change>0, BLUE, ORANGE)); ax.set_yticks(y, top.index)
ax.axvline(0, color='#333', lw=1); ax.set_xlabel('change in net sales Y1 to Y2, GBP thousand'); ax.grid(False)
finish(ax, 'Change by country (eight largest in Y2)', 'country_change.png')
""")
md("## 8. Revenue concentration (identified customers; segmentation comes in Phase 5)")
code("""
display(rv.concentration(m))
fig, ax = plt.subplots(figsize=(5.5,4.5))
for y, col in [('Y1',BLUE),('Y2',ORANGE)]:
    v = rv.customer_values(m, y).clip(lower=0); ax.plot(np.linspace(0,100,len(v)+1), np.r_[0, 100*v.cumsum()/v.sum()], color=col, label=y)
ax.plot([0,100],[0,100], color='#999', ls=':', label='equal spend'); ax.set_xlabel('% of identified customers, largest first'); ax.set_ylabel('% of their net sales'); ax.legend(frameon=False)
finish(ax, 'A small group of customers carries most sales', 'concentration.png')
""")
md("## 9. Service revenue, manual adjustments and fees (reported separately; not lost revenue)")
code("""
rv.non_merchandise(p)
""")
nb["cells"] = cells
nb.metadata["kernelspec"] = {"name":"python3","display_name":"Python 3","language":"python"}
nbf.write(nb, "notebooks/02_Revenue_and_Sales_Analysis.ipynb")
