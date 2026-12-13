
from decimal import Decimal

from app.schemas.invoice import InvoiceExtraction
from app.services.financial_validator import validate_financial_totals
from app.schemas.invoice import LineItem
from app.services.financial_validator import validate_line_items
from app.services.financial_validator import validate_line_items_subtotal
from app.services.financial_validator import validate_invoice_financials


def test_valid_financial_totals():
    invoice = InvoiceExtraction(
        subtotal=Decimal("8100"),
        tax=Decimal("405"),
        total=Decimal("8505")
    )

    result = validate_financial_totals(invoice)

    assert result["passed"] is True


def test_invalid_financial_totals():
    invoice = InvoiceExtraction(
        subtotal=Decimal("8100"),
        tax=Decimal("405"),
        total=Decimal("9000")
    )

    result = validate_financial_totals(invoice)

    assert result["passed"] is False
    assert result["difference"] == "495"

def test_valid_line_item():
    invoice = InvoiceExtraction(
        line_items=[
            LineItem(
                description="Business Cards",
                quantity=Decimal("500"),
                unit_price=Decimal("3"),
                amount=Decimal("1500")
            )
        ]
    )

    results = validate_line_items(invoice)

    assert results[0]["passed"] is True


def test_invalid_line_item():
    invoice = InvoiceExtraction(
        line_items=[
            LineItem(
                description="Business Cards",
                quantity=Decimal("500"),
                unit_price=Decimal("3"),
                amount=Decimal("1600")
            )
        ]
    )

    results = validate_line_items(invoice)

    assert results[0]["passed"] is False
    assert results[0]["difference"] == "100"


def test_missing_line_item_values():
    invoice = InvoiceExtraction(
        line_items=[
            LineItem(
                description="Business Cards",
                quantity=None,
                unit_price=Decimal("3"),
                amount=Decimal("1500")
            )
        ]
    )

    results = validate_line_items(invoice)

    assert results[0]["passed"] is False
    assert results[0]["severity"] == "warning"

def test_line_items_match_subtotal():
    invoice = InvoiceExtraction(
        subtotal=Decimal("8100"),
        line_items=[
            LineItem(
                description="Business Cards",
                quantity=Decimal("500"),
                unit_price=Decimal("3"),
                amount=Decimal("1500")
            ),
            LineItem(
                description="Banner",
                quantity=Decimal("2"),
                unit_price=Decimal("1500"),
                amount=Decimal("3000")
            ),
            LineItem(
                description="Brochure",
                quantity=Decimal("200"),
                unit_price=Decimal("18"),
                amount=Decimal("3600")
            )
        ]
    )

    result = validate_line_items_subtotal(invoice)

    assert result["passed"] is True
    assert result["calculated_subtotal"] == "8100"


def test_line_items_do_not_match_subtotal():
    invoice = InvoiceExtraction(
        subtotal=Decimal("9000"),
        line_items=[
            LineItem(
                quantity=Decimal("2"),
                unit_price=Decimal("100"),
                amount=Decimal("200")
            )
        ]
    )

    result = validate_line_items_subtotal(invoice)

    assert result["passed"] is False
    assert result["difference"] == "8800"


def test_missing_line_item_amount():
    invoice = InvoiceExtraction(
        subtotal=Decimal("500"),
        line_items=[
            LineItem(
                quantity=Decimal("2"),
                unit_price=Decimal("250"),
                amount=None
            )
        ]
    )

    result = validate_line_items_subtotal(invoice)

    assert result["passed"] is False
    assert result["severity"] == "warning"

def test_complete_valid_invoice():
    invoice = InvoiceExtraction(
        subtotal=Decimal("8100"),
        tax=Decimal("405"),
        total=Decimal("8505"),
        line_items=[
            LineItem(
                description="Business Cards",
                quantity=Decimal("500"),
                unit_price=Decimal("3"),
                amount=Decimal("1500")
            ),
            LineItem(
                description="Banner",
                quantity=Decimal("2"),
                unit_price=Decimal("1500"),
                amount=Decimal("3000")
            ),
            LineItem(
                description="Brochure",
                quantity=Decimal("200"),
                unit_price=Decimal("18"),
                amount=Decimal("3600")
            )
        ]
    )

    result = validate_invoice_financials(invoice)

    assert result["document_valid"] is True
    assert result["requires_review"] is False
    assert result["summary"]["errors"] == 0
    assert result["summary"]["warnings"] == 0


def test_invoice_with_financial_discrepancy():
    invoice = InvoiceExtraction(
        subtotal=Decimal("8100"),
        tax=Decimal("405"),
        total=Decimal("9000"),
        line_items=[
            LineItem(
                quantity=Decimal("500"),
                unit_price=Decimal("3"),
                amount=Decimal("1500")
            )
        ]
    )

    result = validate_invoice_financials(invoice)

    assert result["document_valid"] is False
    assert result["requires_review"] is True
    assert result["summary"]["errors"] >= 1