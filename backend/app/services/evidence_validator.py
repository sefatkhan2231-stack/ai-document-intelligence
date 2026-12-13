import csv
import re
from decimal import Decimal, InvalidOperation

from app.schemas.invoice import InvoiceExtraction, FieldEvidence


AMOUNT_FIELDS = {"subtotal", "tax", "total"}

FIELDS = [
    "invoice_number", "invoice_date", "supplier_name", "customer_name",
    "subtotal", "tax", "total", "currency"
]

CURRENCY_ALIASES = {
    "BDT": ["bdt", "৳", "tk"],
    "USD": ["usd", "$"],
    "EUR": ["eur", "€"],
    "GBP": ["gbp", "£"],
    "INR": ["inr", "₹"],
}

NUMBER_PATTERN = r"(?<![\d.,])-?\d+(?:,\d+)*(?:\.\d+)?(?![\d])"


# A label, then its amount on the same line or the next one
AMOUNT_LABELS = {
    "subtotal": r"\bsub[ \t-]?total\b",
    "tax": r"\b(?:vat|tax|gst)\b(?:[ \t]*amount)?(?:[ \t]*\(?[\d.]+[ \t]*%\)?)?",
    "total": r"(?:\bgrand[ \t]*total\b|\btotal[ \t]*due\b|\bamount[ \t]*due\b|\btotal[ \t]*amount\b|^[ \t,|]*(?:invoice[ \t]*)?total\b)",
}


def find_labelled_amount(field: str, value, text: str) -> str | None:
    pattern = (
        AMOUNT_LABELS[field]
        + r"[\s:,|\-]*(?:BDT|USD|EUR|INR|৳|\$)?[ \t]*(\d+(?:,\d+)*(?:\.\d+)?)"
    )
    for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
        if to_decimal(match.group(1)) == value:
            return match.group(0).strip(" \t\r\n,|")
    return None


AMOUNT_COLUMNS = {
    "subtotal": {"subtotal", "sub_total"},
    "tax": {"tax", "vat", "gst", "tax_amount"},
    "total": {"total", "grand_total", "total_amount", "amount_due"},
}


def find_column_amount(field: str, value, text: str) -> str | None:
    """For CSV text: return the row whose matching column holds the value."""
    column = None

    for line in text.splitlines():
        cells = next(csv.reader([line]), [])

        if column is None:
            names = [c.strip().lower().replace(" ", "_") for c in cells]
            if len(names) > 1:
                column = next(
                    (i for i, n in enumerate(names) if n in AMOUNT_COLUMNS[field]),
                    None
                )
        elif column < len(cells) and to_decimal(cells[column]) == value:
            return line

    return None


def normalize_for_matching(value: str) -> str:
    return re.sub(r"\s+", " ", value.lower()).strip()


def to_decimal(value) -> Decimal | None:
    cleaned = re.sub(r"[^\d.\-]", "", str(value))
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def values_agree(field: str, extracted, recorded: str) -> bool:
    if field in AMOUNT_FIELDS:
        return to_decimal(recorded) == extracted
    return normalize_for_matching(recorded) == normalize_for_matching(str(extracted))


def quote_supports(field: str, value, quote: str) -> bool:
    if field in AMOUNT_FIELDS:
        return any(
            to_decimal(number) == value
            for number in re.findall(NUMBER_PATTERN, quote)
        )

    if field == "currency":
        aliases = CURRENCY_ALIASES.get(str(value).upper(), [str(value).lower()])
        return any(alias in quote for alias in aliases)

    needle = re.escape(normalize_for_matching(str(value)))
    return re.search(rf"(?<!\w){needle}(?!\w)", quote) is not None


def repair_quote(field: str, value, quote: str, text: str) -> str:
    """
    Undo literal "\\n" sequences. If the model skipped lines, keep the line
    holding the value, but only when every quoted line is really in the text.
    """
    quote = (
        quote.replace("\\r", "\r").replace("\\n", "\n").replace("\\t", "\t")
    )
    document = normalize_for_matching(text)

    if normalize_for_matching(quote) in document:
        return quote

    parts = [normalize_for_matching(p) for p in quote.splitlines() if p.strip()]

    if parts and all(part in document for part in parts):
        for part in parts:
            if quote_supports(field, value, part):
                return part

    return quote


def verify_invoice_evidence(
    invoice: InvoiceExtraction,
    original_text: str
) -> InvoiceExtraction:

    document = normalize_for_matching(original_text)

    for field in FIELDS:

        value = getattr(invoice, field)

        if value is None:
            continue

        evidence = invoice.field_evidence.get(field)
        reason = None
        lines = original_text.splitlines()
        found = None

        if evidence and evidence.source_text:
            evidence.source_text = repair_quote(
                field, value, evidence.source_text, original_text
            )

        if field in AMOUNT_FIELDS:
            found = (
                find_labelled_amount(field, value, original_text)
                or find_column_amount(field, value, original_text)
            )
            # Never overwrite a quote that is not in the document:
            # leave it in place so the check below rejects it
            if found and evidence and (
                not evidence.source_text
                or normalize_for_matching(evidence.source_text) in document
            ):
                evidence.source_text = found

        elif evidence and evidence.source_text:
            # Widen a partial quote to the full line or CSV row
            quote = normalize_for_matching(evidence.source_text)
            for line in lines:
                if quote in normalize_for_matching(line):
                    evidence.source_text = line
                    break

        elif field == "currency":
            for line in lines:
                if quote_supports(field, value, normalize_for_matching(line)):
                    evidence = FieldEvidence(
                        value=str(value), confidence=0.7, source_text=line
                    )
                    invoice.field_evidence[field] = evidence
                    break

        if evidence is None or not evidence.source_text:
            reason = f"Missing source evidence for {field}"
        else:
            quote = normalize_for_matching(evidence.source_text)

            if quote not in document:
                reason = f"Unverified source evidence for {field}"
            elif evidence.value is not None and not values_agree(field, value, evidence.value):
                reason = f"Evidence value disagrees with {field}"
            elif field in AMOUNT_FIELDS and not found:
                reason = f"Could not verify {field} against its label or column"
            elif field not in AMOUNT_FIELDS and not quote_supports(field, value, quote):
                reason = f"Source evidence does not contain {field}"

        # The model's own confidence is only an estimate
        if not reason and evidence:
            evidence.confidence = (
                0.95 if field in AMOUNT_FIELDS
                else min(evidence.confidence, 0.9)
            )

        if reason:
            setattr(invoice, field, None)
            if evidence:
                evidence.confidence = 0.0
            invoice.requires_review = True
            invoice.review_reasons.append(reason)

    return invoice