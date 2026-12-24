# Phase 5A: RFM customer segmentation

Snapshot 10 December 2011. 5,852 identified buyers, data from 1 December 2009. Rules: `rfm_segment_rules.md`, fixed before
results. Source is a mirror copy; **official UCI verification is pending**. "Inactive" and "at risk" do not mean churned.

## Scope and money
- Buyers' merchandise sales were 17,124,941; credit notes of -711,640 (2,422 customers) give **net spend 16,413,301**.
- Credits are deducted from the customer on the credit note, whenever recorded. Some relate to purchases before the data
  starts. Using gross instead would change the monetary score of 198 customers. 20 buyers have net spend of zero or less.
- Excluded: stock adjustments, zero-price lines, postage, fees, manual entries, and 23 customers who only have credits (-1,406).
- **Not covered:** sales without a customer ID (about 13% of merchandise sale value).
- A qualifying purchase is any merchandise sale invoice, including ones later reversed (see sensitivity).
- Recency score cut points: 20, 59, 187 and 409 days.

## Segments
| Segment | Customers | % buyers | Net spend | % spend | Mean | Median | Median orders | Median recency (days) |
|---|---|---|---|---|---|---|---|---|
| Champions | 1,261 | 21.6 | 11,319,862 | 69.0 | 8,977 | 3,920 | 11 | 17 |
| Loyal Customers | 1,319 | 22.5 | 2,547,819 | 15.5 | 1,932 | 1,132 | 4 | 66 |
| Potential Loyalists | 447 | 7.6 | 320,013 | 2.0 | 716 | 555 | 2 | 44 |
| New Customers | 237 | 4.0 | 79,195 | 0.5 | 334 | 239 | 1 | 30 |
| Needs Attention | 241 | 4.1 | 97,620 | 0.6 | 405 | 270 | 1 | 90 |
| At Risk | 709 | 12.1 | 1,372,226 | 8.4 | 1,935 | 1,127 | 4 | 367 |
| Hibernating | 1,618 | 27.6 | 678,115 | 4.1 | 419 | 288 | 1 | 431 |
| No net spend | 20 | 0.3 | -1,549 | 0.0 | -77 | 0 | 1 | 379 |

---

## 1. Which segments generate the most net revenue?
**Method:** net spend by segment against share of buyers.
**Result:** Champions are 21.6% of buyers and 69.0% of identified net spend (3.2 times their share). No other segment
takes a larger share of spend than of buyers. Champions and Loyal together: 44% of buyers, 84% of spend.
**Meaning:** expected in part, since frequency and value define Champions. The size of the gap is what matters.
**Recommendation:** protect Champions first (table below).

## 2. How dependent is the retailer on its highest-value customers?
**Method:** cumulative net spend of customers ranked by value.
**Result:** top 1% (58 customers) 31.0%; top 5% 51.1%; top 10% 63.2%; top 20% 76.7%.
**Meaning:** a few accounts carry a large part of identified sales. UCI says many customers are wholesalers.
**Recommendation:** manage the top few hundred individually, with an owner and an order-gap alert.

## 3. Are customers purchasing repeatedly?
**Method:** distinct sale invoices per customer.
**Result:** 72.4% of buyers placed two or more orders; they account for 96.7% of identified net spend.
**Meaning:** identified revenue is mostly repeat revenue. Two orders on the same day count as two here.
**Recommendation:** treat the second order as a goal in its own right (see the cohort report).

## 4. Who appears to be becoming inactive?
**Method:** gaps between a customer's purchase days; each customer's silence against their own usual gap.
**Result:** median gap 32 days, 90th percentile 148. 2,581 buyers have been silent for more than 148 days (past net
spend 2,408,002). More telling: **442 customers with at least four purchase days have been silent for over three times
their own median gap** (past spend 1,523,657): 332 At Risk, 102 Loyal, 8 Champions.
**Meaning:** these broke their own rhythm. Some may be seasonal, closed, or now ordering without an ID.
Past spend is not the amount that can be recovered.
**Recommendation:** contact the highest-value of the 442 first. The list is in notebook 03.

## 5. Do segments relate to later behaviour?
**Method:** segment on data before 10 December 2010, then observe 12 months. The outcome is not part of the rules.
**Result**

| Segment at Dec 2010 | Customers | Bought again | 95% interval | Next-year net per customer |
|---|---|---|---|---|
| Champions | 802 | 94.8% | 93.0-96.1 | 5,221 |
| Loyal Customers | 807 | 79.4% | 76.5-82.1 | 1,376 |
| At Risk | 456 | 66.2% | 61.8-70.4 | 937 |
| Potential Loyalists | 445 | 63.6% | 59.0-67.9 | 669 |
| New Customers | 259 | 46.7% | 40.7-52.8 | 368 |
| Needs Attention | 261 | 46.4% | 40.4-52.4 | 303 |
| Hibernating | 1,239 | 37.1% | 34.5-39.9 | 244 |

Chi-square 859 (6 df), p < 0.001, Cramer's V 0.45. (16 "No net spend" customers not tested.)
**Meaning:** segments separate later behaviour strongly. **At Risk is far from lost:** two thirds bought again.
This test uses one year of history, so it supports the approach and is not an exact estimate for today's segments.
**Recommendation:** re-engagement effort on At Risk is worthwhile, but measure against a held-back group, because
many would return anyway.

## 6. Where did identified sales change between the two years?
| Customers (Y1 = Dec 09-Nov 10, Y2 = Dec 10-Nov 11) | Count | Y1 net | Y2 net | Change |
|---|---|---|---|---|
| Bought in both | 2,708 | 7,103,909 | 6,544,094 | -559,815 |
| Bought in Y1 only | 1,531 | 1,023,136 | -3,919 | -1,027,055 |
| Bought in Y2 only | 1,585 | -408 | 1,407,371 | 1,407,779 |
| Credits only | 23 | -1,405 | -1 | 1,404 |

**Result:** 63.9% of Y1 buyers bought in Y2. Those who did spent 7.9% less. Overall identified change: -177,687.
**Meaning:** this explains the Phase 4 decline: new buyers did not quite replace lost and reduced spend. Part of it
could be orders that now go unrecorded against an ID; the data cannot separate the two.
**Recommendation:** review the largest reductions among continuing customers, not only those who stopped.

## Recommendations by segment
These are proposals to test. The data has no campaign, margin or contact information, so no return can be estimated.

| Segment | Approach | Measure |
|---|---|---|
| Champions | Account owner, early access to seasonal ranges, watch order gaps. Avoid blanket discounts | Order gap, annual spend |
| Loyal Customers | Cross-sell related ranges; pre-season ordering reminder in August | Orders per customer |
| Potential Loyalists | Prompt a third order within about 70 days (75% of observed gaps are shorter) | Third-order rate |
| New Customers | Follow-up within 30 days with reorder information | Second-order rate |
| Needs Attention | One reminder tied to the season | Purchase within 90 days |
| At Risk | Personal contact for high value, email for the rest; ask why they stopped | Return rate against a held-back group |
| Hibernating | Low-cost seasonal mailing only | Response rate against cost |
| No net spend | No marketing; check why orders were credited | Reasons recorded |

## Sensitivity
| Change | Customers changing segment | Champions' spend share |
|---|---|---|
| Remove repeated lines | 4 | 69.0% |
| Remove the two large reversed orders | 2 | 69.0% |
| Remove 257 fully reversed invoices and their credits | 21 (13 fewer buyers) | 68.9% |

The reversal matching is a heuristic. Other frequency bands or cut points would move customers between neighbouring segments.
