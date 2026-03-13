"""
List OneDrive folders and IDs to help fill env configuration.
"""
import argparse

from db_config import OneDriveConfig
from onedrive_client import OneDriveClient


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="List OneDrive folders and file IDs.")
    parser.add_argument(
        "--folder-id",
        default="root",
        help="Folder ID to inspect. Use 'root' to list the drive root.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    client = OneDriveClient(OneDriveConfig.from_env())
    items = client.list_children(args.folder_id)
    for item in items:
        item_type = "FILE" if item.mime_type else "FOLDER"
        print(f"{item_type}\t{item.name}\t{item.item_id}\t{item.parent_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
