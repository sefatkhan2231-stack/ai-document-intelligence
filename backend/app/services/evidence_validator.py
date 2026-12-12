
import re

from app.schemas.invoice import InvoiceExtraction


def normalize_for_matching(value: str) -> str:
    return re.sub(
        r"\s+",
        " ",
        value.lower()
    ).strip()


def verify_invoice_evidence(
    invoice: InvoiceExtraction,
    original_text: str
) -> InvoiceExtraction:

    normalized_document = normalize_for_matching(
        original_text
    )

    fields = [
        "invoice_number",
        "invoice_date",
        "supplier_name",
        "customer_name",
        "subtotal",
        "tax",
        "total",
        "currency"
    ]

    for field in fields:

        value = getattr(invoice, field)

        if value is None:
            continue

        evidence = invoice.field_evidence.get(field)

        if evidence is None or not evidence.source_text:

            setattr(invoice, field, None)

            invoice.requires_review = True
            invoice.review_reasons.append(
                f"Missing source evidence for {field}"
            )

            continue

        source = normalize_for_matching(
            evidence.source_text
        )

        if source not in normalized_document:

            setattr(invoice, field, None)

            evidence.confidence = 0.0

            invoice.requires_review = True
            invoice.review_reasons.append(
                f"Unverified source evidence for {field}"
            )

    return invoice
