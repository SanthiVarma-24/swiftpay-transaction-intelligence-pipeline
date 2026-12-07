-- Validate all Bronze dataset record counts

SELECT 'merchants' AS dataset, COUNT(*) AS record_count
FROM swiftpay_bronze.raw_merchants

UNION ALL

SELECT 'terminals', COUNT(*)
FROM swiftpay_bronze.raw_terminals

UNION ALL

SELECT 'transactions', COUNT(*)
FROM swiftpay_bronze.raw_transactions

UNION ALL

SELECT 'risk_events', COUNT(*)
FROM swiftpay_bronze.raw_risk_events

UNION ALL

SELECT 'settlements', COUNT(*)
FROM swiftpay_bronze.raw_settlements

ORDER BY dataset;