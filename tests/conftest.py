import pytest
from sqlalchemy.orm import sessionmaker

from backend.database import engine
from backend.incidents import repository


@pytest.fixture(autouse=True)
def isolated_incidents(monkeypatch):
    with engine.connect() as connection:
        transaction = connection.begin()

        try:
            connection.exec_driver_sql(
                """
                CREATE TEMPORARY TABLE incidents
                (LIKE public.incidents INCLUDING ALL)
                ON COMMIT DROP
                """
            )

            test_sessions = sessionmaker(
                bind=connection,
                join_transaction_mode="create_savepoint"
            )

            monkeypatch.setattr(
                repository, "SessionLocal", test_sessions
            )

            yield
        finally:
            transaction.rollback()