"""
Load merchant-specific risk configurations into DynamoDB.

The script reads merchant master data, assigns transaction
alert thresholds based on risk segments, and performs
repeatable batch writes to DynamoDB.
"""

import csv
import logging
from collections import Counter
from pathlib import Path

import boto3
import yaml
from botocore.exceptions import BotoCoreError, ClientError


# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent

CONFIG_PATH = PROJECT_ROOT / "config" / "aws.yaml"

MERCHANT_PATH = (
    PROJECT_ROOT / "data" / "generated" / "raw" / "merchants.csv"
)


# Load AWS configuration
with CONFIG_PATH.open("r", encoding="utf-8") as file:
    config = yaml.safe_load(file)

REGION = config["aws"]["region"]
TABLE_NAME = config["dynamodb"]["table_name"]
RISK_THRESHOLDS = config["dynamodb"]["risk_thresholds"]


def read_merchants(file_path: Path) -> list[dict]:
    """Read merchant master records from CSV."""

    with file_path.open("r", encoding="utf-8", newline="") as file:
        merchants = list(csv.DictReader(file))

    if not merchants:
        raise ValueError("Merchant master file is empty")

    logger.info("Read %d merchant records", len(merchants))

    return merchants


def build_risk_config(merchant: dict) -> dict:
    """Build an operational risk configuration for one merchant."""

    segment = merchant["risk_segment"]
    threshold = RISK_THRESHOLDS[segment]

    risk_dict = {
        "merchant_id": merchant["merchant_id"],
        "risk_segment": segment,
        "alert_threshold": threshold,
        "review_enabled": True
    }

    return risk_dict


def validate_risk_configs(risk_configs: list[dict]) -> None:
    """Validate configurations before writing to DynamoDB."""

    merchant_ids = [
        item["merchant_id"] for item in risk_configs
    ]

    if len(merchant_ids) != len(set(merchant_ids)):
        raise ValueError("Duplicate merchant IDs detected")

    for item in risk_configs:

        if not item["merchant_id"].strip():
            raise ValueError("Empty merchant ID detected")

        threshold = item["alert_threshold"]

        if type(threshold) is not int or threshold <= 0:
            raise ValueError(
                f"Invalid threshold for {item['merchant_id']}"
            )

    logger.info("Risk configuration validation passed")


def load_to_dynamodb(risk_configs: list[dict]) -> None:
    """Write merchant configurations using DynamoDB batch writes."""

    dynamodb = boto3.resource(
        "dynamodb",
        region_name=REGION
    )

    table = dynamodb.Table(TABLE_NAME)

    with table.batch_writer(
        overwrite_by_pkeys=["merchant_id"]
    ) as batch:

        for item in risk_configs:
            batch.put_item(Item=item)

    logger.info(
        "Successfully loaded %d configurations into %s",
        len(risk_configs),
        TABLE_NAME
    )


def log_summary(risk_configs: list[dict]) -> None:
    """Log merchant distribution by risk segment."""

    distribution = Counter(
        item["risk_segment"] for item in risk_configs
    )

    for segment, count in distribution.items():
        logger.info(
            "Risk segment: %s | Merchants: %d | Threshold: %d INR",
            segment,
            count,
            RISK_THRESHOLDS[segment]
        )


def main() -> None:
    """Execute the merchant risk configuration loading pipeline."""

    try:

        merchants = read_merchants(MERCHANT_PATH)

        risk_configs = [
            build_risk_config(merchant)
            for merchant in merchants
        ]

        validate_risk_configs(risk_configs)

        load_to_dynamodb(risk_configs)

        log_summary(risk_configs)

        logger.info("DynamoDB loading completed successfully")

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ClientError,
        BotoCoreError
    ):
        logger.exception("DynamoDB loading failed")
        raise SystemExit(1)


if __name__ == "__main__":
    main()