# Phase 1: data audit, handling rules and roadmap

Status: approved, with the additions in section 0. Sections 1-5 record the Phase 1 state; section 0 supersedes them where they differ.

## 0. Decisions and results after review

**Overlap (22,523 rows, 1,088 invoices, 1 Dec 2010 08:26 to 9 Dec 2010 20:01).** A first-sheet row is set aside only if its
invoice number is also in the second sheet and the whole invoice matches on all eight fields, with the same number of
occurrences of each line. Every row of both sheets inside the window meets this. A repeat purchase would carry a new
invoice number. Invoice list: `overlap_invoices.csv`. Stacking the sheets would double-count GBP 377,488 (all line types).

**Repeated lines (11,812).** Kept and flagged. Removing them changes gross sales by -0.29%, net sales by -0.28%,
AOV by -0.29% and the cancellation rate from 3.65% to 3.65%. The top 10 months, countries, products and customers by net
sales are unchanged; 56 of 5,875 identified customers change spend quintile.

**Two large reversed orders.** Invoices 541431/C541433 and 581483/C581484. "Without" removes sale and reversal.

| Metric | With | Without |
|---|---|---|
| Gross sales | 19,700,954 | 19,455,301 |
| Cancellations | -719,693 | -474,040 |
| Net sales | 18,981,262 | 18,981,262 |
| Cancellation rate | 3.65% | 2.44% |
| AOV (gross) | 498.56 | 492.36 |
| Units cancelled | 469,882 | 314,672 |

**Missing customer IDs.** Kept in revenue, product and country work; excluded from RFM and cohorts. 13.08% of
merchandise sale value (22.35% of lines) has no ID, so customer results describe identified customers only.

**Cancellations.** Classified by `txn_type` and `item_class`; stock adjustments are separate. A credit note is not
assumed to be a product return.

**Raw data and provenance.** The raw file is never written; its checksum is asserted. See `data_provenance.md`.
The official UCI file has not yet been compared.

**Scope.** All six modules are mandatory: revenue; retention and cohorts; RFM; products; cancellations and leakage;
geography.

## 1. Source of the data used

The UCI site was blocked from my workspace. I used the copy in the R package `onlineretail2`
(github.com/allanvc/onlineretail2, commit 35b2729), which states it includes the data with the donor's
permission, for non-commercial use. UCI lists the dataset as CC BY 4.0.

- File: `onlineretail2.rda`, SHA-256 `be2480b1...d411c6f7`
- Row count (1,067,371) and date range match UCI's page. That does not prove every cell is identical.
- For your portfolio, download `online_retail_II.xlsx` (43.5 MB) from UCI yourself and cite UCI.
  We re-run the audit on it in Phase 2 and compare.
- Not inspected: the Excel file itself, so sheet names, Excel cell types and original column names.
  This copy names the column `CustomerID`; yours may say `Customer ID`.

## 2. Structure

| Column | Type in this copy | Missing | Note |
|---|---|---|---|
| Invoice | text | 0 | 53,628 distinct; prefixes C (19,494 rows) and A (6 rows) |
| StockCode | text | 0 | 5,304 distinct; includes non-product codes |
| Description | text | 4,382 | 1,214 codes have more than one description |
| Quantity | number | 0 | -80,995 to 80,995 |
| InvoiceDate | datetime | 0 | 1 Dec 2009 07:45 to 9 Dec 2011 12:50 |
| Price | number (GBP) | 0 | -53,594.36 to 38,970 |
| CustomerID | number | 243,007 (22.77%) | 5,942 distinct |
| Country | text | 0 | 43 values, including "Unspecified" and "European Community" |

Two blocks, matching the two yearly sheets: 525,461 rows (to 9 Dec 2010) and 541,910 rows (from 1 Dec 2010).

## 3. Data-quality problems

| Problem | Evidence | Why it matters |
|---|---|---|
| The two blocks overlap | 1-9 Dec 2010: 22,523 rows appear identically in both | Concatenating the sheets double-counts nine days |
| Repeated lines within a block | 11,812 extra rows, GBP 54,228 (signed) | Could be real repeat scans or errors |
| Cancellations | 19,493 C rows with negative quantity; 1 C row is positive (a Manual entry) | The prefix is reliable but not perfect |
| Negative quantity without C | 3,457 rows, all price 0, all without customer; notes such as "damaged", "missing" | Stock adjustments, not customer returns |
| Zero price | 6,202 rows | No revenue; includes adjustments |
| Bad-debt entries | 6 "A" invoices, some with negative price | Accounting entries, not sales |
| Non-product codes | POST, DOT, C2, M, D, S, BANK CHARGES, AMAZONFEE, CRUK, tests, vouchers and others | Distort product rankings and order value |
| Missing CustomerID | 22.67% of sale rows, 15.35% of sale value; monthly share 8.5% to 29.9% | Customer analysis covers a subset, unevenly over time |
| Extreme orders | 80,995 and 74,215 units, each reversed minutes later | The two are 34.1% of product cancellation value |
| Code case variants | 173 | Same product split in two |
| Customers in several countries | 13 | Needs one rule for country assignment |
| Partial month | Dec 2011 stops on the 9th | Looks like a collapse if charted as a full month |

## 4. Proposed handling rules

Raw data stays untouched. Each rule becomes a flag column so any figure can be traced.

1. **Sheet overlap:** keep one copy (the second block's).
2. **Repeated lines within a sheet:** *your decision.* I recommend keeping and flagging them, then showing
   how results change without them. An identical line can be a real second scan, and the data cannot tell.
3. **Cancellations:** C prefix and negative quantity. Keep them, and net them against sales in the month
   the cancellation was recorded.
4. **Returns:** the data has no field separating a return from a cancellation. We report one measure,
   "cancellations and credit notes", and do not claim a return rate.
5. **Negative quantity without C, zero price, A invoices:** exclude from revenue; summarise separately.
6. **Non-product codes:** classify from an explicit list, not a pattern. Postage and carriage are reported as
   service revenue. Fees, manual entries, discounts and bad debt are reported as adjustments.
   Real items with unusual codes (DCGS..., vouchers) get reviewed one by one.
7. **Missing CustomerID:** keep for revenue, product and country work; exclude from RFM and cohorts. No imputation.
8. **Extreme reversed orders:** keep and flag; show cancellation results with and without them.
9. **Descriptions and codes:** upper-case codes; use the most frequent description per code.

Definitions (merchandise lines only):
- Gross sales = quantity x price, non-C lines, quantity > 0, price > 0
- Cancellations = quantity x price, C lines with negative quantity (a negative number)
- Net sales = gross sales + cancellations
- AOV = gross sales / distinct sale invoices

**Provisional** figures (overlap removed, other repeats kept, codes picked by a simple 5-digit pattern that
also drops some real items): gross GBP 19.70M, cancellations GBP 0.72M (3.65%), net GBP 18.98M.
These will change in Phase 2 and should not be quoted.

## 5. Early observations that shape the design

- The UK is 85.2% of raw positive sales value, so other countries have much smaller samples.
- 5,852 identified buyers; 72.4% placed two or more orders.
- The top 20% of identified buyers account for 77.1% of identified sales.
- 951 buyers first appear in December 2009. Many are probably existing customers, because history starts there.
- 88.8% of identified cancellation lines have an earlier purchase of the same item by the same customer.
  The rest may relate to purchases before the data starts, or to code or entry differences.
- UCI notes that many customers are wholesalers, so spend is likely to be highly skewed.

## 6. What the data can answer

**Reasonably well**
- Revenue, order and AOV trends, comparing Dec 2009-Nov 2010 with Dec 2010-Nov 2011
- Product and country contribution, and concentration
- RFM segments and repeat purchasing among identified customers
- Monthly cohort retention
- Which customers have been inactive unusually long
- Value of recorded cancellations by product, country and customer group

**With care**
- Seasonality: only two cycles, so it is a description, not a proven pattern
- Declining products: confounded by new, discontinued and seasonal items
- Country comparisons: few customers outside the UK

**Not answerable**
- Profit or margin (no costs)
- Stock shortages or overstock (no inventory data)
- Why customers cancelled or left
- Confirmed churn
- Effect of promotions or marketing (no campaign data)
- Customer demographics, acquisition channel or acquisition cost
- Market potential of a country

## 7. Analytical choices to be ready to defend

- **RFM:** snapshot date 10 Dec 2011. Recency scored in quantiles; frequency in fixed bands, because many
  customers tie at one order. Segment rules written out as a table before any results.
- **Inactive:** threshold taken from the observed gaps between purchases, not a round number picked in advance.
- **Statistics:** skewed data suggests rank-based tests (Mann-Whitney, Kruskal-Wallis) with effect sizes.
  Do not test whether RFM segments differ in spend: spend helps define them, so the result is circular.
- **Machine learning:** none planned. A repeat-purchase model with a time-based split could be justified
  later; decide after Phase 3. It would not be a churn model.

## 8. Roadmap

| Phase | Work | Output | Done when |
|---|---|---|---|
| 2 | Cleaning, flags, line classification | Notebook 01, processed data, data dictionary | Every raw row is accounted for |
| 3 | PostgreSQL schema, load, validation | schema.sql, data_validation.sql | SQL totals equal pandas totals |
| 4 | Revenue and trends | Notebook 02, revenue_analysis.sql | Findings with stated limits |
| 5 | RFM and cohorts | Notebooks 03-04, two SQL files | Segment rules documented and checked |
| 6 | Cancellations | Notebook 05, cancellation_analysis.sql | With and without extreme orders |
| 7 | Products and countries | Notebook 06, product_analysis.sql | Minimum sample sizes applied |
| 8 | Statistical tests | Notebook 07 | Assumptions and effect sizes reported |
| 9 | Power BI | Star schema, DAX, page specifications | Totals match SQL |
| 10 | Write-up | README, findings, recommendations | Each recommendation traces to a result |

SQL starts early (Phase 3) so that it does real work and cross-checks Python.

Power BI Desktop cannot run in my workspace. I will prepare the model tables, DAX and layouts; you build the
report, and we check its totals against SQL.

## 9. Decisions needed from you

1. Repeated lines within a sheet: keep and flag (recommended), or remove?
2. Approve the other rules in section 4, or say what to change.
3. Approve starting Phase 2.
