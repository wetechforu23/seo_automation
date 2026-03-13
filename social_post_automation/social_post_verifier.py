"""
CLI verifier for local files.
"""
import argparse
import sys
from pathlib import Path

from database_client import DatabaseClient
from db_config import DatabaseConfig
from verifier_core import (
    DEFAULT_CONTACT_CROP_START,
    CustomerLocation,
    CustomerProfile,
    VerificationOutcome,
    load_customers,
    verify_input,
)


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CUSTOMERS_FILE = BASE_DIR / "customers.sample.json"


def format_outcome(file_path: Path, outcome: VerificationOutcome, show_text: bool) -> None:
    print("=" * 72)
    print(f"File: {file_path}")
    print(f"Customer: {outcome.customer.name if outcome.customer else 'Unknown'}")
    print(f"Result: {outcome.overall_status}")
    print(f"Confidence: {outcome.confidence_score}%")
    print("-" * 72)
    print(f"Business name: {'OK' if outcome.business_name_ok else 'Mismatch'}")
    print(f"Business type: {'OK' if outcome.business_type_ok else 'Mismatch'}")
    print(f"Website: {'OK' if outcome.website_ok else 'Mismatch'}")
    print(
        f"Services: {'OK' if outcome.services_ok else 'Mismatch'} "
        f"(matched {len(outcome.matched_services)}/{len(outcome.matched_services) + len(outcome.missing_services)})"
    )
    print(
        f"Target keywords: {'OK' if outcome.keywords_ok else 'Mismatch'} "
        f"(matched {len(outcome.matched_keywords)}/{len(outcome.matched_keywords) + len(outcome.missing_keywords)})"
    )
    print(f"Locations: {'OK' if outcome.locations_ok else 'Mismatch'}")
    print(f"Phones: {'OK' if outcome.phones_ok else 'Mismatch'}")
    print(f"Addresses: {'OK' if outcome.addresses_ok else 'Mismatch'}")
    if outcome.detected_websites:
        print(f"Detected websites: {', '.join(outcome.detected_websites)}")
    if outcome.detected_phones:
        print(f"Detected phones: {', '.join(outcome.detected_phones)}")
    if outcome.notes:
        print(f"Notes: {'; '.join(outcome.notes)}")
    if show_text:
        print("-" * 72)
        print("Extracted text:")
        print(outcome.full_text.strip() or "[no text extracted]")
    print("=" * 72)


def load_customer_source(customers_file: Path, use_database: bool) -> dict:
    if use_database:
        return DatabaseClient().load_customers()
    if not customers_file.exists():
        raise FileNotFoundError(f"Customer file not found: {customers_file}")
    return load_customers(customers_file)


def choose_customer_interactively(customers: dict, allow_new: bool = False):
    customer_names = sorted(customers)
    if not customer_names:
        return None

    print("Select customer:")
    option_offset = 0
    if allow_new:
        print("1. Add new customer")
        option_offset = 1
    for index, customer_name in enumerate(customer_names, start=1 + option_offset):
        print(f"{index}. {customer_name}")
    print("Type 'all' to use all customers")

    while True:
        choice = input("Enter customer number or 'all': ").strip()
        if not choice:
            return None
        if choice.lower() == "all":
            return "all"
        if not choice.isdigit():
            print("Enter a valid number.")
            continue
        selected_index = int(choice)
        if allow_new and selected_index == 1:
            return "new"
        adjusted_index = selected_index - 1 - option_offset
        if 0 <= adjusted_index < len(customer_names):
            return customers[customer_names[adjusted_index]]
        print("Number out of range.")


def prompt_list(prompt_text: str) -> list:
    raw = input(prompt_text).strip()
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def prompt_new_customer(customer_name: str) -> CustomerProfile:
    print(f"Customer '{customer_name}' not found. Enter details to create it.")
    aliases = prompt_list("Aliases (comma-separated): ")
    business_type = input("Business type: ").strip() or None
    websites = prompt_list("Websites (comma-separated, no www needed): ")
    services = prompt_list("Services (comma-separated): ")
    target_keywords = prompt_list("Target keywords (comma-separated): ")

    locations = []
    while True:
        location_name = input("Location name (leave blank to stop): ").strip()
        if not location_name:
            break
        phone = input("Phone in E164 format (example +19728072880): ").strip() or None
        address = input("Full address line: ").strip() or None
        locations.append(CustomerLocation(name=location_name, phone=phone, address=address))

    return CustomerProfile(
        name=customer_name,
        aliases=aliases,
        business_type=business_type,
        websites=websites,
        services=services,
        target_keywords=target_keywords,
        locations=locations,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify social media post drafts against customer profile data."
    )
    parser.add_argument("inputs", nargs="*", help="Files to verify.")
    parser.add_argument("--customer", help="Customer name to verify against.")
    parser.add_argument("--customers-file", default=DEFAULT_CUSTOMERS_FILE)
    parser.add_argument(
        "--customer-source",
        choices=["db", "json"],
        default="db",
        help="Load customers from Heroku database or local JSON file.",
    )
    parser.add_argument("--show-db-config", action="store_true")
    parser.add_argument("--contact-crop-start", type=float, default=DEFAULT_CONTACT_CROP_START)
    parser.add_argument("--list-customers", action="store_true")
    parser.add_argument("--show-text", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.show_db_config:
        config = DatabaseConfig.from_env()
        print(f"database_url_set={bool(config.database_url)}")
        print(f"host={config.host or ''}")
        print(f"port={config.port or ''}")
        print(f"database={config.database or ''}")
        print(f"user={config.user or ''}")
        print(f"sslmode={config.sslmode or ''}")
        print(f"schema={config.schema}")
        print(f"customers_table={config.customers_table}")
        print(f"customer_locations_table={config.customer_locations_table}")
        print(f"posts_table={config.posts_table}")
        print(f"verification_results_table={config.verification_results_table}")
        return 0

    customers_file = Path(args.customers_file)
    try:
        customers = load_customer_source(customers_file, use_database=args.customer_source == "db")
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.list_customers:
        for customer_name in sorted(customers):
            print(customer_name)
        return 0

    if not args.inputs:
        print("No input files provided.", file=sys.stderr)
        return 1

    requested_customer = None
    db_client = DatabaseClient() if args.customer_source == "db" else None
    if args.customer:
        requested_customer = customers.get(args.customer)
        if requested_customer is None:
            if args.customer_source != "db":
                print(f"Customer not found: {args.customer}", file=sys.stderr)
                return 1
            create_choice = input(f"Customer '{args.customer}' not found. Create it now? (y/n): ").strip().lower()
            if create_choice != "y":
                return 1
            requested_customer = prompt_new_customer(args.customer)
            requested_customer = db_client.upsert_customer(requested_customer)
            customers[requested_customer.name] = requested_customer
    elif len(customers) > 1:
        selection = choose_customer_interactively(customers, allow_new=args.customer_source == "db")
        if selection is None:
            print("Customer selection cancelled.", file=sys.stderr)
            return 1
        if selection == "all":
            requested_customer = None
        elif selection == "new":
            customer_name = input("Enter new customer name: ").strip()
            if not customer_name:
                print("Customer name is required.", file=sys.stderr)
                return 1
            requested_customer = prompt_new_customer(customer_name)
            requested_customer = db_client.upsert_customer(requested_customer)
            customers[requested_customer.name] = requested_customer
        else:
            requested_customer = selection

    success = True
    for raw_input in args.inputs:
        file_path = Path(raw_input)
        if not file_path.exists():
            print(f"Input file not found: {file_path}", file=sys.stderr)
            success = False
            continue
        try:
            outcome = verify_input(
                file_path,
                customers,
                requested_customer=requested_customer,
                contact_crop_start=args.contact_crop_start,
            )
            format_outcome(file_path, outcome, args.show_text)
            if outcome.overall_status != "PASS":
                success = False
        except Exception as exc:
            print("=" * 72)
            print(f"File: {file_path}")
            print("Result: FAIL")
            print("-" * 72)
            print(f"Error: {exc}")
            print("=" * 72)
            success = False

    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
