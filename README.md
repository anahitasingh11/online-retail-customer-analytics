# Customer Retention Under a Fixed Budget | AntBox Data Scientist Take-Home

**Business question:** Which customers should an online retailer target with a limited retention budget, when the customers most likely to churn are not necessarily the most valuable?

[Open the live Streamlit dashboard](https://retail-churn-analytics-anahita.streamlit.app/) · [Methodology](reports/antbox/methodology.md) · [Validation report](reports/antbox/final_validation.md) · [Stretch analysis](reports/antbox/stretch_analysis.md)

**Release status (30 Dec 2026):** The audited upgrade is published on `main` and the upgraded public Streamlit app has been verified without login. All 39 tests pass, including a regression test for stale policy imports during cloud hot reload. The model, historical metrics, budget and policy arithmetic are unchanged.

## Executive findings

- **Cleaned 1,067,371 raw transaction rows into 1,033,062 merchandise lines.** Net merchandise value is £18.98m; 5,875 identified customers in the full-history table. Unknown-customer financial records are retained, not imputed.
- **4,299 final-test customers:** 49.24% churn over the next 90 days. Five chronological, non-overlapping horizons (four scored), with strict point-in-time features.
- **Logistic regression improves final ranking and probability error:** AP 0.7184, ROC-AUC 0.7659, Brier 0.1955. Recency baseline AP 0.6436, ROC-AUC 0.7003, Brier 0.2414. Baseline has better Brier in March; all folds are reported.
- **Recommend Policy C (expected value):** 429 targets, $6,435 offer spend, $9,830.48 expected net profit, $11,196.41 simulated test net profit (174.0% simulated ROI). Observational scenario, **not causal campaign revenue**.

## A · Data quality and reconciled customer table

Source: Chen, D. (2012), [Online Retail II, UCI Machine Learning Repository](https://doi.org/10.24432/C5CG6D). Public CC BY 4.0 dataset, UK-based retail transactions from Dec 2009 to Dec 2011; the supplied two-sheet workbook SHA-256 is `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. UCI metadata were checked earlier; independent live download/hash comparison is not available.

| Mutually exclusive disposition | Rows | Signed GBP |
|---|---:|---:|
| Raw total | 1,067,371 | 19,287,250.568 |
| Remove confirmed cross-sheet copies | 22,523 | 377,488.450 |
| Remove non-merchandise | 5,813 | −71,499.399 |
| Remove other non-sale/credit | 5,973 | 0.000 |
| **Retained merchandise** | **1,033,062** | **18,981,261.517** |

Gross £19,700,954.457 less £719,692.940 merchandise credits = retained net. 243,007 raw missing-ID rows; 227,214 retained anonymous ledger rows contribute £2,569,366.77 net but are excluded from customer modelling. Retain legitimate repeated lines unless confirmed export duplicates. Retain extreme wholesale buyers; flag using the train-only 95th percentile and transform skewed model inputs. Preserve transaction country; use latest surviving known purchase country per cutoff. 2010 Q4 was 63.5% above the average of its first three quarters; December 2011 is partial.

Evidence: [waterfall](reports/antbox/quality_waterfall.csv), [identity bridge](reports/antbox/quality_identity_bridge.csv), [overlapping diagnostic counts](reports/antbox/quality_flags.csv), [seasonality](reports/antbox/quality_quarterly.csv), [customer table](reports/antbox/customer_table.csv), [source hash and totals](reports/antbox/quality_summary.json).

## B · Leak-free chronological backtesting

Eligible = at least one surviving purchase in the previous 365 days, including one-order buyers. Churn = no surviving positive merchandise purchase in the following half-open 90-day horizon. Use only transactions strictly before cutoff; fit train-only preprocessing, wholesale threshold and logistic model on earlier **matured** label horizons. No random customer split. Initial history has less than 365 days and is disclosed.

| Cutoff | End exclusive | Eligible | Churn | Role |
|---|---|---:|---:|---|
| 2010-09-10 | 2010-12-09 | 3,345 | 42.36% | Initial train only |
| 2010-12-10 | 2011-03-10 | 4,212 | 68.95% | Rolling evaluation |
| 2011-03-10 | 2011-06-08 | 4,263 | 63.31% | Rolling evaluation |
| 2011-06-10 | 2011-09-08 | 4,315 | 64.22% | Validation |
| 2011-09-10 | 2011-12-09 | 4,299 | 49.24% | Final test |

**Late cancellations:** an exact matched credit known before cutoff removes its sale line from historical activity. A future credit cannot be used to retrospectively erase information available at scoring time. The brief's literal prohibition and strict point-in-time information set are in tension; we prioritize the latter and explicitly disclose 254 hindsight-only matched straddling lines (118 customers) in the final horizon. Partial/unmatched returns still reduce signed spend when observed; no exact invoice-to-original-sale key exists.

**Leakage evidence:** independently rebuild the raw prefix at every cutoff; assert equality with the full-ledger prefix, delete future transactions, inject a future reversal, and check historical features and label end boundaries. Test scaler/fitting isolation, model feature whitelist and churn-label-independent policy ranking. [Raw proof](reports/antbox/raw_prefix_check.log) · [Feature checks](reports/antbox/leakage_checks.csv) · [Late-cancellation diagnostic](reports/antbox/late_cancellation_diagnostic.csv).

## C · Model evaluation

Recency baseline: empirical risk in predefined recency bands, smoothed with the training prior. Model: L2 logistic regression (C=1), signed-log transforms on skewed fields and standardization fitted only on historical training folds. No test-set tuning.

| Metric (final out-of-time test) | Recency baseline | Logistic regression |
|---|---:|---:|
| Average precision (step-wise PR-AUC) ↑ | 0.6436 | **0.7184** |
| ROC-AUC ↑ | 0.7003 | **0.7659** |
| Brier score ↓ | 0.2414 | **0.1955** |

Logistic mean prediction 47.47% vs observed 49.24%; baseline mean prediction 64.53%. The model is not claimed to be calibrated. Accuracy alone does not measure ranking or probability reliability for an economically constrained campaign. [All four scored windows](reports/antbox/backtest_metrics.csv) · [Bins and counts](reports/antbox/reliability_bins.csv) · [Segment results](reports/antbox/test_segments.csv).

![Reliability plot: observed versus mean predicted churn on the final horizon](reports/antbox/reliability.png)

## D · Targeting on a fixed budget

All policies share a 429-customer cap (floor of 10% × 4,299 eligible), offer cost $15, save rate 25%, margin 30%. Convert last-90-day signed net GBP spend (floored at zero) at fixed USD 1.5870/GBP ([Federal Reserve H.10](https://www.federalreserve.gov/releases/h10/20110912/)). Customer ID breaks ties deterministically.

**Expected net value = P(churn) × save rate × gross margin × expected spend − offer cost.**

| Policy | Targets | USD cost | Expected net profit (USD) | Simulated test profit (USD) | Test ROI |
|---|---:|---:|---:|---:|---:|
| A · Recency | 429 | 6,435 | −6,435.00 | −6,435.00 | −100.0% |
| B · Churn-only | 429 | 6,435 | −6,401.89 | −6,406.36 | −99.6% |
| **C · Expected value** | **429** | **6,435** | **9,830.48** | **11,196.41** | **174.0%** |

C targets only positive expected value within the cap. Simulated test profit substitutes observed churn for predicted probability with the same hypothetical save rate and spend proxy. It is **not actual incremental profit**; a randomized campaign is required to estimate offer effectiveness. [Policy results](reports/antbox/policy_comparison.csv) · [Three-sentence recommendation](reports/antbox/recommendation.txt).

## Stretch · Uncertainty, sensitivity, drift and slices

The paired fixed-target-count bootstrap gives Policy C's simulated profit a conditional 95% interval of $8,178–$14,597. It does not capture estimated save-rate uncertainty, future population drift, model fitting variability or a causal effect. A and B are unprofitable throughout the tested save-rate × margin grid; C abstains or produces positive simulated results in that grid. These are scenario results, not guarantees.

![Simulated break-even sign by save rate and margin](reports/antbox/policy_break_even.png)

See [full stretch analysis](reports/antbox/stretch_analysis.md), [bootstrap](reports/antbox/policy_bootstrap.csv), [scenario grid](reports/antbox/policy_sensitivity.csv), [drift](reports/antbox/drift_statistics.csv) and [slice audit](reports/antbox/test_segments.csv).

## Architecture and technologies

```mermaid
flowchart LR
    A[UCI two-sheet workbook] --> B[Cleaning and reconciliation]
    B --> C[Merchandise ledger]
    C --> D[Point-in-time features and labels]
    D --> E[Expanding chronological backtest]
    E --> F[Recency baseline and logistic regression]
    F --> G[Budget policy engine]
    G --> H[Precomputed CSV reports]
    F --> H
    H --> I[Streamlit dashboard]
    C -. legacy supporting analysis .-> J[PostgreSQL / notebooks]
```

Python 3.12, pandas/NumPy and openpyxl for data processing; scikit-learn/SciPy for modelling and drift; Matplotlib for static charts; Streamlit/Altair for the app; pytest for automated checks. PostgreSQL/SQL/notebooks are historical supporting analysis, not part of the active assignment execution or deployment.

## Reproduce locally

Run from the repository root. Python 3.12 recommended, dependencies pinned (including transitive versions).

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
python -m pip check
# Download the UCI Online Retail II workbook and extract the file to data/raw/.
python -m src.run_all --raw data/raw/online_retail_II.xlsx
python -m pytest -q
streamlit run app/streamlit_app.py
```

The application needs only committed `app/data/test_customers.csv` and `reports/antbox/reliability_bins.csv` plus pinned runtime dependencies; no workbook, SQL server or model training at startup. It supports all four assumptions, reset, policy comparison, dynamic recommendation, every final-test customer, reliability chart and methods. The Retention Lab dashboard uses a dark violet sidebar, pastel KPI cards, grouped policy-profit bars, a scenario-dependent target allocation donut, and rounded analysis panels. Its existing audited calculations and customer lookup are unchanged. The new design passed all 39 automated tests and was visually verified on the public Streamlit deployment (1363 × 936); sidebar navigation, zero budget and reset were also tested live. Narrow-viewport rendering has not been separately verified.

![Retention Lab dashboard — live, December 31, 2026](reports/antbox/screenshots/retention_lab_dashboard.jpg)

[Previous dashboard release screenshot](reports/antbox/screenshots/live_dashboard.jpg)

[Previous release customer lookup screenshot](reports/antbox/screenshots/live_customer_lookup.jpg) · [Deployment validation](reports/antbox/dashboard_validation.log)

- `src/`: assignment pipeline (`run_all`, `quality_report`, `features`, `backtest`, `policy`, `stretch`) and preserved legacy modules.
- `app/`: Streamlit and precomputed serving data; `app/requirements.txt` pinned runtime.
- `tests/`: assignment and historical unit tests, including Streamlit AppTest.
- `reports/antbox/`: reproducible evidence, results and audit.
- `notebooks/`, `sql/`, legacy `scripts/` and earlier reports: existing portfolio work preserved, not required for the submission.

## Limitations and next steps

Historical inactivity proxies churn; exact return matching is heuristic; unidentified buyers cannot be scored; observed spend is not a forecast of retained spend and extreme buyers can drive results. There are few seasonal folds and repeated customers across them. Probability drift is substantial, so monitor performance and reassess calibration prospectively. Validate uplift/save rate using randomized holdouts; consider spend prediction and independently assessed calibration only with additional temporal validation. No unsupported accuracy or causal claim.

See [deployment checklist](reports/antbox/deployment_checklist.md) and [final validation](reports/antbox/final_validation.md) for release status.
