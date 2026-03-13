"""
Minimal Microsoft Graph OneDrive client for app-only workflow automation.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import requests

from db_config import OneDriveConfig


GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"


@dataclass
class DriveItem:
    item_id: str
    name: str
    parent_path: str
    web_url: str
    mime_type: str
    is_folder: bool = False


class OneDriveClient:
    def __init__(self, config: OneDriveConfig):
        self.config = config
        missing = self.config.validate(require_folders=False)
        if missing:
            raise ValueError(f"Missing OneDrive config values: {', '.join(missing)}")
        self._token = ""

    def _get_access_token(self) -> str:
        if self._token:
            return self._token
        token_url = f"https://login.microsoftonline.com/{self.config.tenant_id}/oauth2/v2.0/token"
        response = requests.post(
            token_url,
            data={
                "client_id": self.config.client_id,
                "client_secret": self.config.client_secret,
                "grant_type": "client_credentials",
                "scope": "https://graph.microsoft.com/.default",
            },
            timeout=30,
        )
        response.raise_for_status()
        self._token = response.json()["access_token"]
        return self._token

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._get_access_token()}"}

    def _drive_base(self) -> str:
        if self.config.user_id_or_upn:
            return f"{GRAPH_BASE_URL}/users/{self.config.user_id_or_upn}/drive"
        return f"{GRAPH_BASE_URL}/drives/{self.get_drive_id()}"

    def get_drive_id(self) -> str:
        if self.config.drive_id:
            return self.config.drive_id
        if not self.config.user_id_or_upn:
            raise ValueError("Missing drive_id and user_id_or_upn in OneDrive config.")
        response = requests.get(
            f"{GRAPH_BASE_URL}/users/{self.config.user_id_or_upn}/drive",
            headers=self._headers(),
            timeout=30,
        )
        response.raise_for_status()
        self.config.drive_id = response.json()["id"]
        return self.config.drive_id

    def get_drive(self) -> dict:
        response = requests.get(
            self._drive_base(),
            headers=self._headers(),
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        if not self.config.drive_id and payload.get("id"):
            self.config.drive_id = payload["id"]
        return payload

    def list_children(self, folder_id: str = "root") -> List[DriveItem]:
        base = self._drive_base()
        endpoint = f"{base}/root/children" if folder_id == "root" else f"{base}/items/{folder_id}/children"
        response = requests.get(endpoint, headers=self._headers(), timeout=30)
        response.raise_for_status()
        items = []
        for item in response.json().get("value", []):
            items.append(
                DriveItem(
                    item_id=item["id"],
                    name=item.get("name", ""),
                    parent_path=item.get("parentReference", {}).get("path", ""),
                    web_url=item.get("webUrl", ""),
                    mime_type=item.get("file", {}).get("mimeType", ""),
                    is_folder=bool(item.get("folder")),
                )
            )
        return items

    def get_child_by_name(self, parent_folder_id: str, child_name: str) -> Optional[DriveItem]:
        for item in self.list_children(parent_folder_id):
            if item.name == child_name:
                return item
        return None

    def create_folder(self, parent_folder_id: str, folder_name: str) -> DriveItem:
        response = requests.post(
            f"{self._drive_base()}/items/{parent_folder_id}/children",
            headers={**self._headers(), "Content-Type": "application/json"},
            json={
                "name": folder_name,
                "folder": {},
                "@microsoft.graph.conflictBehavior": "rename",
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        return DriveItem(
            item_id=payload["id"],
            name=payload.get("name", ""),
            parent_path=payload.get("parentReference", {}).get("path", ""),
            web_url=payload.get("webUrl", ""),
            mime_type="",
            is_folder=True,
        )

    def ensure_folder(self, parent_folder_id: str, folder_name: str) -> DriveItem:
        existing = self.get_child_by_name(parent_folder_id, folder_name)
        if existing and existing.is_folder:
            return existing
        return self.create_folder(parent_folder_id, folder_name)

    def list_jpg_files(self, folder_id: str) -> List[DriveItem]:
        items = []
        for item in self.list_children(folder_id):
            if item.is_folder:
                continue
            if not item.name.lower().endswith((".jpg", ".jpeg")):
                continue
            items.append(item)
        return items

    def download_file(self, item: DriveItem, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        response = requests.get(
            f"{self._drive_base()}/items/{item.item_id}/content",
            headers=self._headers(),
            timeout=60,
        )
        response.raise_for_status()
        destination.write_bytes(response.content)
        return destination

    def upload_file(self, folder_id: str, file_path: Path, upload_name: Optional[str] = None) -> DriveItem:
        upload_name = upload_name or file_path.name
        response = requests.put(
            f"{self._drive_base()}/items/{folder_id}:/{upload_name}:/content",
            headers=self._headers(),
            data=file_path.read_bytes(),
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()
        return DriveItem(
            item_id=payload["id"],
            name=payload.get("name", ""),
            parent_path=payload.get("parentReference", {}).get("path", ""),
            web_url=payload.get("webUrl", ""),
            mime_type=payload.get("file", {}).get("mimeType", ""),
            is_folder=False,
        )

    def move_file(self, item: DriveItem, destination_folder_id: str, new_name: Optional[str] = None) -> str:
        payload = {"parentReference": {"id": destination_folder_id}}
        if new_name:
            payload["name"] = new_name
        response = requests.patch(
            f"{self._drive_base()}/items/{item.item_id}",
            headers={**self._headers(), "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        moved = response.json()
        item.name = moved.get("name", item.name)
        item.parent_path = moved.get("parentReference", {}).get("path", item.parent_path)
        item.web_url = moved.get("webUrl", item.web_url)
        return moved["id"]
