# RFM rules (fixed before results were computed)

Population: identified customers with at least one merchandise sale. Snapshot: 10 December 2011.

| Measure | Definition |
|---|---|
| Recency | Days from the last merchandise sale invoice to the snapshot |
| Frequency | Distinct merchandise sale invoices |
| Monetary | Net merchandise spend: sales plus cancellations/credit notes (negative) |

| Score | Rule |
|---|---|
| R (5 = most recent) | Quintile cut points of recency; equal recency always gets an equal score |
| F | 1 order = 1; 2 = 2; 3-4 = 3; 5-9 = 4; 10 or more = 5 |
| M (5 = highest) | Quintile cut points of monetary |

Segments are applied in this order; the first match wins.

| # | Segment | Rule | Idea |
|---|---|---|---|
| 0 | No net spend | Monetary <= 0 | Purchases fully offset by credits |
| 1 | Champions | R>=4, F>=4, M>=4 | Recent, frequent, high value |
| 2 | Loyal Customers | R>=3, F>=3 | Recent enough, repeat buyers |
| 3 | Potential Loyalists | R>=3, F=2 | Second order placed, habit not yet shown |
| 4 | New Customers | R>=4, F=1 | One recent order |
| 5 | Needs Attention | R=3, F=1 | One order, starting to age |
| 6 | At Risk | R<=2, F>=3 | Repeat buyers who have gone quiet |
| 7 | Hibernating | R<=2, F<=2 | Little history and quiet |

"At Risk" and "Hibernating" describe inactivity. They do not mean a customer has churned.
