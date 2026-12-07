"""SwiftPay Kinesis transaction ingestion and risk screening."""

import base64
import hashlib
import json
import logging
import math
import os

from datetime import datetime, timezone
from decimal import Decimal

import boto3

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# AWS clients initialized outside the handler for reuse
s3_client = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
sqs_client = boto3.client("sqs")

# Environment variables
BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_NAME = os.environ["TABLE_NAME"]
QUEUE_URL = os.environ["QUEUE_URL"]

risk_table = dynamodb.Table(TABLE_NAME)


def decode_records(event):
    """Decode Kinesis records into Python dictionaries."""

    transactions = []

    for record in event["Records"]:
        encoded_data = record["kinesis"]["data"]
        decoded_data = base64.b64decode(encoded_data)
        json_string = decoded_data.decode("utf-8")
        transaction = json.loads(json_string)

        transactions.append(transaction)

    return transactions


def write_to_s3(event, transactions):
    """Persist raw transactions using a deterministic batch key."""

    record_ids = [
        record["eventID"]
        for record in event["Records"]
    ]

    batch_id = hashlib.sha256(
        "|".join(record_ids).encode("utf-8")
    ).hexdigest()

    # Stable ingestion date based on Kinesis arrival timestamp
    arrival_timestamp = event["Records"][0]["kinesis"][
        "approximateArrivalTimestamp"
    ]

    ingestion_date = datetime.fromtimestamp(
        arrival_timestamp,
        tz=timezone.utc
    ).strftime("%Y-%m-%d")

    object_key = (
        f"bronze/transactions/"
        f"ingestion_date={ingestion_date}/"
        f"batch_{batch_id}.jsonl"
    )

    body = "\n".join(
        json.dumps(transaction, ensure_ascii=False)
        for transaction in transactions
    ) + "\n"

    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key=object_key,
        Body=body.encode("utf-8"),
        ContentType="application/x-ndjson"
    )

    logger.info(
        "Persisted %s raw transactions to %s",
        len(transactions),
        object_key
    )

    return object_key


def validate_transaction(transaction):
    """Validate fields required for risk screening."""

    merchant_id = transaction.get("merchant_id")
    terminal_id = transaction.get("terminal_id")
    event_id = transaction.get("event_id")
    amount = transaction.get("transaction_amount")

    if not all(
        isinstance(value, str) and value.strip()
        for value in [merchant_id, terminal_id, event_id]
    ):
        return False

    if type(amount) not in (int, float):
        return False

    if not math.isfinite(amount) or amount <= 0:
        return False

    return True


def get_merchant_risk_config(merchant_id):
    """Retrieve merchant-specific risk rules from DynamoDB."""

    response = risk_table.get_item(
        Key={"merchant_id": merchant_id}
    )

    return response.get("Item")


def send_risk_review_message(transaction, risk_config):
    """Send a suspicious transaction to the SQS review queue."""

    message = {
        "event_id": transaction["event_id"],
        "transaction_id": transaction["transaction_id"],
        "merchant_id": transaction["merchant_id"],
        "transaction_amount": transaction["transaction_amount"],
        "risk_segment": risk_config["risk_segment"],
        "alert_threshold": int(risk_config["alert_threshold"]),
        "review_reason": "merchant_amount_threshold_exceeded"
    }

    sqs_client.send_message(
        QueueUrl=QUEUE_URL,
        MessageBody=json.dumps(message)
    )


def lambda_handler(event, context):
    """Orchestrate raw ingestion and merchant risk screening."""

    try:
        transactions = decode_records(event)

        if not transactions:
            return {"processed": 0}

        # Persist all raw records before applying risk screening
        object_key = write_to_s3(event, transactions)

        risk_cache = {}

        invalid_count = 0
        missing_config_count = 0
        review_count = 0
        screened_count = 0

        for transaction in transactions:

            if not validate_transaction(transaction):
                invalid_count += 1
                continue

            merchant_id = transaction["merchant_id"]

            # Avoid repeated DynamoDB calls within the same batch
            if merchant_id not in risk_cache:
                risk_cache[merchant_id] = (
                    get_merchant_risk_config(merchant_id)
                )

            risk_config = risk_cache[merchant_id]

            if not risk_config:
                missing_config_count += 1
                continue

            if not risk_config.get("review_enabled", False):
                continue

            amount = Decimal(
                str(transaction["transaction_amount"])
            )

            threshold = risk_config["alert_threshold"]

            screened_count += 1

            if amount >= threshold:
                send_risk_review_message(
                    transaction,
                    risk_config
                )

                review_count += 1

        summary = {
            "received": len(transactions),
            "raw_records_written": len(transactions),
            "screened": screened_count,
            "invalid_for_screening": invalid_count,
            "missing_risk_config": missing_config_count,
            "risk_review_messages": review_count,
            "dynamodb_lookups": len(risk_cache),
            "s3_object_key": object_key
        }

        logger.info(
            "Ingestion summary: %s",
            json.dumps(summary)
        )

        return summary

    except Exception:
        logger.exception("Transaction ingestion failed")
        raise