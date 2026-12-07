"""Process SwiftPay risk review messages and publish aggregated alerts."""

import json
import logging
import os

from collections import Counter

import boto3

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

sns_client = boto3.client("sns")

TOPIC_ARN = os.environ["TOPIC_ARN"]


def parse_message(record):
    """Extract transaction information from an SQS message."""

    return json.loads(record["body"])


def publish_alert(high_risk_transactions):
    """Publish one aggregated alert for high-risk merchants."""

    total_amount = sum(
        transaction["transaction_amount"]
        for transaction in high_risk_transactions
    )

    merchant_count = len({
        transaction["merchant_id"]
        for transaction in high_risk_transactions
    })

    message = (
        "SwiftPay High-Risk Transaction Alert\n\n"
        f"Review candidates: {len(high_risk_transactions)}\n"
        f"Unique merchants: {merchant_count}\n"
        f"Total transaction amount: INR {total_amount:,.2f}\n\n"
        "These transactions require further investigation.\n"
        "They are not confirmed fraudulent transactions.\n\n"
        "Sample review candidates:\n"
    )

    # Limit email detail while retaining the full batch summary
    for transaction in high_risk_transactions[:10]:

        message += (
            f"\nTransaction: {transaction['transaction_id']}"
            f"\nMerchant: {transaction['merchant_id']}"
            f"\nAmount: INR {transaction['transaction_amount']:,.2f}"
            f"\nThreshold: INR {transaction['alert_threshold']:,.2f}\n"
        )

    response = sns_client.publish(
        TopicArn=TOPIC_ARN,
        Subject="SwiftPay - High Risk Transaction Review",
        Message=message
    )

    logger.info(
        "SNS notification published. MessageId=%s",
        response["MessageId"]
    )


def lambda_handler(event, context):
    """Process SQS messages and aggregate high-risk alerts."""

    try:

        risk_counts = Counter()

        high_risk_transactions = []

        processed_count = 0

        for record in event["Records"]:

            transaction = parse_message(record)

            risk_segment = transaction["risk_segment"]

            risk_counts[risk_segment] += 1

            logger.info(
                "Review candidate: %s",
                json.dumps(transaction)
            )

            if risk_segment == "high":

                high_risk_transactions.append(transaction)

            processed_count += 1

        notification_sent = False

        if high_risk_transactions:

            publish_alert(high_risk_transactions)

            notification_sent = True

        summary = {
            "processed_messages": processed_count,
            "risk_distribution": dict(risk_counts),
            "high_risk_candidates": len(high_risk_transactions),
            "notification_sent": notification_sent
        }

        logger.info(
            "Risk review summary: %s",
            json.dumps(summary)
        )

        return summary

    except Exception:

        logger.exception("Risk review processing failed")

        raise