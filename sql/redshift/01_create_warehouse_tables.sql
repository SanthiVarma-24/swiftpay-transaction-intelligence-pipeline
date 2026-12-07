CREATE SCHEMA IF NOT EXISTS analytics;


-- 1. Merchant dimension

CREATE TABLE IF NOT EXISTS analytics.dim_merchant (
    merchant_id             VARCHAR(20) NOT NULL,
    merchant_name           VARCHAR(200),
    merchant_category       VARCHAR(30),
    merchant_tier           VARCHAR(30),
    onboarding_date         DATE,
    settlement_account_type VARCHAR(30),
    risk_segment            VARCHAR(20),
    city                    VARCHAR(100),
    state                   VARCHAR(100),
    merchant_status         VARCHAR(20),

    PRIMARY KEY (merchant_id)
)
DISTSTYLE ALL
SORTKEY (merchant_id)
ENCODE AUTO;


-- 2. Terminal dimension

CREATE TABLE IF NOT EXISTS analytics.dim_terminal (
    terminal_id     VARCHAR(20) NOT NULL,
    merchant_id     VARCHAR(20),
    terminal_type   VARCHAR(30),
    device_os       VARCHAR(30),
    install_date    DATE,
    location_type   VARCHAR(30),
    terminal_status VARCHAR(20),

    PRIMARY KEY (terminal_id)
)
DISTSTYLE ALL
SORTKEY (terminal_id)
ENCODE AUTO;


-- 3. Date dimension

CREATE TABLE IF NOT EXISTS analytics.dim_date (
    date_key      INTEGER NOT NULL,
    business_date DATE NOT NULL,
    year_number   SMALLINT,
    month_number  SMALLINT,
    day_of_month  SMALLINT,
    day_of_week   VARCHAR(15),
    is_weekend    BOOLEAN,

    PRIMARY KEY (date_key)
)
DISTSTYLE ALL
SORTKEY (date_key)
ENCODE AUTO;


-- 4. Payment method dimension

CREATE TABLE IF NOT EXISTS analytics.dim_payment_method (
    payment_method_key SMALLINT NOT NULL,
    payment_method     VARCHAR(30) NOT NULL,

    PRIMARY KEY (payment_method_key)
)
DISTSTYLE ALL
SORTKEY (payment_method_key)
ENCODE AUTO;


-- 5. Payment event fact table

CREATE TABLE IF NOT EXISTS analytics.fact_payment_event (
    event_id                  VARCHAR(36) NOT NULL,
    transaction_id            VARCHAR(30) NOT NULL,
    merchant_id               VARCHAR(20) NOT NULL,
    terminal_id               VARCHAR(20) NOT NULL,
    date_key                  INTEGER NOT NULL,
    payment_method_key        SMALLINT NOT NULL,

    customer_id               VARCHAR(30),
    payment_channel           VARCHAR(30),
    transaction_timestamp_utc TIMESTAMP,
    business_date             DATE NOT NULL,
    transaction_amount        DECIMAL(18,2),
    amount_bucket             VARCHAR(20),
    currency                  VARCHAR(3),
    transaction_status        VARCHAR(20),
    failure_reason            VARCHAR(100),
    bank_code                 VARCHAR(20),
    card_network              VARCHAR(30),
    device_type               VARCHAR(30),
    geo_city                  VARCHAR(100),
    geo_state                 VARCHAR(100),

    -- Risk attributes
    risk_event_id             VARCHAR(36),
    fraud_rule_triggered      VARCHAR(500),
    risk_score                INTEGER,
    risk_action               VARCHAR(20),
    review_status             VARCHAR(30),
    decision_timestamp_utc    TIMESTAMP,
    has_risk_event            BOOLEAN,
    fraud_flag                BOOLEAN,

    -- Settlement attributes
    settlement_id             VARCHAR(30),
    settlement_date           DATE,
    settlement_amount         DECIMAL(18,2),
    settlement_status         VARCHAR(20),
    chargeback_flag           BOOLEAN,
    chargeback_reason         VARCHAR(100),
    reversal_flag             BOOLEAN,
    settlement_lag_days       BIGINT,

    PRIMARY KEY (event_id),

    FOREIGN KEY (merchant_id)
        REFERENCES analytics.dim_merchant(merchant_id),

    FOREIGN KEY (terminal_id)
        REFERENCES analytics.dim_terminal(terminal_id),

    FOREIGN KEY (date_key)
        REFERENCES analytics.dim_date(date_key),

    FOREIGN KEY (payment_method_key)
        REFERENCES analytics.dim_payment_method(payment_method_key)
)
DISTSTYLE KEY
DISTKEY (merchant_id)
COMPOUND SORTKEY (business_date, merchant_id)
ENCODE AUTO;