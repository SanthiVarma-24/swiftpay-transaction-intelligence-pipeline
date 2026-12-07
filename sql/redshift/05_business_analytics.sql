-- Daily transaction success rate by merchant category

SELECT
    f.business_date,
    m.merchant_category,
    COUNT(*) AS total_transactions,

    SUM(CASE
        WHEN f.transaction_status = 'success'
        THEN 1 ELSE 0
    END) AS successful_transactions,

    SUM(CASE
        WHEN f.transaction_status = 'failed'
        THEN 1 ELSE 0
    END) AS failed_transactions,

    ROUND(
        100.0 * SUM(CASE
            WHEN f.transaction_status = 'success'
            THEN 1 ELSE 0
        END) / NULLIF(COUNT(*), 0),
        2
    ) AS success_rate_pct

FROM analytics.fact_payment_event f

JOIN analytics.dim_merchant m
    ON f.merchant_id = m.merchant_id

GROUP BY
    f.business_date,
    m.merchant_category

ORDER BY
    f.business_date,
    success_rate_pct;


-- Fraud exposure by city and payment method

SELECT
    f.geo_city,
    p.payment_method,
    COUNT(*) AS total_transactions,

    SUM(CASE
        WHEN f.fraud_flag = TRUE
        THEN 1 ELSE 0
    END) AS confirmed_fraud_count,

    SUM(CASE
        WHEN f.fraud_flag = TRUE
        THEN f.transaction_amount ELSE 0
    END) AS fraud_exposure_amount,

    SUM(CASE
        WHEN f.fraud_flag IS NULL
        THEN 1 ELSE 0
    END) AS unknown_fraud_status,

    ROUND(
        100.0 * SUM(CASE
            WHEN f.fraud_flag = TRUE
            THEN 1 ELSE 0
        END) / NULLIF(COUNT(*), 0),
        2
    ) AS confirmed_fraud_rate_pct

FROM analytics.fact_payment_event f

JOIN analytics.dim_payment_method p
    ON f.payment_method_key = p.payment_method_key

GROUP BY
    f.geo_city,
    p.payment_method

ORDER BY
    fraud_exposure_amount DESC;

-- Settlement lag by merchant tier

SELECT
    m.merchant_tier,
    COUNT(*) AS settled_transactions,

    ROUND(
        AVG(
            CAST(f.settlement_lag_days AS DECIMAL(10,2))
        ),
        2
    ) AS avg_settlement_lag_days,

    MIN(f.settlement_lag_days) AS min_lag_days,
    MAX(f.settlement_lag_days) AS max_lag_days,

    SUM(f.settlement_amount) AS total_settled_amount

FROM analytics.fact_payment_event f

JOIN analytics.dim_merchant m
    ON f.merchant_id = m.merchant_id

WHERE f.settlement_status = 'settled'
    AND f.settlement_lag_days IS NOT NULL

GROUP BY m.merchant_tier

ORDER BY avg_settlement_lag_days;

-- Chargeback ratio by merchant category

SELECT
    m.merchant_category,
    COUNT(*) AS eligible_card_transactions,

    SUM(CASE
        WHEN f.chargeback_flag = TRUE
        THEN 1 ELSE 0
    END) AS chargeback_count,

    SUM(CASE
        WHEN f.chargeback_flag = TRUE
        THEN f.transaction_amount ELSE 0
    END) AS chargeback_amount,

    ROUND(
        100.0 * SUM(CASE
            WHEN f.chargeback_flag = TRUE
            THEN 1 ELSE 0
        END) / NULLIF(COUNT(*), 0),
        2
    ) AS chargeback_ratio_pct

FROM analytics.fact_payment_event f

JOIN analytics.dim_merchant m
    ON f.merchant_id = m.merchant_id

JOIN analytics.dim_payment_method p
    ON f.payment_method_key = p.payment_method_key

WHERE f.settlement_status = 'settled'
    AND p.payment_method IN ('credit_card', 'debit_card')

GROUP BY m.merchant_category

ORDER BY chargeback_ratio_pct DESC;

-- Top 20 merchants by failed transaction amount

SELECT
    m.merchant_id,
    m.merchant_name,
    m.merchant_category,
    m.merchant_tier,
    m.city,

    COUNT(*) AS failed_transaction_count,

    SUM(f.transaction_amount)
        AS total_failed_amount,

    ROUND(
        AVG(f.transaction_amount), 2
    ) AS avg_failed_amount

FROM analytics.fact_payment_event f

JOIN analytics.dim_merchant m
    ON f.merchant_id = m.merchant_id

WHERE f.transaction_status = 'failed'

GROUP BY
    m.merchant_id,
    m.merchant_name,
    m.merchant_category,
    m.merchant_tier,
    m.city

ORDER BY
    total_failed_amount DESC,
    failed_transaction_count DESC,
    m.merchant_id

LIMIT 20;