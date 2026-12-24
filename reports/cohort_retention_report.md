# Phase 5B: cohort retention

Cohort = month of the first purchase in this data. Identified customers, merchandise purchases. Source is a mirror copy;
**official UCI verification is pending**. Observed repeat purchasing is not loyalty, and absence is not confirmed churn.

**Read with these limits**
- December 2009 (951 customers) is left-censored: many are probably existing customers. It is excluded from pooled figures.
- Early 2010 cohorts are likely to include some existing customers too, who had simply not ordered in December 2009.
- Later cohorts have fewer observable months. Unobserved cells are blank, never zero. December 2011 (9 days) is excluded.
- Customers ordering without an ID are invisible, so repeat rates may be understated.

## 1. How large is each cohort?
**Method:** count customers by first purchase month. **Result:** December 2009 has 951; other 2010 months 163-441;
2011 months 72-221. The full table is in notebook 04.
**Meaning:** January-August first-time buyers number 2,348 in 2010 and 909 in 2011. Much of this gap can be an artefact
of the second limit above, so it is **not** evidence that acquisition fell by that amount.
**Recommendation:** record acquisition date and channel at source.

## 2. When is the largest drop?
**Method:** customer-weighted share active k months after first purchase, cohorts from January 2010.
**Result:** 21.0% buy in month 1, 21.5% in month 2, 18.6% in month 6, 13.5% in month 10, 18.4% in month 12.
**Meaning:** the large drop is immediately after the first month (79 points). After that, monthly activity is fairly
steady. Monthly figures are not cumulative: a customer can skip months and return. The month-12 rise is consistent
with annual seasonal buying, which is not tested here.
**Recommendation:** put onboarding effort into the first weeks.

## 3. Are customers coming back at all?
**Method:** Kaplan-Meier time to a second purchase day, which allows for unfinished observation.
**Result:** 17.3% within 30 days, 32.4% within 60, 42.1% within 90, 58.2% within 180, 70.4% within a year.
**Meaning:** most do return, often slowly. About 30% had no second purchase day within a year.
**Recommendation:** follow up first-time buyers at about 30 and 75 days, testing against a held-back group.

## 4. Which cohorts are stronger or weaker?
**Method:** share repeating within 90 days, cohorts January 2010 to August 2011 (all fully observable); chi-square across cohorts.
**Result:** from 15.8% (December 2010, 76 customers) and 30.1% (November 2010) to 52.4% (January 2010) and 50.5% (July 2011).
Cohorts differ (chi-square 94, 19 df, p < 0.001) but the effect is small (Cramer's V 0.15). January-August 2010 and 2011
cohorts repeated at the same rate: 42.8% (40.8-44.8) and 41.6% (38.4-44.8).
**Meaning:** no clear sign that newer customers are less likely to return. The weak November and December 2010 cohorts
may be one-off gift-season buyers; there is only one such season with full follow-up, and January's high figure may
reflect existing customers.
**Recommendation:** give autumn first-time buyers a specific post-season follow-up, and compare next year.

## 5. Is there a calendar effect?
**Method:** share of all earlier cohorts (from January 2010) active in each calendar month.
**Result:** activity rises in autumn: 11.6% in February 2011 against 23.1% in November 2011.
**Meaning:** season affects monthly cells, visible as diagonals in the heatmap. Compare cohorts over equal windows, not single cells.
**Recommendation:** judge any retention change against the same months a year earlier.

## 6. Does first-day spend relate to returning?
**Method:** quartiles of first-day merchandise sales against 90-day repeat.
**Result:** 30.3%, 38.6%, 45.2% and 49.5% from the smallest to the largest quartile (chi-square 93, 3 df, p < 0.001, V 0.15).
**Meaning:** a consistent but modest association. It does not show that raising a first order would cause a return.
**Recommendation:** first-day value can help prioritise follow-up; do not discount small first orders on this basis.
