
"""
SwiftPay Fraud and Risk Event Generator.

Generates reproducible risk assessment events from existing
transaction events and merchant master records.

Risk scores are based on simplified mock business rules.
The generated scores do not represent a real fraud model.
"""

import json
import logging
import random
import uuid

from datetime import datetime, timedelta
from pathlib import Path

from config_loader import load_config

from generate_transactions import read_csv, write_jsonl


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
OUTPUT_PATH = DATA_DIR / "risk_events.jsonl"

# ============================================================
# 3. SIMULATION CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = config["risk_events"]["random_seed"]

NUM_RISK_EVENTS = config["risk_events"]["count"]

REVIEW_THRESHOLD = config["risk_events"]["review_threshold"]

BLOCK_THRESHOLD = config["risk_events"]["block_threshold"]

# ============================================================
# 4. BUSINESS CONFIGURATION
# ============================================================

MERCHANT_RISK_POINTS = {
    "low": 5,
    "medium": 20,
    "high": 40
}

REVIEW_STATUSES = [
    "queued",
    "investigated",
    "confirmed_fraud",
    "false_positive"
]

REQUIRED_FIELDS = {
    "risk_event_id",
    "transaction_id",
    "merchant_id",
    "fraud_rule_triggered",
    "risk_score",
    "risk_action",
    "review_status",
    "decision_timestamp"
}

# ============================================================
# 5. READ JSON LINES
# ============================================================

def read_jsonl(file_path: Path) -> list[dict]:
    """Read JSON Lines records from a source file."""

    records = []

    with open(file_path, mode="r", encoding="utf-8") as file:

        for line in file:

            if line.strip():
                records.append(json.loads(line))

    if not records:
        raise ValueError(f"Source file is empty: {file_path}")

    logger.info(
        "Loaded %d records from %s",
        len(records),
        file_path.name
    )

    return records


# ============================================================
# 6. CALCULATE RISK SCORE
# ============================================================

def calculate_risk(
    transaction: dict,
    merchant: dict,
    rng: random.Random
) -> tuple[int, str]:
    """Calculate a simulated risk score and triggered rules."""

    risk_score = rng.randint(0, 30)

    triggered_rules = []

    risk_segment = merchant["risk_segment"]

    risk_score += MERCHANT_RISK_POINTS[risk_segment]

    if risk_segment == "high":
        triggered_rules.append("high_risk_merchant")

    elif risk_segment == "medium":
        triggered_rules.append("medium_risk_merchant")

    amount = transaction["transaction_amount"]

    if amount >= 20000:

        risk_score += 25
        triggered_rules.append("high_transaction_amount")

    elif amount >= 10000:

        risk_score += 15
        triggered_rules.append("elevated_transaction_amount")

    if transaction["failure_reason"] == "authentication_failed":

        risk_score += 20
        triggered_rules.append("authentication_failure")

    elif transaction["failure_reason"] == "transaction_limit_exceeded":

        risk_score += 20
        triggered_rules.append("transaction_limit_exceeded")

    risk_score = min(risk_score, 100)

    fraud_rule_triggered = (
        "|".join(triggered_rules)
        if triggered_rules
        else "none"
    )

    return risk_score, fraud_rule_triggered


# ============================================================
# 7. DETERMINE RISK ACTION
# ============================================================

def determine_risk_action(risk_score: int) -> str:
    """Determine the risk action using configured thresholds."""

    if risk_score >= BLOCK_THRESHOLD:
        return "block"

    elif risk_score >= REVIEW_THRESHOLD:
        return "review"

    return "allow"


# ============================================================
# 8. GENERATE RISK EVENTS
# ============================================================

def generate_risk_events(
    transactions: list[dict],
    merchant_lookup: dict
) -> list[dict]:
    """Generate risk events for selected existing transactions."""

    rng = random.Random(RANDOM_SEED)

    if NUM_RISK_EVENTS > len(transactions):
        raise ValueError(
            "Requested risk events exceed available transactions"
        )

    selected_transactions = rng.sample(
        transactions,
        NUM_RISK_EVENTS
    )

    risk_events = []

    for transaction in selected_transactions:

        transaction_id = transaction["transaction_id"]
        merchant_id = transaction["merchant_id"]

        merchant = merchant_lookup[merchant_id]

        risk_score, fraud_rule_triggered = calculate_risk(
            transaction,
            merchant,
            rng
        )

        risk_action = determine_risk_action(risk_score)

        # Simulate investigation outcomes.

        if risk_action == "allow":

            review_status = "investigated"

        elif risk_action == "review":

            review_status = rng.choices(
                REVIEW_STATUSES,
                weights=[30, 25, 10, 35],
                k=1
            )[0]

        else:

            review_status = rng.choices(
                REVIEW_STATUSES,
                weights=[20, 20, 45, 15],
                k=1
            )[0]

        transaction_timestamp = datetime.fromisoformat(
            transaction["transaction_timestamp"]
        )

        # Simulate assessment and investigation delays.

        if review_status == "queued":

            delay_seconds = rng.randint(1, 60)

        elif risk_action == "allow":

            delay_seconds = rng.randint(1, 10)

        else:

            delay_seconds = rng.randint(60, 86400)

        decision_timestamp = (
            transaction_timestamp
            + timedelta(seconds=delay_seconds)
        ).isoformat()

        risk_event_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"swiftpay/risk/{transaction['event_id']}"
            )
        )

        risk_event = {
            "risk_event_id": risk_event_id,
            "transaction_id": transaction_id,
            "merchant_id": merchant_id,
            "fraud_rule_triggered": fraud_rule_triggered,
            "risk_score": risk_score,
            "risk_action": risk_action,
            "review_status": review_status,
            "decision_timestamp": decision_timestamp
        }

        risk_events.append(risk_event)

    risk_events.sort(
        key=lambda event: event["decision_timestamp"]
    )

    logger.info(
        "Generated %d risk events",
        len(risk_events)
    )

    return risk_events


# ============================================================
# 9. VALIDATE RISK EVENTS
# ============================================================

def validate_risk_events(
    risk_events: list[dict],
    transactions: list[dict]
) -> None:
    """Validate risk events before writing the clean dataset."""

    if len(risk_events) != NUM_RISK_EVENTS:
        raise ValueError("Risk event count mismatch")

    transaction_lookup = {
        transaction["transaction_id"]: transaction
        for transaction in transactions
    }

    risk_event_ids = set()
    reviewed_transaction_ids = set()

    for event in risk_events:

        # Schema validation

        if set(event) != REQUIRED_FIELDS:
            raise ValueError("Invalid risk event schema")

        risk_event_id = event["risk_event_id"]
        transaction_id = event["transaction_id"]

        # Null and empty value validation

        for field, value in event.items():

            if value is None or (
                isinstance(value, str) and not value.strip()
            ):
                raise ValueError(
                    f"Invalid {field} in {risk_event_id}"
                )

        # Identifier uniqueness

        if risk_event_id in risk_event_ids:
            raise ValueError(
                f"Duplicate risk event ID: {risk_event_id}"
            )

        risk_event_ids.add(risk_event_id)

        # One risk record per selected transaction
        # for this initial simulation.

        if transaction_id in reviewed_transaction_ids:
            raise ValueError(
                f"Duplicate reviewed transaction: {transaction_id}"
            )

        reviewed_transaction_ids.add(transaction_id)

        # Referential integrity

        if transaction_id not in transaction_lookup:
            raise ValueError(
                f"Unknown transaction ID: {transaction_id}"
            )

        transaction = transaction_lookup[transaction_id]

        if event["merchant_id"] != transaction["merchant_id"]:
            raise ValueError(
                f"Merchant mismatch for {transaction_id}"
            )

        # Risk score validation

        risk_score = event["risk_score"]

        if type(risk_score) is not int or not 0 <= risk_score <= 100:
            raise ValueError(
                f"Invalid risk score for {transaction_id}"
            )

        # Risk action validation

        expected_action = determine_risk_action(risk_score)

        if event["risk_action"] != expected_action:
            raise ValueError(
                f"Risk action mismatch for {transaction_id}"
            )

        # Review status validation

        if event["review_status"] not in REVIEW_STATUSES:
            raise ValueError(
                f"Invalid review status for {transaction_id}"
            )

        if (
            event["risk_action"] == "allow"
            and event["review_status"] != "investigated"
        ):
            raise ValueError(
                f"Invalid allow outcome for {transaction_id}"
            )

        # Timestamp validation

        transaction_timestamp = datetime.fromisoformat(
            transaction["transaction_timestamp"]
        )

        decision_timestamp = datetime.fromisoformat(
            event["decision_timestamp"]
        )

        if decision_timestamp.tzinfo is None:
            raise ValueError(
                f"Missing timezone for {transaction_id}"
            )

        if decision_timestamp <= transaction_timestamp:
            raise ValueError(
                f"Invalid decision timestamp for {transaction_id}"
            )

    logger.info("All risk event validations passed")


# ============================================================
# 10. LOG SUMMARY
# ============================================================

def log_summary(risk_events: list[dict]) -> None:
    """Log the distribution of risk actions and review outcomes."""

    action_counts = {}
    review_counts = {}

    for event in risk_events:

        action = event["risk_action"]
        status = event["review_status"]

        action_counts[action] = (
            action_counts.get(action, 0) + 1
        )

        review_counts[status] = (
            review_counts.get(status, 0) + 1
        )

    logger.info("Risk action distribution: %s", action_counts)

    logger.info("Review status distribution: %s", review_counts)


# ============================================================
# 11. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Execute the fraud and risk event generation workflow."""

    logger.info("Starting SwiftPay risk event generator")

    transactions = read_jsonl(TRANSACTION_PATH)

    merchants = read_csv(MERCHANT_PATH)

    merchant_lookup = {
        merchant["merchant_id"]: merchant
        for merchant in merchants
    }

    risk_events = generate_risk_events(
        transactions,
        merchant_lookup
    )

    validate_risk_events(
        risk_events,
        transactions
    )

    write_jsonl(risk_events, OUTPUT_PATH)

    log_summary(risk_events)

    logger.info("Risk event generation completed successfully")


if __name__ == "__main__":

    try:
        main()

    except (OSError, ValueError, KeyError, TypeError):
        logger.exception("Risk event generation failed")
        raise SystemExit(1)
