import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.database import Base, normalize_database_url
from app.models import EmployerProfile, Job, User, UserRole
from migrate_sqlite_to_postgres import migrate


def test_migrate_copies_users_and_profiles_with_ids(tmp_path):
    source_engine = create_engine(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = create_engine(f"sqlite:///{tmp_path / 'target.db'}")
    try:
        Base.metadata.create_all(source_engine)
        with Session(source_engine) as session:
            user = User(
                id=27,
                full_name="Employer Example",
                email="employer@example.test",
                hashed_password="hashed-password",
                role=UserRole.EMPLOYER,
                is_active=True,
                email_verified=True,
            )
            user.employer_profile = EmployerProfile(id=42, company_name="Example Co")
            user.employer_profile.jobs.append(
                Job(
                    id=73,
                    title="Backend Engineer",
                    description="Build APIs",
                    required_skills=["Python", "PostgreSQL"],
                    embedding=[0.1, 0.2],
                )
            )
            session.add(user)
            session.commit()

        copied = migrate(source_engine, target_engine)

        assert copied["users"] == 1
        assert copied["employer_profiles"] == 1
        assert copied["jobs"] == 1
        with Session(target_engine) as session:
            user = session.get(User, 27)
            assert user is not None
            assert user.employer_profile.id == 42
            assert user.employer_profile.company_name == "Example Co"
            job = session.get(Job, 73)
            assert job.required_skills == ["Python", "PostgreSQL"]
            assert job.embedding == [0.1, 0.2]
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_migration_refuses_nonempty_target(tmp_path):
    source_engine = create_engine(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = create_engine(f"sqlite:///{tmp_path / 'target.db'}")
    try:
        Base.metadata.create_all(source_engine)
        Base.metadata.create_all(target_engine)
        with Session(target_engine) as session:
            session.add(
                User(
                    full_name="Existing",
                    email="existing@example.test",
                    hashed_password="hashed-password",
                    role=UserRole.EMPLOYER,
                )
            )
            session.commit()

        with pytest.raises(RuntimeError, match="not empty"):
            migrate(source_engine, target_engine)
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_migrate_handles_legacy_sqlite_columns(tmp_path):
    source_engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    target_engine = create_engine(f"sqlite:///{tmp_path / 'target.db'}")
    try:
        with source_engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE users ("
                    "id INTEGER PRIMARY KEY, full_name VARCHAR(120) NOT NULL, "
                    "email VARCHAR(255) NOT NULL, hashed_password VARCHAR(255) NOT NULL, "
                    "role VARCHAR(20) NOT NULL, is_active BOOLEAN NOT NULL, "
                    "created_at DATETIME)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO users VALUES "
                    "(9, 'Legacy User', 'legacy@example.test', 'hashed-password', "
                    "'employer', 1, '2025-01-02 03:04:05')"
                )
            )

        migrate(source_engine, target_engine)

        with Session(target_engine) as session:
            user = session.get(User, 9)
            assert user is not None
            assert user.email_verified is False
            assert user.email_verified_at is None
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_migration_refuses_sqlite_file_without_app_tables(tmp_path):
    source_engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    target_engine = create_engine(f"sqlite:///{tmp_path / 'target.db'}")
    try:
        with pytest.raises(RuntimeError, match="does not contain any TalentMatch"):
            migrate(source_engine, target_engine)
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_postgres_legacy_url_is_normalized():
    assert normalize_database_url("postgres://host/db") == "postgresql://host/db"
    assert normalize_database_url("sqlite:///app.db") == "sqlite:///app.db"
