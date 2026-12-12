
from pathlib import Path

from PIL import Image

from app.services.pdf_processor import extract_pdf_text
from app.services.ocr_processor import extract_text_from_image

from app.services.spreadsheet_processor import (
    extract_xlsx,
    extract_xls,
    extract_csv
)


def extract_image_text(file_path: str) -> dict:
    """
    Process single and multipage image files.
    TIFF files may contain multiple frames.
    """

    pages = []

    with Image.open(file_path) as image:

        frame_count = getattr(image, "n_frames", 1)

        for index in range(frame_count):

            image.seek(index)

            frame = image.convert("RGB")

            text = extract_text_from_image(frame)

            pages.append({
                "page_number": index + 1,
                "method": "ocr",
                "text": text
            })

    full_text = "\n\n".join(
        f"--- PAGE {page['page_number']} ---\n{page['text']}"
        for page in pages
    )

    return {
        "document_type": "image",
        "total_pages": len(pages),
        "extraction_method": "tesseract",
        "pages": pages,
        "text": full_text
    }


def extract_document(file_path: str) -> dict:
    """
    Unified extraction entry point.
    """

    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":
        return extract_pdf_text(file_path)

    elif extension in {
        ".jpg", ".jpeg", ".png", ".tif", ".tiff"
    }:
        return extract_image_text(file_path)

    elif extension == ".xlsx":
        return extract_xlsx(file_path)

    elif extension == ".xls":
        return extract_xls(file_path)

    elif extension == ".csv":
        return extract_csv(file_path)

    else:
        raise ValueError(
            f"Unsupported document type: {extension}"
        )
