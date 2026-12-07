import json

from collections import Counter
from pathlib import Path


def read_records(paths):
    records = Counter()

    for path in paths:
        with path.open(encoding="utf-8") as file:
            for line in file:
                record = json.loads(line)

                canonical = json.dumps(
                    record,
                    sort_keys=True
                )

                records[canonical] += 1

    return records


source = read_records([
    Path("data/generated/raw/transactions.jsonl")
])

ingested = read_records(
    Path(
        "data/generated/verification/transactions"
    ).rglob("*.jsonl")
)

missing = source - ingested
extra = ingested - source

print("Source records:", sum(source.values()))
print("Ingested records:", sum(ingested.values()))
print("Missing records:", sum(missing.values()))
print("Extra records:", sum(extra.values()))

if source == ingested:
    print("PASS: All raw records match exactly.")
else:
    raise SystemExit("FAIL: Data reconciliation failed.")