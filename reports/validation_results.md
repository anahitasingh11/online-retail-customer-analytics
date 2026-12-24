# Validation results

Output of `sql/data_validation.sql`. Source: mirror copy; official UCI verification **pending**.

```
 raw_rows | fact_rows | overlap_copies | analysis_rows | repeated_lines 
----------+-----------+----------------+---------------+----------------
  1067371 |   1067371 |          22523 |       1044848 |          11812
(1 row)

 invoices_all | sale_orders | customers_all | buying_customers | customers_with_merch_activity 
--------------+-------------+---------------+------------------+-------------------------------
        53628 |       39516 |          5942 |             5852 |                          5875
(1 row)

 invoice | stock_code | description | quantity | invoice_ts | price | customer_id | country 
---------+------------+-------------+----------+------------+-------+-------------+---------
       0 |          0 |        4382 |        0 |          0 |     0 |      243007 |       0
(1 row)

 duplicate_extra_rows 
----------------------
                34335
(1 row)

         min         |         max         
---------------------+---------------------
 2009-12-01 07:45:00 | 2011-12-09 12:50:00
(1 row)

         scenario         | gross_sales  | cancellations |  net_sales   
--------------------------+--------------+---------------+--------------
 all                      | 19700954.457 |   -719692.940 | 18981261.517
 without two large orders | 19455301.257 |   -474039.740 | 18981261.517
(2 rows)

```
