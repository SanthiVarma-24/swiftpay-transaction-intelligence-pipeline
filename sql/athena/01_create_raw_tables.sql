-- Merchant master snapshot

CREATE EXTERNAL TABLE IF NOT EXISTS swiftpay_bronze.raw_merchants (
    merchant_id STRING,
    merchant_name STRING,
    merchant_category STRING,
    merchant_tier STRING,
    onboarding_date STRING,
    settlement_account_type STRING,
    risk_segment STRING,
    city STRING,
    state STRING,
    merchant_status STRING
)
ROW FORMAT SERDE
    'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
    'separatorChar' = ',',
    'quoteChar' = '"'
)
STORED AS TEXTFILE
LOCATION 's3://${BUCKET_NAME}/bronze/merchants/'
TBLPROPERTIES (
    'skip.header.line.count' = '1'
);

-- Terminal master snapshot

CREATE EXTERNAL TABLE IF NOT EXISTS swiftpay_bronze.raw_terminals (
    terminal_id STRING,
    merchant_id STRING,
    terminal_type STRING,
    device_os STRING,
    install_date STRING,
    location_type STRING,
    terminal_status STRING
)
ROW FORMAT SERDE
    'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
    'separatorChar' = ',',
    'quoteChar' = '"'
)
STORED AS TEXTFILE
LOCATION 's3://${BUCKET_NAME}/bronze/terminals/'
TBLPROPERTIES (
    'skip.header.line.count' = '1'
);

-- Raw transaction events partitioned by ingestion date

CREATE EXTERNAL TABLE IF NOT EXISTS swiftpay_bronze.raw_transactions (
    event_id STRING,
    transaction_id STRING,
    merchant_id STRING,
    terminal_id STRING,
    customer_id STRING,
    payment_channel STRING,
    payment_method STRING,
    transaction_timestamp STRING,
    transaction_amount DOUBLE,
    currency STRING,
    transaction_status STRING,
    failure_reason STRING,
    bank_code STRING,
    card_network STRING,
    device_type STRING,
    geo_city STRING,
    geo_state STRING
)
PARTITIONED BY (
    ingestion_date STRING
)
ROW FORMAT SERDE
    'org.openx.data.jsonserde.JsonSerDe'
STORED AS TEXTFILE
LOCATION 's3://${BUCKET_NAME}/bronze/transactions/';

-- Fraud and risk review events

CREATE EXTERNAL TABLE IF NOT EXISTS swiftpay_bronze.raw_risk_events (
    risk_event_id STRING,
    transaction_id STRING,
    merchant_id STRING,
    fraud_rule_triggered STRING,
    risk_score INT,
    risk_action STRING,
    review_status STRING,
    decision_timestamp STRING
)
ROW FORMAT SERDE
    'org.openx.data.jsonserde.JsonSerDe'
STORED AS TEXTFILE
LOCATION 's3://${BUCKET_NAME}/bronze/risk_events/';

-- Settlement and chargeback updates

CREATE EXTERNAL TABLE IF NOT EXISTS swiftpay_bronze.raw_settlements (
    settlement_id STRING,
    transaction_id STRING,
    merchant_id STRING,
    settlement_date STRING,
    settlement_amount STRING,
    settlement_status STRING,
    chargeback_flag STRING,
    chargeback_reason STRING,
    reversal_flag STRING
)
ROW FORMAT SERDE
    'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
    'separatorChar' = ',',
    'quoteChar' = '"'
)
STORED AS TEXTFILE
LOCATION 's3://${BUCKET_NAME}/bronze/settlements/'
TBLPROPERTIES (
    'skip.header.line.count' = '1'
);

-- Discover Hive-style partitions in S3

MSCK REPAIR TABLE swiftpay_bronze.raw_transactions;