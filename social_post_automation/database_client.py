"""
Database access for customer loading and QC result persistence.
"""
from typing import Dict, Optional
import json

import psycopg
from psycopg.rows import dict_row

from db_config import DatabaseConfig
from verifier_core import CustomerLocation, CustomerProfile, VerificationOutcome


def get_connection(config: DatabaseConfig) -> psycopg.Connection:
    if config.database_url:
        return psycopg.connect(config.database_url, row_factory=dict_row)
    return psycopg.connect(row_factory=dict_row, **config.connection_kwargs())


class DatabaseClient:
    def __init__(self, config: Optional[DatabaseConfig] = None):
        self.config = config or DatabaseConfig.from_env()

    def load_customers(self) -> Dict[str, CustomerProfile]:
        schema = self.config.schema
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT
                        c.id,
                        c.customer_name,
                        c.aliases,
                        c.business_type,
                        c.websites,
                        c.services,
                        c.target_keywords,
                        l.location_name,
                        l.phone_e164,
                        COALESCE(
                            NULLIF(
                                trim(concat_ws(' ', l.address_line, l.city, l.state_code, l.postal_code)),
                                ''
                            ),
                            NULL
                        ) AS address
                    FROM {schema}.{self.config.customers_table} c
                    LEFT JOIN {schema}.{self.config.customer_locations_table} l
                        ON l.customer_id = c.id
                    WHERE c.is_active = TRUE
                    ORDER BY c.customer_name, l.is_primary DESC, l.id
                    """
                )
                rows = cursor.fetchall()

        customers: Dict[str, CustomerProfile] = {}
        for row in rows:
            name = row["customer_name"]
            if name not in customers:
                customers[name] = CustomerProfile(
                    name=name,
                    aliases=row["aliases"] or [],
                    business_type=row["business_type"],
                    websites=row["websites"] or [],
                    services=row["services"] or [],
                    target_keywords=row["target_keywords"] or [],
                    locations=[],
                    database_id=row["id"],
                )
            if row["location_name"] or row["phone_e164"] or row["address"]:
                customers[name].locations.append(
                    CustomerLocation(
                        name=row["location_name"],
                        phone=row["phone_e164"],
                        address=row["address"],
                    )
                )
        return customers

    def upsert_customer(self, profile: CustomerProfile) -> CustomerProfile:
        schema = self.config.schema
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO {schema}.{self.config.customers_table} (
                        customer_name,
                        aliases,
                        business_type,
                        websites,
                        services,
                        target_keywords,
                        is_active
                    ) VALUES (%s, %s::jsonb, %s, %s::jsonb, %s::jsonb, %s::jsonb, TRUE)
                    ON CONFLICT (customer_name) DO UPDATE SET
                        aliases = EXCLUDED.aliases,
                        business_type = EXCLUDED.business_type,
                        websites = EXCLUDED.websites,
                        services = EXCLUDED.services,
                        target_keywords = EXCLUDED.target_keywords,
                        updated_at = NOW()
                    RETURNING id
                    """,
                    (
                        profile.name,
                        json.dumps(profile.aliases),
                        profile.business_type,
                        json.dumps(profile.websites),
                        json.dumps(profile.services),
                        json.dumps(profile.target_keywords),
                    ),
                )
                customer_id = cursor.fetchone()["id"]

                cursor.execute(
                    f"DELETE FROM {schema}.{self.config.customer_locations_table} WHERE customer_id = %s",
                    (customer_id,),
                )
                for index, location in enumerate(profile.locations):
                    cursor.execute(
                        f"""
                        INSERT INTO {schema}.{self.config.customer_locations_table} (
                            customer_id,
                            location_name,
                            phone_e164,
                            address_line,
                            city,
                            state_code,
                            postal_code,
                            country_code,
                            is_primary
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            customer_id,
                            location.name,
                            location.phone,
                            location.address,
                            None,
                            None,
                            None,
                            "US",
                            index == 0,
                        ),
                    )
            connection.commit()
        profile.database_id = customer_id
        return profile

    def insert_post(
        self,
        *,
        run_id: Optional[int],
        customer_id: Optional[int],
        source_name: str,
        source_path: str,
        source_web_url: str,
        source_item_id: str,
        file_name: str,
        file_type: str,
        extracted_text: str,
        contact_text: str,
        detected_websites: list,
        detected_phones: list,
    ) -> int:
        schema = self.config.schema
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO {schema}.{self.config.posts_table} (
                        run_id,
                        customer_id,
                        source_name,
                        source_path,
                        source_web_url,
                        source_item_id,
                        file_name,
                        file_type,
                        extracted_text,
                        contact_text,
                        detected_websites,
                        detected_phones
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb)
                    RETURNING id
                    """,
                    (
                        run_id,
                        customer_id,
                        source_name,
                        source_path,
                        source_web_url,
                        source_item_id,
                        file_name,
                        file_type,
                        extracted_text,
                        contact_text,
                        json.dumps(detected_websites),
                        json.dumps(detected_phones),
                    ),
                )
                post_id = cursor.fetchone()["id"]
            connection.commit()
        return post_id

    def insert_verification_result(self, post_id: int, outcome: VerificationOutcome, run_id: Optional[int] = None) -> int:
        schema = self.config.schema
        customer_id = outcome.customer.database_id if outcome.customer else None
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO {schema}.{self.config.verification_results_table} (
                        post_id,
                        run_id,
                        customer_id,
                        overall_status,
                        confidence_score,
                        business_name_ok,
                        business_type_ok,
                        website_ok,
                        services_ok,
                        keywords_ok,
                        locations_ok,
                        phones_ok,
                        addresses_ok,
                        matched_services,
                        missing_services,
                        matched_keywords,
                        missing_keywords,
                        failure_reason,
                        error_message,
                        notes
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s::jsonb
                    )
                    RETURNING id
                    """,
                    (
                        post_id,
                        run_id,
                        customer_id,
                        outcome.overall_status,
                        outcome.confidence_score,
                        outcome.business_name_ok,
                        outcome.business_type_ok,
                        outcome.website_ok,
                        outcome.services_ok,
                        outcome.keywords_ok,
                        outcome.locations_ok,
                        outcome.phones_ok,
                        outcome.addresses_ok,
                        json.dumps(outcome.matched_services),
                        json.dumps(outcome.missing_services),
                        json.dumps(outcome.matched_keywords),
                        json.dumps(outcome.missing_keywords),
                        outcome.failure_reason,
                        outcome.error_message,
                        json.dumps(outcome.notes),
                    ),
                )
                result_id = cursor.fetchone()["id"]
            connection.commit()
        return result_id

    def update_post_destination(self, post_id: int, destination_folder: str, destination_item_id: str) -> None:
        schema = self.config.schema
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    UPDATE {schema}.{self.config.posts_table}
                    SET destination_folder = %s,
                        destination_item_id = %s
                    WHERE id = %s
                    """,
                    (destination_folder, destination_item_id, post_id),
                )
            connection.commit()

    def create_processing_run(self, source_name: str, selected_customer_name: Optional[str]) -> int:
        schema = self.config.schema
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO {schema}.processing_runs (
                        source_name,
                        selected_customer_name
                    ) VALUES (%s, %s)
                    RETURNING id
                    """,
                    (source_name, selected_customer_name),
                )
                run_id = cursor.fetchone()["id"]
            connection.commit()
        return run_id

    def complete_processing_run(
        self,
        run_id: int,
        *,
        run_status: str,
        processed_count: int,
        passed_count: int,
        failed_count: int,
    ) -> None:
        schema = self.config.schema
        with get_connection(self.config) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    UPDATE {schema}.processing_runs
                    SET run_status = %s,
                        processed_count = %s,
                        passed_count = %s,
                        failed_count = %s,
                        completed_at = NOW()
                    WHERE id = %s
                    """,
                    (run_status, processed_count, passed_count, failed_count, run_id),
                )
            connection.commit()
