
import json

import httpx

from app.schemas.invoice import InvoiceExtraction


OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:3b"


SYSTEM_PROMPT = """
You are an expert financial document information extraction system.

Extract invoice information from the supplied document text.

Rules:

1. Extract only information explicitly supported by the document.
2. Never invent missing values.
3. Use null for missing information.
4. Extract invoice number and date exactly as written.
5. Extract supplier and customer names carefully.
6. Extract subtotal, tax and total as numeric values.
7. Preserve the currency.
8. Extract all clearly identifiable line items.
9. Do not calculate missing amounts.
10. Return valid JSON matching the supplied schema.
11. For each extracted field, provide a source_text quote
    copied exactly from the document.
12. If you cannot find reliable evidence, return null
    for that field and confidence 0.
"""


async def extract_with_ollama(
    text: str
) -> InvoiceExtraction:

    schema = InvoiceExtraction.model_json_schema()

    prompt = f"""
{SYSTEM_PROMPT}

OUTPUT JSON SCHEMA:
{json.dumps(schema)}

DOCUMENT TEXT:
{text}

Return only JSON.
"""

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "format": schema,
        "options": {
            "temperature": 0
        }
    }

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(300.0)
    ) as client:

        response = await client.post(
            OLLAMA_URL,
            json=payload
        )

        response.raise_for_status()

        result = response.json()

    raw_output = result.get("response", "")

    parsed = json.loads(raw_output)

    invoice = InvoiceExtraction.model_validate(
        parsed
    )

    invoice.extraction_method = "ollama"

    return invoice
