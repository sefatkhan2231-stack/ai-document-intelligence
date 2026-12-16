
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.cross_document_verifier import (
    compare_decimal_field,
    compare_line_items,
    compare_text_field,
    verify_cross_documents,
)


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def make_line_item(
    description="A4 Paper Ream",
    quantity="10",
    unit_price="450.00",
    amount="4500.00",
):
    return SimpleNamespace(
        description=description,
        quantity=Decimal(quantity) if quantity is not None else None,
        unit_price=Decimal(unit_price) if unit_price is not None else None,
        amount=Decimal(amount) if amount is not None else None,
    )


def make_invoice(**overrides):
    data = {
        "invoice_number": "INV-1001",
        "invoice_date": "2026-11-02",
        "supplier_name": "Padma Office Supplies",
        "customer_name": "Demo Tech Ltd",
        "subtotal": Decimal("6420.00"),
        "tax": Decimal("321.00"),
        "total": Decimal("6741.00"),
        "currency": "BDT",
        "line_items": [
            make_line_item(),
            make_line_item(
                "Ballpoint Pen Box", "5", "240.00", "1200.00"
            ),
            make_line_item(
                "Stapler", "4", "180.00", "720.00"
            ),
        ],
    }

    data.update(overrides)
    return SimpleNamespace(**data)


def make_document(document_id, filename="invoice.pdf", extension=".pdf"):
    return SimpleNamespace(
        id=document_id,
        original_filename=filename,
        file_extension=extension,
    )


@pytest.fixture
def matching_invoices(monkeypatch):
    invoice_a = make_invoice()
    invoice_b = make_invoice()

    document_a = make_document("doc-001", "invoice.pdf")
    document_b = make_document(
        "doc-002", "invoice-copy.xlsx", ".xlsx"
    )

    invoices = {
        "doc-001": invoice_a,
        "doc-002": invoice_b,
    }

    def mock_get_invoice_data(document):
        return invoices[document.id]

    monkeypatch.setattr(
        "app.services.cross_document_verifier.get_invoice_data",
        mock_get_invoice_data,
    )

    return document_a, document_b, invoices


# --------------------------------------------------
# Text comparison tests
# --------------------------------------------------

def test_matching_text_values():
    result = compare_text_field(
        "supplier_name",
        "Padma Office Supplies",
        "Padma Office Supplies",
    )

    assert result["status"] == "matched"


def test_text_comparison_ignores_punctuation_and_case():
    result = compare_text_field(
        "supplier_name",
        "Padma Office Supplies",
        "padma-office supplies",
    )

    assert result["status"] == "matched"


def test_missing_text_value_is_not_verifiable():
    result = compare_text_field(
        "customer_name",
        "Demo Tech Ltd",
        None,
    )

    assert result["status"] == "not_verifiable"


# --------------------------------------------------
# Decimal comparison tests
# --------------------------------------------------

def test_decimal_values_within_tolerance_match():
    result = compare_decimal_field(
        "tax",
        Decimal("321.00"),
        Decimal("321.01"),
    )

    assert result["status"] == "matched"
    assert result["difference"] == "0.01"


def test_decimal_values_outside_tolerance_mismatch():
    result = compare_decimal_field(
        "tax",
        Decimal("321.00"),
        Decimal("321.02"),
    )

    assert result["status"] == "mismatch"
    assert result["difference"] == "0.02"


def test_missing_decimal_is_not_verifiable():
    result = compare_decimal_field(
        "tax",
        Decimal("321.00"),
        None,
    )

    assert result["status"] == "not_verifiable"


# --------------------------------------------------
# Line-item comparison tests
# --------------------------------------------------

def test_matching_line_items():
    items_a = [make_line_item()]
    items_b = [make_line_item()]

    result = compare_line_items(items_a, items_b)

    assert result["status"] == "matched"


def test_line_item_description_mismatch():
    items_a = [make_line_item(description="A4 Paper Ream")]
    items_b = [make_line_item(description="A3 Paper Ream")]

    result = compare_line_items(items_a, items_b)

    assert result["status"] == "mismatch"
    assert result["items"][0]["status"] == "mismatch"


def test_different_line_item_counts():
    items_a = [make_line_item()]
    items_b = [
        make_line_item(),
        make_line_item(description="Stapler"),
    ]

    result = compare_line_items(items_a, items_b)

    assert result["status"] == "mismatch"
    assert result["count_a"] == 1
    assert result["count_b"] == 2


def test_empty_line_items_are_not_verifiable():
    result = compare_line_items([], [make_line_item()])

    assert result["status"] == "not_verifiable"


# --------------------------------------------------
# Complete cross-document verification tests
# --------------------------------------------------

def test_matching_documents(
    matching_invoices,
):
    document_a, document_b, _ = matching_invoices

    result = verify_cross_documents(document_a, document_b)

    assert result["comparable"] is True
    assert result["status"] == "matched"
    assert result["requires_review"] is False
    assert result["summary"]["mismatches"] == 0
    assert result["summary"]["not_verifiable"] == 0


def test_different_invoice_numbers_are_not_comparable(
    matching_invoices,
):
    document_a, document_b, invoices = matching_invoices

    invoices["doc-002"] = make_invoice(
        invoice_number="INV-1002"
    )

    result = verify_cross_documents(document_a, document_b)

    assert result["comparable"] is False
    assert result["status"] == "different_invoices"


def test_different_suppliers_are_not_comparable(
    matching_invoices,
):
    document_a, document_b, invoices = matching_invoices

    invoices["doc-002"] = make_invoice(
        supplier_name="Different Supplier"
    )

    result = verify_cross_documents(document_a, document_b)

    assert result["comparable"] is False
    assert result["status"] == "different_invoices"


def test_amount_mismatch_requires_review(
    matching_invoices,
):
    document_a, document_b, invoices = matching_invoices

    invoices["doc-002"] = make_invoice(
        tax=Decimal("300.00"),
        total=Decimal("6720.00"),
    )

    result = verify_cross_documents(document_a, document_b)

    assert result["comparable"] is True
    assert result["status"] == "mismatch"
    assert result["requires_review"] is True
    assert result["summary"]["mismatches"] == 2


def test_missing_field_produces_partial_verification(
    matching_invoices,
):
    document_a, document_b, invoices = matching_invoices

    invoices["doc-002"] = make_invoice(
        customer_name=None
    )

    result = verify_cross_documents(document_a, document_b)

    assert result["comparable"] is True
    assert result["status"] == "partially_verifiable"
    assert result["requires_review"] is True
    assert result["summary"]["not_verifiable"] >= 1


def test_same_document_is_rejected():
    document = make_document("doc-001")

    result = verify_cross_documents(document, document)

    assert result["comparable"] is False
    assert result["status"] == "invalid_comparison"
    assert result["requires_review"] is True
