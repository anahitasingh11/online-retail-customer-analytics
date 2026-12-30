# Find the customers worth saving | AntBox take-home

A reproducible retail retention decision pipeline: clean the UCI Online Retail II transactions; score customer churn without future data; and compare three targeting policies under a fixed budget.

**[Open the live Streamlit dashboard](https://retail-churn-analytics-anahita.streamlit.app/)**

**Submission status:** Parts A–D implemented, locally tested and published here. Streamlit dashboard deployed publicly and independently verified without login on 30 Dec 2026. Budget recalculation and customer lookup were tested on the live app.

## Quick start

Python 3.12 recommended. Run from the repository root.

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
python -m pytest -q
# Download Online Retail II from UCI, extract online_retail_II.xlsx into data/raw/.
python -m src.run_all --raw data/raw/online_retail_II.xlsx
streamlit run app/streamlit_app.py
```

The app can run directly from the included small precomputed `app/data/test_customers.csv` without downloading the workbook or using PostgreSQL. The full pipeline rebuilds all assignment results. The raw workbook and temporary intermediate data are intentionally excluded from Git.

Dataset: Chen, D. (2012). *Online Retail II*. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D — https://archive.ics.uci.edu/dataset/502/online+retail+ii. The supplied UCI-format workbook contains both sheets and 1,067,371 rows; workbook SHA-256 is `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. The official UCI metadata confirms the workbook name, row count, date range, and CC BY 4.0 license. No independent live download/hash comparison was possible here.

## Results

| Part | Result | Evidence |
|---|---|---|
| A | 1,067,371 raw rows → 1,033,062 merchandise rows; £18,981,261.52 clean signed net revenue; 5,875 identified customer rows | [Quality summary](reports/antbox/quality_summary.json), [waterfall](reports/antbox/quality_waterfall.csv), [identity bridge](reports/antbox/quality_identity_bridge.csv), [customer table](reports/antbox/customer_table.csv) |
| B | Five nonoverlapping 90-day horizons; 4,299 eligible final-test customers; raw and feature prefix-invariance checks at every cutoff | [Windows](reports/antbox/backtest_windows.csv), [raw checks](reports/antbox/raw_prefix_check.log), [feature checks](reports/antbox/leakage_checks.csv) |
| C | Final logistic AP 0.7184, ROC-AUC 0.7659, Brier 0.1955; baseline 0.6436, 0.7003, 0.2414 | [Metrics](reports/antbox/backtest_metrics.csv), [calibration bins](reports/antbox/reliability_bins.csv), [segments](reports/antbox/test_segments.csv) |
| D | At 10% cap: simulated profits A −$6,435.00, B −$6,406.36, C +$11,196.41 | [Policy report](reports/antbox/policy_comparison.csv), [recommendation](reports/antbox/recommendation.txt) |

![Final-test reliability plot](reports/antbox/reliability.png)

## Method and leakage proof

See [methodology and results](reports/antbox/methodology.md) for definitions, currency conversion, cancellation interpretation, all windows, and limitations. The final test is time-ordered; the model uses earlier completed horizons only. No hyperparameter search or fit on the final test. First cutoff supplies training labels only; no honest out-of-time model exists for it.

## Deploy publicly (Streamlit Community Cloud)

1. Push the repository to GitHub and ensure it is **public**.
2. Sign into https://share.streamlit.io/ with GitHub, create a new app, select the repository and branch, and set main file path to `app/streamlit_app.py`.
3. Select Python 3.12 if prompted; the app-local requirements pin runtime packages. The app reads only a small committed CSV.
4. Deploy and verify the public URL works in a logged-out/incognito browser. Ensure the app is public. The current deployment is linked above.
5. Submit the GitHub URL and the verified live app URL in AntBox's form with your KIIT email.

## Repository structure

- `src/quality_report.py`, `src/customer_table.py`: standalone Part A and reconciliation.
- `src/features.py`, `src/backtest.py`: Part B and C, chronological features/labels, checks, predictions/metrics/reliability.
- `src/policy.py`: shared Part D arithmetic and policy decisions.
- `src/run_all.py`: complete rebuild entry point.
- `app/streamlit_app.py`, `app/data/`: working dashboard using precomputed scores.
- `tests/test_antbox*.py`: targeted assignment and app tests; existing project tests retained.
- `reports/antbox/`: generated evidence, tables and results.
- `notebooks/`, `sql/`, earlier `src/` modules, and existing reports: historical analytical work preserved as references. The assignment does not rely on notebooks, SQL or historical precomputed reports.
- `requirements-legacy.txt`: prior notebook/database environment retained separately.

The original repository is the Retail Revenue & Customer Retention Intelligence System. Existing work is preserved; this assignment adds a separately reproducible workflow.
