# Phase 4 validation: Python vs SQL

Run 2026-12-24 10:06. **15 of 15 comparisons pass.**
Official UCI verification of the source file is **pending**.

Money tolerance GBP 0.005; ratios and scores 1e-6.

| Comparison | Rows | Columns | Largest difference | Result |
|---|---|---|---|---|
| Monthly KPIs and growth | 25 | 13 | 1.16e-10 | PASS |
| Quarterly | 8 | 4 | 4.66e-10 | PASS |
| Annual, with and without two orders | 6 | 6 | 0.00e+00 | PASS |
| December 1-9 like for like | 2 | 3 | 0.00e+00 | PASS |
| With / without customer ID | 4 | 4 | 0.00e+00 | PASS |
| Unit-value price index | 3 | 5 | 2.22e-16 | PASS |
| Countries | 43 | 6 | 6.69e-10 | PASS |
| Customer concentration | 2 | 7 | 7.11e-15 | PASS |
| Weekday | 7 | 3 | 0.00e+00 | PASS |
| Hour of day | 15 | 2 | 0.00e+00 | PASS |
| Weekly unusual-period scores | 101 | 3 | 2.91e-11 | PASS |
| Dotcom-charge orders | 7 | 2 | 9.31e-10 | PASS |
| Non-merchandise | 17 | 3 | 2.91e-11 | PASS |
| Invoices counted from both sheets (expect 0) | 0 | 1 | 0 | PASS |
| Sum of monthly net = total net | 1 | 1 | 0.00e+00 | PASS |

The bootstrap intervals and hypothesis tests in notebook 02 are Python only.
