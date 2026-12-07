-- 1. Validate record count and enrichment coverage

SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT event_id) AS unique_events,
    COUNT_IF(merchant_name IS NULL) AS missing_merchants,
    COUNT_IF(terminal_type IS NULL) AS missing_terminals,
    COUNT_IF(has_risk_event) AS transactions_with_risk,
    COUNT_IF(NOT has_risk_event) AS transactions_without_risk,
    COUNT(settlement_id) AS transactions_with_settlement,
    COUNT_IF(settlement_id IS NULL)
        AS transactions_without_settlement

FROM swiftpay_silver.enriched_transactions;


-- 2. Validate fraud and chargeback outcomes

SELECT
    COUNT_IF(fraud_flag = TRUE) AS confirmed_fraud,
    COUNT_IF(fraud_flag = FALSE) AS false_positives,
    COUNT_IF(fraud_flag IS NULL) AS unknown_fraud_outcomes,
    COUNT_IF(chargeback_flag = TRUE) AS chargebacks,
    COUNT_IF(reversal_flag = TRUE) AS reversals

FROM swiftpay_silver.enriched_transactions;


-- 3. Validate settlement lag

SELECT
    merchant_tier,
    COUNT(*) AS settled_transactions,
    MIN(settlement_lag_days) AS minimum_lag,
    MAX(settlement_lag_days) AS maximum_lag,
    ROUND(AVG(settlement_lag_days), 2) AS average_lag

FROM swiftpay_silver.enriched_transactions

WHERE settlement_status = 'settled'

GROUP BY merchant_tier
ORDER BY merchant_tier;


-- 4. Validate amount buckets

SELECT
    amount_bucket,
    COUNT(*) AS transaction_count,
    SUM(transaction_amount) AS total_amount

FROM swiftpay_silver.enriched_transactions

GROUP BY amount_bucket
ORDER BY amount_bucket;


-- 5. Inspect Iceberg snapshots

SELECT
    committed_at,
    snapshot_id,
    operation

FROM "swiftpay_silver"."enriched_transactions$snapshots";