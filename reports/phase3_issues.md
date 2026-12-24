# Phase 3: consistency check, issues and open decisions

## Consistency check before loading
The Phase 2 parquet file equals an in-memory rebuild from raw on every column, the notebook's headline outputs
match it, and the audit's section 0 figures agree. No blocking inconsistency was found.

Some Phase 1 figures in audit sections 3 and 5 differ from Phase 2 because they count a different population.
Section 0 of the audit supersedes them.

| Figure | Phase 1 | Phase 2 | Reason |
|---|---|---|---|
| Stock adjustment lines | 3,457 | 3,393 | Overlap copies removed |
| Sale value without customer ID | 15.35% | 13.08% | All lines vs merchandise, overlap removed |
| Cancellations with an earlier purchase | 88.8% | 91.3% | All item types vs merchandise only |

## Issues met
- One validation query failed on an ambiguous column name; fixed and rerun.
- `description_clean` varies by line for codes never sold as merchandise, so the database stores a product name
  where one exists and falls back to the line description.
- `cancel_evidence` is loaded from Python. SQL does not re-derive its one-to-one matching.

## Open
- **Official UCI verification: pending.**
- **Module C scope (decide before Phase 6).** The documented rules keep non-merchandise credits outside net sales.
  They are large: manual adjustments -438,279, fees -285,923, against merchandise cancellations of -719,693 (GBP).
  Manual entries also include 349,657 of positive lines. Recommendation: keep net sales as defined, and report
  these in a separate section of the leakage analysis without calling them lost revenue.
- **RFM (decide in Phase 5).** 20 of 5,852 buyers have net spend of zero or less.

## Fixed: Phase 2 package did not run from a fresh unzip
The zip had no `data/processed/` folder, so notebook 01 failed when saving its output. The Phase 2 clean-copy test
did not catch this because it copied the empty folder. `scripts/get_data.py` now creates it. No data, rule or
result changed.
