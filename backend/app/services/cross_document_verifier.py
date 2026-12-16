
import re
from decimal import Decimal, InvalidOperation

from app.models.document import Document
from app.schemas.invoice import InvoiceExtraction


TOLERANCE = Decimal("0.01")


def normalize_text(value: str | None) -> str:
    if value is None:
        return ""

    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def to_decimal(value) -> Decimal | None:
    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def get_invoice_data(document: Document) -> InvoiceExtraction:
    """Convert stored extraction JSON into the invoice schema."""

    stored_data = document.extracted_data or {}

    invoice_fields = InvoiceExtraction.model_fields.keys()

    invoice_data = {
        key: stored_data[key]
        for key in invoice_fields
        if key in stored_data
    }

    return InvoiceExtraction.model_validate(invoice_data)


def compare_text_field(
    field: str,
    value_a: str | None,
    value_b: str | None
) -> dict:
    if not value_a or not value_b:
        return {
            "field": field,
            "status": "not_verifiable",
            "value_a": value_a,
            "value_b": value_b,
            "message": "One or both documents are missing this field."
        }

    matched = normalize_text(value_a) == normalize_text(value_b)

    return {
        "field": field,
        "status": "matched" if matched else "mismatch",
        "value_a": value_a,
        "value_b": value_b,
        "message": (
            "Values match."
            if matched
            else "Values differ between documents."
        )
    }


def compare_decimal_field(
    field: str,
    value_a: Decimal | None,
    value_b: Decimal | None,
    tolerance: Decimal = TOLERANCE
) -> dict:
    if value_a is None or value_b is None:
        return {
            "field": field,
            "status": "not_verifiable",
            "value_a": str(value_a) if value_a is not None else None,
            "value_b": str(value_b) if value_b is not None else None,
            "difference": None,
            "message": "One or both documents are missing this amount."
        }

    difference = abs(value_a - value_b)
    matched = difference <= tolerance

    return {
        "field": field,
        "status": "matched" if matched else "mismatch",
        "value_a": str(value_a),
        "value_b": str(value_b),
        "difference": str(difference),
        "message": (
            "Amounts match."
            if matched
            else "Amounts differ between documents."
        )
    }


def compare_line_items(
    items_a: list,
    items_b: list
) -> dict:
    """
    Compare line items by position.

    This is a conservative comparison: it does not attempt to
    reorder or guess which differently ordered items correspond.
    """

    if not items_a or not items_b:
        return {
            "field": "line_items",
            "status": "not_verifiable",
            "message": "One or both documents have no line items.",
            "items": []
        }

    if len(items_a) != len(items_b):
        return {
            "field": "line_items",
            "status": "mismatch",
            "message": "The documents contain different numbers of line items.",
            "count_a": len(items_a),
            "count_b": len(items_b),
            "items": []
        }

    comparisons = []

    for index, (item_a, item_b) in enumerate(
        zip(items_a, items_b),
        start=1
    ):
        fields = [
            compare_text_field(
                "description",
                item_a.description,
                item_b.description
            ),
            compare_decimal_field(
                "quantity",
                item_a.quantity,
                item_b.quantity
            ),
            compare_decimal_field(
                "unit_price",
                item_a.unit_price,
                item_b.unit_price
            ),
            compare_decimal_field(
                "amount",
                item_a.amount,
                item_b.amount
            )
        ]

        comparisons.append({
            "line_number": index,
            "status": (
                "mismatch"
                if any(f["status"] == "mismatch" for f in fields)
                else (
                    "not_verifiable"
                    if any(f["status"] == "not_verifiable" for f in fields)
                    else "matched"
                )
            ),
            "fields": fields
        })

    overall_status = (
        "mismatch"
        if any(item["status"] == "mismatch" for item in comparisons)
        else (
            "not_verifiable"
            if any(item["status"] == "not_verifiable" for item in comparisons)
            else "matched"
        )
    )

    return {
        "field": "line_items",
        "status": overall_status,
        "message": "Line items compared by position.",
        "items": comparisons
    }


def verify_cross_documents(
    document_a: Document,
    document_b: Document
) -> dict:
    """Compare two extracted invoices from separate documents."""

    if document_a.id == document_b.id:
        return {
            "comparable": False,
            "status": "invalid_comparison",
            "requires_review": True,
            "message": "Cannot compare a document with itself.",
            "comparisons": []
        }

    invoice_a = get_invoice_data(document_a)
    invoice_b = get_invoice_data(document_b)

    # Verify that both documents refer to the same invoice.
    supplier_a = normalize_text(invoice_a.supplier_name)
    supplier_b = normalize_text(invoice_b.supplier_name)

    number_a = normalize_text(invoice_a.invoice_number)
    number_b = normalize_text(invoice_b.invoice_number)

    if not supplier_a or not supplier_b or not number_a or not number_b:
        return {
            "comparable": False,
            "status": "insufficient_information",
            "requires_review": True,
            "message": (
                "Supplier name or invoice number is missing. "
                "The documents cannot be reliably matched."
            ),
            "comparisons": []
        }

    if supplier_a != supplier_b or number_a != number_b:
        return {
            "comparable": False,
            "status": "different_invoices",
            "requires_review": False,
            "message": (
                "The documents do not appear to describe the same invoice."
            ),
            "invoice_identity": {
                "supplier_a": invoice_a.supplier_name,
                "supplier_b": invoice_b.supplier_name,
                "invoice_number_a": invoice_a.invoice_number,
                "invoice_number_b": invoice_b.invoice_number
            },
            "comparisons": []
        }

    comparisons = [
        compare_text_field(
            "invoice_date",
            invoice_a.invoice_date,
            invoice_b.invoice_date
        ),
        compare_text_field(
            "supplier_name",
            invoice_a.supplier_name,
            invoice_b.supplier_name
        ),
        compare_text_field(
            "customer_name",
            invoice_a.customer_name,
            invoice_b.customer_name
        ),
        compare_text_field(
            "currency",
            invoice_a.currency,
            invoice_b.currency
        ),
        compare_decimal_field(
            "subtotal",
            invoice_a.subtotal,
            invoice_b.subtotal
        ),
        compare_decimal_field(
            "tax",
            invoice_a.tax,
            invoice_b.tax
        ),
        compare_decimal_field(
            "total",
            invoice_a.total,
            invoice_b.total
        ),
        compare_line_items(
            invoice_a.line_items,
            invoice_b.line_items
        ),
        compare_text_field(
            "invoice_number",
            invoice_a.invoice_number,
            invoice_b.invoice_number
        ),
    ]

    mismatches = sum(
        result["status"] == "mismatch"
        for result in comparisons
    )

    unverifiable = sum(
        result["status"] == "not_verifiable"
        for result in comparisons
    )

    if mismatches:
        status = "mismatch"
    elif unverifiable:
        status = "partially_verifiable"
    else:
        status = "matched"

    return {
        "comparable": True,
        "status": status,
        "requires_review": mismatches > 0 or unverifiable > 0,
        "summary": {
            "total_checks": len(comparisons),
            "matched": sum(
                result["status"] == "matched"
                for result in comparisons
            ),
            "mismatches": mismatches,
            "not_verifiable": unverifiable
        },
        "documents": {
            "document_a": {
                "document_id": document_a.id,
                "filename": document_a.original_filename,
                "format": document_a.file_extension
            },
            "document_b": {
                "document_id": document_b.id,
                "filename": document_b.original_filename,
                "format": document_b.file_extension
            }
        },
        "message": (
            "The documents contain conflicting information."
            if mismatches
            else (
                "The documents were compared, but some fields "
                "could not be verified."
                if unverifiable
                else "All compared invoice fields match."
            )
        ),
        "comparisons": comparisons
    }
