"""
Create and resolve customer-specific OneDrive folder structure.
"""
import re
from typing import Dict

from db_config import OneDriveConfig
from onedrive_client import OneDriveClient
from verifier_core import CustomerProfile


def sanitize_folder_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]+', " ", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or "Unnamed Customer"


def ensure_customer_folders(
    client: OneDriveClient,
    customer: CustomerProfile,
    config: OneDriveConfig,
) -> Dict[str, str]:
    root_folder_id = config.customer_root_folder_id
    customer_folder = client.ensure_folder(root_folder_id, sanitize_folder_name(customer.name))
    pending_folder = client.ensure_folder(customer_folder.item_id, config.pending_subfolder_name)
    approved_folder = client.ensure_folder(customer_folder.item_id, config.approved_subfolder_name)
    failed_folder = client.ensure_folder(customer_folder.item_id, config.failed_subfolder_name)
    return {
        "customer_folder_id": customer_folder.item_id,
        "pending_folder_id": pending_folder.item_id,
        "approved_folder_id": approved_folder.item_id,
        "failed_folder_id": failed_folder.item_id,
    }
