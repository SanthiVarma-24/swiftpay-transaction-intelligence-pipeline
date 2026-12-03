
"""
SwiftPay Merchant Master Data Generator.

Generates reproducible synthetic merchant master records
for the SwiftPay Transaction Intelligence Pipeline.

Features:
    - Realistic Indian merchant profiles
    - Configurable merchant count
    - Weighted merchant tier and risk distributions
    - Consistent city-state relationships
    - Unique merchant identifiers
    - Comprehensive data quality validation
    - Atomic CSV output
    - Structured logging and exception handling
"""

import csv
import logging
import random

from collections import Counter
from datetime import date
from pathlib import Path

from config_loader import load_config

from faker import Faker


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

OUTPUT_PATH = DATA_DIR / "merchants.csv"


# ============================================================
# 3. SIMULATION CONFIGURATION
# ============================================================

config = load_config()

RANDOM_SEED = 42

NUM_MERCHANTS = 200

MIN_ONBOARDING_DATE = date(2021, 1, 1)

SIMULATION_DATE = date(2026, 11, 1)

FAKER_LOCALE = "en_IN"


# ============================================================
# 4. BUSINESS CONFIGURATION
# ============================================================

MERCHANT_CATEGORIES = [
    "grocery",
    "pharmacy",
    "fuel",
    "e-commerce",
    "travel",
    "healthcare"
]

MERCHANT_TIERS = [
    "enterprise",
    "mid-market",
    "long-tail"
]

MERCHANT_TIER_WEIGHTS = [10, 30, 60]

SETTLEMENT_ACCOUNT_TYPES = [
    "current",
    "nodal",
    "escrow"
]

RISK_SEGMENTS = [
    "low",
    "medium",
    "high"
]

RISK_SEGMENT_WEIGHTS = [70, 25, 5]

MERCHANT_STATUSES = [
    "active",
    "paused",
    "terminated"
]

MERCHANT_STATUS_WEIGHTS = [90, 7, 3]

CITY_STATE_MAPPING = {
    "Hyderabad": "Telangana",
    "Mumbai": "Maharashtra",
    "Bengaluru": "Karnataka",
    "Chennai": "Tamil Nadu",
    "Vijayawada": "Andhra Pradesh",
    "Pune": "Maharashtra",
    "Kochi": "Kerala",
    "Jaipur": "Rajasthan",
    "Kolkata": "West Bengal",
    "Lucknow": "Uttar Pradesh"
}


# ============================================================
# 5. SCHEMA CONFIGURATION
# ============================================================

FIELDNAMES = [
    "merchant_id",
    "merchant_name",
    "merchant_category",
    "merchant_tier",
    "onboarding_date",
    "settlement_account_type",
    "risk_segment",
    "city",
    "state",
    "merchant_status"
]

REQUIRED_FIELDS = set(FIELDNAMES)

VALID_FIELD_VALUES = {
    "merchant_category": MERCHANT_CATEGORIES,
    "merchant_tier": MERCHANT_TIERS,
    "settlement_account_type": SETTLEMENT_ACCOUNT_TYPES,
    "risk_segment": RISK_SEGMENTS,
    "merchant_status": MERCHANT_STATUSES
}


# ============================================================
# 6. GENERATE MERCHANT RECORDS
# ============================================================

def generate_merchants(
    num_merchants: int
) -> list[dict]:
    """
    Generate reproducible synthetic merchant records.

    Args:
        num_merchants: Number of merchants to generate.

    Returns:
        List of merchant dictionaries.

    Raises:
        ValueError: If merchant count is not positive.
    """

    if num_merchants <= 0:
        raise ValueError(
            "Merchant count must be greater than zero"
        )

    rng = random.Random(RANDOM_SEED)

    fake = Faker(FAKER_LOCALE)

    fake.seed_instance(RANDOM_SEED)

    cities = list(CITY_STATE_MAPPING.keys())

    merchants = []

    for i in range(1, num_merchants + 1):

        merchant_id = f"M{i:05d}"

        city = rng.choice(cities)

        merchant = {
            "merchant_id": merchant_id,

            "merchant_name": fake.company(),

            "merchant_category": rng.choice(
                MERCHANT_CATEGORIES
            ),

            "merchant_tier": rng.choices(
                MERCHANT_TIERS,
                weights=MERCHANT_TIER_WEIGHTS,
                k=1
            )[0],

            "onboarding_date": fake.date_between(
                start_date=MIN_ONBOARDING_DATE,
                end_date=SIMULATION_DATE
            ).isoformat(),

            "settlement_account_type": rng.choice(
                SETTLEMENT_ACCOUNT_TYPES
            ),

            "risk_segment": rng.choices(
                RISK_SEGMENTS,
                weights=RISK_SEGMENT_WEIGHTS,
                k=1
            )[0],

            "city": city,

            "state": CITY_STATE_MAPPING[city],

            "merchant_status": rng.choices(
                MERCHANT_STATUSES,
                weights=MERCHANT_STATUS_WEIGHTS,
                k=1
            )[0]
        }

        merchants.append(merchant)

    logger.info(
        "Generated %d merchant records",
        len(merchants)
    )

    return merchants


# ============================================================
# 7. VALIDATE MERCHANT RECORDS
# ============================================================

def validate_merchants(
    merchants: list[dict],
    expected_count: int
) -> None:
    """
    Validate merchant schema, identifiers, business values,
    city-state relationships and onboarding dates.

    Args:
        merchants: Generated merchant records.
        expected_count: Expected number of merchant records.

    Raises:
        ValueError: If any data quality validation fails.
    """

    # Record count validation.

    if len(merchants) != expected_count:

        raise ValueError(
            f"Expected {expected_count} merchants, "
            f"received {len(merchants)}"
        )

    if not merchants:
        raise ValueError("Merchant dataset is empty")

    logger.info("Record count validation passed")

    merchant_ids = set()

    for merchant in merchants:

        merchant_id = merchant.get(
            "merchant_id",
            "UNKNOWN"
        )

        # Schema validation.

        actual_fields = set(merchant.keys())

        missing_fields = REQUIRED_FIELDS - actual_fields

        unexpected_fields = actual_fields - REQUIRED_FIELDS

        if missing_fields or unexpected_fields:

            raise ValueError(
                f"Invalid schema for {merchant_id}: "
                f"missing={missing_fields}, "
                f"unexpected={unexpected_fields}"
            )

        # Mandatory field and data type validation.

        for field, value in merchant.items():

            if (
                not isinstance(value, str)
                or not value.strip()
            ):

                raise ValueError(
                    f"Invalid value for {field} "
                    f"in merchant {merchant_id}: "
                    f"{value!r}"
                )

        # Merchant ID uniqueness validation.

        if merchant_id in merchant_ids:

            raise ValueError(
                f"Duplicate merchant ID: {merchant_id}"
            )

        merchant_ids.add(merchant_id)

        # Merchant ID format validation.

        if (
            not merchant_id.startswith("M")
            or not merchant_id[1:].isdigit()
            or len(merchant_id) < 6
        ):

            raise ValueError(
                f"Invalid merchant ID format: {merchant_id}"
            )

        # Business domain validation.

        for field, allowed_values in VALID_FIELD_VALUES.items():

            if merchant[field] not in allowed_values:

                raise ValueError(
                    f"Invalid {field} in {merchant_id}: "
                    f"{merchant[field]}"
                )

        # City-state relationship validation.

        city = merchant["city"]

        actual_state = merchant["state"]

        expected_state = CITY_STATE_MAPPING.get(city)

        if expected_state is None:

            raise ValueError(
                f"Unrecognized city {city} "
                f"in merchant {merchant_id}"
            )

        if actual_state != expected_state:

            raise ValueError(
                f"Invalid state for {merchant_id}: "
                f"city={city}, "
                f"expected={expected_state}, "
                f"actual={actual_state}"
            )

        # Onboarding date validation.

        onboarding_date = merchant["onboarding_date"]

        parsed_date = date.fromisoformat(
            onboarding_date
        )

        if parsed_date.isoformat() != onboarding_date:

            raise ValueError(
                f"Invalid date format in {merchant_id}: "
                f"{onboarding_date}"
            )

        if not (
            MIN_ONBOARDING_DATE
            <= parsed_date
            <= SIMULATION_DATE
        ):

            raise ValueError(
                f"Onboarding date outside simulation range "
                f"for merchant {merchant_id}: "
                f"{onboarding_date}"
            )

    logger.info("Schema validation passed")

    logger.info("Mandatory field validation passed")

    logger.info("Merchant ID validation passed")

    logger.info("Business domain validation passed")

    logger.info("City-state validation passed")

    logger.info("Onboarding date validation passed")

    logger.info("All merchant validations passed")


# ============================================================
# 8. WRITE CSV OUTPUT
# ============================================================

def write_csv(
    merchants: list[dict],
    output_path: Path
) -> None:
    """
    Write validated merchant records to a CSV file.

    A temporary file is used to avoid replacing an existing
    valid dataset with a partially written file.

    Args:
        merchants: Validated merchant records.
        output_path: Destination CSV file.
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

            writer.writerows(merchants)

        temporary_path.replace(output_path)

    finally:

        temporary_path.unlink(missing_ok=True)

    logger.info(
        "Successfully wrote %d records to %s",
        len(merchants),
        output_path
    )


# ============================================================
# 9. LOG BUSINESS SUMMARY
# ============================================================

def log_summary(
    merchants: list[dict]
) -> None:
    """Log merchant distributions for business verification."""

    category_counts = Counter(
        merchant["merchant_category"]
        for merchant in merchants
    )

    tier_counts = Counter(
        merchant["merchant_tier"]
        for merchant in merchants
    )

    risk_counts = Counter(
        merchant["risk_segment"]
        for merchant in merchants
    )

    status_counts = Counter(
        merchant["merchant_status"]
        for merchant in merchants
    )

    city_counts = Counter(
        merchant["city"]
        for merchant in merchants
    )

    logger.info(
        "Merchant category distribution: %s",
        dict(category_counts)
    )

    logger.info(
        "Merchant tier distribution: %s",
        dict(tier_counts)
    )

    logger.info(
        "Merchant risk distribution: %s",
        dict(risk_counts)
    )

    logger.info(
        "Merchant status distribution: %s",
        dict(status_counts)
    )

    logger.info(
        "Merchant city distribution: %s",
        dict(city_counts)
    )


# ============================================================
# 10. MAIN EXECUTION
# ============================================================

def main() -> None:
    """Execute the merchant generation workflow."""

    logger.info("Starting SwiftPay merchant generator")

    merchants = generate_merchants(
        NUM_MERCHANTS
    )

    validate_merchants(
        merchants,
        NUM_MERCHANTS
    )

    write_csv(
        merchants,
        OUTPUT_PATH
    )

    log_summary(merchants)

    logger.info(
        "Merchant generation completed successfully"
    )


if __name__ == "__main__":

    try:

        main()

    except (OSError, ValueError, KeyError, TypeError):

        logger.exception(
            "Merchant generation failed"
        )

        raise SystemExit(1)
