"""
Pull JPG posts from OneDrive, compare against customer data in Heroku Postgres,
store QC results, and move files to the next OneDrive folder.
"""
import tempfile
from pathlib import Path

from customer_folder_workflow import ensure_customer_folders
from database_client import DatabaseClient
from db_config import OneDriveConfig
from onedrive_client import OneDriveClient
from report_utils import build_fail_report_pdf, build_meaningful_filename, slugify
from social_post_verifier import choose_customer_interactively, prompt_new_customer
from verifier_core import VerificationOutcome, verify_input


def choose_destination_folder(outcome, approved_folder_id: str, failed_folder_id: str) -> tuple[str, str]:
    if outcome.overall_status == "PASS":
        return "approved", approved_folder_id
    return "failed", failed_folder_id


def build_error_outcome(customer, error_message: str) -> VerificationOutcome:
    return VerificationOutcome(
        customer=customer,
        overall_status="FAIL",
        confidence_score=0.0,
        full_text="",
        contact_text="",
        detected_websites=[],
        detected_phones=[],
        business_name_ok=False,
        business_type_ok=False,
        website_ok=False,
        services_ok=False,
        keywords_ok=False,
        locations_ok=False,
        phones_ok=False,
        addresses_ok=False,
        matched_services=[],
        missing_services=customer.services if customer else [],
        matched_keywords=[],
        missing_keywords=customer.target_keywords if customer else [],
        notes=[error_message],
        suggestions=["Install missing OCR dependencies or review the image quality and rerun QC."],
        failure_reason=error_message,
        error_message=error_message,
    )


def main() -> int:
    database_client = DatabaseClient()
    customers = database_client.load_customers()
    if not customers:
        print("No active customers found in the database.")
        return 1

    onedrive_client = OneDriveClient(OneDriveConfig.from_env())
    selection = choose_customer_interactively(customers, allow_new=True)
    if selection is None:
        print("Customer selection cancelled.")
        return 1
    if selection == "all":
        selected_customers = [customers[name] for name in sorted(customers)]
    elif selection == "new":
        customer_name = input("Enter new customer name: ").strip()
        if not customer_name:
            print("Customer name is required.")
            return 1
        new_customer = prompt_new_customer(customer_name)
        new_customer = database_client.upsert_customer(new_customer)
        customers[new_customer.name] = new_customer
        selected_customers = [new_customer]
    else:
        selected_customers = [selection]
    selected_customer_name = None if len(selected_customers) != 1 else selected_customers[0].name
    run_id = database_client.create_processing_run("onedrive", selected_customer_name)

    with tempfile.TemporaryDirectory(prefix="social-post-qc-") as temp_dir:
        temp_root = Path(temp_dir)
        processed_count = 0
        passed_count = 0
        failed_count = 0
        for customer in selected_customers:
            folder_ids = ensure_customer_folders(onedrive_client, customer, onedrive_client.config)
            items = onedrive_client.list_jpg_files(folder_ids["pending_folder_id"])
            if not items:
                continue

            for item in items:
                local_path = temp_root / item.name
                try:
                    onedrive_client.download_file(item, local_path)
                    outcome = verify_input(local_path, customers, requested_customer=customer)
                except Exception as exc:
                    outcome = build_error_outcome(customer, str(exc))

                post_id = database_client.insert_post(
                    run_id=run_id,
                    customer_id=customer.database_id,
                    source_name="onedrive",
                    source_path=item.parent_path,
                    source_web_url=item.web_url,
                    source_item_id=item.item_id,
                    file_name=item.name,
                    file_type=local_path.suffix.lower(),
                    extracted_text=outcome.full_text,
                    contact_text=outcome.contact_text,
                    detected_websites=outcome.detected_websites,
                    detected_phones=outcome.detected_phones,
                )
                database_client.insert_verification_result(post_id, outcome, run_id=run_id)

                destination_label, destination_folder_id = choose_destination_folder(
                    outcome,
                    folder_ids["approved_folder_id"],
                    folder_ids["failed_folder_id"],
                )
                meaningful_name = build_meaningful_filename(customer.name, item.name, outcome)
                moved_item_id = onedrive_client.move_file(item, destination_folder_id, new_name=meaningful_name)
                database_client.update_post_destination(post_id, destination_label, moved_item_id)

                if outcome.overall_status != "PASS":
                    report_name = f"{slugify(customer.name)}_{Path(meaningful_name).stem}_fail_report.pdf"
                    report_path = temp_root / report_name
                    build_fail_report_pdf(
                        report_path,
                        customer_name=customer.name,
                        original_post_name=item.name,
                        renamed_post_name=meaningful_name,
                        outcome=outcome,
                    )
                    onedrive_client.upload_file(destination_folder_id, report_path, upload_name=report_name)

                print(
                    f"{meaningful_name}: {outcome.overall_status} | "
                    f"confidence={outcome.confidence_score}% | "
                    f"customer={customer.name} | moved_to={destination_label} | "
                    f"reason={outcome.failure_reason or 'passed'}"
                )
                processed_count += 1
                if outcome.overall_status == "PASS":
                    passed_count += 1
                else:
                    failed_count += 1
        if processed_count == 0:
            database_client.complete_processing_run(
                run_id,
                run_status="COMPLETED",
                processed_count=0,
                passed_count=0,
                failed_count=0,
            )
            print("No JPG posts found in any customer pending folders.")
            return 0
    database_client.complete_processing_run(
        run_id,
        run_status="COMPLETED",
        processed_count=processed_count,
        passed_count=passed_count,
        failed_count=failed_count,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
