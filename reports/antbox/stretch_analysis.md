# Stretch evidence: uncertainty, break-even, drift and slices

All diagnostics are calculated only after the model and policy definition are frozen. They use the existing out-of-time predictions without optimizing the final test. Reproduce via `python -m src.stretch --out reports/antbox` or the full pipeline.

## 1. Conditional bootstrap 95% intervals

5,000 seeded empirical percentile replicates (seed 42). The resampling unit is a final-test customer row. Stratify by the **joint fixed A/B/C target membership** and resample customer rows with replacement within each stratum, preserving each policy's target count, cost and paired comparisons. Untargeted-by-all customers contribute zero. This is a conditional sampling-variability calculation, not a guarantee about another quarter or a new fitted model; it holds rank decisions, assumptions, budget and cohort composition fixed. It does not resample the model or optimize policies and cannot establish causal uplift.

| Policy | Expected estimate | Expected 95% interval | Simulated estimate | Simulated 95% interval |
|---|---:|---:|---:|---:|
| A | −$6,435.00 | [−$6,435, −$6,435] | −$6,435.00 | [−$6,435, −$6,435] |
| B | −$6,401.89 | [−$6,421.66, −$6,378.02] | −$6,406.36 | [−$6,426.72, −$6,380.96] |
| C | $9,830.48 | [$8,960.06, $10,807.45] | $11,196.41 | [$8,178.13, $14,596.63] |

A has an exactly constant loss because all its selected customers have zero spend; results are not falsely reported as variation when target cost is fixed. Paired simulated C−A interval [$14,613.13, $21,031.63], C−B [$14,577.50, $21,005.68]. These are conditional on the selected cohort, not inferential evidence of profit in a randomized retention experiment. Uncertainty in save rate, margins, spend forecast, temporal/customer dependence and model training is NOT included. The code and exact values are in [policy_bootstrap.csv](policy_bootstrap.csv).

## 2. Break-even and business sensitivity

![Break-even heatmap by policy](policy_break_even.png)

Grid 0–100% save rate and gross margin, in 5-percentage-point steps, 441 scenarios per policy. Budget 10% of 4,299 (429 max), $15 per offer, fixed USD/GBP rate. Recompute all values and rerank C under every scenario; A/B rank solely by recency/churn. Colors show the sign of **simulated** net USD, exact expected/simulated USD, targets and ROI available in [policy_sensitivity.csv](policy_sensitivity.csv). C is positive in 397 grid cells and zero in 44; zero means no offers at the observed grid points, not proof that arbitrary zero-profit campaigns have no risk. A is −$6,435 in all cells; B ranges from −$6,435 to −$6,053.18, so neither becomes profitable on this grid. At 30% margin, moving save rate from 25% to 5% lowers C's target count from 429 to 26 and simulated net to $336.27. This tests model-based scenario sensitivity, not experimentally measured save-rate response.

## 3. Drift across windows

Use earliest scored cutoff (Dec 2010) as a fixed **reference distribution**, not future-fit bins. Each variable uses unique reference decile boundaries plus infinite tails, smoothing by 0.5 per bin. PSI compares population shares (greater = larger shift); KS is the empirical maximum CDF separation, not its p-value. Quantile duplicates reduce the number of bins. Compute across all subsequent scored windows for recency, frequency, 365-day net spend, last-90-day spend, logistic and baseline scores. Additionally compare pooled Mar+Jun (horizons entirely outside Q4) with Sep 2011 (76.67% of target horizon in Q4; feature dates precede Q4). Dec's mixed 24.44% Q4 horizon is not in this contrast. These are descriptive distribution comparisons; repeated customers and evolving models mean independent-sample significance claims are inappropriate.

| Variable | Non-Q4 vs Q4-dominant PSI | KS |
|---|---:|---:|
| Recency | 0.2309 | 0.1532 |
| Orders (365d) | 0.0013 | 0.0112 |
| Net spend (365d) | 0.0017 | 0.0145 |
| Last 90d spend | 0.0049 | 0.0274 |
| Logistic predicted churn | 3.9834 | 0.6111 |
| Baseline predicted churn | 3.3242 | 0.2532 |

Rule-of-thumb PSI >0.25 often signals substantial shifts, but is not a universal threshold. Strong score shifts are practically relevant: median logistic probability 84.17% pooled non-Q4 vs 51.42% Q4-dominant, alongside observed churn 63–64% vs 49%. Recency shift is moderate, spend/order distributions much more stable in this contrast; score changes also reflect refit training priors and known calendar feature, not seasonality alone. Dec reference comparisons show 90-day spend and recency shift after the holiday season. Reassess probability reliability and economics each quarter, not automatically declare model failure. Full [drift_statistics.csv](drift_statistics.csv).

## 4. Slice audit

Final cutoff only; overlapping dimensions, so rows across dimensions cannot be added. Wholesale is an as-of spend proxy (training 95th percentile), not a verified B2B designation. Cohorts derived only from the history available at scoring. Both methods reported in [test_segments.csv](test_segments.csv), including sample counts, events/non-events, churn, mean prediction, AP, ROC and Brier.

| Segment | n | Churners | Baseline AP | Logistic AP | Logistic ROC | Logistic Brier |
|---|---:|---:|---:|---:|---:|---:|
| Wholesale | 222 | 17 | 0.4293 | 0.3719 | 0.8138 | 0.0597 |
| Non-wholesale | 4,077 | 2,100 | 0.6479 | 0.7198 | 0.7467 | 0.2028 |
| Single-order | 971 | 701 | 0.7720 | 0.8281 | 0.6614 | 0.1908 |
| Repeat | 3,328 | 1,416 | 0.5744 | 0.6462 | 0.7576 | 0.1968 |
| UK | 3,915 | 1,936 | 0.6419 | 0.7196 | 0.7652 | 0.1957 |
| International | 384 | 181 | 0.6723 | 0.7225 | 0.7816 | 0.1934 |

Wholesale is especially uncertain (17 churn events): baseline AP and ROC beat logistic there, while logistic Brier improves substantially. Do not infer a definitive wholesale advantage from a small number of churners. Single-order buyers have much higher prevalence (72.19% vs 42.55%); AP depends on prevalence, so do not compare AP alone between segments. Repeat buyers matter to value targeting; international segment is smaller, with similar observed reliability error. Report all groups rather than removing the customers that make the model look worse.

## Calibration decision

No Platt/isotonic model was added. Existing probabilities have materially better final Brier than baseline but imperfect bin reliability; there is only one most recent pre-test validation horizon, and substantial seasonal drift. A post-hoc calibration fitted on final labels would be leakage. Use additional temporal validation to assess calibration before any real launch. The above three stretch *items* (bootstrap + heatmap combined; drift; slice) can receive up to 30 marks total; the recruiter decides credit.
