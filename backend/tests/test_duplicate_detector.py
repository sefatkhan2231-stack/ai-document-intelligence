from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.schemas.invoice import InvoiceExtraction
from app.services.duplicate_detector import detect_duplicate_invoice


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
    return detect_duplicate_invoice(db, invoice, "current-id")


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