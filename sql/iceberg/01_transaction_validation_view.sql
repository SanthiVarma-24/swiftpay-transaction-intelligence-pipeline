-- Deduplicate, normalize and validate Bronze transactions

CREATE OR REPLACE VIEW swiftpay_silver.v_transaction_validation AS

WITH ranked AS (
    SELECT
        t.*,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY ingestion_date DESC, "$path"
        ) AS row_num
    FROM swiftpay_bronze.raw_transactions t
),

normalized AS (
    SELECT
        event_id,
        transaction_id,
        NULLIF(TRIM(merchant_id), '') AS merchant_id,
        NULLIF(TRIM(terminal_id), '') AS terminal_id,
        customer_id,
        LOWER(TRIM(payment_channel)) AS payment_channel,
        LOWER(TRIM(payment_method)) AS payment_method,

        CAST(
            TRY(from_iso8601_timestamp(transaction_timestamp))
            AT TIME ZONE 'UTC'
            AS TIMESTAMP
        ) AS parsed_timestamp,

        CAST(
            TRY(from_iso8601_timestamp(transaction_timestamp))
            AT TIME ZONE 'Asia/Kolkata'
            AS DATE
        ) AS business_date,

        transaction_timestamp AS raw_transaction_timestamp,

        TRY_CAST(
            transaction_amount AS DECIMAL(18, 2)
        ) AS transaction_amount,

        UPPER(TRIM(currency)) AS currency,
        LOWER(TRIM(transaction_status)) AS transaction_status,
        NULLIF(TRIM(failure_reason), '') AS failure_reason,
        bank_code,
        card_network,
        device_type,
        geo_city,
        geo_state,
        ingestion_date

    FROM ranked
    WHERE row_num = 1
),

validated AS (
    SELECT
        n.*,

        CASE
            WHEN n.event_id IS NULL
                OR TRIM(n.event_id) = ''
                THEN 'MISSING_EVENT_ID'

            WHEN n.transaction_id IS NULL
                OR TRIM(n.transaction_id) = ''
                THEN 'MISSING_TRANSACTION_ID'

            WHEN n.merchant_id IS NULL
                THEN 'MISSING_MERCHANT_ID'

            WHEN n.terminal_id IS NULL
                THEN 'MISSING_TERMINAL_ID'

            WHEN n.transaction_amount IS NULL
                OR n.transaction_amount <= 0
                THEN 'INVALID_TRANSACTION_AMOUNT'

            WHEN n.parsed_timestamp IS NULL
                THEN 'INVALID_TIMESTAMP'

            WHEN m.merchant_id IS NULL
                THEN 'INVALID_MERCHANT_REFERENCE'

            WHEN d.terminal_id IS NULL
                THEN 'INVALID_TERMINAL_REFERENCE'

            WHEN n.merchant_id <> d.merchant_id
                THEN 'MERCHANT_TERMINAL_MISMATCH'

            WHEN n.payment_method IS NULL
                OR n.payment_method NOT IN (
                    'upi',
                    'credit_card',
                    'debit_card',
                    'wallet',
                    'net_banking'
                )
                THEN 'INVALID_PAYMENT_METHOD'

            WHEN n.transaction_status IS NULL
                OR n.transaction_status NOT IN (
                    'success',
                    'failed',
                    'pending',
                    'reversed'
                )
                THEN 'INVALID_TRANSACTION_STATUS'

            WHEN n.transaction_status = 'failed'
                AND n.failure_reason IS NULL
                THEN 'INCONSISTENT_FAILURE_REASON'

            WHEN n.transaction_status <> 'failed'
                AND n.failure_reason IS NOT NULL
                THEN 'INCONSISTENT_FAILURE_REASON'

            ELSE NULL

        END AS rejection_reason

    FROM normalized n

    LEFT JOIN swiftpay_bronze.raw_merchants m
        ON n.merchant_id = m.merchant_id

    LEFT JOIN swiftpay_bronze.raw_terminals d
        ON n.terminal_id = d.terminal_id
)

SELECT *
FROM validated;