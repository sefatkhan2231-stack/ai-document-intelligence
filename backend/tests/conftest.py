import os

import pytest

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.database.session import Base

# Import both models so SQLAlchemy registers their tables.
from app.models.document import Document
from app.models.document_chunk import DocumentChunk

from app.core.security import get_current_visitor


TEST_VISITOR_ID = "11111111-1111-4111-8111-111111111111"


@pytest.fixture(autouse=True)
def test_visitor(monkeypatch):
    """Run every test as the same fixed visitor."""

    from app.main import app

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_visitor,
        lambda: TEST_VISITOR_ID
    )

    return TEST_VISITOR_ID


@pytest.fixture(scope="session")
def postgres_engine():
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.skip(
            "TEST_DATABASE_URL is not configured."
        )

    parsed_url = make_url(database_url)

    if parsed_url.database != "document_intelligence_test":
        raise RuntimeError(
            "Integration tests must use "
            "document_intelligence_test. "
            f"Current database: {parsed_url.database}"
        )

    engine = create_engine(
        database_url,
        pool_pre_ping=True
    )

    try:
        Base.metadata.create_all(bind=engine)
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def postgres_db(postgres_engine):
    connection = postgres_engine.connect()
    transaction = connection.begin()

    TestingSessionLocal = sessionmaker(
        bind=connection,
        autoflush=False,
        autocommit=False,
        join_transaction_mode="create_savepoint"
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()