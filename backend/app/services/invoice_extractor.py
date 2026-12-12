
from app.core.config import settings

from app.services.rule_extractor import (
    extract_invoice_rules
)

from app.services.llm_extractor import (
    extract_with_ollama
)

from app.services.text_preprocessor import (
    select_invoice_context,
    normalize_text
)

from app.services.evidence_validator import (
    verify_invoice_evidence
)


async def extract_invoice(text: str):

    text = normalize_text(text)

    if not text:
        raise ValueError(
            "No extracted document text available"
        )

    provider = settings.EXTRACTION_PROVIDER.lower()

    if provider == "ollama":

        try:

            context = select_invoice_context(
                text,
                max_chars=12000
            )

            invoice = await extract_with_ollama(
                context
            )

            invoice.extraction_method = "ollama"

        except Exception as exc:

            # Safe fallback: never lose the document
            invoice = extract_invoice_rules(text)

            invoice.extraction_method = "rules_fallback"

            invoice.requires_review = True

            invoice.review_reasons.append(
                f"AI extraction failed; rules fallback used: {str(exc)[:200]}"
            )

    else:

        invoice = extract_invoice_rules(text)

    invoice = verify_invoice_evidence(
        invoice,
        text
    )

    if invoice.extraction_method in {
        "rules",
        "rules_fallback"
    }:
        invoice.requires_review = True

        invoice.review_reasons.append(
            "Rule-based extraction requires human verification"
        )

    return invoice
