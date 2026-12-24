import nbformat as nbf
nb = nbf.v4.new_notebook(); cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# 01. Data audit and cleaning
**Business question:** can revenue, customer and cancellation figures from this data be trusted, and what must be handled first?

**Why it matters:** double-counted days, accounting entries or reversed mistakes would distort every later decision.

**Rule:** no raw row is deleted. Each decision is a flag column, built by `src/cleaning.py`.
""")
code("""
import sys, hashlib
from pathlib import Path
import pandas as pd, numpy as np, matplotlib.pyplot as plt
ROOT = Path.cwd() if (Path.cwd()/'src').exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT/'src'))
import cleaning as cl
pd.set_option('display.float_format', '{:,.2f}'.format)
pd.set_option('display.width', 160)
""")
md("""
## 1. Source and integrity
The working file is a **mirror** (R package `onlineretail2`), not the official UCI download. See `reports/data_provenance.md`.
The checksum makes sure the raw file has not changed.
""")
code("""
RAW = ROOT/'data/raw/onlineretail2.rda'
EXPECTED = 'be2480b1fcb1fa123f90d731f63ab3cf44f6c97cba0a38eabee93759d411c6f7'
before = cl.sha256(RAW); assert before == EXPECTED, 'raw file differs from the audited one'
df = cl.build(RAW, ROOT/'config/stockcode_classes.csv')
assert cl.sha256(RAW) == before
assert len(df) == 1_067_371
df[cl.RAW_COLS].dtypes.to_frame('dtype').assign(missing=df[cl.RAW_COLS].isna().sum())
""")
md("""
## 2. The sheet overlap
Both sheets contain 1-9 December 2010. A row is treated as an export copy only when **all** of these hold:

1. it comes from the first sheet;
2. its invoice number also exists in the second sheet;
3. that whole invoice matches: all eight fields, and the same number of occurrences of each line.

A customer buying the same thing again gets a new invoice number, so it cannot meet rule 2.
A repeated line *inside* one sheet is not touched by this rule. The function stops with an error if any shared invoice differs.
""")
code("""
ov = df[df.is_overlap_copy]
second = df[(df.source_sheet == cl.SHEETS[1]) & df.Invoice.isin(ov.Invoice)]
start, end = df[df.source_sheet == cl.SHEETS[1]].InvoiceDate.min(), df[df.source_sheet == cl.SHEETS[0]].InvoiceDate.max()
window_a = df[(df.source_sheet == cl.SHEETS[0]) & (df.InvoiceDate >= start)]
window_b = df[(df.source_sheet == cl.SHEETS[1]) & (df.InvoiceDate <= end)]
print(f'window {start} to {end}')
print(f'rows in window: first sheet {len(window_a):,}, second sheet {len(window_b):,}')
print(f'shared invoices {ov.Invoice.nunique():,}; rows flagged {len(ov):,}; matching rows kept {len(second):,}')
assert len(ov) == len(window_a) == len(window_b) == len(second) == 22_523
assert set(window_a.Invoice) == set(window_b.Invoice) == set(ov.Invoice)
inv = ov.groupby('Invoice').agg(invoice_time=('InvoiceDate','min'), lines=('raw_row','size'),
        value=('line_value','sum'), first_raw_row=('raw_row','min'), last_raw_row=('raw_row','max'))
inv.to_csv(ROOT/'reports/overlap_invoices.csv')
print(f'value double-counted if stacked (all line types): GBP {ov.line_value.sum():,.2f}')
inv.head()
""")
md("""
## 3. Line classification
`txn_type` says what a line *is*; `item_class` says whether it is merchandise. A negative quantity is not automatically a cancellation:

| txn_type | Rule |
|---|---|
| sale | not C/A, quantity > 0, price > 0 |
| cancellation | C invoice, quantity < 0 (a cancellation or credit note; **not proof of a return**) |
| stock_adjustment | not C, quantity < 0, price 0 |
| zero_price | quantity > 0, price 0 |
| accounting_adjustment | A invoice |
| credit_note_positive_qty | C invoice with positive quantity |
""")
code("""
base = df[~df.is_overlap_copy]
pd.crosstab(base.txn_type, base.item_class, margins=True)
""")
code("""
adj = base[base.txn_type == 'stock_adjustment']
print(len(adj), 'stock adjustment lines;', f'{-adj.Quantity.sum():,.0f}', 'units;', adj.has_customer.sum(), 'with a customer')
note = adj.Description.str.strip().str.lower()
print(f'no description: {note.isna().mean():.1%}')
note.value_counts().head(10)
""")
md("""
### Cancellation evidence
The data does not link a credit note to its original sale. `cancel_evidence` is our own matching, so treat it as evidence, not fact.
""")
code("""
c = df[df.is_merch_cancel]
ev = c.groupby('cancel_evidence').agg(lines=('raw_row','size'), value=('line_value','sum'))
ev['share_of_value_pct'] = 100*ev.value/ev.value.sum()
big = c.is_extreme_reversed
ev['share_excl_2_large_pct'] = (100*c[~big].groupby('cancel_evidence').line_value.sum()/c[~big].line_value.sum())
ev
""")
md("""
## 4. Missing customer IDs
Kept for revenue, product and country work. Excluded from RFM and cohorts, so **customer results describe identified customers only**.
""")
code("""
s = df[df.is_merch_sale]
miss = s[~s.has_customer]
print(f'merchandise sale lines without ID: {len(miss)/len(s):.2%}; value: {miss.line_value.sum()/s.line_value.sum():.2%}')
uk = s.assign(uk=np.where(s.Country=='United Kingdom','UK','Other'))
print(uk.groupby('uk').apply(lambda g: 100*g.line_value[~g.has_customer].sum()/g.line_value.sum()))
monthly = s.groupby('month').apply(lambda g: 100*g.line_value[~g.has_customer].sum()/g.line_value.sum())
fig, ax = plt.subplots(figsize=(11,3.5))
ax.bar(monthly.index, monthly.values, color='#2a78d6')
ax.set_title('Share of merchandise sales value with no customer ID (%)', loc='left')
ax.tick_params(axis='x', rotation=90); ax.spines[['top','right']].set_visible(False)
ax.set_xlabel('month (2011-12 covers 9 days only)'); plt.tight_layout(); plt.show()
""")
md("""
## 5. Sensitivity: repeated lines
The data cannot show whether a repeated line is an error or a second scan, so the main analysis **keeps** them. Here they are removed to see what would change.
""")
code("""
r = base[base.is_repeat_line]
print(f'{len(r):,} repeated lines; merchandise sale lines among them: {r.is_merch_sale.sum():,}')
def compare(**kw):
    t = pd.DataFrame({'main': cl.metrics(df), 'alternative': cl.metrics(df, **kw)})
    t['change'] = t.alternative - t['main']; t['change_pct'] = 100*t.change/t['main'].abs()
    return t
compare(include_repeats=False)
""")
code("""
def view(repeats=True, extreme=True):
    k = df
    if not repeats: k = k[~k.is_repeat_line]
    if not extreme: k = k[~k.is_extreme_reversed]
    return k[k.is_merch_sale | k.is_merch_cancel]

def impact(a, b, label):
    out = {}
    for key in ['month','Country','stock_code','CustomerID']:
        x, y = a.groupby(key).line_value.sum(), b.groupby(key).line_value.sum()
        y = y.reindex(x.index, fill_value=0)
        pct = (100*(y-x)/x.abs().replace(0,np.nan)).abs()
        out[key] = {'groups': len(x), 'changed': int((y.sub(x).abs()>0.005).sum()),
                    'max_abs_change_gbp': (y-x).abs().max(), 'median_pct_among_changed': pct[pct>0].median(),
                    'top10_kept': len(set(x.nlargest(10).index) & set(y.nlargest(10).index))}
    print(label); return pd.DataFrame(out).T
impact(view(), view(repeats=False), 'Net merchandise sales: repeats kept vs removed')
""")
code("""
def monetary_band(v):
    m = v[v.is_merch_sale | v.is_merch_cancel].dropna(subset=['CustomerID']).groupby('CustomerID').line_value.sum()
    return pd.qcut(m.rank(method='first'), 5, labels=False)
a, b = monetary_band(view()), monetary_band(view(repeats=False))
print(f'identified customers whose spend quintile changes: {(a != b.reindex(a.index)).sum():,} of {len(a):,}')
""")
md("""
## 6. Sensitivity: the two very large reversed orders
Invoices 541431 / C541433 (74,215 units) and 581483 / C581484 (80,995 units) were each reversed within 20 minutes. "Without" removes **both** the sale and its reversal.
""")
code("""
assert df.is_extreme_reversed.sum() == 4
display(df[df.is_extreme_reversed][['Invoice','InvoiceDate','stock_code','Quantity','Price','line_value','CustomerID']])
compare(include_extreme=False)
""")
code("""
def month_table(v):
    g = v.groupby('month'); gross = v[v.is_merch_sale].groupby('month').line_value.sum()
    canc = v[v.is_merch_cancel].groupby('month').line_value.sum()
    return pd.DataFrame({'gross':gross,'cancel_rate_pct':-100*canc/gross,'net':g.line_value.sum(),
                         'aov':gross/v[v.is_merch_sale].groupby('month').Invoice.nunique()})
w, wo = month_table(view()), month_table(view(extreme=False))
both = w.join(wo, lsuffix='_with', rsuffix='_without')
display(both.loc[['2011-01','2011-12']].T)
fig, ax = plt.subplots(figsize=(11,3.8))
ax.plot(w.index, w.cancel_rate_pct, color='#2a78d6', marker='o', label='with the two orders')
ax.plot(wo.index, wo.cancel_rate_pct, color='#eb6834', marker='o', label='without')
ax.set_title('Cancellation value as % of gross merchandise sales', loc='left'); ax.legend(frameon=False)
ax.tick_params(axis='x', rotation=90); ax.spines[['top','right']].set_visible(False)
ax.set_xlabel('month (2011-12 covers 9 days only)'); plt.tight_layout(); plt.show()
display(impact(view(), view(extreme=False), 'Net merchandise sales with vs without'))
for cust, part in df[df.is_extreme_reversed].groupby('CustomerID'):
    v = view(); v = v[v.CustomerID == cust]
    sales, canc = v[v.is_merch_sale].line_value.sum(), v[v.is_merch_cancel].line_value.sum()
    pair = part[part.line_value>0].line_value.sum()
    print(f'customer {cust:.0f}: gross {sales:,.0f} (without pair {sales-pair:,.0f}); net {sales+canc:,.0f}')
""")
md("""
## 7. Save and reconcile
Every raw row is written out with its flags. Later notebooks and PostgreSQL read this file.
""")
code("""
role = np.select([df.is_overlap_copy, df.item_class!='merchandise', df.is_merch_sale, df.is_merch_cancel],
                 ['overlap copy','non-merchandise','merchandise sale','merchandise cancellation'], default='merchandise, not revenue')
recon = df.groupby(role).agg(rows=('raw_row','size'), value=('line_value','sum'))
assert recon.rows.sum() == len(df)
assert abs(recon.value.sum() - (df.Quantity*df.Price).sum()) < 0.01
out = ROOT/'data/processed/transactions_flagged.parquet'
df.to_parquet(out, index=False)
assert len(pd.read_parquet(out, columns=['raw_row'])) == len(df)
recon
""")
md("""
## 8. What this means for the business
These are data-quality findings; revenue and customer findings come in later notebooks.

- **Two reversed orders are about a third of cancellation value.** Reading them as ordinary revenue leakage would point effort at the wrong problem. They look like entry mistakes, although the data cannot prove it. *Action to consider:* a confirmation step for unusually large quantities.
- **13% of merchandise sales value has no customer ID** (14.9% for the UK, 2.2% elsewhere), so retention work cannot see it. *Action to consider:* find out which order routes do not record an ID.
- **Stock adjustments are mostly unexplained.** *Action to consider:* require a reason code.
- **Reports built by stacking the two sheets** would overstate early December 2010.

**Limits:** the source is a mirror; cancellations are not confirmed returns; 2011-12 is partial; history starts in December 2009.
""")
nb["cells"] = cells
nb.metadata["kernelspec"] = {"name":"python3","display_name":"Python 3","language":"python"}
nbf.write(nb, "notebooks/01_Data_Audit_and_Cleaning.ipynb")
