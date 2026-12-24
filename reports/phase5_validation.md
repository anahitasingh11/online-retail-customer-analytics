# Phase 5 validation: Python vs SQL

Run 2026-12-24 10:16. **12 of 12 comparisons pass.**
Official UCI verification of the source file is **pending**.

| Comparison | Rows | Columns | Largest numeric difference | Text mismatches | Result |
|---|---|---|---|---|---|
| RFM per customer (values, scores, segment) | 5852 | 8 | 1.46e-11 | 0 | PASS |
| Segment summary | 8 | 9 | 2.27e-13 | 0 | PASS |
| Purchase-gap percentiles | 1 | 5 | 0.00e+00 | 0 | PASS |
| Overdue customers | 442 | 5 | 0.00e+00 | 0 | PASS |
| Forward test from 10 Dec 2010 | 8 | 5 | 2.27e-13 | 0 | PASS |
| Year-to-year customer movement | 4 | 4 | 6.98e-10 | 0 | PASS |
| Cohort cells | 325 | 3 | 1.78e-15 | 0 | PASS |
| Pooled retention curve | 23 | 3 | 0.00e+00 | 0 | PASS |
| 90-day repeat by cohort | 20 | 3 | 0.00e+00 | 0 | PASS |
| Kaplan-Meier curve | 643 | 4 | 5.68e-14 | 0 | PASS |
| Repeat by first-day value quartile | 4 | 4 | 0.00e+00 | 0 | PASS |
| RFM monetary total = buyers' net lines | 1 | 1 | 0.00e+00 | 0 | PASS |

Python only: the fully-reversed-invoice sensitivity and the chi-square tests.
