"""
Validate Microsoft Graph auth and current OneDrive access configuration.
"""
from db_config import OneDriveConfig
from onedrive_client import OneDriveClient


def main() -> int:
    config = OneDriveConfig.from_env()
    missing = config.validate(require_folders=False)
    if missing:
        print(f"Missing config values: {', '.join(missing)}")
        return 1

    client = OneDriveClient(config)
    drive = client.get_drive()
    print(f"Drive connected: {drive.get('name', '')}")
    print(f"Drive ID: {drive.get('id', '')}")

    root_items = client.list_children("root")
    print(f"Root item count: {len(root_items)}")
    for item in root_items[:20]:
        kind = "folder" if not item.mime_type else "file"
        print(f"{kind}: {item.name} | id={item.item_id}")

    if config.incoming_folder_id:
        incoming_items = client.list_children(config.incoming_folder_id)
        print(f"Incoming folder item count: {len(incoming_items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
