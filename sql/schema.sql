-- PostgreSQL 16. Run by scripts/load_postgres.py, which also loads the data.
CREATE SCHEMA raw;        -- source rows exactly as received
CREATE SCHEMA analytics;  -- Phase 2 cleaned data, flags and views

CREATE TABLE raw.transactions (
    raw_row      integer PRIMARY KEY,          -- position in the source file, 0-based
    source_sheet text    NOT NULL,
    invoice      text    NOT NULL,
    stock_code   text    NOT NULL,
    description  text,
    quantity     integer NOT NULL,
    invoice_ts   timestamp NOT NULL,
    price        numeric(12,3) NOT NULL,       -- GBP
    customer_id  integer,
    country      text    NOT NULL
);

CREATE TABLE analytics.dim_product (
    stock_code   text PRIMARY KEY,             -- upper-cased, trimmed
    product_name text,                         -- most frequent sale description; NULL if never sold as merchandise
    item_class   text NOT NULL CHECK (item_class IN ('merchandise','service_charge','manual_adjustment',
                 'fee','bad_debt','sample','gift_voucher','test'))
);

CREATE TABLE analytics.dim_customer (
    customer_id      integer PRIMARY KEY,
    customer_country text NOT NULL             -- most frequent country
);

CREATE TABLE analytics.dim_country (
    country text PRIMARY KEY,
    is_specific_country boolean NOT NULL       -- false for Unspecified and European Community
);

CREATE TABLE analytics.dim_date (
    date_day         date PRIMARY KEY,
    year             smallint NOT NULL,
    month            text NOT NULL,            -- YYYY-MM
    is_partial_month boolean NOT NULL
);

-- One row per raw row. Nothing is aggregated or removed.
CREATE TABLE analytics.fact_transaction_line (
    raw_row             integer PRIMARY KEY REFERENCES raw.transactions,
    source_sheet        text    NOT NULL,
    invoice             text    NOT NULL,      -- not unique: many lines per invoice
    stock_code_original text    NOT NULL,
    stock_code          text    NOT NULL REFERENCES analytics.dim_product,
    description         text,
    quantity            integer NOT NULL,
    invoice_ts          timestamp NOT NULL,
    invoice_date        date    NOT NULL REFERENCES analytics.dim_date,
    price               numeric(12,3) NOT NULL,
    customer_id         integer REFERENCES analytics.dim_customer,
    country             text    NOT NULL REFERENCES analytics.dim_country,
    line_value          numeric(14,3) GENERATED ALWAYS AS (quantity * price) STORED,
    txn_type            text    NOT NULL CHECK (txn_type IN ('sale','cancellation','stock_adjustment',
                        'zero_price','accounting_adjustment','credit_note_positive_qty')),
    cancel_evidence     text    CHECK (cancel_evidence IN ('exact_reversal','item_bought_earlier',
                        'no_earlier_purchase','no_customer_id')),
    is_overlap_copy     boolean NOT NULL,
    is_repeat_line      boolean NOT NULL,
    is_merch_sale       boolean NOT NULL,
    is_merch_cancel     boolean NOT NULL,
    is_extreme_reversed boolean NOT NULL,
    CHECK (NOT (is_merch_sale AND is_merch_cancel)),
    CHECK (NOT is_overlap_copy OR NOT (is_merch_sale OR is_merch_cancel OR is_repeat_line)),
    CHECK (NOT is_merch_sale OR (quantity > 0 AND price > 0)),
    CHECK (NOT is_merch_cancel OR (quantity < 0 AND price > 0))
);
CREATE INDEX ON analytics.fact_transaction_line (invoice_date);
CREATE INDEX ON analytics.fact_transaction_line (customer_id);
CREATE INDEX ON analytics.fact_transaction_line (stock_code);
CREATE INDEX ON analytics.fact_transaction_line (country);
CREATE INDEX ON analytics.fact_transaction_line (invoice);
