"""
Create the OneDrive customer folder structure for all active customers.
"""
from customer_folder_workflow import ensure_customer_folders
from database_client import DatabaseClient
from db_config import OneDriveConfig
from onedrive_client import OneDriveClient


def main() -> int:
    database_client = DatabaseClient()
    customers = database_client.load_customers()
    if not customers:
        print("No active customers found in the database.")
        return 1

    config = OneDriveConfig.from_env()
    if not config.customer_root_folder_id:
        print("Missing MS_CUSTOMER_ROOT_FOLDER_ID in env.")
        return 1

    client = OneDriveClient(config)
    for customer in customers.values():
        folder_ids = ensure_customer_folders(client, customer, config)
        print(
            f"{customer.name}: "
            f"customer={folder_ids['customer_folder_id']} | "
            f"pending={folder_ids['pending_folder_id']} | "
            f"approved={folder_ids['approved_folder_id']} | "
            f"failed={folder_ids['failed_folder_id']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
