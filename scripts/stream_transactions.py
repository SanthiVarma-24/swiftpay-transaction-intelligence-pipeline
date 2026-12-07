"""Publish SwiftPay raw transactions to Kinesis Data Streams."""

import argparse
import json
import logging
import time

from pathlib import Path

import boto3
import yaml

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CONFIG_PATH = PROJECT_ROOT / "config" / "aws.yaml"

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "generated"
    / "raw"
    / "transactions.jsonl"
)

MAX_RETRIES = 5


def load_config():
    """Load AWS resource configuration."""

    with CONFIG_PATH.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def read_transactions(start, limit):
    """Read a selected range of raw transactions."""

    count = 0

    with DATA_PATH.open(encoding="utf-8") as file:

        for index, line in enumerate(file):

            if index < start:
                continue

            if limit is not None and count >= limit:
                break

            transaction = json.loads(line)

            yield transaction

            count += 1


def build_record(transaction):
    """Convert a transaction into a Kinesis record."""

    return {
        "Data": json.dumps(
            transaction,
            ensure_ascii=False
        ).encode("utf-8"),

        "PartitionKey": transaction["transaction_id"]
    }


def publish_batch(client, stream_name, records):
    """Publish a batch and retry explicitly failed records."""

    pending_records = records
    successful_count = 0

    for attempt in range(MAX_RETRIES + 1):

        response = client.put_records(
            StreamName=stream_name,
            Records=pending_records
        )

        failed_records = []

        for record, result in zip(
            pending_records,
            response["Records"]
        ):

            if "ErrorCode" in result:
                failed_records.append(record)
            else:
                successful_count += 1

        if not failed_records:
            return successful_count

        logger.warning(
            "Attempt %s: %s records failed",
            attempt + 1,
            len(failed_records)
        )

        pending_records = failed_records

        if attempt < MAX_RETRIES:
            time.sleep(2 ** attempt)

    raise RuntimeError(
        f"{len(pending_records)} records failed "
        f"after retries. "
        f"{successful_count} records succeeded "
        f"within this batch."
    )


def stream_transactions(start, limit):
    """Read and publish transactions in controlled batches."""

    config = load_config()

    region = config["aws"]["region"]

    stream_name = config["kinesis"]["stream_name"]

    batch_size = config["kinesis"]["producer_batch_size"]

    if not 1 <= batch_size <= 500:
        raise ValueError("Invalid Kinesis batch size")

    client = boto3.client(
        "kinesis",
        region_name=region
    )

    batch = []
    total_published = 0

    for transaction in read_transactions(start, limit):

        batch.append(build_record(transaction))

        if len(batch) >= batch_size:

            total_published += publish_batch(
                client,
                stream_name,
                batch
            )

            logger.info(
                "Total records published: %s",
                total_published
            )

            batch = []

            # Control throughput for our single shard
            time.sleep(0.5)

    # Publish the final incomplete batch
    if batch:

        total_published += publish_batch(
            client,
            stream_name,
            batch
        )

    logger.info(
        "Streaming completed. Start=%s, Published=%s",
        start,
        total_published
    )


def main():

    parser = argparse.ArgumentParser(
        description="SwiftPay Kinesis transaction producer"
    )

    parser.add_argument(
        "--start",
        type=int,
        default=0
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    args = parser.parse_args()

    try:

        if args.start < 0:
            raise ValueError("Start must be non-negative")

        if args.limit is not None and args.limit <= 0:
            raise ValueError("Limit must be positive")

        stream_transactions(args.start, args.limit)

    except Exception:
        logger.exception("Streaming failed")
        raise SystemExit(1)


if __name__ == "__main__":
    main()