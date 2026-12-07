-- Create analytics-ready enriched Iceberg table

CREATE TABLE swiftpay_silver.enriched_transactions

WITH (
    table_type = 'ICEBERG',
    is_external = false,
    location = 's3://${BUCKET_NAME}/silver/enriched_transactions/',
    format = 'PARQUET',
    partitioning = ARRAY['business_date']
)

AS

WITH valid_risk AS (

    SELECT
        r.risk_event_id,
        r.transaction_id,
        r.merchant_id,
        r.fraud_rule_triggered,
        r.risk_score,
        r.risk_action,
        r.review_status,

        CAST(
            TRY(from_iso8601_timestamp(r.decision_timestamp))
            AT TIME ZONE 'UTC'
            AS TIMESTAMP
        ) AS decision_timestamp_utc

    FROM swiftpay_bronze.raw_risk_events r

    INNER JOIN swiftpay_silver.clean_transactions t
        ON r.transaction_id = t.transaction_id
        AND r.merchant_id = t.merchant_id

    WHERE r.risk_score BETWEEN 0 AND 100

        AND CAST(
            TRY(from_iso8601_timestamp(r.decision_timestamp))
            AT TIME ZONE 'UTC'
            AS TIMESTAMP
        ) >= t.transaction_timestamp_utc
),

valid_settlements AS (

    SELECT
        s.settlement_id,
        s.transaction_id,
        s.merchant_id,

        TRY_CAST(s.settlement_date AS DATE)
            AS settlement_date,

        TRY_CAST(s.settlement_amount AS DECIMAL(18, 2))
            AS settlement_amount,

        LOWER(TRIM(s.settlement_status))
            AS settlement_status,

        TRY_CAST(s.chargeback_flag AS BOOLEAN)
            AS chargeback_flag,

        NULLIF(TRIM(s.chargeback_reason), '')
            AS chargeback_reason,

        TRY_CAST(s.reversal_flag AS BOOLEAN)
            AS reversal_flag

    FROM swiftpay_bronze.raw_settlements s

    INNER JOIN swiftpay_silver.clean_transactions t
        ON s.transaction_id = t.transaction_id
        AND s.merchant_id = t.merchant_id

    WHERE TRY_CAST(s.settlement_date AS DATE)
        >= t.business_date
)

SELECT
    t.*,

    -- Merchant enrichment
    m.merchant_name,
    m.merchant_category,
    m.merchant_tier,
    m.risk_segment,
    m.city AS merchant_city,
    m.state AS merchant_state,
    m.merchant_status,
    m.settlement_account_type,

    -- Terminal enrichment
    d.terminal_type,
    d.device_os,
    d.location_type,
    d.terminal_status,

    -- Risk enrichment
    r.risk_event_id,
    r.fraud_rule_triggered,
    r.risk_score,
    r.risk_action,
    r.review_status,
    r.decision_timestamp_utc,

    CASE
        WHEN r.risk_event_id IS NOT NULL
            THEN TRUE
        ELSE FALSE
    END AS has_risk_event,

    CASE
        WHEN r.review_status = 'confirmed_fraud'
            THEN TRUE
        WHEN r.review_status = 'false_positive'
            THEN FALSE
        ELSE NULL
    END AS fraud_flag,

    -- Settlement enrichment
    s.settlement_id,
    s.settlement_date,
    s.settlement_amount,
    s.settlement_status,
    s.chargeback_flag,
    s.chargeback_reason,
    s.reversal_flag,

    CASE
        WHEN s.settlement_status = 'settled'
            THEN DATE_DIFF(
                'day',
                t.business_date,
                s.settlement_date
            )
        ELSE NULL
    END AS settlement_lag_days

FROM swiftpay_silver.clean_transactions t

LEFT JOIN swiftpay_bronze.raw_merchants m
    ON t.merchant_id = m.merchant_id

LEFT JOIN swiftpay_bronze.raw_terminals d
    ON t.terminal_id = d.terminal_id

LEFT JOIN valid_risk r
    ON t.transaction_id = r.transaction_id
    AND t.merchant_id = r.merchant_id

LEFT JOIN valid_settlements s
    ON t.transaction_id = s.transaction_id
    AND t.merchant_id = s.merchant_id;