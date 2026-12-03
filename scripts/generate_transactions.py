
"""
SwiftPay Transaction Event Generator.

Generates reproducible mock payment transaction events using
merchant and terminal master datasets.

Features:
    - Merchant-terminal referential integrity
    - Business-rule-based payment attributes
    - Configurable transaction volume
    - Five-day transaction simulation
    - Deterministic event identifiers
    - Data quality validation
    - JSON Lines output for downstream AWS ingestion
    - Logging and exception handling
"""

import csv
import json
import logging
import random
import uuid

from config_loader import load_config

from datetime import datetime, timedelta, timezone
from pathlib import Path


# ============================================================
# 1. LOGGING CONFIGURATION
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)


# ============================================================
# 2. PATH CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "generated"

MERCHANT_PATH = DATA_DIR / "merchants.csv"
TERMINAL_PATH = DATA_DIR / "terminals.csv"
OUTPUT_PATH = DATA_DIR / "transactions.jsonl"


# ============================================================
# 3. SIMULATION CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = config["transactions"]["random_seed"]

IST = timezone(
    timedelta(
        hours=config["simulation"]["timezone_offset_hours"]
    )
)

START_DATE = datetime.fromisoformat(
    config["simulation"]["start_date"]
).replace(tzinfo=IST)

NUM_DAYS = config["simulation"]["num_days"]

TRANSACTIONS_PER_DAY = config["transactions"]["transactions_per_day"]

NUM_CUSTOMERS = config["transactions"]["num_customers"]

CURRENCY = config["simulation"]["currency"]


# ============================================================
# 4. BUSINESS REFERENCE MAPPINGS
# ============================================================

TERMINAL_CHANNEL_MAPPING = {
    "static_qr": ["qr"],
    "soundbox": ["qr"],
    "pos_machine": ["in_store", "qr"],
    "payment_gateway": ["website", "app"],
    "mobile_sdk": ["app"]
}

CHANNEL_METHOD_MAPPING = {
    "in_store": ["credit_card", "debit_card"],
    "qr": ["UPI", "wallet"],
    "app": [
        "UPI", "credit_card", "debit_card",
        "wallet", "net_banking"
    ],
    "website": [
        "UPI", "credit_card", "debit_card",
        "wallet", "net_banking"
    ]
}

CATEGORY_AMOUNT_MAPPING = {
    "grocery": (50, 5000),
    "pharmacy": (100, 8000),
    "fuel": (200, 6000),
    "e-commerce": (100, 50000),
    "travel": (500, 75000),
    "healthcare": (200, 30000)
}

TRANSACTION_STATUSES = [
    "success", "failed", "pending", "reversed"
]

STATUS_WEIGHTS = [85, 10, 3, 2]

FAILURE_REASONS = [
    "insufficient_funds",
    "bank_timeout",
    "authentication_failed",
    "network_error",
    "transaction_limit_exceeded",
    "invalid_payment_details"
]

CARD_NETWORKS = ["Visa", "Mastercard", "RuPay"]

BANK_CODES = ["SBI", "HDFC", "ICICI", "AXIS", "KOTAK", "PNB"]

CARD_METHODS = ["credit_card", "debit_card"]

CHANNEL_DEVICE_MAPPING = {
    "in_store": ["pos_terminal"],
    "qr": ["smartphone"],
    "app": ["smartphone", "tablet"],
    "website": ["desktop", "laptop", "smartphone"]
}

REQUIRED_FIELDS = {
    "event_id",
    "transaction_id",
    "merchant_id",
    "terminal_id",
    "customer_id",
    "payment_channel",
    "payment_method",
    "transaction_timestamp",
    "transaction_amount",
    "currency",
    "transaction_status",
    "failure_reason",
    "bank_code",
    "card_network",
    "device_type",
    "geo_city",
    "geo_state"
}

NULLABLE_FIELDS = {
    "failure_reason",
    "bank_code",
    "card_network"
}


# ============================================================
# 5. READ SOURCE DATA
# ============================================================

def read_csv(file_path: Path) -> list[dict]:
    """Read a CSV file and return its records as dictionaries."""

    logger.info("Reading source file: %s", file_path)

    with open(
        file_path,
        mode="r",
        newline="",
        encoding="utf-8"
    ) as file:

        records = list(csv.DictReader(file))

    if not records:
        raise ValueError(f"Source file is empty: {file_path}")

    logger.info(
        "Loaded %d records from %s",
        len(records),
        file_path.name
    )

    return records


# ============================================================
# 6. IDENTIFY ELIGIBLE TERMINALS
# ============================================================

def get_eligible_terminals(
    terminal_list: list[dict],
    merchant_lookup: dict
) -> list[dict]:
    """Select active terminals belonging to active merchants."""

    eligible_terminals = []

    for terminal in terminal_list:

        merchant_id = terminal["merchant_id"]

        if merchant_id not in merchant_lookup:
            raise ValueError(
                f"Invalid merchant ID {merchant_id} "
                f"for terminal {terminal['terminal_id']}"
            )

        merchant = merchant_lookup[merchant_id]

        if (
            terminal["terminal_status"] == "active"
            and merchant["merchant_status"] == "active"
        ):
            eligible_terminals.append(terminal)

    if not eligible_terminals:
        raise ValueError("No eligible terminals available")

    logger.info(
        "Eligible terminals: %d out of %d",
        len(eligible_terminals),
        len(terminal_list)
    )

    return eligible_terminals


# ============================================================
# 7. GENERATE TRANSACTIONS
# ============================================================

def generate_transactions(
    eligible_terminals: list[dict],
    merchant_lookup: dict
) -> list[dict]:
    """Generate mock transactions across the simulation period."""

    rng = random.Random(RANDOM_SEED)

    transactions = []
    transaction_counter = 1

    for day in range(NUM_DAYS):

        current_date = START_DATE + timedelta(days=day)

        for _ in range(TRANSACTIONS_PER_DAY):

            # 1. Select terminal and associated merchant

            selected_terminal = rng.choice(eligible_terminals)

            selected_merchant_id = selected_terminal["merchant_id"]

            selected_merchant = merchant_lookup[
                selected_merchant_id
            ]

            merchant_category = selected_merchant[
                "merchant_category"
            ]

            # 2. Generate payment channel and method

            selected_terminal_type = selected_terminal[
                "terminal_type"
            ]

            allowed_channels = TERMINAL_CHANNEL_MAPPING[
                selected_terminal_type
            ]

            payment_channel = rng.choice(allowed_channels)

            allowed_methods = CHANNEL_METHOD_MAPPING[
                payment_channel
            ]

            payment_method = rng.choice(allowed_methods)

            # 3. Generate transaction amount

            min_amount, max_amount = CATEGORY_AMOUNT_MAPPING[
                merchant_category
            ]

            transaction_amount = round(
                rng.uniform(min_amount, max_amount), 2
            )

            # 4. Generate status and failure reason

            transaction_status = rng.choices(
                TRANSACTION_STATUSES,
                weights=STATUS_WEIGHTS,
                k=1
            )[0]

            if transaction_status == "failed":
                failure_reason = rng.choice(FAILURE_REASONS)
            else:
                failure_reason = None

            # 5. Generate bank, card and device attributes

            if payment_method in CARD_METHODS:
                card_network = rng.choice(CARD_NETWORKS)
            else:
                card_network = None

            if payment_method != "wallet":
                bank_code = rng.choice(BANK_CODES)
            else:
                bank_code = None

            allowed_devices = CHANNEL_DEVICE_MAPPING[
                payment_channel
            ]

            device_type = rng.choice(allowed_devices)

            # 6. Generate identifiers and timestamp

            transaction_id = f"TX{transaction_counter:08d}"

            event_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"swiftpay/{START_DATE.date()}/{transaction_id}"
                )
            )

            customer_id = (
                f"C{rng.randint(1, NUM_CUSTOMERS):06d}"
            )

            transaction_timestamp = (
                current_date
                + timedelta(seconds=rng.randint(0, 86399))
            ).astimezone(timezone.utc).isoformat()

            # 7. Assemble transaction event

            transaction = {
                "event_id": event_id,
                "transaction_id": transaction_id,
                "merchant_id": selected_merchant_id,
                "terminal_id": selected_terminal["terminal_id"],
                "customer_id": customer_id,
                "payment_channel": payment_channel,
                "payment_method": payment_method,
                "transaction_timestamp": transaction_timestamp,
                "transaction_amount": transaction_amount,
                "currency": CURRENCY,
                "transaction_status": transaction_status,
                "failure_reason": failure_reason,
                "bank_code": bank_code,
                "card_network": card_network,
                "device_type": device_type,
                "geo_city": selected_merchant["city"],
                "geo_state": selected_merchant["state"]
            }

            # 8. Store transaction and increment counter

            transactions.append(transaction)

            transaction_counter += 1

        logger.info(
            "Generated %d transactions for business date %s",
            TRANSACTIONS_PER_DAY,
            current_date.date()
        )

    # Arrange events chronologically for streaming replay.

    transactions.sort(
        key=lambda transaction: transaction["transaction_timestamp"]
    )

    return transactions


# ============================================================
# 8. VALIDATE TRANSACTIONS
# ============================================================

def validate_transactions(
    transactions: list[dict],
    merchant_lookup: dict,
    eligible_terminals: list[dict]
) -> None:
    """Validate clean transactions before dirty-data injection."""

    expected_count = NUM_DAYS * TRANSACTIONS_PER_DAY

    if len(transactions) != expected_count:
        raise ValueError(
            f"Expected {expected_count} transactions, "
            f"received {len(transactions)}"
        )

    event_ids = set()
    transaction_ids = set()

    terminal_lookup = {
        terminal["terminal_id"]: terminal
        for terminal in eligible_terminals
    }

    daily_counts = {}

    simulation_end = START_DATE + timedelta(days=NUM_DAYS)

    for transaction in transactions:

        # Schema validation

        missing_fields = REQUIRED_FIELDS - set(transaction)

        if missing_fields:
            raise ValueError(
                f"Missing transaction fields: {missing_fields}"
            )

        unexpected_fields = set(transaction) - REQUIRED_FIELDS

        if unexpected_fields:
            raise ValueError(
                f"Unexpected fields: {unexpected_fields}"
            )

        event_id = transaction["event_id"]
        transaction_id = transaction["transaction_id"]

        # Mandatory field validation

        for field in REQUIRED_FIELDS - NULLABLE_FIELDS:

            value = transaction[field]

            if value is None or (
                isinstance(value, str) and not value.strip()
            ):
                raise ValueError(
                    f"Invalid {field} in {transaction_id}"
                )

        # Identifier uniqueness

        if event_id in event_ids:
            raise ValueError(f"Duplicate event ID: {event_id}")

        event_ids.add(event_id)

        if transaction_id in transaction_ids:
            raise ValueError(
                f"Duplicate transaction ID: {transaction_id}"
            )

        transaction_ids.add(transaction_id)

        # Referential integrity

        merchant_id = transaction["merchant_id"]
        terminal_id = transaction["terminal_id"]

        if merchant_id not in merchant_lookup:
            raise ValueError(
                f"Invalid merchant ID: {merchant_id}"
            )

        if terminal_id not in terminal_lookup:
            raise ValueError(
                f"Invalid terminal ID: {terminal_id}"
            )

        merchant = merchant_lookup[merchant_id]
        terminal = terminal_lookup[terminal_id]

        if terminal["merchant_id"] != merchant_id:
            raise ValueError(
                f"Merchant-terminal mismatch in {transaction_id}"
            )

        # Payment channel and method validation

        channel = transaction["payment_channel"]
        method = transaction["payment_method"]

        if channel not in TERMINAL_CHANNEL_MAPPING[
            terminal["terminal_type"]
        ]:
            raise ValueError(
                f"Invalid payment channel in {transaction_id}"
            )

        if method not in CHANNEL_METHOD_MAPPING[channel]:
            raise ValueError(
                f"Invalid payment method in {transaction_id}"
            )

        # Amount and currency validation

        amount = transaction["transaction_amount"]

        min_amount, max_amount = CATEGORY_AMOUNT_MAPPING[
            merchant["merchant_category"]
        ]

        if not min_amount <= amount <= max_amount:
            raise ValueError(
                f"Invalid transaction amount in {transaction_id}"
            )

        if transaction["currency"] != CURRENCY:
            raise ValueError(
                f"Invalid currency in {transaction_id}"
            )

        # Status and failure reason validation

        status = transaction["transaction_status"]
        reason = transaction["failure_reason"]

        if status not in TRANSACTION_STATUSES:
            raise ValueError(
                f"Invalid transaction status in {transaction_id}"
            )

        if status == "failed" and reason not in FAILURE_REASONS:
            raise ValueError(
                f"Invalid failure reason in {transaction_id}"
            )

        if status != "failed" and reason is not None:
            raise ValueError(
                f"Unexpected failure reason in {transaction_id}"
            )

        # Card network validation

        network = transaction["card_network"]

        if method in CARD_METHODS:

            if network not in CARD_NETWORKS:
                raise ValueError(
                    f"Invalid card network in {transaction_id}"
                )

        elif network is not None:
            raise ValueError(
                f"Unexpected card network in {transaction_id}"
            )

        # Bank code validation

        bank_code = transaction["bank_code"]

        if method == "wallet":

            if bank_code is not None:
                raise ValueError(
                    f"Unexpected bank code in {transaction_id}"
                )

        elif bank_code not in BANK_CODES:
            raise ValueError(
                f"Invalid bank code in {transaction_id}"
            )

        # Device validation

        if transaction["device_type"] not in (
            CHANNEL_DEVICE_MAPPING[channel]
        ):
            raise ValueError(
                f"Invalid device type in {transaction_id}"
            )

        # Geographic consistency

        if (
            transaction["geo_city"] != merchant["city"]
            or transaction["geo_state"] != merchant["state"]
        ):
            raise ValueError(
                f"Geographic mismatch in {transaction_id}"
            )

        # Timestamp validation

        timestamp = datetime.fromisoformat(
            transaction["transaction_timestamp"]
        )

        if timestamp.tzinfo is None:
            raise ValueError(
                f"Missing timezone in {transaction_id}"
            )

        if not START_DATE <= timestamp < simulation_end:
            raise ValueError(
                f"Timestamp outside simulation period: "
                f"{transaction_id}"
            )

        business_date = timestamp.astimezone(IST).date()

        onboarding_date = datetime.fromisoformat(
            merchant["onboarding_date"]
        ).date()

        install_date = datetime.fromisoformat(
            terminal["install_date"]
        ).date()

        if business_date < max(onboarding_date, install_date):
            raise ValueError(
                f"Transaction before onboarding or installation: "
                f"{transaction_id}"
            )

        daily_counts[business_date] = (
            daily_counts.get(business_date, 0) + 1
        )

    # Daily record count validation

    for day in range(NUM_DAYS):

        expected_date = (
            START_DATE + timedelta(days=day)
        ).date()

        actual_count = daily_counts.get(expected_date, 0)

        if actual_count != TRANSACTIONS_PER_DAY:
            raise ValueError(
                f"Invalid daily count for {expected_date}: "
                f"{actual_count}"
            )

    logger.info(
        "All transaction validations passed for %d records",
        len(transactions)
    )


# ============================================================
# 9. WRITE JSON LINES OUTPUT
# ============================================================

def write_jsonl(
    transactions: list[dict],
    output_path: Path
) -> None:
    """Write one JSON transaction event per line."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = output_path.with_suffix(".jsonl.tmp")

    try:

        with open(
            temporary_path,
            mode="w",
            encoding="utf-8"
        ) as file:

            for transaction in transactions:

                file.write(
                    json.dumps(
                        transaction,
                        ensure_ascii=False,
                        allow_nan=False
                    ) + "\n"
                )

        temporary_path.replace(output_path)

    finally:

        temporary_path.unlink(missing_ok=True)

    logger.info(
        "Successfully wrote %d records to %s",
        len(transactions),
        output_path
    )


# ============================================================
# 10. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Execute the transaction generation workflow."""

    logger.info("Starting SwiftPay transaction generator")

    merchant_list = read_csv(MERCHANT_PATH)
    terminal_list = read_csv(TERMINAL_PATH)

    merchant_lookup = {
        merchant["merchant_id"]: merchant
        for merchant in merchant_list
    }

    if len(merchant_lookup) != len(merchant_list):
        raise ValueError("Duplicate merchant IDs in source data")

    terminal_ids = {
        terminal["terminal_id"]
        for terminal in terminal_list
    }

    if len(terminal_ids) != len(terminal_list):
        raise ValueError("Duplicate terminal IDs in source data")

    eligible_terminals = get_eligible_terminals(
        terminal_list,
        merchant_lookup
    )

    transactions = generate_transactions(
        eligible_terminals,
        merchant_lookup
    )

    validate_transactions(
        transactions,
        merchant_lookup,
        eligible_terminals
    )

    write_jsonl(transactions, OUTPUT_PATH)

    logger.info("Transaction generation completed successfully")


if __name__ == "__main__":

    try:
        main()

    except (OSError, ValueError, KeyError, TypeError):
        logger.exception("Transaction generation failed")
        raise SystemExit(1)
