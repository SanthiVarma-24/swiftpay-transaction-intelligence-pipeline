"""Execute parameterized SQL files in Amazon Athena."""

import argparse
import logging
import time
from pathlib import Path

import boto3
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "aws.yaml"


def load_config():
    """Load AWS resource configuration."""

    with CONFIG_PATH.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_statements(sql_path, bucket_name):
    """Read SQL and substitute the configured S3 bucket."""

    sql = sql_path.read_text(encoding="utf-8")

    sql = sql.replace("${BUCKET_NAME}", bucket_name)

    # Remove standalone SQL comment lines
    sql = "\n".join(
        line for line in sql.splitlines()
        if not line.strip().startswith("--")
    )

    return [
        statement.strip()
        for statement in sql.split(";")
        if statement.strip()
    ]


def execute_query(client, statement, database, workgroup):
    """Submit an Athena query and wait for completion."""

    response = client.start_query_execution(
        QueryString=statement,
        QueryExecutionContext={
            "Database": database,
            "Catalog": "AwsDataCatalog"
        },
        WorkGroup=workgroup
    )

    query_id = response["QueryExecutionId"]

    logger.info("Query submitted: %s", query_id)

    while True:

        response = client.get_query_execution(
            QueryExecutionId=query_id
        )

        execution = response["QueryExecution"]

        status = execution["Status"]["State"]

        if status == "SUCCEEDED":

            scanned_bytes = execution.get(
                "Statistics", {}
            ).get("DataScannedInBytes", 0)

            logger.info(
                "Query succeeded. Bytes scanned: %s",
                scanned_bytes
            )

            return query_id

        if status in ("FAILED", "CANCELLED"):

            reason = execution["Status"].get(
                "StateChangeReason",
                "Unknown error"
            )

            raise RuntimeError(
                f"Query {query_id}: {status}: {reason}"
            )

        time.sleep(2)

def display_results(client, query_id):
    """Display the first 25 rows of Athena query results."""

    response = client.get_query_results(
        QueryExecutionId=query_id,
        MaxResults=26
    )

    rows = response["ResultSet"]["Rows"]

    print("\n" + "-" * 80)

    for row in rows:

        values = [
            column.get("VarCharValue", "NULL")
            for column in row["Data"]
        ]

        print(" | ".join(values))

    print("-" * 80 + "\n")

    if response.get("NextToken"):

        logger.info(
            "Additional rows are available in Athena"
        )

def main():
    """Execute all SQL statements sequentially."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "sql_file",
        help="Path to the SQL file"
    )

    args = parser.parse_args()

    config = load_config()

    client = boto3.client(
        "athena",
        region_name=config["aws"]["region"]
    )

    bucket_name = config["s3"]["bucket_name"]
    database = config["glue"]["database_name"]
    workgroup = config["athena"]["workgroup_name"]

    statements = load_statements(
        Path(args.sql_file),
        bucket_name
    )

    if not statements:
        raise ValueError("No SQL statements found")

    for index, statement in enumerate(statements, start=1):

        logger.info(
            "Executing statement %s of %s",
            index,
            len(statements)
        )

        query_id = execute_query(
            client,
            statement,
            database,
            workgroup
        )

        if statement.upper().startswith(("SELECT", "WITH")):

            display_results(client, query_id)

    logger.info(
        "All %s SQL statements completed successfully",
        len(statements)
    )


if __name__ == "__main__":

    try:
        main()

    except Exception:

        logger.exception("Athena SQL execution failed")

        raise SystemExit(1)