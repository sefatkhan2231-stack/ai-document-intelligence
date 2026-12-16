from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.session import Base
from app.models.document import Document
from app.schemas.invoice import InvoiceExtraction
from app.services.duplicate_detector import detect_duplicate_invoice


OWNER_ID = "11111111-1111-4111-8111-111111111111"
OTHER_OWNER_ID = "22222222-2222-4222-8222-222222222222"

STORED = {
    "supplier_name": "Halda Stationery",
    "invoice_number": "INV-1007",
    "invoice_date": "2026-12-05",
    "total": "4410.00",
}


def fake_db(*records):
    """A session whose query returns the given stored invoices."""
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(
            id=f"doc-{i}", original_filename="old.pdf", extracted_data=data
        )
        for i, data in enumerate(records)
    ]
    return db


def detect(db, **changes):
    invoice = InvoiceExtraction(**{**STORED, **changes})
    return detect_duplicate_invoice(
        db, invoice, "current-id", owner_id=OWNER_ID
    )


def test_exact_duplicate():
    result = detect(fake_db(STORED), total="4410")

    assert result["classification"] == "exact_business_duplicate"
    assert result["requires_review"]


@pytest.mark.parametrize(
    "changes", [{"total": "4500"}, {"invoice_date": "2026-12-06"}]
)
def test_possible_duplicate(changes):
    result = detect(fake_db(STORED), **changes)

    assert result["classification"] == "possible_duplicate"


def test_different_supplier_is_not_a_duplicate():
    result = detect(fake_db(STORED), supplier_name="Surma Print Studio")

    assert result["classification"] == "no_duplicate"
    assert not result["requires_review"]


def test_unknown_invoice_number_is_not_a_duplicate():
    result = detect(fake_db(), invoice_number="INV-9999")

    assert result["classification"] == "no_duplicate"


@pytest.mark.parametrize("field", ["supplier_name", "invoice_number"])
def test_missing_information(field):
    db = fake_db(STORED)

    result = detect(db, **{field: None})

    assert result["classification"] == "insufficient_information"
    assert result["requires_review"]
    db.query.assert_not_called()


def test_only_the_owners_invoices_are_compared():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        db.add(Document(
            owner_id=OTHER_OWNER_ID,
            original_filename="other.pdf",
            stored_filename="other.pdf",
            file_extension=".pdf",
            file_size=100,
            sha256="a" * 64,
            extracted_data=STORED,
        ))
        db.commit()

        assert detect(db)["classification"] == "no_duplicate"

        # The same invoice is found once it belongs to this visitor.
        db.query(Document).update({Document.owner_id: OWNER_ID})
        db.commit()

        assert detect(db)["classification"] == "exact_business_duplicate"

    engine.dispose()