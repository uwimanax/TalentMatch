"""Copy application data from SQLite to an empty PostgreSQL database.

Run from the backend directory with POSTGRES_DATABASE_URL set to the destination:
    python migrate_sqlite_to_postgres.py --source talentmatch.db
"""

import argparse
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import MetaData, create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.sql.sqltypes import DateTime

from app.config import settings
from app.database import Base, normalize_database_url
from app import models  # noqa: F401 - register all application tables with Base.metadata

logger = logging.getLogger("sqlite_migration")
BATCH_SIZE = 500


def _value_for_target(value, column):
    if (
        isinstance(value, datetime)
        and isinstance(column.type, DateTime)
        and column.type.timezone
        and value.tzinfo is None
    ):
        return value.replace(tzinfo=timezone.utc)
    return value


def _ensure_target_is_empty(target_engine: Engine) -> None:
    existing_names = set(inspect(target_engine).get_table_names())
    application_names = {table.name for table in Base.metadata.sorted_tables}
    existing_application_names = existing_names & application_names
    if not existing_application_names:
        return

    existing_metadata = MetaData()
    existing_metadata.reflect(bind=target_engine, only=sorted(existing_application_names))
    with target_engine.connect() as connection:
        populated = [
            name
            for name, table in existing_metadata.tables.items()
            if connection.scalar(select(func.count()).select_from(table))
        ]
    if populated:
        raise RuntimeError(
            "The PostgreSQL database is not empty. Refusing to copy SQLite data over "
            f"existing records in: {', '.join(sorted(populated))}"
        )

    missing_columns = []
    for table in Base.metadata.sorted_tables:
        existing_table = existing_metadata.tables.get(table.name)
        if existing_table is None:
            continue
        existing_columns = set(existing_table.columns.keys())
        missing = {column.name for column in table.columns} - existing_columns
        if missing:
            missing_columns.append(f"{table.name}: {', '.join(sorted(missing))}")
    if missing_columns:
        raise RuntimeError(
            "The empty PostgreSQL database has outdated application tables. "
            "Use a fresh database before migrating: " + "; ".join(missing_columns)
        )


def _sync_postgres_sequences(connection, table) -> None:
    if connection.dialect.name != "postgresql" or len(table.primary_key.columns) != 1:
        return

    primary_key = next(iter(table.primary_key.columns))
    maximum = connection.scalar(select(func.max(primary_key)))
    if maximum is None:
        return

    sequence_name = connection.scalar(
        text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
        {"table_name": table.name, "column_name": primary_key.name},
    )
    if sequence_name:
        connection.execute(
            text("SELECT setval(CAST(:sequence_name AS regclass), :last_value, true)"),
            {"sequence_name": sequence_name, "last_value": maximum},
        )


def migrate(source_engine: Engine, target_engine: Engine) -> dict[str, int]:
    if source_engine.dialect.name != "sqlite":
        raise ValueError("The source database must be SQLite.")
    if source_engine.url == target_engine.url:
        raise ValueError("Source and destination must be different databases.")

    application_names = {table.name for table in Base.metadata.sorted_tables}
    source_names = set(inspect(source_engine).get_table_names())
    if not source_names & application_names:
        raise RuntimeError("The SQLite file does not contain any TalentMatch application tables.")

    _ensure_target_is_empty(target_engine)
    Base.metadata.create_all(bind=target_engine)

    source_metadata = MetaData()
    source_metadata.reflect(bind=source_engine, only=sorted(source_names & application_names))
    copied: dict[str, int] = {}

    with source_engine.connect() as source_connection, target_engine.begin() as target_connection:
        for target_table in Base.metadata.sorted_tables:
            source_table = source_metadata.tables.get(target_table.name)
            if source_table is None:
                copied[target_table.name] = 0
                continue

            source_columns = set(source_table.columns.keys())
            shared_columns = [
                column.name for column in target_table.columns if column.name in source_columns
            ]
            result = source_connection.execute(select(source_table)).mappings()
            count = 0
            while rows := result.fetchmany(BATCH_SIZE):
                values = [
                    {
                        name: _value_for_target(row[name], target_table.columns[name])
                        for name in shared_columns
                    }
                    for row in rows
                ]
                target_connection.execute(target_table.insert(), values)
                count += len(values)

            copied[target_table.name] = count
            _sync_postgres_sequences(target_connection, target_table)

    return copied


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        required=True,
        type=Path,
        help="Path to the SQLite database file",
    )
    args = parser.parse_args()
    source_path = args.source.expanduser().resolve()
    if not source_path.is_file():
        parser.error(f"SQLite database file not found: {source_path}")

    target_url = normalize_database_url(
        os.environ.get("POSTGRES_DATABASE_URL") or settings.database_url
    )
    target_engine = create_engine(target_url, pool_pre_ping=True)
    source_engine = create_engine(URL.create("sqlite", database=str(source_path)))
    try:
        if target_engine.dialect.name != "postgresql":
            parser.error(
                "Set POSTGRES_DATABASE_URL or DATABASE_URL to the PostgreSQL destination "
                "before running this script."
            )
        copied = migrate(source_engine, target_engine)
    finally:
        source_engine.dispose()
        target_engine.dispose()

    print("SQLite data copied to PostgreSQL:")
    for table_name, count in copied.items():
        print(f"  {table_name}: {count}")
    print("Review the counts before switching the app's DATABASE_URL.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
