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

def load_sql_statements(sql_path, bucket_name):
    sql_text = sql_path.read_text(encoding="utf-8")

    sql_text = sql_text.replace(
        "${BUCKET_NAME}", bucket_name
    )

    lines = [
        line for line in sql_text.splitlines()
        if not line.strip().startswith("--")
    ]

    sql_text = "\n".join(lines)

    statements = [
        statement.strip()
        for statement in sql_text.split(";")
        if statement.strip()
    ]

    return statements

def wait_for_completion(client, statement_id):
    while True:
        response = client.describe_statement(
            Id=statement_id
        )

        status = response["Status"]

        if status == "FINISHED":
            logger.info("SQL execution succeeded")
            return response

        elif status in ("FAILED", "ABORTED"):
            raise RuntimeError(
                f"Statement {statement_id}: "
                f"{status}: "
                f"{response.get('Error', 'Unknown error')}"
            )

        time.sleep(2)

def execute_query(client, statement, workgroup, database):

    response = client.execute_statement(
        WorkgroupName=workgroup,
        Database=database,
        Sql=statement
    )

    statement_id = response["Id"]

    logger.info("Query submitted: %s", statement_id)

    result = wait_for_completion(client, statement_id)

    return result

def execute_batch(client, statements, workgroup, database):

    batch_statements = [
        statement for statement in statements
        if statement.strip().upper() not in ("BEGIN", "COMMIT")
    ]

    logger.info(
        "Executing transactional batch of %s statements",
        len(batch_statements)
    )

    response = client.batch_execute_statement(
        WorkgroupName=workgroup,
        Database=database,
        Sqls=batch_statements
    )

    statement_id = response["Id"]

    logger.info("Batch submitted: %s", statement_id)

    result = wait_for_completion(client, statement_id)

    return result

def display_results(client, statement_id):

    response = client.get_statement_result(
        Id=statement_id
    )

    column_names = [
        column["name"]
        for column in response["ColumnMetadata"]
    ]

    print(" | ".join(column_names))
    print("-" * 80)

    for record in response["Records"]:

        values = []

        for field in record:

            if field.get("isNull"):
                values.append("NULL")
            else:
                values.append(
                    str(next(iter(field.values())))
                )

        print(" | ".join(values))

    logger.info(
        "Total result rows: %s",
        response.get("TotalNumRows", 0)
    )

    if response.get("NextToken"):
        logger.warning(
            "Additional result pages are available"
        )

def main():

    parser = argparse.ArgumentParser(
        description="Execute Redshift SQL files"
    )

    parser.add_argument(
        "sql_file",
        help="Path to the SQL file"
    )

    parser.add_argument(
        "--batch",
        action="store_true",
        help="Execute statements as a single transaction"
    )

    args = parser.parse_args()

    config_path = PROJECT_ROOT / "config" / "aws.yaml"

    with config_path.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)

    region = config["aws"]["region"]
    bucket_name = config["s3"]["bucket_name"]

    workgroup = config["redshift"]["workgroup_name"]
    database = config["redshift"]["database_name"]

    sql_path = Path(args.sql_file)

    statements = load_sql_statements(
        sql_path,
        bucket_name
    )

    client = boto3.client(
        "redshift-data",
        region_name=region
    )

    try:

        if not statements:
            raise ValueError("No SQL statements found")

        if args.batch:

            execute_batch(
                client,
                statements,
                workgroup,
                database
            )

        else:

            for index, statement in enumerate(
                statements, start=1
            ):

                logger.info(
                    "Executing statement %s of %s",
                    index,
                    len(statements)
                )

                result = execute_query(
                    client,
                    statement,
                    workgroup,
                    database
                )

                if result.get("HasResultSet"):
                    display_results(
                        client,
                        result["Id"]
                    )

        logger.info(
            "All SQL statements completed successfully"
        )

    except Exception:
        logger.exception("Redshift SQL execution failed")
        raise SystemExit(1)


if __name__ == "__main__":
    main()