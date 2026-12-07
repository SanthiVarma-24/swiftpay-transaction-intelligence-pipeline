
"""
SwiftPay Intentional Dirty Data Injector.

Preserves clean source datasets and creates raw-ready
datasets containing controlled data quality issues.

A manifest records each intentional modification for
downstream Athena and Iceberg validation.
"""

import csv
import json
import logging
import random
import shutil

from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from config_loader import load_config

from generate_transactions import IST, read_csv, write_jsonl
from generate_risk_events import read_jsonl


# ============================================================
# 1. LOGGING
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

CLEAN_DIR = PROJECT_ROOT / "data" / "generated"

RAW_DIR = CLEAN_DIR / "raw"

MANIFEST_PATH = RAW_DIR / "dirty_data_manifest.json"

# ============================================================
# 3. SIMULATION CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = config["dirty_data"]["random_seed"]

DUPLICATE_COUNT = config["dirty_data"]["duplicate_count"]

ORPHAN_RISK_COUNT = config["dirty_data"]["orphan_risk_count"]

INVALID_SETTLEMENT_COUNT = config["dirty_data"]["invalid_settlement_count"]

TRANSACTION_ISSUE_COUNTS = config["dirty_data"]["transaction_issue_counts"]

# ============================================================
# 4. DIRTY DATA CONFIGURATION
# ============================================================

TRANSACTION_ISSUE_COUNTS = {
    "null_merchant_id": 10,
    "null_terminal_id": 10,
    "negative_amount": 10,
    "malformed_timestamp": 10,
    "inconsistent_failure_reason": 10,
    "invalid_terminal_reference": 10,
    "nonstandard_payment_method": 10,
    "nonstandard_transaction_status": 10
}

DUPLICATE_COUNT = 25

ORPHAN_RISK_COUNT = 5

INVALID_SETTLEMENT_COUNT = 5


# ============================================================
# 5. MANIFEST HELPER
# ============================================================

def record_issue(
    manifest: list[dict],
    dataset: str,
    record_id: str,
    issue: str,
    field: str,
    original_value,
    modified_value
) -> None:
    """Record an intentional data quality modification."""

    manifest.append({
        "dataset": dataset,
        "record_id": record_id,
        "issue": issue,
        "field": field,
        "original_value": original_value,
        "modified_value": modified_value
    })


# ============================================================
# 6. INJECT TRANSACTION ISSUES
# ============================================================

def inject_transaction_issues(
    transactions: list[dict],
    manifest: list[dict],
    rng: random.Random
) -> list[dict]:
    """Create corrupted transaction records and duplicates."""

    dirty_transactions = [
        transaction.copy()
        for transaction in transactions
    ]

    total_required = (
        sum(TRANSACTION_ISSUE_COUNTS.values())
        + DUPLICATE_COUNT
    )

    if total_required > len(dirty_transactions):
        raise ValueError(
            "Insufficient transactions for dirty data injection"
        )

    # Select distinct record positions to prevent overlapping
    # corruption scenarios.

    selected_indices = rng.sample(
        range(len(dirty_transactions)),
        total_required
    )

    cursor = 0

    for issue, count in TRANSACTION_ISSUE_COUNTS.items():

        issue_indices = selected_indices[
            cursor:cursor + count
        ]

        cursor += count

        for index in issue_indices:

            record = dirty_transactions[index]

            if issue == "null_merchant_id":

                field = "merchant_id"
                new_value = None

            elif issue == "null_terminal_id":

                field = "terminal_id"
                new_value = None

            elif issue == "negative_amount":

                field = "transaction_amount"
                new_value = -abs(record[field])

            elif issue == "malformed_timestamp":

                field = "transaction_timestamp"
                new_value = "invalid_timestamp"

            elif issue == "inconsistent_failure_reason":

                field = "failure_reason"

                if record["transaction_status"] == "failed":
                    new_value = None
                else:
                    new_value = "bank_timeout"

            elif issue == "invalid_terminal_reference":

                field = "terminal_id"
                new_value = "INVALID_TERMINAL_999"

            elif issue == "nonstandard_payment_method":

                field = "payment_method"
                new_value = f" {record[field].lower()} "

            elif issue == "nonstandard_transaction_status":

                field = "transaction_status"
                new_value = f" {record[field].upper()} "

            else:

                raise ValueError(
                    f"Unsupported dirty data issue: {issue}"
                )

            original_value = record[field]

            record[field] = new_value

            record_issue(
                manifest,
                "transactions",
                record["event_id"],
                issue,
                field,
                original_value,
                new_value
            )

    # Append exact copies of otherwise clean transactions.

    duplicate_indices = selected_indices[
        cursor:cursor + DUPLICATE_COUNT
    ]

    for index in duplicate_indices:

        duplicate = dirty_transactions[index].copy()

        dirty_transactions.append(duplicate)

        record_issue(
            manifest,
            "transactions",
            duplicate["event_id"],
            "duplicate_event_id",
            "event_id",
            duplicate["event_id"],
            duplicate["event_id"]
        )

    logger.info(
        "Transaction records: clean=%d, raw=%d",
        len(transactions),
        len(dirty_transactions)
    )

    return dirty_transactions


# ============================================================
# 7. INJECT ORPHAN RISK EVENTS
# ============================================================

def inject_risk_issues(
    risk_events: list[dict],
    manifest: list[dict],
    rng: random.Random
) -> list[dict]:
    """Create risk events referencing unknown transactions."""

    dirty_risk_events = [
        event.copy()
        for event in risk_events
    ]

    selected_records = rng.sample(
        dirty_risk_events,
        ORPHAN_RISK_COUNT
    )

    for index, record in enumerate(
        selected_records,
        start=1
    ):

        original_value = record["transaction_id"]

        modified_value = f"INVALID_TX_{index:05d}"

        record["transaction_id"] = modified_value

        record_issue(
            manifest,
            "risk_events",
            record["risk_event_id"],
            "orphan_risk_event",
            "transaction_id",
            original_value,
            modified_value
        )

    logger.info(
        "Injected %d orphan risk events",
        ORPHAN_RISK_COUNT
    )

    return dirty_risk_events


# ============================================================
# 8. INJECT INVALID SETTLEMENT DATES
# ============================================================

def inject_settlement_issues(
    settlements: list[dict],
    transactions: list[dict],
    manifest: list[dict],
    rng: random.Random
) -> list[dict]:
    """Create settlement dates earlier than transaction dates."""

    dirty_settlements = [
        settlement.copy()
        for settlement in settlements
    ]

    transaction_lookup = {
        transaction["transaction_id"]: transaction
        for transaction in transactions
    }

    selected_records = rng.sample(
        dirty_settlements,
        INVALID_SETTLEMENT_COUNT
    )

    for record in selected_records:

        transaction = transaction_lookup[
            record["transaction_id"]
        ]

        transaction_date = datetime.fromisoformat(
            transaction["transaction_timestamp"]
        ).astimezone(IST).date()

        invalid_date = (
            transaction_date
            - timedelta(days=rng.randint(1, 3))
        ).isoformat()

        original_value = record["settlement_date"]

        record["settlement_date"] = invalid_date

        record_issue(
            manifest,
            "settlements",
            record["settlement_id"],
            "settlement_before_transaction",
            "settlement_date",
            original_value,
            invalid_date
        )

    logger.info(
        "Injected %d invalid settlement dates",
        INVALID_SETTLEMENT_COUNT
    )

    return dirty_settlements


# ============================================================
# 9. VALIDATE INJECTION RESULTS
# ============================================================

def validate_injection(
    transactions: list[dict],
    dirty_transactions: list[dict],
    risk_events: list[dict],
    dirty_risk_events: list[dict],
    settlements: list[dict],
    dirty_settlements: list[dict],
    manifest: list[dict]
) -> None:
    """Verify expected record counts and injection counts."""

    if len(dirty_transactions) != (
        len(transactions) + DUPLICATE_COUNT
    ):
        raise ValueError(
            "Unexpected raw transaction count"
        )

    if len(dirty_risk_events) != len(risk_events):
        raise ValueError(
            "Unexpected raw risk event count"
        )

    if len(dirty_settlements) != len(settlements):
        raise ValueError(
            "Unexpected raw settlement count"
        )

    event_counts = Counter(
        record["event_id"]
        for record in dirty_transactions
    )

    duplicate_count = sum(
        count - 1
        for count in event_counts.values()
        if count > 1
    )

    if duplicate_count != DUPLICATE_COUNT:
        raise ValueError(
            "Unexpected duplicate event count"
        )

    expected_issues = {
        **TRANSACTION_ISSUE_COUNTS,
        "duplicate_event_id": DUPLICATE_COUNT,
        "orphan_risk_event": ORPHAN_RISK_COUNT,
        "settlement_before_transaction":
            INVALID_SETTLEMENT_COUNT
    }

    actual_issues = Counter(
        entry["issue"]
        for entry in manifest
    )

    if dict(actual_issues) != expected_issues:
        raise ValueError(
            "Dirty data manifest count mismatch"
        )

    logger.info("All injection count validations passed")


# ============================================================
# 10. WRITE CSV
# ============================================================

def write_csv(
    records: list[dict],
    output_path: Path
) -> None:
    """Write raw CSV records while preserving source schema."""

    if not records:
        raise ValueError("Cannot write an empty dataset")

    with open(
        output_path,
        mode="w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(records[0].keys())
        )

        writer.writeheader()

        writer.writerows(records)

    logger.info(
        "Wrote %d records to %s",
        len(records),
        output_path.name
    )


# ============================================================
# 11. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Create reproducible raw-ready datasets."""

    logger.info("Starting SwiftPay dirty data injection")

    rng = random.Random(RANDOM_SEED)

    manifest = []

    transactions = read_jsonl(
        CLEAN_DIR / "transactions.jsonl"
    )

    risk_events = read_jsonl(
        CLEAN_DIR / "risk_events.jsonl"
    )

    settlements = read_csv(
        CLEAN_DIR / "settlements.csv"
    )

    dirty_transactions = inject_transaction_issues(
        transactions,
        manifest,
        rng
    )

    dirty_risk_events = inject_risk_issues(
        risk_events,
        manifest,
        rng
    )

    dirty_settlements = inject_settlement_issues(
        settlements,
        transactions,
        manifest,
        rng
    )

    validate_injection(
        transactions,
        dirty_transactions,
        risk_events,
        dirty_risk_events,
        settlements,
        dirty_settlements,
        manifest
    )

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Merchant and terminal master snapshots remain unchanged.

    for filename in ["merchants.csv", "terminals.csv"]:

        shutil.copy2(
            CLEAN_DIR / filename,
            RAW_DIR / filename
        )

        logger.info(
            "Copied clean master dataset: %s",
            filename
        )

    write_jsonl(
        dirty_transactions,
        RAW_DIR / "transactions.jsonl"
    )

    write_jsonl(
        dirty_risk_events,
        RAW_DIR / "risk_events.jsonl"
    )

    write_csv(
        dirty_settlements,
        RAW_DIR / "settlements.csv"
    )

    issue_counts = Counter(
        entry["issue"]
        for entry in manifest
    )

    manifest_output = {
        "random_seed": RANDOM_SEED,
        "total_injected_issues": len(manifest),
        "issue_counts": dict(issue_counts),
        "records": manifest
    }

    with open(
        MANIFEST_PATH,
        mode="w",
        encoding="utf-8"
    ) as file:

        json.dump(
            manifest_output,
            file,
            indent=4,
            ensure_ascii=False
        )

    logger.info(
        "Dirty data distribution: %s",
        dict(issue_counts)
    )

    logger.info(
        "Total injected issues: %d",
        len(manifest)
    )

    logger.info(
        "Manifest written to %s",
        MANIFEST_PATH
    )

    logger.info(
        "Dirty data injection completed successfully"
    )


if __name__ == "__main__":

    try:
        main()

    except (OSError, ValueError, KeyError, TypeError):

        logger.exception("Dirty data injection failed")

        raise SystemExit(1)
