-- Daily transaction volume based on Indian business date

SELECT
    CAST(
        TRY(from_iso8601_timestamp(transaction_timestamp))
        AT TIME ZONE 'Asia/Kolkata'
        AS DATE
    ) AS business_date,
    COUNT(*) AS transaction_count,
    ROUND(SUM(transaction_amount), 2) AS total_amount
FROM swiftpay_bronze.raw_transactions
GROUP BY 1
ORDER BY 1;

-- Raw payment method distribution

SELECT
    payment_method,
    COUNT(*) AS transaction_count,
    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS percentage
FROM swiftpay_bronze.raw_transactions
GROUP BY payment_method
ORDER BY transaction_count DESC;

-- Identify duplicate event IDs

SELECT
    event_id,
    COUNT(*) AS occurrence_count
FROM swiftpay_bronze.raw_transactions
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC, event_id;

-- Identify transactions referencing nonexistent terminals

SELECT
    t.terminal_id,
    COUNT(*) AS invalid_reference_count
FROM swiftpay_bronze.raw_transactions t
LEFT JOIN swiftpay_bronze.raw_terminals d
    ON t.terminal_id = d.terminal_id
WHERE d.terminal_id IS NULL
    AND t.terminal_id IS NOT NULL
GROUP BY t.terminal_id
ORDER BY invalid_reference_count DESC;

-- Analyze payment failure reasons

SELECT
    payment_method,
    failure_reason,
    COUNT(*) AS failed_transactions,
    ROUND(SUM(transaction_amount), 2) AS failed_amount
FROM swiftpay_bronze.raw_transactions
WHERE LOWER(TRIM(transaction_status)) = 'failed'
GROUP BY payment_method, failure_reason
ORDER BY failed_transactions DESC;