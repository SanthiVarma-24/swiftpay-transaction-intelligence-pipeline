
"""
SwiftPay Terminal and Device Master Data Generator.

Generates reproducible terminal master records using
the existing merchant master dataset.

Features:
    - One-to-many merchant-terminal relationships
    - Merchant category and location compatibility
    - Location and terminal type compatibility
    - Terminal and operating system compatibility
    - Installation date consistency
    - Weighted terminal status distribution
    - Referential integrity validation
    - Atomic CSV output
    - Structured logging and exception handling
"""

import csv
import logging
import random

from collections import Counter
from datetime import date
from pathlib import Path
from faker import Faker

from config_loader import load_config

from generate_merchants import (
    SIMULATION_DATE,
    FAKER_LOCALE,
    validate_merchants
)

from generate_transactions import read_csv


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

OUTPUT_PATH = DATA_DIR / "terminals.csv"


# ============================================================
# 3. SIMULATION CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = config["terminals"]["random_seed"]

MIN_TERMINALS_PER_MERCHANT = config["terminals"]["min_per_merchant"]

MAX_TERMINALS_PER_MERCHANT = config["terminals"]["max_per_merchant"]


# ============================================================
# 4. BUSINESS CONFIGURATION
# ============================================================

TERMINAL_OS_MAPPING = {
    "static_qr": ["not_applicable"],
    "soundbox": ["embedded_linux", "firmware"],
    "pos_machine": ["android", "linux"],
    "payment_gateway": ["linux", "windows"],
    "mobile_sdk": ["android", "ios"]
}

CATEGORY_LOCATION_MAPPING = {
    "grocery": ["store", "warehouse"],
    "pharmacy": ["store", "warehouse"],
    "fuel": ["fuel_station"],
    "e-commerce": ["online", "warehouse"],
    "travel": ["store", "online"],
    "healthcare": ["clinic", "online"]
}

PHYSICAL_TERMINAL_TYPES = [
    "static_qr",
    "soundbox",
    "pos_machine"
]

ONLINE_TERMINAL_TYPES = [
    "payment_gateway",
    "mobile_sdk"
]

LOCATION_TERMINAL_MAPPING = {
    "store": PHYSICAL_TERMINAL_TYPES,
    "warehouse": PHYSICAL_TERMINAL_TYPES,
    "clinic": PHYSICAL_TERMINAL_TYPES,
    "fuel_station": PHYSICAL_TERMINAL_TYPES,
    "online": ONLINE_TERMINAL_TYPES
}

TERMINAL_STATUSES = [
    "active",
    "inactive",
    "faulty"
]

TERMINAL_STATUS_WEIGHTS = [90, 7, 3]


# ============================================================
# 5. SCHEMA CONFIGURATION
# ============================================================

FIELDNAMES = [
    "terminal_id",
    "merchant_id",
    "terminal_type",
    "device_os",
    "install_date",
    "location_type",
    "terminal_status"
]

REQUIRED_FIELDS = set(FIELDNAMES)


# ============================================================
# 6. GENERATE TERMINAL RECORDS
# ============================================================

def generate_terminals(
    merchants: list[dict]
) -> list[dict]:
    """
    Generate terminal records for existing merchants.

    Each merchant receives between one and five terminals.
    Terminal attributes are derived from compatible merchant
    categories, locations and terminal types.

    Args:
        merchants: Validated merchant master records.

    Returns:
        List of terminal dictionaries.

    Raises:
        ValueError: If the merchant dataset is empty.
    """

    if not merchants:
        raise ValueError("Merchant dataset is empty")

    rng = random.Random(RANDOM_SEED)

    fake = Faker(FAKER_LOCALE)

    fake.seed_instance(RANDOM_SEED)

    terminals = []

    terminal_counter = 1

    for merchant in merchants:

        merchant_id = merchant["merchant_id"]

        category = merchant["merchant_category"]

        onboarding_date = date.fromisoformat(
            merchant["onboarding_date"]
        )

        num_terminals = rng.randint(
            MIN_TERMINALS_PER_MERCHANT,
            MAX_TERMINALS_PER_MERCHANT
        )

        for _ in range(num_terminals):

            terminal_id = f"T{terminal_counter:05d}"

            # Installation must occur on or after
            # the merchant onboarding date.

            install_date = fake.date_between(
                start_date=onboarding_date,
                end_date=SIMULATION_DATE
            ).isoformat()

            # Select a compatible location.

            selected_location = rng.choice(
                CATEGORY_LOCATION_MAPPING[category]
            )

            # Select a compatible terminal type.

            selected_terminal = rng.choice(
                LOCATION_TERMINAL_MAPPING[
                    selected_location
                ]
            )

            # Select a compatible operating system.

            device_os = rng.choice(
                TERMINAL_OS_MAPPING[selected_terminal]
            )

            terminal_status = rng.choices(
                TERMINAL_STATUSES,
                weights=TERMINAL_STATUS_WEIGHTS,
                k=1
            )[0]

            terminal = {
                "terminal_id": terminal_id,
                "merchant_id": merchant_id,
                "terminal_type": selected_terminal,
                "device_os": device_os,
                "install_date": install_date,
                "location_type": selected_location,
                "terminal_status": terminal_status
            }

            terminals.append(terminal)

            terminal_counter += 1

    logger.info(
        "Generated %d terminals for %d merchants",
        len(terminals),
        len(merchants)
    )

    return terminals


# ============================================================
# 7. VALIDATE TERMINAL RECORDS
# ============================================================

def validate_terminals(
    terminals: list[dict],
    merchants: list[dict]
) -> None:
    """
    Validate terminal schema, identifiers, foreign keys,
    installation dates and business compatibility rules.

    Args:
        terminals: Generated terminal records.
        merchants: Source merchant master records.

    Raises:
        ValueError: If a data quality validation fails.
    """

    if not terminals:
        raise ValueError("Terminal dataset is empty")

    if not merchants:
        raise ValueError("Merchant dataset is empty")

    merchant_lookup = {
        merchant["merchant_id"]: merchant
        for merchant in merchants
    }

    if len(merchant_lookup) != len(merchants):

        raise ValueError(
            "Duplicate merchant IDs in source dataset"
        )

    terminal_ids = set()

    merchant_terminal_counts = {
        merchant_id: 0
        for merchant_id in merchant_lookup
    }

    for terminal in terminals:

        terminal_id = terminal.get(
            "terminal_id",
            "UNKNOWN"
        )

        # 1. Exact schema validation.

        actual_fields = set(terminal.keys())

        missing_fields = REQUIRED_FIELDS - actual_fields

        unexpected_fields = actual_fields - REQUIRED_FIELDS

        if missing_fields or unexpected_fields:

            raise ValueError(
                f"Invalid schema for {terminal_id}: "
                f"missing={missing_fields}, "
                f"unexpected={unexpected_fields}"
            )

        # 2. Mandatory field and data type validation.

        for field, value in terminal.items():

            if (
                not isinstance(value, str)
                or not value.strip()
            ):

                raise ValueError(
                    f"Invalid {field} in terminal "
                    f"{terminal_id}: {value!r}"
                )

        # 3. Terminal ID format validation.

        if (
            not terminal_id.startswith("T")
            or not terminal_id[1:].isdigit()
            or len(terminal_id) < 6
        ):

            raise ValueError(
                f"Invalid terminal ID format: {terminal_id}"
            )

        # 4. Terminal ID uniqueness validation.

        if terminal_id in terminal_ids:

            raise ValueError(
                f"Duplicate terminal ID: {terminal_id}"
            )

        terminal_ids.add(terminal_id)

        # 5. Referential integrity validation.

        merchant_id = terminal["merchant_id"]

        if merchant_id not in merchant_lookup:

            raise ValueError(
                f"Invalid merchant ID {merchant_id} "
                f"in terminal {terminal_id}"
            )

        merchant = merchant_lookup[merchant_id]

        merchant_terminal_counts[merchant_id] += 1

        # 6. Installation date validation.

        onboarding_date = date.fromisoformat(
            merchant["onboarding_date"]
        )

        install_date = date.fromisoformat(
            terminal["install_date"]
        )

        if (
            install_date.isoformat()
            != terminal["install_date"]
        ):

            raise ValueError(
                f"Invalid installation date format "
                f"in {terminal_id}"
            )

        if not (
            onboarding_date
            <= install_date
            <= SIMULATION_DATE
        ):

            raise ValueError(
                f"Invalid installation date in {terminal_id}: "
                f"onboarding={onboarding_date}, "
                f"installation={install_date}"
            )

        # 7. Category-location compatibility.

        category = merchant["merchant_category"]

        location = terminal["location_type"]

        if location not in CATEGORY_LOCATION_MAPPING[category]:

            raise ValueError(
                f"Invalid location in {terminal_id}: "
                f"category={category}, location={location}"
            )

        # 8. Location-terminal compatibility.

        terminal_type = terminal["terminal_type"]

        if terminal_type not in LOCATION_TERMINAL_MAPPING[location]:

            raise ValueError(
                f"Invalid terminal type in {terminal_id}: "
                f"location={location}, type={terminal_type}"
            )

        # 9. Terminal-OS compatibility.

        device_os = terminal["device_os"]

        if device_os not in TERMINAL_OS_MAPPING[terminal_type]:

            raise ValueError(
                f"Invalid device OS in {terminal_id}: "
                f"type={terminal_type}, OS={device_os}"
            )

        # 10. Terminal status validation.

        if terminal["terminal_status"] not in TERMINAL_STATUSES:

            raise ValueError(
                f"Invalid terminal status in {terminal_id}"
            )

    # 11. Terminal count per merchant validation.

    for merchant_id, count in merchant_terminal_counts.items():

        if not (
            MIN_TERMINALS_PER_MERCHANT
            <= count
            <= MAX_TERMINALS_PER_MERCHANT
        ):

            raise ValueError(
                f"Invalid terminal count {count} "
                f"for merchant {merchant_id}"
            )

    logger.info("Schema validation passed")

    logger.info("Mandatory field validation passed")

    logger.info("Terminal ID validation passed")

    logger.info("Referential integrity validation passed")

    logger.info("Installation date validation passed")

    logger.info("Category-location validation passed")

    logger.info("Location-terminal validation passed")

    logger.info("Terminal-OS validation passed")

    logger.info("Terminal status validation passed")

    logger.info("Terminal count per merchant validation passed")

    logger.info("All terminal validations passed")


# ============================================================
# 8. WRITE CSV OUTPUT
# ============================================================

def write_csv(
    terminals: list[dict],
    output_path: Path
) -> None:
    """
    Write validated terminal records to a CSV file.

    Uses a temporary file to preserve the previous output
    if writing fails.

    Args:
        terminals: Validated terminal records.
        output_path: Destination CSV path.
    """

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = output_path.with_suffix(
        ".csv.tmp"
    )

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

            writer.writerows(terminals)

        temporary_path.replace(output_path)

    finally:

        temporary_path.unlink(missing_ok=True)

    logger.info(
        "Successfully wrote %d records to %s",
        len(terminals),
        output_path
    )


# ============================================================
# 9. LOG BUSINESS SUMMARY
# ============================================================

def log_summary(
    terminals: list[dict],
    merchants: list[dict]
) -> None:
    """Log terminal distributions and transaction eligibility."""

    type_counts = Counter(
        terminal["terminal_type"]
        for terminal in terminals
    )

    os_counts = Counter(
        terminal["device_os"]
        for terminal in terminals
    )

    location_counts = Counter(
        terminal["location_type"]
        for terminal in terminals
    )

    status_counts = Counter(
        terminal["terminal_status"]
        for terminal in terminals
    )

    merchant_terminal_counts = Counter(
        terminal["merchant_id"]
        for terminal in terminals
    )

    active_merchant_ids = {
        merchant["merchant_id"]
        for merchant in merchants
        if merchant["merchant_status"] == "active"
    }

    eligible_terminal_count = sum(
        terminal["terminal_status"] == "active"
        and terminal["merchant_id"] in active_merchant_ids
        for terminal in terminals
    )

    average_terminals = (
        len(terminals) / len(merchants)
    )

    logger.info(
        "Terminal type distribution: %s",
        dict(type_counts)
    )

    logger.info(
        "Device OS distribution: %s",
        dict(os_counts)
    )

    logger.info(
        "Terminal location distribution: %s",
        dict(location_counts)
    )

    logger.info(
        "Terminal status distribution: %s",
        dict(status_counts)
    )

    logger.info(
        "Merchants represented: %d",
        len(merchant_terminal_counts)
    )

    logger.info(
        "Minimum terminals per merchant: %d",
        min(merchant_terminal_counts.values())
    )

    logger.info(
        "Maximum terminals per merchant: %d",
        max(merchant_terminal_counts.values())
    )

    logger.info(
        "Average terminals per merchant: %.2f",
        average_terminals
    )

    logger.info(
        "Terminals eligible for transactions: %d",
        eligible_terminal_count
    )


# ============================================================
# 10. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Execute the terminal generation workflow."""

    logger.info("Starting SwiftPay terminal generator")

    merchants = read_csv(MERCHANT_PATH)

    # Validate the merchant master before using it.

    validate_merchants(
        merchants,
        len(merchants)
    )

    terminals = generate_terminals(merchants)

    validate_terminals(
        terminals,
        merchants
    )

    write_csv(
        terminals,
        OUTPUT_PATH
    )

    log_summary(
        terminals,
        merchants
    )

    logger.info(
        "Terminal generation completed successfully"
    )


if __name__ == "__main__":

    try:

        main()

    except (OSError, ValueError, KeyError, TypeError):

        logger.exception(
            "Terminal generation failed"
        )

        raise SystemExit(1)
