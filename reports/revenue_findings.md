# Phase 4: revenue and sales trends

Merchandise only, GBP. **Y1** = Dec 2009-Nov 2010, **Y2** = Dec 2010-Nov 2011. December 2011 covers 1-9 only.
Source is a mirror copy; **official UCI verification is pending**. Analysis: `notebooks/02_Revenue_and_Sales_Analysis.ipynb`.

## Row accounting
| Step | Rows | Value of lines |
|---|---|---|
| Original raw rows | 1,067,371 | |
| less overlap copies (second export of 1-9 Dec 2010) | -22,523 | 377,488 |
| **Analytical rows** | **1,044,848** | |
| of which merchandise sales | 1,015,088 | 19,700,954 |
| of which merchandise cancellations / credit notes | 17,974 | -719,693 |
| of which merchandise with no value (adjustments, zero price) | 5,973 | 0 |
| of which non-merchandise | 5,813 | -71,499 |

The database fact table holds all 1,067,371 rows, with overlap copies flagged and excluded by every view and query.
No invoice contributes rows from both sheets (checked in SQL). The 11,812 repeated lines within a sheet are included.

## Conventions
- Net sales = gross sales + cancellations/credit notes.
- **A cancellation counts in the month the credit note was recorded.** The data does not link it to the original sale,
  so a month can carry credits for earlier sales, and late sales may be cancelled after the data ends.
- Service revenue, manual adjustments and fees are reported separately (finding 9).

---

## 1. Is revenue growing?
**Method:** compare two full 12-month years; bootstrap the 12 month pairs; Wilcoxon signed-rank test on monthly differences.

**Result**

| | Y1 | Y2 | Change |
|---|---|---|---|
| Gross sales | 9,429,521 | 9,655,940 | +2.4% |
| Cancellations | -240,969 | -304,597 | +26.4% |
| Net sales | 9,188,553 | 9,351,342 | +1.8% |
| Orders | 19,743 | 18,957 | -4.0% |
| Average order value | 477.61 | 509.36 | +6.7% |
| Units | 5,644,854 | 5,263,820 | -6.8% |

The 95% bootstrap interval for net growth is -4.6% to +8.0%. Six months of twelve rose (Wilcoxon p = 0.52,
rank-biserial 0.23). Without the two large reversed orders, cancellations **fell** 5.6% rather than rising 26.4%.

**Meaning:** revenue was broadly flat. The data does not show a consistent upward trend, and two years are too few to establish one.

**Recommendation:** plan on flat demand unless other evidence supports growth.

## 2. Why did order value rise while orders fell?
**Method:** median order value with a customer-level bootstrap; a unit-value index over 3,146 products sold in both years.

**Result:** the median order barely moved (300.65 to 302.72; difference interval -1.96 to 9.36; Cliff's delta 0.01).
The unit-value index is 1.03 (Fisher), but its two halves disagree (Laspeyres 1.08, Paasche 0.99) and the median product is unchanged (1.00).

**Meaning:** the higher average comes from the large-order end, not from the typical order. There is no clear evidence of
a general price rise. Unit value is not a list price: it shifts with order size and customer mix.

**Recommendation:** track median order value beside the average. Check price lists before attributing anything to pricing.

## 3. Where did the growth come from?
**Method:** split by presence of a customer ID, then by whether the invoice carries a dotcom postage (`DOT`) line.

| Net sales | Y1 | Y2 | Change |
|---|---|---|---|
| With customer ID | 8,125,231 | 7,947,544 | -2.2% |
| Without customer ID | 1,063,321 | 1,403,798 | +32.0% |

| Gross sales without ID | Y1 | Y2 | Change |
|---|---|---|---|
| Orders with a dotcom charge | 755,082 (712 orders) | 947,361 (675 orders) | +25.5% |
| Other orders | 310,565 (839 orders) | 460,742 (656 orders) | +48.4% |

In Y1 no order with an ID carried a dotcom charge; in Y2, 15 did. UK identified net sales fell 5.3% (6.89m to 6.53m).

**Meaning:** all net growth is in sales that cannot be tied to a customer, while identified sales declined. About 56% of
the no-ID growth is in dotcom-charge orders. This could be a real shift toward a channel that does not record IDs, or a
change in how orders are recorded. The data cannot say which. Phases 5 and 6 (retention, RFM) will not see these sales.

**Recommendation:** find out how dotcom orders are captured and record a customer identifier for them. Until then, do not
read a fall in identified-customer activity as the whole business shrinking.

## 4. How seasonal is demand?
**Method:** month profiles for both years; Spearman correlation; Mann-Whitney on daily gross sales, September-November against other months.

**Result:** month profiles agree (rank correlation 0.82). September-November produced 36.1% of net sales in Y1 and 37.5% in Y2.
The median trading day in those months was 40,015 against 25,372 (Y1) and 45,481 against 25,225 (Y2); Cliff's delta 0.57 and 0.60.
Neighbouring days are related, so the p-values are optimistic.

Quarters (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov), Y2 against Y1: -3.9%, -5.3%, +7.7%, +5.8%.

**Meaning:** a large autumn peak recurred. UCI describes a gift-ware seller with many wholesalers, so pre-Christmas
buying is a plausible reason, not one this data proves.

**Recommendation:** have staffing, fulfilment and supplier commitments ready by September. This says nothing about stock levels.

## 5. Which periods were unusually weak or strong?
**Method:** each week against the median of the nine surrounding weeks (robust z, threshold 3.5); monthly year-on-year growth.

**Result:** three weak weeks: starting 8 Feb 2010, 20 Dec 2010 and 25 Apr 2011. No week was unusually strong once the
seasonal level is allowed for. The two large reversed orders do not change the flags.
April 2011 was 24.4% below April 2010 (17% per trading day; 21 trading days against 23). May 2011 was 20.4% above May 2010.

**Meaning:** the December and April weeks had only four trading days and fall at holiday periods (Christmas; Easter and
the 29 April 2011 UK holiday). Timing is a likely explanation, not a tested one. The February 2010 week has no explanation in the data.

**Recommendation:** compare April and May together, or per trading day, before reacting to either.

**December 2011 (1-9) against 1-9 December 2010:** net +9.7%, orders -1.7%. Gross includes a reversed order of 168,470;
without it gross is up 9.3%. Nine days are not a forecast for the month.

## 6. Which countries contribute, and which changed?
**Method:** net sales by transaction country, with identified-customer counts and the largest customer's share. Overview only.

| Country | Y1 | Y2 | Change | Y2 identified customers | Largest one's share |
|---|---|---|---|---|---|
| United Kingdom | 7,919,363 | 7,902,405 | -0.2% | 3,908 | 4% |
| Netherlands | 262,618 | 271,752 | +3.5% | 9 | 98% |
| EIRE | 343,744 | 252,540 | -26.5% | 3 | 51% |
| Germany | 174,324 | 193,964 | +11.3% | 94 | 7% |
| France | 111,463 | 175,772 | +57.7% | 86 | 11% |
| Australia | 29,360 | 136,990 | +366.6% | 9 | 90% |

The UK is 84.5% of Y2 net sales. All other countries together grew 14.2%.

**Meaning:** the Netherlands, EIRE and Australia figures are essentially a few accounts, not markets. France and Germany
have broader customer bases.

**Recommendation:** manage the large overseas buyers as accounts, and review why EIRE fell. Look at France in the
geographic phase. These figures do not measure market potential.

## 7. How concentrated is revenue?
**Method:** rank identified customers by net sales within each year.

| | Y1 | Y2 |
|---|---|---|
| Top 1% share of identified net sales | 28.1% | 30.1% |
| Top 20% share of identified net sales | 73.2% | 73.8% |
| Top 10 customers, share of all net sales | 14.5% | 14.1% |

**Meaning:** losing a few accounts would be material. Concentration was similar in both years.

**Recommendation:** monitor the order gaps of the largest accounts individually. Segmentation follows in Phase 5.

## 8. When do orders arrive?
**Result:** 74.6% of gross sales are ordered between 10:00 and 15:59. Thursday has the highest sales per trading day
(39,030), Sunday the lowest of the regular days (18,195); Saturday appears once. Weekday differences: epsilon-squared 0.21.

**Meaning:** ordering follows working hours, consistent with trade buyers, though the data does not identify buyer type.

**Recommendation:** none yet. Timestamps have no time zone and show order entry, not necessarily customer behaviour.

## 9. What sits outside merchandise sales?
| Net, GBP | Y1 | Y2 |
|---|---|---|
| Service revenue (postage, carriage) | 153,930 | 256,665 |
| Fees | -28,307 | -206,121 |
| Manual adjustments | -13,881 | -74,372 |
| Bad debt adjustments | -136,552 | -11,062 |

Fees in Y2 are mainly `AMAZONFEE` lines (-192,098). Samples and gift vouchers are small (notebook section 9).

**Meaning:** these are not lost merchandise revenue. The jump in fee lines may be new business or new bookkeeping.

**Recommendation:** ask finance what the Amazon fee lines represent and why none carried value in Y1.

## Limitations
No costs, so no profit. No inventory, marketing, price-list or reason data. No time-series forecasting: 24 months is too
short. Bootstrap and test results describe stability within this record, not a wider population.
