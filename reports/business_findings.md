# Business findings

## Phase 2: data quality (GBP, merchandise, overlap removed, repeated lines kept)

| # | Finding | Evidence | Implication |
|---|---|---|---|
| 1 | Two orders reversed within 20 minutes dominate the leakage figure | They are 34.1% of cancellation value; the rate is 3.65% with them and 2.44% without | Report leakage both ways. Net sales are the same either way |
| 2 | They distort single months | Cancellation rate Jan 2011: 13.62% vs 2.41%; Dec 2011 (9 days): 28.29% vs 1.27% | A monthly spike here is not a trend |
| 3 | They distort two customers | Gross about 77k and 168k; net 169 and 3 | Customer value must be measured on net spend |
| 4 | Most cancellation value mirrors an earlier sale line | 76.3% of value has an exact match (same customer, item, quantity, price); 64.1% without the two orders | Worth testing order-entry causes. The data does not record reasons |
| 5 | Some sales cannot be tied to a customer | 13.08% of sale value; UK 14.9%, other countries 2.2% | RFM and cohorts cover identified customers only |
| 6 | Stock adjustments are poorly documented | 3,393 lines; 77.6% have no description | Losses cannot be attributed to causes |
| 7 | Repeated lines barely affect totals | Removing 11,812 lines changes net sales by -0.28%; top 10 products, countries, months and customers unchanged; 56 of 5,875 customers change spend quintile | Keeping them is a low-risk choice for headline results |

Product and geographic findings will be added in their phases.

Revenue findings from Phase 4 are in `revenue_findings.md`.
Customer findings from Phase 5 are in `customer_segmentation_report.md` and `cohort_retention_report.md`.
