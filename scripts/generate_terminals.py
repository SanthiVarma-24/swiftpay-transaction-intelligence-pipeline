import csv
import random
from pathlib import Path
from datetime import date
from faker import Faker

fake = Faker("en_IN")

random.seed(42)
fake.seed_instance(42)
SIMULATION_DATE = date(2026, 11, 1)

# Read merchant master CSV
project_root = Path(__file__).resolve().parent.parent
source_path = project_root / "data" / "generated" / "merchants.csv"
output_path = project_root / "data" / "generated"

with open(source_path, mode="r", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    merchant_list = list(reader)

# Terminal type and operating system mapping
terminal_os_mapping = {
    "static_qr": ["not_applicable"],
    "soundbox": ["embedded_linux", "firmware"],
    "pos_machine": ["android", "linux"],
    "payment_gateway": ["linux", "windows"],
    "mobile_sdk": ["android", "ios"]
}

# Merchant category and location mapping
category_location_mapping = {
    "grocery": ["store", "warehouse"],
    "pharmacy": ["store", "warehouse"],
    "fuel": ["fuel_station"],
    "e-commerce": ["online", "warehouse"],
    "travel": ["store", "online"],
    "healthcare": ["clinic", "online"]
}

# Physical and online terminal types
terminal_types = ["static_qr", "soundbox", "pos_machine"]
online_type = ["payment_gateway", "mobile_sdk"]

# Location and compatible terminal mapping
location_terminal_mapping = {
    "store": terminal_types,
    "warehouse": terminal_types,
    "clinic": terminal_types,
    "fuel_station": terminal_types,
    "online": online_type
}

terminal_status = ["active", "inactive", "faulty"]


# Generate terminal master records
def generate_terminals(merchant_list):
    terminals = []
    terminal_counter = 1

    for merchant in merchant_list:
        merchant_id = merchant["merchant_id"]
        num_terminals = random.randint(1, 5)

        onboarding_date = merchant["onboarding_date"]
        parsed_date = date.fromisoformat(onboarding_date)
        category = merchant["merchant_category"]

        for i in range(num_terminals):
            terminal_id = f"T{terminal_counter:05d}"
            terminal_counter += 1

            print(
                f"Merchant: {merchant_id}, "
                f"Start date: {parsed_date}, "
                f"End date: {SIMULATION_DATE}"
            )

            install_date = fake.date_between(
                    start_date=parsed_date,
                    end_date=SIMULATION_DATE
                ).isoformat()

            # Select location based on merchant category
            selected_location = random.choice(
                category_location_mapping[category]
            )

            # Select terminal based on location
            selected_terminal = random.choice(
                location_terminal_mapping[selected_location]
            )

            # Select OS based on terminal type
            device_os = random.choice(
                terminal_os_mapping[selected_terminal]
            )

            terminal = {
                "terminal_id": terminal_id,
                "merchant_id": merchant_id,
                "terminal_type": selected_terminal,
                "device_os": device_os,
                "install_date": install_date,
                "location_type": selected_location,
                "terminal_status": random.choices(
                    terminal_status,
                    weights=[90, 7, 3],
                    k=1
                )[0]
            }

            terminals.append(terminal)

    return terminals


terminal_list = generate_terminals(merchant_list)

#print(terminal_list[:3])
print(f"Total terminals: {len(terminal_list)}")

def validate_terminals(terminal_list, merchant_list):

    required_fields = {
        "terminal_id",
        "merchant_id",
        "terminal_type",
        "device_os",
        "install_date",
        "location_type",
        "terminal_status"
    }

    merchant_lookup = {
        merchant["merchant_id"]: merchant
        for merchant in merchant_list
    }

    terminal_ids = set()

    merchant_terminal_counts = {
        merchant_id: 0
        for merchant_id in merchant_lookup
    }

    for terminal in terminal_list:

        # 1. Required fields validation
        missing_fields = required_fields - set(terminal.keys())

        if missing_fields:
            raise ValueError(f"Missing fields: {missing_fields}")

        terminal_id = terminal["terminal_id"]
        merchant_id = terminal["merchant_id"]

        # 2. Null and empty values validation
        for key, value in terminal.items():
            if value is None or str(value).strip() == "":
                raise ValueError(
                    f"Invalid {key} in terminal {terminal_id}"
                )

        # 3. Terminal ID uniqueness
        if terminal_id in terminal_ids:
            raise ValueError(
                f"Duplicate terminal ID: {terminal_id}"
            )

        terminal_ids.add(terminal_id)

        # 4. Referential integrity
        if merchant_id not in merchant_lookup:
            raise ValueError(
                f"Invalid merchant ID {merchant_id} "
                f"in terminal {terminal_id}"
            )

        merchant = merchant_lookup[merchant_id]

        # Track terminal count per merchant
        merchant_terminal_counts[merchant_id] += 1

        # 5. Installation date validation
        onboarding_date = date.fromisoformat(
            merchant["onboarding_date"]
        )

        install_date = date.fromisoformat(
            terminal["install_date"]
        )

        if not onboarding_date <= install_date <= SIMULATION_DATE:
            raise ValueError(
                f"Invalid installation date in {terminal_id}"
            )

        # 6. Category-location compatibility
        category = merchant["merchant_category"]
        location = terminal["location_type"]

        if location not in category_location_mapping[category]:
            raise ValueError(
                f"Invalid location in {terminal_id}"
            )

        # 7. Location-terminal compatibility
        selected_terminal = terminal["terminal_type"]

        if selected_terminal not in location_terminal_mapping[location]:
            raise ValueError(
                f"Invalid terminal type in {terminal_id}"
            )

        # 8. Terminal-OS compatibility
        device_os = terminal["device_os"]

        if device_os not in terminal_os_mapping[selected_terminal]:
            raise ValueError(
                f"Invalid device OS in {terminal_id}"
            )

        # 9. Terminal status validation
        if terminal["terminal_status"] not in terminal_status:
            raise ValueError(
                f"Invalid terminal status in {terminal_id}"
            )

    # 10. Terminal count per merchant
    for merchant_id, count in merchant_terminal_counts.items():

        if not 1 <= count <= 5:
            raise ValueError(
                f"Invalid terminal count {count} "
                f"for merchant {merchant_id}"
            )

validate_terminals(terminal_list, merchant_list)
print("All terminal validations passed")

output_file = output_path / "terminals.csv"
fieldnames = list(terminal_list[0].keys())

with open(output_file, mode="w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(terminal_list)

print(f"CSV generated successfully: {output_file}")