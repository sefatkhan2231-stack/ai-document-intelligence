
from pathlib import Path

import pytest

from app.services.document_extractor import (
    extract_document
)


SAMPLE_DIR = Path("..") / "sample_documents"


@pytest.mark.parametrize(
    "filename",
    [
        "invoice.pdf",
        "invoice.jpg",
        "invoice.png",
        "invoice.tiff",
        "invoice.xlsx",
        "invoice.xls",
        "invoice.csv"
    ]
)
def test_document_extraction(filename):

    file_path = SAMPLE_DIR / filename

    if not file_path.exists():
        pytest.skip(f"Sample file missing: {filename}")

    result = extract_document(str(file_path))

    assert "text" in result
    assert "document_type" in result
    assert "extraction_method" in result

    assert isinstance(result["text"], str)


def test_unsupported_extension():

    with pytest.raises(ValueError):

        extract_document("invoice.docx")
