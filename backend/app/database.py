from typing import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgres://"):
        return "postgresql://" + database_url[len("postgres://") :]
    return database_url


connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    normalize_database_url(settings.database_url),
    pool_pre_ping=True,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def ensure_user_email_verification_columns() -> None:
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return

    existing_columns = {column["name"] for column in inspector.get_columns("users")}
    dialect = engine.dialect.name
    with engine.begin() as connection:
        if "email_verified" not in existing_columns:
            default = "FALSE" if dialect == "postgresql" else "0"
            connection.execute(
                text(f"ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT {default}")
            )
        if "email_verified_at" not in existing_columns:
            timestamp_type = "TIMESTAMP WITH TIME ZONE" if dialect == "postgresql" else "DATETIME"
            connection.execute(
                text(f"ALTER TABLE users ADD COLUMN email_verified_at {timestamp_type}")
            )


def ensure_job_qualifications_column(database_engine: Engine | None = None) -> None:
    target_engine = database_engine if database_engine is not None else engine
    inspector = inspect(target_engine)
    if "jobs" not in inspector.get_table_names():
        return

    existing_columns = {column["name"] for column in inspector.get_columns("jobs")}
    if "qualifications" not in existing_columns:
        with target_engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE jobs ADD COLUMN qualifications "
                    "VARCHAR(5000) NOT NULL DEFAULT ''"
                )
            )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
