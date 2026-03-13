"""
Initialize the Heroku/Postgres schema for social post automation.
"""
from pathlib import Path

import psycopg

from db_config import DatabaseConfig


BASE_DIR = Path(__file__).resolve().parent
SCHEMA_FILE = BASE_DIR / "schema.sql"


def build_sql(config: DatabaseConfig) -> str:
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    replacements = {
        "__SCHEMA__": config.schema,
        "__CUSTOMERS_TABLE__": config.customers_table,
        "__CUSTOMER_LOCATIONS_TABLE__": config.customer_locations_table,
        "__POSTS_TABLE__": config.posts_table,
        "__VERIFICATION_RESULTS_TABLE__": config.verification_results_table,
    }

    for source, target in replacements.items():
        sql = sql.replace(source, target)
    return sql


def get_connection(config: DatabaseConfig) -> psycopg.Connection:
    if config.database_url:
        return psycopg.connect(config.database_url)
    return psycopg.connect(**config.connection_kwargs())


def main() -> int:
    config = DatabaseConfig.from_env()
    sql = build_sql(config)

    with get_connection(config) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql)
        connection.commit()

    print("Database schema initialized successfully.")
    print(f"schema={config.schema}")
    print(f"customers_table={config.customers_table}")
    print(f"customer_locations_table={config.customer_locations_table}")
    print(f"posts_table={config.posts_table}")
    print(f"verification_results_table={config.verification_results_table}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
