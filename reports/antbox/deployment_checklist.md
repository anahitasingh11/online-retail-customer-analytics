# Deployment checklist
- [x] Existing public repository opens without login (verified in browser, 30 Dec 2026).
- [x] Workbook parsed, Part A reconciliation, Part B time checks, Part C evaluation, Part D outcomes.
- [x] Streamlit app local boot returned HTTP 200 and health endpoint "ok".
- [x] Streamlit AppTest exercised all sliders, customer lookup, zero budget, zero margin and zero save rate.
- [x] Fresh isolated Python 3.12 environment installed from pinned transitive lock; 30 tests pass.
- [x] GitHub write access confirmed and assignment files committed to main.
- [x] Deployed public Streamlit Community Cloud app: https://retail-churn-analytics-anahita.streamlit.app/
- [x] Opened live app without login, confirmed zero-budget recalculation and interactive customer lookup, and recorded URL in README (30 Dec 2026).
- [ ] Submit both URLs with KIIT sign-in before 12 PM IST, 31 Dec 2026.

## Audited local upgrade (30 Dec 2026)
- [x] All 118 public blobs reconstructed from main commit and verified.
- [x] Prior live deployment loaded without login again.
- [x] Two upgraded rebuilds, including fresh isolated locked dependencies; all 26 reports + app CSV identical.
- [x] Full 38-test suite passed in clean environment.
- [x] Local Streamlit startup/health and AppTest controls, customer data and reliability chart.
- [ ] Public upgrade publication awaiting explicit approval; no remote changes made.
- [ ] After publication, inspect upgraded public app incl. screenshots, narrow viewport, text/table and controls.
- [ ] Repository About/topics optional: set description "Leak-free retail churn prediction and budget-constrained targeting | AntBox data scientist take-home"; topics `data-science`, `customer-churn`, `retention`, `machine-learning`, `streamlit`, `scikit-learn`, `backtesting`, `customer-analytics`. No repo metadata modifications made.
