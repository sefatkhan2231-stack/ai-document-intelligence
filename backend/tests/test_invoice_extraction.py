
from decimal import Decimal

from app.services.rule_extractor import (
    extract_invoice_rules
)

from app.services.evidence_validator import (
    verify_invoice_evidence
)


SAMPLE_INVOICE = """
ABC TECHNOLOGIES LTD.

INVOICE NO: INV-2026-105
INVOICE DATE: 12/11/2026

BILL TO: XYZ Corporation

Subtotal: 104000
VAT: 15600
Grand Total: 119600 BDT
"""


def test_invoice_number():
    result = extract_invoice_rules(SAMPLE_INVOICE)

    assert result.invoice_number == "INV-2026-105"


def test_supplier():
    result = extract_invoice_rules(SAMPLE_INVOICE)

    # The supplier regex only recognizes explicit
    # supplier/vendor labels at this stage.
    assert result.supplier_name is None


def test_customer():
    result = extract_invoice_rules(SAMPLE_INVOICE)

    assert result.customer_name == "XYZ Corporation"


def test_financial_amounts():
    result = extract_invoice_rules(SAMPLE_INVOICE)

    assert result.subtotal == Decimal("104000")
    assert result.tax == Decimal("15600")
    assert result.total == Decimal("119600")


def test_currency():
    result = extract_invoice_rules(SAMPLE_INVOICE)

    assert result.currency == "BDT"


def test_missing_fields_are_null():
    result = extract_invoice_rules(
        "This document has no invoice information."
    )

    assert result.invoice_number is None
    assert result.total is None
    assert result.requires_review is True


def test_unverified_evidence():

    result = extract_invoice_rules(SAMPLE_INVOICE)

    result.field_evidence["total"].source_text = (
        "Total: 999999"
    )

    verified = verify_invoice_evidence(
        result,
        SAMPLE_INVOICE
    )

    assert verified.total is None
    assert verified.requires_review is True
