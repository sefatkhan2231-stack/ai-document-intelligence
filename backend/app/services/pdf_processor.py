
import pymupdf

from PIL import Image

from app.services.ocr_processor import (
    extract_text_from_image
)


def extract_pdf_text(file_path: str) -> dict:
    """
    Extract text from digital and scanned PDFs.

    Processing is performed one page at a time.
    Scanned pages are handled using OCR.
    """

    results = []

    digital_pages = 0
    ocr_pages = 0
    failed_pages = 0

    with pymupdf.open(file_path) as pdf:

        total_pages = pdf.page_count

        for page_number, page in enumerate(pdf):

            try:
                # First attempt: digital text extraction
                text = page.get_text("text").strip()

                # Fallback: OCR for scanned or nearly empty pages
                if len(text) < 30:

                    pixmap = page.get_pixmap(
                        matrix=pymupdf.Matrix(2, 2),
                        colorspace=pymupdf.csRGB,
                        alpha=False
                    )

                    image = Image.frombytes(
                        "RGB",
                        [
                            pixmap.width,
                            pixmap.height
                        ],
                        pixmap.samples
                    )

                    text = extract_text_from_image(image)

                    ocr_pages += 1

                    method = "ocr"

                else:

                    digital_pages += 1

                    method = "digital"

                results.append({
                    "page_number": page_number + 1,
                    "method": method,
                    "text": text
                })

            except Exception as exc:

                failed_pages += 1

                results.append({
                    "page_number": page_number + 1,
                    "method": "failed",
                    "text": "",
                    "error": str(exc)
                })

    full_text = "\n\n".join(
        (
            f"--- PAGE {item['page_number']} "
            f"[{item['method'].upper()}] ---\n"
            f"{item['text']}"
        )
        for item in results
    )

    return {
        "document_type": "pdf",
        "total_pages": total_pages,
        "digital_pages": digital_pages,
        "ocr_pages": ocr_pages,
        "failed_pages": failed_pages,
        "extraction_method": "hybrid",
        "text": full_text,
        "pages": results
    }
