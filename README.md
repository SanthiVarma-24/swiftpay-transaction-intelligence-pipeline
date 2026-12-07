# SwiftPay — Transaction Intelligence Lakehouse & Warehouse Pipeline

## Project Overview

An end-to-end AWS data engineering project simulating a digital payment platform. The pipeline combines streaming ingestion, batch reference data, operational risk screening, lakehouse transformations and dimensional warehouse modeling to support business analytics.

## Technology Stack

- **Programming:** Python, SQL, Boto3, Faker, PyYAML
- **Streaming:** Amazon Kinesis Data Streams
- **Compute:** AWS Lambda
- **Storage:** Amazon S3, Apache Parquet
- **Operational database:** Amazon DynamoDB
- **Messaging and notifications:** Amazon SQS, Amazon SNS
- **Data catalog:** AWS Glue Data Catalog
- **Lakehouse:** Amazon Athena, Apache Iceberg
- **Data warehouse:** Amazon Redshift Serverless
- **Development:** VS Code, Git, GitHub, pytest

## Architecture

```mermaid
flowchart TD
    A[Python Transaction Producer] --> B[Kinesis Data Streams]
    B --> C[Ingestion Lambda]
    D[DynamoDB Merchant Risk Configuration] --> C
    C --> E[S3 Bronze Zone]
    C --> F[SQS Risk Review Queue]
    F --> G[Risk Review Lambda]
    G --> H[SNS Fraud Risk Alerts]
    I[Batch Master Risk and Settlement Data] --> E
    E --> J[Glue Data Catalog]
    J --> K[Athena Raw Data Exploration]
    K --> L[Validation and Deduplication]
    L --> M[S3 Quarantine Zone]
    L --> N[Silver Iceberg Clean Transactions]
    N --> O[Silver Iceberg Enriched Transactions]
    E --> O
    O --> P[Athena UNLOAD]
    E --> P
    P --> Q[S3 Gold Parquet]
    Q --> R[Redshift COPY]
    R --> S[Dimensional Warehouse]
    S --> T[Business Analytics]
```

## Dataset Overview

Synthetic datasets were generated using Python with configurable random seeds to support reproducible simulations.

| Dataset | Generated Records |
|---|---:|
| Merchant master | 200 |
| Terminal master | 620 |
| Original transaction events | 25,000 |
| Transaction events after duplicate injection | 25,025 |
| Fraud and risk events | 2,500 |
| Settlement records | 21,738 |

The transaction dataset covers five business days from November 2 to November 6, 2026.

All datasets contain synthetic information.

## Pipeline Architecture

### Bronze — Raw Data Ingestion

- Generated transaction events using Python and published them to Kinesis in batches.
- Implemented a Kinesis-triggered Lambda function to decode and land raw transaction events in S3.
- Organized streaming data using ingestion-date partitions.
- Loaded merchant, terminal, risk and settlement reference datasets through batch ingestion.
- Used deterministic batch object keys to reduce duplicate S3 writes during identical batch retries.

### Operational Risk Screening

DynamoDB stores merchant-level risk configurations and transaction amount thresholds.

| Risk Segment | Review Threshold |
|---|---:|
| Low | INR 50,000 |
| Medium | INR 25,000 |
| High | INR 10,000 |

Lambda retrieves merchant risk configurations and routes qualifying transactions to SQS.

A separate SQS-triggered Lambda processes risk-review candidates and publishes SNS notifications for high-risk merchants.

DynamoDB provides low-latency key-based lookups without requiring analytical database queries during streaming ingestion.

SQS decouples transaction ingestion from asynchronous risk-review processing.

### Silver — Apache Iceberg Lakehouse

Registered raw datasets in Glue Data Catalog using Athena DDL statements.

Implemented two curated Iceberg tables:

- `swiftpay_silver.clean_transactions`
- `swiftpay_silver.enriched_transactions`

Transformations include:

- Event-level deduplication.
- Null and invalid reference validation.
- Transaction amount validation.
- Timestamp parsing and normalization.
- Payment method and status standardization.
- Business-date derivation using Indian Standard Time.
- Transaction amount categorization.
- Merchant and terminal enrichment.
- Fraud and risk enrichment.
- Settlement lag calculation.
- Chargeback and reversal identification.

Invalid transaction records are retained in a separate quarantine table.

### Iceberg Modeling Decisions

Curated transaction tables are partitioned by business date to support date-based analytical queries and partition pruning.

Apache Iceberg was selected because it provides:

- ACID transaction support.
- Snapshot-based table management.
- Schema evolution.
- Hidden partitioning.
- Support for incremental data modifications.
- Time-travel capabilities.

The current implementation uses batch CTAS transformations. Incremental MERGE operations are a future enhancement.

### Gold — Warehouse-Ready Data

Athena UNLOAD exports warehouse-ready fact and dimension datasets into S3 using Parquet with SNAPPY compression.

Column order and data types are explicitly aligned with the Redshift target schema.

Timestamp precision is converted to milliseconds to resolve Iceberg-to-Athena export compatibility.

### S3 Layout

```text
bronze/
    merchants/
    terminals/
    transactions/
        ingestion_date=YYYY-MM-DD/
    risk_events/
    settlements/

silver/
    clean_transactions/
    enriched_transactions/

quarantine/
    transactions/

gold/
    dim_merchant/
    dim_terminal/
    dim_date/
    dim_payment_method/
    fact_payment_event/

audit/
athena-results/
```

## Dirty Data Handling

The simulation intentionally introduces duplicate records, missing identifiers, invalid amounts, malformed timestamps, inconsistent failure reasons, invalid terminal references, nonstandard values, orphan risk events and invalid settlement dates.

| Transaction Validation Metric | Records |
|---|---:|
| Raw transaction records | 25,025 |
| Duplicate events removed | 25 |
| Invalid transactions quarantined | 60 |
| Clean transaction records | 24,940 |
| Duplicate events in curated data | 0 |

Invalid or unmatched risk and settlement records are excluded from the enrichment joins.

Left joins preserve clean transactions even when corresponding risk or settlement information is unavailable.

Unknown fraud outcomes remain NULL rather than being classified as non-fraudulent.

## Redshift Dimensional Warehouse

The warehouse uses a star schema with one transaction-level fact table and four dimensions.

### Fact Table

`analytics.fact_payment_event`

Grain: One row per unique payment event.

Contains transaction measures, payment status, geographical attributes, risk outcomes, settlement information, chargeback indicators and reversal indicators.

### Dimension Tables

| Table | Primary Key | Records |
|---|---|---:|
| dim_merchant | merchant_id | 200 |
| dim_terminal | terminal_id | 620 |
| dim_date | date_key | 5 |
| dim_payment_method | payment_method_key | 5 |

The merchant and terminal dimensions represent current master snapshots, without historical SCD Type 2 tracking.

## Redshift Physical Design

| Table | Distribution Style | Sort Key |
|---|---|---|
| fact_payment_event | KEY (merchant_id) | business_date, merchant_id |
| dim_merchant | ALL | merchant_id |
| dim_terminal | ALL | terminal_id |
| dim_date | ALL | date_key |
| dim_payment_method | ALL | payment_method_key |

### Distribution Strategy

- KEY distribution organizes fact records by merchant identifier to support merchant-oriented workloads.
- ALL distribution replicates small dimension tables to compute nodes, reducing data redistribution during joins.
- EVEN distribution is an alternative when no suitable distribution key exists or when key-based distribution causes significant data skew.

The selected design is appropriate for the demonstration workload but should be benchmarked against AUTO and alternative distribution strategies at production scale.

### Sort Keys and Compression

The fact table uses a compound sort key beginning with business date to support date-range filtering and merchant-level analysis.

ENCODE AUTO allows Redshift to manage column compression.

### MPP Architecture

Redshift uses massively parallel processing to distribute analytical workloads across compute resources.

The leader-node role coordinates query planning and execution, while compute resources perform distributed processing.

Columnar storage reduces unnecessary column reads for analytical queries.

Redshift Serverless manages the underlying compute infrastructure automatically.

## Repeatable Warehouse Loading

Implemented a parameterized Python runner using the Redshift Data API.

The warehouse loading process:

1. Reads SQL statements from a file.
2. Resolves the S3 bucket from YAML configuration.
3. Removes explicit transaction-control statements when using the transactional batch API.
4. Deletes existing warehouse records.
5. Loads all dimensions and the fact table using COPY.
6. Commits the batch only when all statements succeed.

DELETE is used instead of TRUNCATE because Redshift TRUNCATE automatically commits and cannot be rolled back.

This transactional full-refresh approach prevents duplicate accumulation during repeated warehouse loads.

## Warehouse Validation Results

| Metric | Validated Result |
|---|---:|
| Fact records | 24,940 |
| Unique payment events | 24,940 |
| Duplicate payment events | 0 |
| Missing dimension references | 0 |
| Total transaction amount (INR) | 381,418,956.23 |
| Transactions with risk events | 2,489 |
| Confirmed fraud | 127 |
| False-positive fraud reviews | 316 |
| Unknown fraud outcomes | 24,497 |
| Chargebacks | 91 |
| Reversals | 525 |

The total transaction amount represents all transaction statuses, not revenue or settled funds.

Primary and foreign key relationships are explicitly validated because Redshift does not enforce these constraints.

## Business Analytics

Successfully executed five analytical SQL queries:

1. Daily transaction success rate by merchant category.
2. Fraud exposure by city and payment method.
3. Settlement lag by merchant tier.
4. Chargeback ratio by merchant category.
5. Top 20 merchants by failed transaction amount.

### Metric Definitions

- Success rate: Successful transactions divided by all transaction events.
- Fraud exposure: Transaction amount associated with confirmed fraud, not actual realized financial loss.
- Settlement lag: Calendar days between transaction business date and settlement date for settled transactions.
- Chargeback ratio: Chargebacks divided by eligible settled credit and debit card transactions.
- Failed transaction amount: Sum of transaction amounts associated with failed payment events.

## Repository Structure

```text
swiftpay-transaction-intelligence-pipeline/
    config/
    data/
    docs/
    lambdas/
    screenshots/
    scripts/
    sql/
        athena/
        iceberg/
        redshift/
    tests/
    .gitignore
    requirements.txt
    README.md
```

## Execution

Install dependencies:

```bash
python -m venv .venv
pip install -r requirements.txt
```

Activate the virtual environment before installing dependencies.

### AWS Configuration Setup

Configure AWS credentials locally using the AWS CLI.

Copy the example configuration file:

```powershell
Copy-Item config/aws.example.yaml config/aws.yaml
```

Update `config/aws.yaml` with your AWS resource details.

The `config/iam/` directory contains reusable IAM trust policies and permission policy templates. Replace the `<ACCOUNT_ID>` and `<BUCKET_NAME>` placeholders with your actual AWS resource details before deploying the policies.

Account-specific configuration and permission policy files are excluded from version control.

Execute Athena SQL files using:

```bash
python scripts/run_athena_sql.py <sql_file>
```

Export curated datasets:

```bash
python scripts/run_athena_sql.py sql/redshift/02_export_curated_data.sql
```

The Gold export destination prefixes must be empty before a full export.

Load the Redshift warehouse:

```bash
python scripts/run_redshift_sql.py sql/redshift/03_load_warehouse.sql --batch
```

Validate the warehouse:

```bash
python scripts/run_redshift_sql.py sql/redshift/04_validate_warehouse.sql
```

Execute business analytics:

```bash
python scripts/run_redshift_sql.py sql/redshift/05_business_analytics.sql
```

## Security and Cost Management

- IAM roles with scoped service permissions.
- Separate AWS IAM and Redshift database permissions.
- S3 encryption and public access blocking.
- Externalized resource configuration.
- AWS credentials excluded from source control.
- Redshift Serverless capacity and usage limits.
- AWS budget alerts.
- Cleanup of billable resources after project completion.

## Limitations and Future Enhancements

- Incremental Iceberg MERGE and warehouse loading.
- SCD Type 2 historical dimension tracking.
- Durable event-level idempotency across streaming retries.
- Dead-letter queues and partial batch failure handling.
- Automated orchestration and CI/CD.
- Comprehensive data quality testing.
- SQL runner pagination, polling timeouts and checkpoint-based recovery.
- Production-scale performance benchmarking.
- Late-arriving event handling.
- PII masking, tokenization and fine-grained access control.
- Enhanced monitoring and operational alerting.

## Conclusion

This project demonstrates an end-to-end AWS data engineering pipeline integrating streaming and batch ingestion, operational risk screening, lakehouse transformations, dimensional modeling, transactional warehouse loading and business analytics using a realistic multi-dataset fintech simulation.