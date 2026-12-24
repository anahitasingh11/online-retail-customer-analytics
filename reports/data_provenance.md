# Data provenance

## Official source
Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
https://archive.ics.uci.edu/dataset/502/online+retail+ii (licence CC BY 4.0, file `online_retail_II.xlsx`, 43.5 MB)

## File actually used
| Item | Value |
|---|---|
| Copy | R package `onlineretail2`, https://github.com/allanvc/onlineretail2 |
| Commit | 35b2729b7bb4c46831cb4fb4efde29edd3a8dd7e |
| File | `onlineretail2.rda` |
| SHA-256 | be2480b1fcb1fa123f90d731f63ab3cf44f6c97cba0a38eabee93759d411c6f7 |
| Stated terms | Included with the donor's permission; non-commercial use only |

The official file was **not** downloaded or compared: the UCI host is blocked in the environment where this work was done.

## Checks that were possible
1. Row count 1,067,371 and date range 1 Dec 2009 to 9 Dec 2011 match UCI's published description.
2. Cell comparison with two other redistributions from https://github.com/jmsallan/BAdatasets
   (commit 6f830a08083a3475ca7d914ac86f4447b794e6d6):
   - `online_retail2.RData` (first year; its script reads a CSV and cites Kaggle and UCI): all 525,461 rows match on
     seven fields. Timestamps differ by 1 or 2 hours, consistent with a time-zone conversion.
   - `online_retail.RData` (the earlier one-year UCI "Online Retail" release): 541,909 rows match, with matching
     timestamps (checked per invoice, item and quantity). Our copy has one extra row (invoice 581587, POSTAGE, France).

## What this does and does not show
The copies agree, which makes an error introduced by one packager unlikely. They may share an upstream source,
so agreement is **not** verification against the official file.

## To close the gap
Download the official file into `data/raw/`, then run:

    python -I scripts/cross_check_copies.py data/raw data/raw/online_retail_II.xlsx

The script also needs the two `.RData` files from BAdatasets in `data/raw/`. Record the output here.
