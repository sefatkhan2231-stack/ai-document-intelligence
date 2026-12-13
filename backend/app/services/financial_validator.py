
from decimal import Decimal
from app.schemas.invoice import InvoiceExtraction


def validate_financial_totals(
    invoice: InvoiceExtraction,
    tolerance: Decimal = Decimal("0.01")
) -> dict:
    """
    Validate whether subtotal + tax equals total.
    """

    subtotal = invoice.subtotal
    tax = invoice.tax
    total = invoice.total

    # Cannot validate if required values are missing
    if subtotal is None or total is None:
        return {
            "rule": "subtotal_plus_tax_equals_total",
            "passed": False,
            "severity": "warning",
            "message": "Missing subtotal or total. Manual review required.",
            "difference": None
        }

    # Treat missing tax as zero for this calculation
    if tax is None:
        tax = Decimal("0")

    expected_total = subtotal + tax
    difference = abs(expected_total - total)

    passed = difference <= tolerance

    return {
        "rule": "subtotal_plus_tax_equals_total",
        "passed": passed,
        "severity": "info" if passed else "error",
        "message": (
            "Financial totals are consistent."
            if passed
            else "Subtotal plus tax does not equal the invoice total."
        ),
        "expected_total": str(expected_total),
        "actual_total": str(total),
        "difference": str(difference)
    }


def validate_line_items(invoice: InvoiceExtraction) -> list[dict]:
    """
    Validate quantity × unit price against line-item amount.
    """

    results = []

    for index, item in enumerate(invoice.line_items):

        if (
            item.quantity is None
            or item.unit_price is None
            or item.amount is None
        ):
            results.append({
                "rule": "quantity_times_unit_price",
                "line_number": index + 1,
                "passed": False,
                "severity": "warning",
                "message": "Missing quantity, unit price, or amount."
            })
            continue

        expected_amount = item.quantity * item.unit_price
        difference = abs(expected_amount - item.amount)

        passed = difference <= Decimal("0.01")

        results.append({
            "rule": "quantity_times_unit_price",
            "line_number": index + 1,
            "passed": passed,
            "severity": "info" if passed else "error",
            "expected_amount": str(expected_amount),
            "actual_amount": str(item.amount),
            "difference": str(difference),
            "message": (
                "Line item calculation is correct."
                if passed
                else "Quantity × unit price does not equal amount."
            )
        })

    return results



def validate_line_items_subtotal(
    invoice: InvoiceExtraction,
    tolerance: Decimal = Decimal("0.01")
) -> dict:
    """
    Validate whether the sum of line-item amounts
    matches the invoice subtotal.
    """

    if invoice.subtotal is None:
        return {
            "rule": "line_items_sum_equals_subtotal",
            "passed": False,
            "severity": "warning",
            "message": "Invoice subtotal is missing.",
            "difference": None
        }

    if not invoice.line_items:
        return {
            "rule": "line_items_sum_equals_subtotal",
            "passed": False,
            "severity": "warning",
            "message": "No line items available for validation.",
            "difference": None
        }

    if any(item.amount is None for item in invoice.line_items):
        return {
            "rule": "line_items_sum_equals_subtotal",
            "passed": False,
            "severity": "warning",
            "message": "One or more line-item amounts are missing.",
            "difference": None
        }

    calculated_subtotal = sum(
        (item.amount for item in invoice.line_items),
        Decimal("0")
    )

    difference = abs(calculated_subtotal - invoice.subtotal)

    passed = difference <= tolerance

    return {
        "rule": "line_items_sum_equals_subtotal",
        "passed": passed,
        "severity": "info" if passed else "error",
        "calculated_subtotal": str(calculated_subtotal),
        "actual_subtotal": str(invoice.subtotal),
        "difference": str(difference),
        "message": (
            "Line-item sum matches invoice subtotal."
            if passed
            else "Line-item sum does not match invoice subtotal."
        )
    }



def validate_invoice_financials(
    invoice: InvoiceExtraction
) -> dict:
    """
    Run all financial validation checks for an invoice.
    """

    checks = []

    # Check 1: Subtotal + tax = total
    checks.append(
        validate_financial_totals(invoice)
    )

    # Check 2: Quantity × unit price = amount
    line_item_results = validate_line_items(invoice)

    checks.extend(line_item_results)

    # Check 3: Sum of line items = subtotal
    checks.append(
        validate_line_items_subtotal(invoice)
    )

    errors = [
        check for check in checks
        if check["severity"] == "error"
    ]

    warnings = [
        check for check in checks
        if check["severity"] == "warning"
    ]

    passed_checks = [
        check for check in checks
        if check["passed"]
    ]

    return {
        "document_valid": len(errors) == 0 and len(warnings) == 0,
        "requires_review": len(errors) > 0 or len(warnings) > 0,
        "summary": {
            "total_checks": len(checks),
            "passed": len(passed_checks),
            "errors": len(errors),
            "warnings": len(warnings)
        },
        "checks": checks
    }
