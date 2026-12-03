
"""
SwiftPay Settlement and Chargeback Generator.

Generates settlement records from clean transaction events,
merchant master data and fraud/risk review events.

Features:
    - Transaction and merchant referential integrity
    - Merchant-tier-based settlement delays
    - Risk-based settlement holds
    - Chargeback and reversal simulation
    - Reproducible mock data
    - Data quality validation
    - CSV output
    - Logging and exception handling
"""

import csv
import logging
import random

from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from config_loader import load_config

from generate_transactions import read_csv, IST
from generate_risk_events import read_jsonl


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

TRANSACTION_PATH = DATA_DIR / "transactions.jsonl"
MERCHANT_PATH = DATA_DIR / "merchants.csv"
RISK_PATH = DATA_DIR / "risk_events.jsonl"

OUTPUT_PATH = DATA_DIR / "settlements.csv"


# ============================================================
# 3. SIMULATION CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = config["settlements"]["random_seed"]

CHARGEBACK_PROBABILITY = config["settlements"]["chargeback_probability"]

# ============================================================
# 4. BUSINESS CONFIGURATION
# ============================================================


ELIGIBLE_TRANSACTION_STATUSES = {
    "success",
    "reversed"
}

SETTLEMENT_STATUSES = [
    "settled",
    "on_hold",
    "failed"
]

SETTLEMENT_WEIGHTS = [95, 4, 1]

TIER_SETTLEMENT_LAG = {
    "enterprise": (0, 1),
    "mid-market": (1, 2),
    "long-tail": (2, 3)
}

CARD_METHODS = {
    "credit_card",
    "debit_card"
}

CHARGEBACK_PROBABILITY = 0.02

CHARGEBACK_REASONS = [
    "unauthorized_transaction",
    "duplicate_billing",
    "service_not_received",
    "incorrect_amount"
]

FIELDNAMES = [
    "settlement_id",
    "transaction_id",
    "merchant_id",
    "settlement_date",
    "settlement_amount",
    "settlement_status",
    "chargeback_flag",
    "chargeback_reason",
    "reversal_flag"
]


# ============================================================
# 5. RISK-BASED SETTLEMENT RULES
# ============================================================

def requires_settlement_hold(
    risk_event: dict | None
) -> bool:
    """Determine whether a risk assessment requires a hold."""

    if risk_event is None:
        return False

    review_status = risk_event["review_status"]
    risk_action = risk_event["risk_action"]

    if review_status == "confirmed_fraud":
        return True

    if review_status == "false_positive":
        return False

    if review_status == "queued":
        return True

    if risk_action == "block":
        return True

    return False


# ============================================================
# 6. GENERATE SETTLEMENT RECORDS
# ============================================================

def generate_settlements(
    transactions: list[dict],
    merchant_lookup: dict,
    risk_lookup: dict
) -> list[dict]:
    """Generate settlement outcomes for eligible transactions."""

    rng = random.Random(RANDOM_SEED)

    settlements = []

    settlement_counter = 1

    for transaction in transactions:

        transaction_status = transaction["transaction_status"]

        # Skip transactions that are not settlement eligible.

        if transaction_status not in ELIGIBLE_TRANSACTION_STATUSES:
            continue

        transaction_id = transaction["transaction_id"]
        merchant_id = transaction["merchant_id"]

        merchant = merchant_lookup[merchant_id]

        # Retrieve risk assessment if available.

        risk_event = risk_lookup.get(transaction_id)

        # Convert UTC timestamp to Indian business date.

        transaction_timestamp = datetime.fromisoformat(
            transaction["transaction_timestamp"]
        )

        transaction_date = (
            transaction_timestamp.astimezone(IST).date()
        )

        # Determine settlement lag using merchant tier.

        merchant_tier = merchant["merchant_tier"]

        min_lag, max_lag = TIER_SETTLEMENT_LAG[
            merchant_tier
        ]

        settlement_lag = rng.randint(min_lag, max_lag)

        reversal_flag = transaction_status == "reversed"

        # Determine settlement status.

        if reversal_flag:

            settlement_status = "failed"

        elif requires_settlement_hold(risk_event):

            settlement_status = "on_hold"

        else:

            settlement_status = rng.choices(
                SETTLEMENT_STATUSES,
                weights=SETTLEMENT_WEIGHTS,
                k=1
            )[0]

        # Simulate additional processing delays.

        if settlement_status == "on_hold":
            settlement_lag += rng.randint(1, 5)

        elif settlement_status == "failed":
            settlement_lag += rng.randint(0, 2)

        settlement_date = (
            transaction_date
            + timedelta(days=settlement_lag)
        )

        # Ensure the final settlement snapshot does not
        # predate the associated risk decision.

        if risk_event is not None:

            decision_timestamp = datetime.fromisoformat(
                risk_event["decision_timestamp"]
            )

            decision_date = (
                decision_timestamp.astimezone(IST).date()
            )

            settlement_date = max(
                settlement_date,
                decision_date
            )

        # Settlement amount represents actual disbursed funds.

        if settlement_status == "settled":

            settlement_amount = transaction[
                "transaction_amount"
            ]

        else:

            settlement_amount = 0.0

        # Simulate chargebacks on settled card transactions.

        chargeback_flag = False
        chargeback_reason = ""

        if (
            settlement_status == "settled"
            and transaction["payment_method"] in CARD_METHODS
        ):

            chargeback_flag = (
                rng.random() < CHARGEBACK_PROBABILITY
            )

            if chargeback_flag:

                chargeback_reason = rng.choice(
                    CHARGEBACK_REASONS
                )

        settlement_id = f"ST{settlement_counter:08d}"

        settlement = {
            "settlement_id": settlement_id,
            "transaction_id": transaction_id,
            "merchant_id": merchant_id,
            "settlement_date": settlement_date.isoformat(),
            "settlement_amount": settlement_amount,
            "settlement_status": settlement_status,
            "chargeback_flag": chargeback_flag,
            "chargeback_reason": chargeback_reason,
            "reversal_flag": reversal_flag
        }

        settlements.append(settlement)

        settlement_counter += 1

    settlements.sort(
        key=lambda record: (
            record["settlement_date"],
            record["settlement_id"]
        )
    )

    logger.info(
        "Generated %d settlement records",
        len(settlements)
    )

    return settlements


# ============================================================
# 7. VALIDATE SETTLEMENT RECORDS
# ============================================================

def validate_settlements(
    settlements: list[dict],
    transactions: list[dict],
    risk_lookup: dict
) -> None:
    """Validate clean settlement records before writing."""

    transaction_lookup = {
        transaction["transaction_id"]: transaction
        for transaction in transactions
    }

    expected_transaction_ids = {
        transaction["transaction_id"]
        for transaction in transactions
        if transaction["transaction_status"]
        in ELIGIBLE_TRANSACTION_STATUSES
    }

    expected_count = len(expected_transaction_ids)

    if len(settlements) != expected_count:

        raise ValueError(
            f"Expected {expected_count} settlements, "
            f"received {len(settlements)}"
        )

    settlement_ids = set()
    settled_transaction_ids = set()

    for settlement in settlements:

        # Schema validation.

        if set(settlement) != set(FIELDNAMES):
            raise ValueError("Invalid settlement schema")

        settlement_id = settlement["settlement_id"]
        transaction_id = settlement["transaction_id"]

        # Mandatory field validation.

        for field, value in settlement.items():

            if field == "chargeback_reason":
                continue

            if value is None or (
                isinstance(value, str) and not value.strip()
            ):
                raise ValueError(
                    f"Invalid {field} in {settlement_id}"
                )

        # Unique identifiers.

        if settlement_id in settlement_ids:
            raise ValueError(
                f"Duplicate settlement ID: {settlement_id}"
            )

        settlement_ids.add(settlement_id)

        if transaction_id in settled_transaction_ids:
            raise ValueError(
                f"Duplicate settlement transaction: "
                f"{transaction_id}"
            )

        settled_transaction_ids.add(transaction_id)

        # Referential integrity.

        if transaction_id not in transaction_lookup:
            raise ValueError(
                f"Unknown transaction ID: {transaction_id}"
            )

        transaction = transaction_lookup[transaction_id]

        if settlement["merchant_id"] != transaction["merchant_id"]:
            raise ValueError(
                f"Merchant mismatch in {settlement_id}"
            )

        # Transaction eligibility.

        if (
            transaction["transaction_status"]
            not in ELIGIBLE_TRANSACTION_STATUSES
        ):
            raise ValueError(
                f"Ineligible transaction: {transaction_id}"
            )

        # Settlement date validation.

        transaction_date = datetime.fromisoformat(
            transaction["transaction_timestamp"]
        ).astimezone(IST).date()

        settlement_date = date.fromisoformat(
            settlement["settlement_date"]
        )

        if settlement_date < transaction_date:
            raise ValueError(
                f"Settlement before transaction: {settlement_id}"
            )

        risk_event = risk_lookup.get(transaction_id)

        if risk_event is not None:

            decision_date = datetime.fromisoformat(
                risk_event["decision_timestamp"]
            ).astimezone(IST).date()

            if settlement_date < decision_date:
                raise ValueError(
                    f"Settlement before risk decision: "
                    f"{settlement_id}"
                )

        # Settlement status validation.

        status = settlement["settlement_status"]

        if status not in SETTLEMENT_STATUSES:
            raise ValueError(
                f"Invalid settlement status: {settlement_id}"
            )

        # Settlement amount validation.

        amount = settlement["settlement_amount"]

        if amount < 0 or amount > transaction["transaction_amount"]:
            raise ValueError(
                f"Invalid settlement amount: {settlement_id}"
            )

        if status == "settled":

            if amount != transaction["transaction_amount"]:
                raise ValueError(
                    f"Incorrect settled amount: {settlement_id}"
                )

        elif amount != 0:

            raise ValueError(
                f"Unexpected disbursed amount: {settlement_id}"
            )

        # Risk hold validation.

        if (
            requires_settlement_hold(risk_event)
            and status == "settled"
        ):
            raise ValueError(
                f"Risk-restricted transaction settled: "
                f"{transaction_id}"
            )

        # Boolean flag validation.

        chargeback_flag = settlement["chargeback_flag"]
        reversal_flag = settlement["reversal_flag"]

        if (
            type(chargeback_flag) is not bool
            or type(reversal_flag) is not bool
        ):
            raise ValueError(
                f"Invalid Boolean flag: {settlement_id}"
            )

        # Reversal validation.

        expected_reversal = (
            transaction["transaction_status"] == "reversed"
        )

        if reversal_flag != expected_reversal:
            raise ValueError(
                f"Reversal flag mismatch: {settlement_id}"
            )

        if reversal_flag and status != "failed":
            raise ValueError(
                f"Invalid reversed settlement: {settlement_id}"
            )

        # Chargeback validation.

        reason = settlement["chargeback_reason"]

        if chargeback_flag:

            if status != "settled":
                raise ValueError(
                    f"Chargeback on unsettled transaction: "
                    f"{settlement_id}"
                )

            if transaction["payment_method"] not in CARD_METHODS:
                raise ValueError(
                    f"Invalid chargeback payment method: "
                    f"{settlement_id}"
                )

            if reason not in CHARGEBACK_REASONS:
                raise ValueError(
                    f"Invalid chargeback reason: {settlement_id}"
                )

        elif reason != "":

            raise ValueError(
                f"Unexpected chargeback reason: {settlement_id}"
            )

    # Confirm that all eligible transactions are represented.

    if settled_transaction_ids != expected_transaction_ids:
        raise ValueError("Settlement coverage mismatch")

    logger.info("All settlement validations passed")


# ============================================================
# 8. WRITE CSV OUTPUT
# ============================================================

def write_csv(
    settlements: list[dict],
    output_path: Path
) -> None:
    """Write validated settlement records to a CSV file."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = output_path.with_suffix(".csv.tmp")

    try:

        with open(
            temporary_path,
            mode="w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=FIELDNAMES
            )

            writer.writeheader()

            for settlement in settlements:

                record = settlement.copy()

                # Standardize Boolean representation for Athena.

                record["chargeback_flag"] = str(
                    record["chargeback_flag"]
                ).lower()

                record["reversal_flag"] = str(
                    record["reversal_flag"]
                ).lower()

                writer.writerow(record)

        temporary_path.replace(output_path)

    finally:

        temporary_path.unlink(missing_ok=True)

    logger.info(
        "Successfully wrote %d records to %s",
        len(settlements),
        output_path
    )


# ============================================================
# 9. LOG BUSINESS SUMMARY
# ============================================================

def log_summary(settlements: list[dict]) -> None:
    """Log settlement status, chargeback and reversal counts."""

    status_counts = Counter(
        record["settlement_status"]
        for record in settlements
    )

    chargeback_count = sum(
        record["chargeback_flag"]
        for record in settlements
    )

    reversal_count = sum(
        record["reversal_flag"]
        for record in settlements
    )

    total_settlement_amount = sum(
        record["settlement_amount"]
        for record in settlements
    )

    logger.info(
        "Settlement status distribution: %s",
        dict(status_counts)
    )

    logger.info(
        "Total chargebacks: %d",
        chargeback_count
    )

    logger.info(
        "Total reversals: %d",
        reversal_count
    )

    logger.info(
        "Total gross disbursed amount: INR %.2f",
        total_settlement_amount
    )


# ============================================================
# 10. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Execute the settlement generation workflow."""

    logger.info("Starting SwiftPay settlement generator")

    transactions = read_jsonl(TRANSACTION_PATH)

    merchants = read_csv(MERCHANT_PATH)

    risk_events = read_jsonl(RISK_PATH)

    merchant_lookup = {
        merchant["merchant_id"]: merchant
        for merchant in merchants
    }

    risk_lookup = {
        event["transaction_id"]: event
        for event in risk_events
    }

    if len(risk_lookup) != len(risk_events):
        raise ValueError(
            "Multiple risk records per transaction detected"
        )

    settlements = generate_settlements(
        transactions,
        merchant_lookup,
        risk_lookup
    )

    validate_settlements(
        settlements,
        transactions,
        risk_lookup
    )

    write_csv(
        settlements,
        OUTPUT_PATH
    )

    log_summary(settlements)

    logger.info(
        "Settlement generation completed successfully"
    )


if __name__ == "__main__":

    try:
        main()

    except (OSError, ValueError, KeyError, TypeError):

        logger.exception("Settlement generation failed")

        raise SystemExit(1)
