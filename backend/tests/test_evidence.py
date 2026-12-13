from decimal import Decimal

from app.schemas.invoice import FieldEvidence, InvoiceExtraction
from app.services.evidence_validator import verify_invoice_evidence
from app.services.rule_extractor import extract_invoice_rules


def test_comma_separated_amounts_keep_evidence():
    text = "Subtotal: 104,000\nVAT: 15,600\nGrand Total: 119,600 BDT\n"

    result = verify_invoice_evidence(extract_invoice_rules(text), text)

    assert result.subtotal == Decimal("104000")
    assert result.tax == Decimal("15600")
    assert result.total == Decimal("119600")


def test_total_that_disagrees_with_evidence_is_rejected():
    text = "Invoice Total: 119600"
    invoice = InvoiceExtraction(
        total=Decimal("999999"),
        field_evidence={
            "total": FieldEvidence(value="999999", confidence=0.9, source_text=text)
        },
    )

    result = verify_invoice_evidence(invoice, text)

    assert result.total is None
    assert result.requires_review


def test_label_only_quotes_are_resolved_from_document():
    text = "Subtotal:\n6420.00\nTax (5%):\n321.00\nTotal:\n6741.00"
    values = {"subtotal": "6420.00", "tax": "321.00", "total": "6741.00"}
    quotes = {"subtotal": "Subtotal:", "tax": "Tax (5%):", "total": "Subtotal:"}
    invoice = InvoiceExtraction(
        **{k: Decimal(v) for k, v in values.items()},
        field_evidence={
            k: FieldEvidence(value=v, source_text=quotes[k])
            for k, v in values.items()
        },
    )

    result = verify_invoice_evidence(invoice, text)

    assert result.total == Decimal("6741.00")
    assert result.subtotal and result.tax


def test_subtotal_is_not_accepted_as_total():
    text = "Subtotal:\n6420.00\nTotal:\n6741.00"
    invoice = InvoiceExtraction(
        total=Decimal("6420.00"),
        field_evidence={"total": FieldEvidence(value="6420.00", source_text="Total:")},
    )

    assert verify_invoice_evidence(invoice, text).total is None


def test_csv_amounts_are_checked_against_their_column():
    header = "invoice_number,amount,subtotal,tax,total"
    text = f"{header}\nINV-1005,8400,14400,720,15120"

    def run(total):
        invoice = InvoiceExtraction(
            total=Decimal(total),
            field_evidence={"total": FieldEvidence(value=total, source_text="INV-1005")},
        )
        return verify_invoice_evidence(invoice, text).total

    assert run("15120") == Decimal("15120")
    assert run("14400") is None

def test_amount_without_a_matching_label_is_rejected():
    text = "Previous Invoice Total: 8505\nCurrent balance 9200"
    invoice = InvoiceExtraction(
        total=Decimal("8505"),
        field_evidence={
            "total": FieldEvidence(value="8505", confidence=1, source_text=text)
        },
    )

    assert verify_invoice_evidence(invoice, text).total is None


def test_quote_with_literal_newlines_and_skipped_line():
    text = "INVOICE\n\nVendor: Meghna\nInvoice Number: INV-1002"

    def run(quote):
        invoice = InvoiceExtraction(
            invoice_number="INV-1002",
            field_evidence={
                "invoice_number": FieldEvidence(value="INV-1002", source_text=quote)
            },
        )
        return verify_invoice_evidence(invoice, text).invoice_number

    assert run("INVOICE\\n\\nInvoice Number: INV-1002") == "INV-1002"
    assert run("RECEIPT\\n\\nInvoice Number: INV-1002") is None


def test_pipe_separated_spreadsheet_amounts():
    text = " | | Subtotal | 4200.0\n | | Tax (5%) | 210.0\n | | Total | 4410.0"
    values = {"subtotal": "4200.0", "tax": "210.0", "total": "4410.0"}
    invoice = InvoiceExtraction(
        **{k: Decimal(v) for k, v in values.items()},
        field_evidence={
            k: FieldEvidence(value=v, source_text=line)
            for (k, v), line in zip(values.items(), text.splitlines())
        },
    )

    result = verify_invoice_evidence(invoice, text)

    assert (result.subtotal, result.tax, result.total) == (4200, 210, 4410)
    assert result.review_reasons == []