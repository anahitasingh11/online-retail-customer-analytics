# AntBox audit and final validation — 30 December 2026

**Outcome:** the mandatory submission was already working; the audited upgrade preserves the verified model and financial results. Three extra-credit items are implemented and reproducible. After explicit owner approval, the upgrade was committed to the public repository and the live Streamlit app verified without login on 30 December 2026. An initial cloud ImportError was corrected with a targeted hot-reload fix, with model and policy arithmetic unchanged.

## 1. Inspection scope and findings

Before modifications, inspected the official 3-page assignment, 118-file public repository tree at main commit `4e72a99b07d1b0dad1cf2420511f5c73d4e0197e` and the live app. Verified all 118 public blob hashes: 106 matched the local project copies, 12 differed or were missing (README, deployment checklist and historical notebook/report/SQL/script files); fetched the exact remaining public blobs. The archive uses that verified public tree as its base and does not overwrite historical work with other local variants. Reviewed the active pipeline, configuration, test files, model/report outputs and methodology. Historical notebooks and PostgreSQL analysis are preserved; their full notebook/DB runs were not executed and they are not part of the required active pipeline. The existing public app showed all sliders, comparison and lookup; default values matched the reports.

**No demonstrated error in the original core results.** The following genuine bugs, weaknesses and omissions were addressed rather than replacing the model:

| Finding | Correction / reason |
|---|---|
| Dashboard best-policy string could truncate | Single policy letter KPI with full-name caption; explicit tie and no-budget state |
| At zero budget, idxmax arbitrarily selected A | No-budget display avoids implying any policy won; no positive expected value means no campaign |
| Recommendation chose retrospective winner and omitted expected profit | Recommend using expected value, tie preferentially C, distinguish the observed-label simulation and uncertainty |
| Profit chart default legend used internal column names; stacked bars poorly communicated individual policy outcomes | Grouped bars with human-readable series labels, preserve losses |
| Missing frequency/recency presentation, no reset, no probability reliability chart | Precompute as-of 365-day frequency, display customer details and three Target/Skip badges, four-slider reset, show actual vs predicted with counts |
| Validation holes for non-finite or inconsistent policy inputs | Reject non-finite scenario/data, out-of-range probability, non-binary labels, invalid/duplicate IDs, negative recency; keep signed recent spend floor |
| Potential chart/CSV inconsistency for probability exactly on bin edges | Shared bin implementation; actual original chart and bins identical |
| Original data-quality report did not explicitly tabulate cancellation/negative quantities/adjustments and complete Q4 vs other quarters | Diagnostic counts with raw vs deduplicated scopes (not additive), anonymous signed value, complete-quarter flag; original waterfall unchanged |
| Training isolation tests were indirect; horizon lower boundary not explicitly tested | Extract fold fit helper with mature-horizon assertions; test scaler/train-only threshold, test-label/feature-whitelist isolation, chronological order/duplicates, exact start/end and late-credit boundary |
| Policy end-to-end leakage tests incomplete | Flip test labels/permute rows and verify decisions unchanged; budget and non-positive values tests |
| Limited probability and segment interpretation | All windows and actual mean predicted/observed rates; subgroup counts and exceptions where baseline wins |
| No bootstrap/heatmap/drift | Reproducible seeded conditional bootstrap, scenario re-ranking, PSI and KS; slice audit improved |
| Existing app startup dependency documentation and README could better communicate assignment | Pinned Altair direct dependency (already in lock), cache scenarios, diagram and explicit retired/legacy SQL/notebooks; clear release status |

No raw workbook was included in the public repo or staged package. No model features, model class, fitted hyperparameters, input dataset, ranking formula, default economics or actual prediction values were changed. The code intentionally avoids retrospective cancellation removal from pre-cutoff features; it is the strict point-in-time interpretation, but rubric ambiguity remains and may merit recruiter clarification.

## 2. Validation checks

| Check | Status | Evidence |
|---|---|---|
| Source and Part A data reconciliation | Pass | Workbook hash unchanged; 1,067,371 = 1,033,062 + 34,309 excluded; signed raw £19,287,250.568 = £18,981,261.517 clean + £305,989.051 exclusions. |
| Reversal/identity/season diagnostics | Pass | 5,875 identified customers; 227,214 retained anonymous rows net £2,569,366.77; 17,974 retained credit rows; 2010 Q4 63.47% above earlier quarter avg. |
| Leakage checks | Pass | All 5 raw-prefix equality checks and future deletion/injected credit tests; label horizon prefix invariance; explicit tests for end-exclusive boundary and fold isolation. |
| Backtest | Pass | Five disjoint 90-day cutoffs; four scored; 16,135 matured training observations for final, 4,299 eligible OOT test. |
| Final model metrics | Pass | AP 0.718441, ROC 0.765924, Brier 0.195455 vs baseline 0.643556, 0.700269, 0.241372. Every fold byte-identical to public results. |
| Budget engine | Pass | All default selections/profits unchanged; each targets 429 by default; C EV $9,830.48 vs simulated $11,196.41; no rank depends on label. |
| Stretch | Pass | 5,000 bootstrap draws, 441 scenarios per policy, PSI/KS comparisons and final audit of 6 overlapping groups. Reproduced outputs byte-for-byte. |
| Tests | Pass | 38 passed in the initial isolated audit, then 39 passed after the live hot-reload regression was added; 1 upstream pytest deprecation warning (anyio), no failures or skips. |
| Dashboard (upgrade local) | Pass, functional | Root HTTP 200, health 200 ok; AppTest no errors, 4 controls and reset, 2 chart specs, all 4,299 customer IDs, zero/full/edge budget and rates, lookup. |
| Dashboard (upgrade pixel/live) | Pass, desktop | Public upgraded app opened without login after import fix. Verified default C, exact policy table, budget 0/no-campaign, reset, change of ID 12347 to 12348, and reliability chart. Desktop screenshot inspected; narrow/mobile viewport not independently tested. |
| Reproducibility | Pass | Two independent workbook-based builds, one fresh isolated lock-file environment with pip check clean; all 26 generated report files and app CSV byte-identical. |

Executed: complete workbook cleaning and reconciliation, all feature snapshots and backtests, policy and stretch outputs, 38 initial tests plus one deployment regression (39 passed), server health/root, AppTest UI. Upgraded public app successfully verified in cloud browser; desktop rendering inspected, narrow/mobile viewport unverified. Full legacy notebooks/SQL analyses not part of active rerun. See [rebuild.log](rebuild.log), [rebuild_comparison.log](rebuild_comparison.log), [clean_environment_tests.log](clean_environment_tests.log), [dashboard_validation.log](dashboard_validation.log), [deployment checklist](deployment_checklist.md).

### Comparison to the published baseline

The original backtest windows and metrics, all prediction files, as-of customer table, original leakage checks, policy results + individual decisions, financial waterfall and identity bridge, monthly report, original reliability bins and PNG are byte-identical. Existing fields in quality summary, slice CSV, and app customer CSV are identical; new fields are added intentionally. Recommendation wording is improved, unchanged core calculations. New diagnostic files contain computed results; no prior metrics were silently replaced. See hash manifest in `rebuild_comparison.log`.

## 3. Final results

See README and methodology for exact raw accounting, complete fold metrics and default policy comparison. Policy C wins on both expected and simulated values; the largest risk is the retention save-rate assumption and historical spend proxy, not whether the policy computes its ranking.

## 4. Score estimate (not an official mark)

| Rubric | Maximum | Conservative estimate |
|---|---:|---:|
| Part A | 20 | 19 |
| Part B | 20 | 17 |
| Part C | 15 | 14 |
| Part D | 15 | 14 |
| Stretch: bootstrap + heatmap | 10 | 8 |
| Stretch: drift | 10 | 8 |
| Stretch: slice audit | 10 | 8 |
| **Total** | **100** | **88** |

Estimate **88/100** for the tested and published upgrade, not a recruiter grade. Part B's wording is ambiguous; a literal future-cancellation exclusion would introduce hindsight into features. Stretch intervals are conditional and seasonality has limited temporal coverage; actual campaign effects are unknown. The published upgrade passed desktop live UI review. Additional complexity (calibration, spend model, SHAP) was deliberately omitted because the brief caps stretch at three items, and no independent extra validation fold was available for defensible calibration. Priority is submission before 12 PM IST, 31 Dec; submit the verified public repository and live Streamlit links.

## 5. Interview readiness: likely senior recruiter questions

1. Why retain anonymous transactions? They contribute legitimate net sales; only customer-level scoring requires identity.
2. What reconciles raw to clean totals? Mutually exclusive dispositions, signed GBP with retained credits, no double counting of diagnostic flags.
3. Why not delete repeated rows? Without source line IDs, within-sheet repeats can be legitimate; only identical complete invoice exports are confirmed overlap copies.
4. How are returns handled? Exact past-only reversal match for purchase activity, all retained credit values for monetary totals.
5. Why not remove orders later cancelled? At scoring the later cancellation is unobservable; report it separately, otherwise retrospectively remove valid predictor information.
6. Why use 365-day eligibility? Captures seasonal repeat customers without including all indefinitely inactive buyers; includes one-order buyers; risk: limited initial history.
7. Why use an expanding window? Prior completed labels only; 90-day horizon nonoverlap; repeated customers allowed in different windows, not random split.
8. How prove no leakage? Raw-prefix rebuild, strict event-time cutoff, synthetic future credit, horizon-label invariance, train-only scaler and threshold, whitelist.
9. Why logistic rather than boosted trees? Interpretable, simple baseline comparison, stable default regularization, no test tuning.
10. Why AP, ROC and Brier? Ranking under prevalence, discrimination, probability error for financial values; threshold accuracy alone misses those.
11. Is model calibrated? No fit/calibration claim; discuss actual reliability bins and sparse top band.
12. Why can high-risk customers be skipped? Expected spend and cost jointly determine EV; C also caps budget.
13. Why use historical FX? Align assumption currencies without adding a speculative exchange-rate model.
14. What does the simulated profit actually mean? Observed inactivity substituted for model probability and hypothetical save/margin fixed; not experimental campaign impact.
15. What does the bootstrap capture? Fixed fitted ranking/target counts and observational customer variation, conditional on the scenario. Not uncertainty in save rate or future deployment.
16. Why does Q4 shift matter? Inactivity, recency and score distributions change; different models/priors also explain drift. Review reliability each season.
17. Why not remove wholesale customers? They are economically material; flag by historical threshold, signed-log inputs, slice evaluation; 17 churners implies uncertainty.
18. What would you do before a real campaign? Randomized holdout, estimate incremental save rate, validate spending proxy and season-specific reliability, monitor ROI and drift.

## 6. Files changed

See [change_manifest.csv](change_manifest.csv) for the complete file-by-file diff against the verified public commit, including added reports, app data, tests, logs and documentation. All other public files preserved exactly. The 31-file audited upgrade was published after explicit approval, then a targeted app hot-reload patch and test were committed. The release documentation, additional test log, and desktop screenshots record the successful live verification. Repository About/topics metadata were not changed.

## 7. Post-approval release validation

- Audited upgrade commit: `022590664999e230ffd5e9e09858e929f1e30433` (129 files, 98 original blobs unchanged, 20 modified, 11 added).
- Cloud hot-reload fix commit: `c07b4025a293ecbd00ed17feff55cfeaf4712286`. An ImportError on the new `recommend` import was consistent with an earlier policy module remaining loaded. The UI now reads the shared repository policy source into a fresh namespace, without changing or duplicating the calculations.
- [Deployment regression tests](deployment_fix_tests.log): 39 passed, one upstream warning.
- [Default live screenshot](screenshots/live_dashboard.jpg) and [customer lookup screenshot](screenshots/live_customer_lookup.jpg) (1363 × 936, public app).
- [Live app](https://retail-churn-analytics-anahita.streamlit.app/): 4,299 eligible; Policy C 429 selected, $6,435 offer spend, $9,830.48 expected and $11,196.41 simulated profit; reset restores defaults. Customer ID change updated churn, spend, expected value, recency, and order count. No login required. Narrow/mobile viewport was not independently exercised.
