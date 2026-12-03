
"""
SwiftPay Sample Dataset Exporter.

Exports reproducible, relationally consistent sample datasets
for GitHub documentation and local analytical demonstrations.

Transactions are sampled first. Related merchant, terminal,
risk and settlement records are selected using their keys.
"""

import csv
import logging
import random
import shutil

from pathlib import Path

from config_loader import load_config

from generate_transactions import read_csv, write_jsonl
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
# 2. PATH AND SAMPLE CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SOURCE_DIR = PROJECT_ROOT / "data" / "generated"

SAMPLE_DIR = PROJECT_ROOT / "data" / "samples"

# ============================================================
# 3. SAMPLE CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = config["samples"]["random_seed"]

SAMPLE_TRANSACTION_COUNT = config["samples"]["transaction_count"]


# ============================================================
# 4. SELECT RELATED SAMPLE RECORDS
# ============================================================

def select_samples(
    merchants: list[dict],
    terminals: list[dict],
    transactions: list[dict],
    risk_events: list[dict],
    settlements: list[dict]
) -> dict[str, list[dict]]:
    """
    Select transaction samples and their related records.

    Returns:
        Dictionary containing five related sample datasets.
    """

    rng = random.Random(RANDOM_SEED)

    if not 0 < SAMPLE_TRANSACTION_COUNT <= len(transactions):
        raise ValueError("Invalid transaction sample count")

    sample_transactions = rng.sample(
        transactions,
        SAMPLE_TRANSACTION_COUNT
    )

    sample_transactions.sort(
        key=lambda record: record["transaction_timestamp"]
    )

    transaction_ids = {
        record["transaction_id"]
        for record in sample_transactions
    }

    merchant_ids = {
        record["merchant_id"]
        for record in sample_transactions
    }

    terminal_ids = {
        record["terminal_id"]
        for record in sample_transactions
    }

    sample_merchants = [
        record
        for record in merchants
        if record["merchant_id"] in merchant_ids
    ]

    sample_terminals = [
        record
        for record in terminals
        if record["terminal_id"] in terminal_ids
    ]

    sample_risk_events = [
        record
        for record in risk_events
        if record["transaction_id"] in transaction_ids
    ]

    sample_settlements = [
        record
        for record in settlements
        if record["transaction_id"] in transaction_ids
    ]

    return {
        "merchants": sample_merchants,
        "terminals": sample_terminals,
        "transactions": sample_transactions,
        "risk_events": sample_risk_events,
        "settlements": sample_settlements
    }


# ============================================================
# 5. VALIDATE SAMPLE RELATIONSHIPS
# ============================================================

def validate_samples(
    samples: dict[str, list[dict]]
) -> None:
    """
    Validate sample counts and referential integrity.

    Raises:
        ValueError: If sample relationships are invalid.
    """

    if len(samples["transactions"]) != SAMPLE_TRANSACTION_COUNT:
        raise ValueError("Incorrect transaction sample count")

    merchant_lookup = {
        record["merchant_id"]: record
        for record in samples["merchants"]
    }

    terminal_lookup = {
        record["terminal_id"]: record
        for record in samples["terminals"]
    }

    transaction_lookup = {
        record["transaction_id"]: record
        for record in samples["transactions"]
    }

    if len(transaction_lookup) != SAMPLE_TRANSACTION_COUNT:
        raise ValueError("Duplicate sample transaction IDs")

    # Validate terminal-to-merchant relationships.

    for terminal in samples["terminals"]:

        if terminal["merchant_id"] not in merchant_lookup:

            raise ValueError(
                f"Missing merchant for terminal "
                f"{terminal['terminal_id']}"
            )

    # Validate transaction relationships.

    for transaction in samples["transactions"]:

        merchant_id = transaction["merchant_id"]

        terminal_id = transaction["terminal_id"]

        if merchant_id not in merchant_lookup:
            raise ValueError("Missing sample merchant")

        if terminal_id not in terminal_lookup:
            raise ValueError("Missing sample terminal")

        if terminal_lookup[terminal_id]["merchant_id"] != merchant_id:

            raise ValueError(
                "Transaction and terminal merchant mismatch"
            )

    # Validate risk and settlement relationships.

    for dataset in ["risk_events", "settlements"]:

        for record in samples[dataset]:

            transaction_id = record["transaction_id"]

            if transaction_id not in transaction_lookup:

                raise ValueError(
                    f"Orphan record in {dataset}: "
                    f"{transaction_id}"
                )

            transaction = transaction_lookup[transaction_id]

            if record["merchant_id"] != transaction["merchant_id"]:

                raise ValueError(
                    f"Merchant mismatch in {dataset}: "
                    f"{transaction_id}"
                )

    logger.info("All sample relationship validations passed")


# ============================================================
# 6. WRITE CSV SAMPLES
# ============================================================

def write_csv(
    records: list[dict],
    output_path: Path
) -> None:
    """Write sample records using atomic CSV replacement."""

    if not records:

        raise ValueError(
            f"No sample records available for {output_path.name}"
        )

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
                fieldnames=list(records[0].keys())
            )

            writer.writeheader()

            writer.writerows(records)

        temporary_path.replace(output_path)

    finally:

        temporary_path.unlink(missing_ok=True)

    logger.info(
        "Exported %d records to %s",
        len(records),
        output_path.name
    )


# ============================================================
# 7. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Execute the sample dataset export workflow."""

    logger.info("Starting SwiftPay sample export")

    merchants = read_csv(
        SOURCE_DIR / "merchants.csv"
    )

    terminals = read_csv(
        SOURCE_DIR / "terminals.csv"
    )

    transactions = read_jsonl(
        SOURCE_DIR / "transactions.jsonl"
    )

    risk_events = read_jsonl(
        SOURCE_DIR / "risk_events.jsonl"
    )

    settlements = read_csv(
        SOURCE_DIR / "settlements.csv"
    )

    samples = select_samples(
        merchants,
        terminals,
        transactions,
        risk_events,
        settlements
    )

    validate_samples(samples)

    SAMPLE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    write_csv(
        samples["merchants"],
        SAMPLE_DIR / "merchants.csv"
    )

    write_csv(
        samples["terminals"],
        SAMPLE_DIR / "terminals.csv"
    )

    write_jsonl(
        samples["transactions"],
        SAMPLE_DIR / "transactions.jsonl"
    )

    write_jsonl(
        samples["risk_events"],
        SAMPLE_DIR / "risk_events.jsonl"
    )

    write_csv(
        samples["settlements"],
        SAMPLE_DIR / "settlements.csv"
    )

    shutil.copy2(
        SOURCE_DIR / "raw" / "dirty_data_manifest.json",
        SAMPLE_DIR / "dirty_data_manifest.json"
    )

    logger.info("Copied full dirty-data manifest")

    for dataset, records in samples.items():

        logger.info(
            "Sample dataset %s: %d records",
            dataset,
            len(records)
        )

    logger.info("Sample export completed successfully")


if __name__ == "__main__":

    try:

        main()

    except (OSError, ValueError, KeyError, TypeError):

        logger.exception("Sample export failed")

        raise SystemExit(1)
