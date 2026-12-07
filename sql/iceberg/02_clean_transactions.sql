-- Create curated transaction Iceberg table

CREATE TABLE swiftpay_silver.clean_transactions

WITH (
    table_type = 'ICEBERG',
    is_external = false,
    location = 's3://${BUCKET_NAME}/silver/clean_transactions/',
    format = 'PARQUET',
    partitioning = ARRAY['business_date']
)

AS

SELECT
    event_id,
    transaction_id,
    merchant_id,
    terminal_id,
    customer_id,
    payment_channel,
    payment_method,

    parsed_timestamp AS transaction_timestamp_utc,
    business_date,

    transaction_amount,

    CASE
        WHEN transaction_amount < 1000
            THEN 'low'
        WHEN transaction_amount < 10000
            THEN 'medium'
        WHEN transaction_amount < 50000
            THEN 'high'
        ELSE 'very_high'
    END AS amount_bucket,

    currency,
    transaction_status,
    failure_reason,
    bank_code,
    card_network,
    device_type,
    geo_city,
    geo_state,
    ingestion_date

FROM swiftpay_silver.v_transaction_validation

WHERE rejection_reason IS NULL;