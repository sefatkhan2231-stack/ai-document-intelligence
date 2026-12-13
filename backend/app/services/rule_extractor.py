import re

from decimal import Decimal, InvalidOperation

from app.schemas.invoice import (
    InvoiceExtraction,
    FieldEvidence
)


def clean_amount(value: str):
    """
    Convert financial text into Decimal.
    """

    if not value:
        return None

    value = value.strip()
    value = value.replace(",", "")
    value = value.replace(" ", "")

    value = re.sub(
        r"^(BDT|USD|EUR|INR|৳|\$|€|£)",
        "",
        value,
        flags=re.IGNORECASE
    )

    value = value.rstrip("%")

    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def find_field(
    text: str,
    patterns: list[str],
    flags=re.IGNORECASE
):
    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            flags
        )

        if match:
            return match.group(1).strip()

    return None


def get_evidence(
    text: str,
    value: str | None,
    page_number: int | None = None,
    search_value: str | None = None
):
    if not value:
        return FieldEvidence()

    needle = search_value or value
    # Whole-token match, so "15" is not found inside "2015"
    match = re.search(
        rf"(?<![\w.,]){re.escape(needle)}(?![\w]|[.,]\d)",
        text,
        re.IGNORECASE
    )
    position = match.start() if match else -1

    # Currency symbols can sit directly against digits
    if position == -1 and needle in "৳$€£":
        position = text.find(needle)

    if position == -1:
        return FieldEvidence(
            value=value,
            confidence=0.0,
            page_number=page_number
        )

    start = max(0, position - 60)
    end = min(
        len(text),
        position + len(needle) + 60
    )

    return FieldEvidence(
        value=value,
        confidence=0.90,
        page_number=page_number,
        source_text=text[start:end]
    )


def extract_invoice_rules(text: str):
    """
    Baseline invoice extraction using regex rules.
    """

    invoice_number = find_field(
        text,
        [
            r"invoice\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9\-\/]+)",
            r"bill\s*(?:number|no\.?)\s*[:\-]?\s*([A-Z0-9\-\/]+)"
        ]
    )

    invoice_date = find_field(
        text,
        [
            r"invoice\s*date\s*[:\-]?\s*([0-9]{1,4}[\/\-.][0-9]{1,2}[\/\-.][0-9]{1,4})",
            r"date\s*[:\-]?\s*([0-9]{1,4}[\/\-.][0-9]{1,2}[\/\-.][0-9]{1,4})"
        ]
    )

    supplier = find_field(
        text,
        [
            r"supplier\s*(?:name)?\s*[:\-]?\s*([^\n]+)",
            r"vendor\s*(?:name)?\s*[:\-]?\s*([^\n]+)"
        ]
    )

    customer = find_field(
        text,
        [
            r"(?:bill\s*to|customer\s*(?:name)?)\s*[:\-]?\s*([^\n]+)"
        ]
    )

    subtotal_raw = find_field(
        text,
        [
            r"sub[\s-]?total\s*[:\-]?\s*(?:BDT|USD|EUR|INR|৳|\$)?\s*([0-9,]+(?:\.[0-9]{1,2})?)"
        ]
    )

    tax_raw = find_field(
        text,
        [
            r"\b(?:vat|tax|gst)\b\s*(?:amount)?\s*(?:\(?\s*[0-9]+(?:\.[0-9]+)?\s*%\s*\)?)?\s*[:\-]?\s*(?:BDT|USD|EUR|INR|৳|\$)?\s*([0-9,]+(?:\.[0-9]{1,2})?)"
        ]
    )

    total_raw = find_field(
        text,
        [
            r"\bgrand\s*total\b\s*[:\-]?\s*(?:BDT|USD|EUR|INR|৳|\$)?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
            r"(?<!sub )(?<!sub-)\b(?:total\s*due|amount\s*due|total\s*amount)\b\s*[:\-]?\s*(?:BDT|USD|EUR|INR|৳|\$)?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
            r"(?m)^[ \t]*total\b\s*[:\-]?\s*(?:BDT|USD|EUR|INR|৳|\$)?\s*([0-9,]+(?:\.[0-9]{1,2})?)"
        ]
    )

    subtotal = clean_amount(subtotal_raw)
    tax = clean_amount(tax_raw)
    total = clean_amount(total_raw)

    currency = find_field(
        text,
        [
            r"\b(BDT|USD|EUR|INR|GBP)\b",
        ]
    )

    if not currency:
        if "৳" in text:
            currency = "BDT"
        elif "$" in text:
            currency = "USD"
        elif "€" in text:
            currency = "EUR"
        elif "£" in text:
            currency = "GBP"

    invoice = InvoiceExtraction(
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        supplier_name=supplier,
        customer_name=customer,
        subtotal=subtotal,
        tax=tax,
        total=total,
        currency=currency,
        extraction_method="rules"
    )

    symbols = {"BDT": "৳", "USD": "$", "EUR": "€", "GBP": "£"}
    currency_raw = currency

    if currency and currency.lower() not in text.lower():
        currency_raw = symbols.get(currency)

    raw_evidence_values = {
        "currency": currency_raw,
        "subtotal": subtotal_raw,
        "tax": tax_raw,
        "total": total_raw,
    }

    for field in [
        "invoice_number",
        "invoice_date",
        "supplier_name",
        "customer_name",
        "subtotal",
        "tax",
        "total",
        "currency"
    ]:
        value = getattr(invoice, field)

        invoice.field_evidence[field] = get_evidence(
            text,
            str(value) if value is not None else None,
            search_value=raw_evidence_values.get(field)
        )

    missing_fields = [
        field
        for field in [
            "invoice_number",
            "invoice_date",
            "supplier_name",
            "customer_name",
            "total"
        ]
        if getattr(invoice, field) is None
    ]

    if missing_fields:
        invoice.requires_review = True
        invoice.review_reasons.append(
            "Missing fields: " + ", ".join(missing_fields)
        )

    return invoice