-- Transaction data quality audit

SELECT
    COUNT(*) AS total_records,

    COUNT(DISTINCT event_id) AS unique_event_ids,

    COUNT(*) - COUNT(DISTINCT event_id)
        AS duplicate_excess_records,

    COUNT_IF(merchant_id IS NULL)
        AS null_merchant_ids,

    COUNT_IF(terminal_id IS NULL)
        AS null_terminal_ids,

    COUNT_IF(transaction_amount < 0)
        AS negative_amounts,

    COUNT_IF(
        TRY(from_iso8601_timestamp(transaction_timestamp))
        IS NULL
    ) AS malformed_timestamps,

    COUNT_IF(
        (LOWER(TRIM(transaction_status)) = 'failed'
            AND NULLIF(TRIM(failure_reason), '') IS NULL)
        OR
        (LOWER(TRIM(transaction_status)) <> 'failed'
            AND NULLIF(TRIM(failure_reason), '') IS NOT NULL)
    ) AS inconsistent_failure_reasons,

    COUNT_IF(
        payment_method <> TRIM(payment_method)
    ) AS nonstandard_payment_methods,

    COUNT_IF(
        transaction_status <> LOWER(TRIM(transaction_status))
    ) AS nonstandard_transaction_statuses

FROM swiftpay_bronze.raw_transactions;

-- Invalid terminal references

SELECT COUNT(*) AS invalid_terminal_references
FROM swiftpay_bronze.raw_transactions t
LEFT JOIN swiftpay_bronze.raw_terminals d
    ON t.terminal_id = d.terminal_id
WHERE d.terminal_id IS NULL
    AND t.terminal_id IS NOT NULL;

-- Orphan risk events

SELECT COUNT(*) AS orphan_risk_events
FROM swiftpay_bronze.raw_risk_events r
WHERE NOT EXISTS (
    SELECT 1
    FROM swiftpay_bronze.raw_transactions t
    WHERE t.transaction_id = r.transaction_id
);

-- Settlements dated before the original transaction

WITH transaction_dates AS (
    SELECT DISTINCT
        transaction_id,
        CAST(
            TRY(from_iso8601_timestamp(transaction_timestamp))
            AT TIME ZONE 'Asia/Kolkata'
            AS DATE
        ) AS business_date
    FROM swiftpay_bronze.raw_transactions
)

SELECT COUNT(*) AS invalid_settlement_dates
FROM swiftpay_bronze.raw_settlements s
JOIN transaction_dates t
    ON s.transaction_id = t.transaction_id
WHERE TRY_CAST(s.settlement_date AS DATE) < t.business_date;