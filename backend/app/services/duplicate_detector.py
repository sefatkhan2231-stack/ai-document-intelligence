import re
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from app.models.document import Document
from app.schemas.invoice import InvoiceExtraction


def normalize_text(value: str | None) -> str:
    """Normalize text for comparison."""
    if not value:
        return ""

    return re.sub(r"[^a-z0-9]", "", value.lower())


def to_decimal(value) -> Decimal | None:
    """Safely convert a value to Decimal."""
    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def detect_duplicate_invoice(
    db: Session,
    invoice: InvoiceExtraction,
    current_document_id: str,
    owner_id: str
) -> dict:
    """
    Find previously extracted invoices with the same
    supplier and invoice number.
    """

    invoice_number = normalize_text(invoice.invoice_number)
    supplier_name = normalize_text(invoice.supplier_name)

    # Without these fields, reliable matching is impossible.
    if not invoice_number or not supplier_name:
        return {
            "duplicate_found": False,
            "requires_review": True,
            "classification": "insufficient_information",
            "message": (
                "Supplier name or invoice number is missing. "
                "Duplicate detection could not be completed."
            ),
            "matches": []
        }

    # Find previously extracted documents with the same invoice number.
    # We compare supplier names in Python afterward.
    candidates = (
        db.query(Document)
        .filter(
            Document.owner_id == owner_id,
            Document.id != current_document_id,
            Document.extracted_data.isnot(None),
            Document.extracted_data["invoice_number"].as_string()
            == invoice.invoice_number
        )
        .all()
    )

    matches = []

    for document in candidates:
        existing = document.extracted_data or {}

        existing_supplier = normalize_text(
            existing.get("supplier_name")
        )

        existing_number = normalize_text(
            existing.get("invoice_number")
        )

        if (
            existing_supplier != supplier_name
            or existing_number != invoice_number
        ):
            continue

        existing_date = existing.get("invoice_date")
        existing_total = to_decimal(existing.get("total"))

        current_total = to_decimal(invoice.total)

        same_date = (
            existing_date is not None
            and invoice.invoice_date is not None
            and existing_date == invoice.invoice_date
        )

        same_total = (
            existing_total is not None
            and current_total is not None
            and existing_total == current_total
        )

        if same_date and same_total:
            classification = "exact_business_duplicate"
        else:
            classification = "possible_duplicate"

        matches.append({
            "document_id": document.id,
            "filename": document.original_filename,
            "classification": classification,
            "existing_invoice_date": existing_date,
            "existing_total": (
                str(existing_total)
                if existing_total is not None
                else None
            )
        })

    if not matches:
        return {
            "duplicate_found": False,
            "requires_review": False,
            "classification": "no_duplicate",
            "message": "No matching invoice was found.",
            "matches": []
        }

    exact_matches = [
        match for match in matches
        if match["classification"] == "exact_business_duplicate"
    ]

    return {
        "duplicate_found": True,
        "requires_review": True,
        "classification": (
            "exact_business_duplicate"
            if exact_matches
            else "possible_duplicate"
        ),
        "message": (
            "An identical business invoice was found."
            if exact_matches
            else "A matching invoice number was found, "
                 "but its date or total differs."
        ),
        "matches": matches
    }