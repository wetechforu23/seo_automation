"""
Database configuration for the social post automation module.
"""
import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), "social_post_automation.env"))


@dataclass
class DatabaseConfig:
    database_url: str = ""
    host: str = ""
    port: str = ""
    database: str = ""
    user: str = ""
    password: str = ""
    sslmode: str = "require"
    schema: str = "social_post_automation"
    customers_table: str = "customers"
    customer_locations_table: str = "customer_locations"
    posts_table: str = "posts"
    verification_results_table: str = "verification_results"

    @classmethod
    def from_env(cls) -> "DatabaseConfig":
        return cls(
            database_url=os.getenv("HEROKU_DATABASE_URL", os.getenv("DATABASE_URL", "")),
            host=os.getenv("HEROKU_DB_HOST", ""),
            port=os.getenv("HEROKU_DB_PORT", ""),
            database=os.getenv("HEROKU_DB_NAME", ""),
            user=os.getenv("HEROKU_DB_USER", ""),
            password=os.getenv("HEROKU_DB_PASSWORD", ""),
            sslmode=os.getenv("HEROKU_DB_SSLMODE", "require"),
            schema=os.getenv("HEROKU_DB_SCHEMA", "social_post_automation"),
            customers_table=os.getenv("HEROKU_DB_CUSTOMERS_TABLE", "customers"),
            customer_locations_table=os.getenv("HEROKU_DB_CUSTOMER_LOCATIONS_TABLE", "customer_locations"),
            posts_table=os.getenv("HEROKU_DB_POSTS_TABLE", "posts"),
            verification_results_table=os.getenv("HEROKU_DB_VERIFICATION_RESULTS_TABLE", "verification_results"),
        )

    def connection_kwargs(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "dbname": self.database,
            "user": self.user,
            "password": self.password,
            "sslmode": self.sslmode,
        }


@dataclass
class OneDriveConfig:
    tenant_id: str = ""
    client_id: str = ""
    client_secret: str = ""
    drive_id: str = ""
    user_id_or_upn: str = ""
    customer_root_folder_id: str = ""
    pending_subfolder_name: str = "Posts To Be Approved"
    approved_subfolder_name: str = "QC Approved"
    failed_subfolder_name: str = "QC Failed"

    @classmethod
    def from_env(cls) -> "OneDriveConfig":
        return cls(
            tenant_id=os.getenv("MS_TENANT_ID", ""),
            client_id=os.getenv("MS_CLIENT_ID", ""),
            client_secret=os.getenv("MS_CLIENT_SECRET", ""),
            drive_id=os.getenv("MS_DRIVE_ID", ""),
            user_id_or_upn=os.getenv("MS_USER_ID_OR_UPN", ""),
            customer_root_folder_id=os.getenv("MS_CUSTOMER_ROOT_FOLDER_ID", ""),
            pending_subfolder_name=os.getenv("MS_PENDING_SUBFOLDER_NAME", "Posts To Be Approved"),
            approved_subfolder_name=os.getenv("MS_APPROVED_SUBFOLDER_NAME", "QC Approved"),
            failed_subfolder_name=os.getenv("MS_FAILED_SUBFOLDER_NAME", "QC Failed"),
        )

    def validate(self, require_folders: bool = True) -> list:
        missing = []
        required_fields = [
            "tenant_id",
            "client_id",
            "client_secret",
        ]
        if require_folders:
            required_fields.extend(
                [
                    "drive_id",
                    "customer_root_folder_id",
                ]
            )
        for field_name in required_fields:
            if not getattr(self, field_name):
                missing.append(field_name)
        return missing
