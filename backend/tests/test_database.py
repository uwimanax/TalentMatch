from sqlalchemy import create_engine, inspect, text

from app.database import ensure_job_qualifications_column, normalize_database_url


def test_postgres_legacy_url_is_normalized():
    assert normalize_database_url("postgres://host/db") == "postgresql://host/db"
    assert normalize_database_url("sqlite:///app.db") == "sqlite:///app.db"


def test_legacy_jobs_table_gets_qualifications_column():
    legacy_engine = create_engine("sqlite://")
    try:
        with legacy_engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE jobs (id INTEGER PRIMARY KEY, title VARCHAR(160) NOT NULL)")
            )
            connection.execute(
                text("INSERT INTO jobs (id, title) VALUES (1, 'Existing job')")
            )

        ensure_job_qualifications_column(legacy_engine)
        ensure_job_qualifications_column(legacy_engine)

        columns = {column["name"] for column in inspect(legacy_engine).get_columns("jobs")}
        assert "qualifications" in columns
        with legacy_engine.connect() as connection:
            job = connection.execute(
                text("SELECT title, qualifications FROM jobs WHERE id = 1")
            ).one()
        assert job == ("Existing job", "")
    finally:
        legacy_engine.dispose()
