# Retail Revenue & Customer Retention Intelligence System

How can an online retailer use transaction history to understand revenue, find valuable and inactive customers,
improve retention and detect revenue leakage?

## Status
| Module | Status |
|---|---|
| Data audit and cleaning | Done (notebook 01) |
| Revenue performance and trends | Done (notebook 02, `reports/revenue_findings.md`) |
| RFM customer segmentation | Done (notebook 03, `reports/customer_segmentation_report.md`) |
| Cohort retention | Done (notebook 04, `reports/cohort_retention_report.md`) |
| Cancellation and revenue leakage | Planned (classification done) |
| Product intelligence | Planned |
| Geographic markets | Planned |
| PostgreSQL schema, load and validation | Done (see `reports/data_loading.md`) |
| Statistics, Power BI | Planned |

## Reproduce
    pip install -r requirements.txt
    python scripts/get_data.py
    python -m pytest -q tests
    python scripts/run_notebook.py

    python scripts/run_notebook.py notebooks/02_Revenue_and_Sales_Analysis.ipynb

    python scripts/run_notebook.py notebooks/03_RFM_Customer_Segmentation.ipynb
    python scripts/run_notebook.py notebooks/04_Cohort_Retention_Analysis.ipynb

For PostgreSQL, follow `reports/data_loading.md`, then `python scripts/reconcile_revenue.py` and
`python scripts/reconcile_customers.py`.

## Data
UCI Online Retail II (Chen, 2012). The working copy is a mirror, **not yet verified against the official file**:
see `reports/data_provenance.md`. Data files are not committed.

## Limitations
No costs, inventory, campaign or return-reason fields. Customer analysis covers identified customers only.
December 2011 is partial. No churn label exists.

## Headline revenue result
Net merchandise sales were broadly flat (+1.8%, Dec 2010-Nov 2011 against the year before). All net growth came from
sales with no customer ID; identified-customer sales fell 2.2%. 1,044,848 of 1,067,371 raw rows are analysed
(22,523 overlap copies excluded).

## Headline customer results (identified customers only)
Champions are 22% of buyers and 69% of net spend. 72% of buyers ordered more than once. Counting from the first
purchase (2010 onward), 42% bought again on a later day within 90 days and 70% within a year.
