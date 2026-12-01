import random
from faker import Faker
import csv
from datetime import date
from pathlib import Path

script_path = Path(__file__).resolve()
project_root = Path(__file__).resolve().parent.parent
output_dir = project_root / "data" / "generated"
output_dir.mkdir(parents=True, exist_ok=True)


print(output_dir)

fake = Faker("en_IN")

random.seed(42)
fake.seed_instance(42)
SIMULATION_DATE = date(2026, 11, 1)


merchant_category = ["grocery", "pharmacy", "fuel", "e-commerce", "travel", "healthcare"]
merchant_tier = ["enterprise", "mid-market", "long-tail"]
settlement_account_type = ["current", "nodal", "escrow"]
risk_segment = ["low", "medium", "high"]
merchant_status = ["active", "paused", "terminated"]
city_state_mapping = {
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

def generate_merchants(num_merchants):
    merchant_ids = [f"M{i:05d}" for i in range(1, num_merchants + 1)]
    merchants = []
    for merchant_id in merchant_ids:
        city = random.choice(list(city_state_mapping.keys()))
        merchant = {
            "merchant_id": merchant_id,
            "merchant_name": fake.company(),
            "merchant_category": random.choice(merchant_category),
            "merchant_tier": random.choices(merchant_tier, weights=[10, 30, 60], k=1)[0],
            "onboarding_date": fake.date_between(start_date=date(2021, 1, 1), end_date=SIMULATION_DATE).isoformat(),
            "settlement_account_type": random.choice(settlement_account_type),
            "risk_segment": random.choices(risk_segment, weights=[70, 25, 5], k=1)[0],
            "city": city,
            "state": city_state_mapping[city],
            "merchant_status": random.choices(merchant_status, weights=[90, 7, 3], k=1)[0]
        }

        merchants.append(merchant)
    return merchants

num_merchants = 5
merchant_list = generate_merchants(num_merchants)
#print(merchant_list)
#print(len(merchant_list))

fieldnames = list(merchant_list[0].keys())
print(fieldnames)

merchantid_list = [merchant["merchant_id"] for merchant in merchant_list]
unique_merchant_ids = set(merchantid_list)
print(merchantid_list)
print(unique_merchant_ids)

if len(merchantid_list) == len(unique_merchant_ids):
    print("Merchant ID uniqueness validation passed")
else:
    raise ValueError("Duplicate merchant IDs detected")

if len(merchant_list) == num_merchants:
    print("Record count validation passed")
else:
    raise ValueError("Count not matched")

required_fields_list = ["merchant_id", "merchant_name", "merchant_category", "merchant_tier", "onboarding_date", "settlement_account_type", "risk_segment", "city", "state", "merchant_status"]
required_fields = set(required_fields_list)

for merchant in merchant_list:
    actual_keys = set(merchant.keys())
    missing_fields = required_fields - actual_keys
    if missing_fields:
        raise ValueError(f"Missing fields {missing_fields} in merchant {merchant['merchant_id']}")

for merchant in merchant_list:
    for key, value in merchant.items():
        if (value is None) or value.strip() == "":
            print(key, repr(value))
            raise ValueError(f"Invalid value for {key} in merchant {merchant['merchant_id']}") 

for merchant in merchant_list:
    city = merchant["city"]
    actual_state = merchant["state"]
    expected_state = city_state_mapping.get(city)
    
    if expected_state is None:
        raise ValueError(f"Unrecognized city {city} in {merchant["merchant_id"]}")
    
    if actual_state != expected_state:
        raise ValueError(f"Invalid state for {merchant["merchant_id"]}: city={city}, expected={expected_state}, actual={actual_state}")

for merchant in merchant_list:
    onboarding_date = merchant["onboarding_date"]
    parsed_date = date.fromisoformat(onboarding_date)
    
    if parsed_date.isoformat() != onboarding_date:
        raise ValueError(f"Invalid date format: {onboarding_date}")

    if parsed_date > SIMULATION_DATE:
        raise ValueError(
        f"Invalid onboarding date {parsed_date} "
        f"for merchant {merchant['merchant_id']}"
    )

print("Date validation passed")
print("City-state validation passed")


output_file = output_dir / "merchants.csv"

with open(output_file, mode="w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(merchant_list)

print(f"CSV generated successfully: {output_file}")