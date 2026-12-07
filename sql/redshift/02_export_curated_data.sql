-- 1. Export merchant dimension

UNLOAD (
    SELECT
        merchant_id,
        merchant_name,
        merchant_category,
        merchant_tier,
        CAST(onboarding_date AS DATE) as onboarding_date,
        settlement_account_type,
        risk_segment,
        city,
        state,
        merchant_status
    FROM swiftpay_bronze.raw_merchants
)
TO 's3://${BUCKET_NAME}/gold/dim_merchant/'
WITH (
    format = 'PARQUET',
    compression = 'SNAPPY'
);


-- 2. Export terminal dimension

UNLOAD (
    SELECT
        terminal_id,
        merchant_id,
        terminal_type,
        device_os,
        CAST(install_date AS DATE) AS install_date,
        location_type,
        terminal_status
    FROM swiftpay_bronze.raw_terminals
)
TO 's3://${BUCKET_NAME}/gold/dim_terminal/'
WITH (
    format = 'PARQUET',
    compression = 'SNAPPY'
);


-- 3. Export date dimension

UNLOAD (
    SELECT DISTINCT
        CAST(
            DATE_FORMAT(business_date, '%Y%m%d')
            AS INTEGER
        ) AS date_key,
        business_date,
        CAST(YEAR(business_date) AS SMALLINT)
            AS year_number,
        CAST(MONTH(business_date) AS SMALLINT)
            AS month_number,
        CAST(DAY(business_date) AS SMALLINT)
            AS day_of_month,
        DATE_FORMAT(business_date, '%W')
            AS day_of_week,
        DAY_OF_WEEK(business_date) IN (6, 7)
            AS is_weekend

    FROM swiftpay_silver.enriched_transactions
)
TO 's3://${BUCKET_NAME}/gold/dim_date/'
WITH (
    format = 'PARQUET',
    compression = 'SNAPPY'
);


-- 4. Export payment method dimension

UNLOAD (
    SELECT
        CAST(method_key AS SMALLINT)
            AS payment_method_key,
        payment_method
    FROM (
        VALUES
            (1, 'upi'),
            (2, 'credit_card'),
            (3, 'debit_card'),
            (4, 'wallet'),
            (5, 'net_banking')
    ) AS methods(method_key, payment_method)
)
TO 's3://${BUCKET_NAME}/gold/dim_payment_method/'
WITH (
    format = 'PARQUET',
    compression = 'SNAPPY'
);


-- 5. Export payment event fact table

UNLOAD (
    SELECT
        event_id,
        transaction_id,
        merchant_id,
        terminal_id,

        CAST(
            DATE_FORMAT(business_date, '%Y%m%d')
            AS INTEGER
        ) AS date_key,

        CAST(
            CASE payment_method
                WHEN 'upi' THEN 1
                WHEN 'credit_card' THEN 2
                WHEN 'debit_card' THEN 3
                WHEN 'wallet' THEN 4
                WHEN 'net_banking' THEN 5
            END AS SMALLINT
        ) AS payment_method_key,

        customer_id,
        payment_channel,
        CAST(transaction_timestamp_utc AS TIMESTAMP(3))
            AS transaction_timestamp_utc,
        business_date,
        transaction_amount,
        amount_bucket,
        currency,
        transaction_status,
        failure_reason,
        bank_code,
        card_network,
        device_type,
        geo_city,
        geo_state,

        risk_event_id,
        fraud_rule_triggered,
        risk_score,
        risk_action,
        review_status,
        CAST(decision_timestamp_utc AS TIMESTAMP(3))
            AS decision_timestamp_utc,
        has_risk_event,
        fraud_flag,

        settlement_id,
        settlement_date,
        settlement_amount,
        settlement_status,
        chargeback_flag,
        chargeback_reason,
        reversal_flag,
        settlement_lag_days

    FROM swiftpay_silver.enriched_transactions
)
TO 's3://${BUCKET_NAME}/gold/fact_payment_event/'
WITH (
    format = 'PARQUET',
    compression = 'SNAPPY'
);