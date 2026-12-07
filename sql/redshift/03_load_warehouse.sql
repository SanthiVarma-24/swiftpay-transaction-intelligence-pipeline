BEGIN;

-- Clear existing data for repeatable full refresh

DELETE FROM analytics.fact_payment_event;
DELETE FROM analytics.dim_merchant;
DELETE FROM analytics.dim_terminal;
DELETE FROM analytics.dim_date;
DELETE FROM analytics.dim_payment_method;


-- Load merchant dimension

COPY analytics.dim_merchant
FROM 's3://${BUCKET_NAME}/gold/dim_merchant/'
IAM_ROLE default
FORMAT AS PARQUET;


-- Load terminal dimension

COPY analytics.dim_terminal
FROM 's3://${BUCKET_NAME}/gold/dim_terminal/'
IAM_ROLE default
FORMAT AS PARQUET;


-- Load date dimension

COPY analytics.dim_date
FROM 's3://${BUCKET_NAME}/gold/dim_date/'
IAM_ROLE default
FORMAT AS PARQUET;


-- Load payment method dimension

COPY analytics.dim_payment_method
FROM 's3://${BUCKET_NAME}/gold/dim_payment_method/'
IAM_ROLE default
FORMAT AS PARQUET;


-- Load payment event fact table

COPY analytics.fact_payment_event
FROM 's3://${BUCKET_NAME}/gold/fact_payment_event/'
IAM_ROLE default
FORMAT AS PARQUET;

COMMIT;