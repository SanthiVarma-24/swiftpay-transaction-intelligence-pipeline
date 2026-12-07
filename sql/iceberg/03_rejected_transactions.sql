-- Preserve rejected transactions for investigation

CREATE TABLE swiftpay_silver.rejected_transactions

WITH (
    table_type = 'ICEBERG',
    is_external = false,
    location = 's3://${BUCKET_NAME}/quarantine/transactions/',
    format = 'PARQUET'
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
    raw_transaction_timestamp,
    transaction_amount,
    currency,
    transaction_status,
    failure_reason,
    bank_code,
    card_network,
    device_type,
    geo_city,
    geo_state,
    ingestion_date,
    rejection_reason

FROM swiftpay_silver.v_transaction_validation

WHERE rejection_reason IS NOT NULL;