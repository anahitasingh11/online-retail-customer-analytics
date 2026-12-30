# Retail Revenue & Customer Retention Intelligence System

**An analytics case study on two years and more than a million lines of online retail transactions: where revenue comes from, which customers carry it, and when they come back.**

Python · PostgreSQL · SQL · pandas · Jupyter · Matplotlib

> **Project status: ongoing.** Data preparation, revenue analysis, customer segmentation, cohort retention and SQL validation are complete. Leakage, product, geographic and dashboard work is planned.

[Findings](#key-findings) · [Insights](#business-insights) · [Methodology](#methodology) · [Validation](#validation) · [Run it](#reproducing-the-analysis) · [Limitations](#limitations)

## The business problem

A retailer can post a stable sales total while the customers it knows are spending less. Without knowing who buys, who has gone quiet and how quickly new buyers return, retention budgets are spread thinly and warning signs are missed.

This project asks how transaction history can be used to understand revenue, find valuable and inactive customers, and improve retention. Investigating revenue leakage is the next planned step.

## Key findings

| Question | Finding |
|---|---:|
| Net merchandise sales, year over year | **+1.8%** |
| Identified-customer sales, year over year | **−2.2%** |
| Champions: share of buyers → share of net spend | **21.6% → 69.0%** |
| Net spend from the top 10% of customers | **63.2%** |
| Buyers with two or more orders | **72.4%** |
| Second purchase day within 90 days / one year | **42.1% / 70.4%** |

<sub>Money is GBP, merchandise only. Year over year compares Dec 2010–Nov 2011 with Dec 2009–Nov 2010. Customer metrics cover identified customers only. The 90-day and one-year figures are Kaplan-Meier estimates for customers first seen from January 2010.</sub>

## Business insights

*Actions are proposals to test; no financial benefit has been estimated.*

### 1. All net growth came from sales with no customer ID

Sales without an ID rose 32.0% while identified sales fell 2.2%. About 56% of the no-ID growth (gross) was in orders carrying a dotcom postage charge. The data cannot say whether buying moved to a channel that records no ID or recording practice changed.

**Proposed action to test:** capture a customer identifier on dotcom and other unidentified orders.

![Net sales with and without a customer ID, by year](reports/figures/identified_vs_not.png)

### 2. About a fifth of buyers account for over two thirds of spend

Champions are 21.6% of identified buyers and 69.0% of identified net spend. The top 1% alone (58 customers) account for 31.0%.

**Proposed action to test:** give the largest accounts named owners and monitor gaps between their orders.

![Share of buyers and net spend by RFM segment](reports/figures/rfm_segment_share.png)

### 3. 442 regular customers have broken their usual rhythm

These customers had at least four purchase days and have been silent for more than three times their own median gap. Their past net spend is £1.52m. The three-times threshold is a chosen screening rule. This is not confirmed churn, nor an estimate of recoverable revenue.

**Proposed action to test:** contact the highest-value accounts first, and measure the response against a held-back group.

### 4. Many customers return, often slowly

An estimated 42.1% of customers first seen from January 2010 bought again on a later day within 90 days, and 70.4% within a year. Some early ones are likely existing customers.

**Proposed action to test:** test follow-ups for first-time buyers at about 30 and 75 days against a held-back group.

![Cumulative share of customers making a second purchase](reports/figures/second_purchase_km.png)

### 5. Sales peaked in autumn in both years

September–November produced 36.1% and 37.5% of net sales in the two years.

**Proposed action to test:** plan capacity and supplier needs before September, checking against operational data.

![Monthly net merchandise sales for both years](reports/figures/monthly_net_y1_y2.png)

Revenue analysis: [Full report](reports/revenue_findings.md)

## Customer segmentation (RFM)

5,852 identified buyers were scored on recency, frequency and net monetary value at 10 December 2011, using [rules fixed before results](reports/rfm_segment_rules.md).

| Segment | Customers | % of buyers | % of net spend |
|---|---:|---:|---:|
| Champions | 1,261 | 21.6 | 69.0 |
| Loyal Customers | 1,319 | 22.5 | 15.5 |
| Potential Loyalists | 447 | 7.6 | 2.0 |
| New Customers | 237 | 4.0 | 0.5 |
| Needs Attention | 241 | 4.1 | 0.6 |
| At Risk | 709 | 12.1 | 8.4 |
| Hibernating | 1,618 | 27.6 | 4.1 |
| No net spend | 20 | 0.3 | 0.0 |

**Do segments relate to later behaviour?** Segments built only on data before 10 December 2010 were followed for 12 months: 94.8% of Champions, 66.2% of At Risk and 37.1% of Hibernating customers bought again. In this earlier-period test, many At Risk customers returned. [Full report](reports/customer_segmentation_report.md)

## Cohort retention

Customers were grouped by the month of their first purchase in the data. Across cohorts from January 2010, 21.0% bought in the month after their first, and 18.6% in month six. Monthly activity is not cumulative: customers can skip months and return.

![Cohort retention heatmap](reports/figures/cohort_heatmap.png)

The December 2009 cohort probably includes many existing customers and is excluded from pooled figures. [Full report](reports/cohort_retention_report.md)

## Methodology

```mermaid
flowchart TD
    A[Raw transactions<br>1,067,371 rows] --> B[Audit and cleaning<br>Python]
    B --> C[1,044,848 rows analysed]
    B -->|all 1,067,371 rows,<br>overlap copies flagged| D[PostgreSQL<br>analysis views exclude overlap copies]
    C --> E[Revenue, RFM and cohorts<br>Python]
    D --> F[Same measures<br>in SQL]
    E --> G[Reconciliation]
    F --> G
```

- **Cleaning:** 22,523 overlap copies (a second export of 1–9 December 2010) are excluded. 11,812 repeated lines are flagged and kept; removing them changes net sales by −0.28%.
- **Classification:** sales, cancellations, stock adjustments and non-merchandise lines are treated separately.
- **Revenue:** trends, order value, seasonality, countries and concentration, with bootstrap intervals and non-parametric tests.
- **Customers:** RFM segmentation, a 12-month forward test, cohort retention and Kaplan-Meier time to second purchase.

## Validation

Recorded results of comparing Python with PostgreSQL:

| Scope | Result |
|---|---|
| Data load and classification rules | [42 of 42 checks pass](reports/reconciliation_report.md) |
| Revenue analysis | [15 of 15 comparisons pass](reports/phase4_validation.md) |
| Segmentation and retention | [12 of 12 comparisons pass](reports/phase5_validation.md) |

Bootstrap intervals and statistical tests were run in Python only. These checks confirm that the two implementations agree. They do not verify the source data.

## Technology

| Area | Tools |
|---|---|
| Analysis | Python, pandas, NumPy, SciPy |
| Database | PostgreSQL (tested on 16), SQL, psycopg |
| Notebooks and charts | Jupyter, Matplotlib |
| Testing | pytest, SQL–Python reconciliation |

## Project structure

```text
.
├── config/        stock code classification
├── notebooks/     01 audit and cleaning · 02 revenue · 03 RFM · 04 cohorts
├── reports/       findings, validation records, data documentation
│   └── figures/   charts
├── scripts/       data download, database load, reconciliation
├── sql/           schema, views, analysis and validation queries
├── src/           cleaning.py · revenue.py · customers.py
├── tests/         cleaning tests
└── requirements.txt
```

## Reproducing the analysis

Requires Python 3.12 or later and git. Run all commands from the project root.

**1. Install dependencies**

```bash
pip install -r requirements.txt
```

**2. Download the data and run the tests**

```bash
python scripts/get_data.py
python -m pytest -q tests
```

**3. Run the notebooks in order** (notebook 01 builds the cleaned data used by the others)

```bash
python scripts/run_notebook.py notebooks/01_Data_Audit_and_Cleaning.ipynb
python scripts/run_notebook.py notebooks/02_Revenue_and_Sales_Analysis.ipynb
python scripts/run_notebook.py notebooks/03_RFM_Customer_Segmentation.ipynb
python scripts/run_notebook.py notebooks/04_Cohort_Retention_Analysis.ipynb
```

**4. Optional: PostgreSQL load and validation.** Follow the [loading guide](reports/data_loading.md).

## Dataset

Chen, D. (2012). *Online Retail II*, UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D (CC BY 4.0). It covers a UK-based online gift-ware retailer from 1 December 2009 to 9 December 2011.

This analysis uses a mirror copy from the [`onlineretail2`](https://github.com/allanvc/onlineretail2) R package, whose stated terms allow non-commercial use only. **It has not been verified against the official UCI file.** See [data provenance](reports/data_provenance.md). Raw and processed datasets are not committed.

## Limitations

- No cost, inventory, campaign or return-reason data, so profit and campaign effect cannot be measured.
- Segmentation and retention cover identified customers only; about 13% of merchandise sale value has no ID.
- December 2011 is a partial month.
- There is no churn label. Repeat-purchase analysis is not a churn prediction model.

## Progress and future scope

| Module | Status |
|---|---|
| Data audit and cleaning | Completed |
| Revenue performance and trends | Completed |
| RFM customer segmentation | Completed |
| Cohort retention analysis | Completed |
| PostgreSQL schema, load and validation | Completed |
| Cancellation and revenue leakage analysis | Planned (line classification done) |
| Product intelligence | Planned |
| Geographic market analysis | Planned |
| Further statistical analysis and Power BI dashboard | Planned |
| Verification against the official UCI file | Pending |
