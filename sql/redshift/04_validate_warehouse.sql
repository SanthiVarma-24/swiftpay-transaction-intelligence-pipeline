SELECT 'dim_merchant' AS table_name,
       COUNT(*) AS record_count
FROM analytics.dim_merchant

UNION ALL

SELECT 'dim_terminal', COUNT(*)
FROM analytics.dim_terminal

UNION ALL

SELECT 'dim_date', COUNT(*)
FROM analytics.dim_date

UNION ALL

SELECT 'dim_payment_method', COUNT(*)
FROM analytics.dim_payment_method

UNION ALL

SELECT 'fact_payment_event', COUNT(*)
FROM analytics.fact_payment_event

ORDER BY table_name;

SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT event_id) AS unique_events,
    COUNT(*) - COUNT(DISTINCT event_id)
        AS duplicate_events
FROM analytics.fact_payment_event;

SELECT
    COUNT(*) AS total_fact_records,

    COUNT(CASE WHEN m.merchant_id IS NULL
        THEN 1 END) AS missing_merchants,

    COUNT(CASE WHEN t.terminal_id IS NULL
        THEN 1 END) AS missing_terminals,

    COUNT(CASE WHEN d.date_key IS NULL
        THEN 1 END) AS missing_dates,

    COUNT(CASE WHEN p.payment_method_key IS NULL
        THEN 1 END) AS missing_payment_methods

FROM analytics.fact_payment_event f

LEFT JOIN analytics.dim_merchant m
    ON f.merchant_id = m.merchant_id

LEFT JOIN analytics.dim_terminal t
    ON f.terminal_id = t.terminal_id

LEFT JOIN analytics.dim_date d
    ON f.date_key = d.date_key

LEFT JOIN analytics.dim_payment_method p
    ON f.payment_method_key = p.payment_method_key;


SELECT
    COUNT(*) AS total_transactions,
    SUM(transaction_amount) AS total_amount,
    MIN(business_date) AS first_business_date,
    MAX(business_date) AS last_business_date
FROM analytics.fact_payment_event;

SELECT
    COUNT(CASE WHEN has_risk_event = TRUE
        THEN 1 END) AS risk_events,

    COUNT(CASE WHEN fraud_flag = TRUE
        THEN 1 END) AS confirmed_fraud,

    COUNT(CASE WHEN fraud_flag = FALSE
        THEN 1 END) AS false_positives,

    COUNT(CASE WHEN fraud_flag IS NULL
        THEN 1 END) AS unknown_fraud_status,

    COUNT(CASE WHEN chargeback_flag = TRUE
        THEN 1 END) AS chargebacks,

    COUNT(CASE WHEN reversal_flag = TRUE
        THEN 1 END) AS reversals

FROM analytics.fact_payment_event;

SELECT
    "table",
    diststyle,
    sortkey1,
    sortkey_num,
    encoded
FROM svv_table_info
WHERE "schema" = 'analytics'
ORDER BY "table";