-- 1. Record count reconciliation

SELECT 'bronze_transactions' AS dataset,
    COUNT(*) AS record_count
FROM swiftpay_bronze.raw_transactions

UNION ALL

SELECT 'clean_transactions', COUNT(*)
FROM swiftpay_silver.clean_transactions

UNION ALL

SELECT 'rejected_transactions', COUNT(*)
FROM swiftpay_silver.rejected_transactions;


-- 2. Rejection reason distribution

SELECT
    rejection_reason,
    COUNT(*) AS rejected_count
FROM swiftpay_silver.rejected_transactions
GROUP BY rejection_reason
ORDER BY rejection_reason;


-- 3. Event ID uniqueness

SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT event_id) AS unique_events,
    COUNT(*) - COUNT(DISTINCT event_id) AS duplicates
FROM swiftpay_silver.clean_transactions;


-- 4. Daily transaction distribution

SELECT
    business_date,
    COUNT(*) AS transaction_count
FROM swiftpay_silver.clean_transactions
GROUP BY business_date
ORDER BY business_date;