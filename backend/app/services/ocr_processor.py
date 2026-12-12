
import os
import shutil

import pytesseract

from PIL import (
    Image,
    ImageOps,
    ImageEnhance,
    ImageFilter
)

from app.core.config import settings



pytesseract.pytesseract.tesseract_cmd = (
    os.getenv("TESSERACT_CMD")
    or shutil.which("tesseract")
    or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

def preprocess_image(image: Image.Image) -> Image.Image:
    """
    Improve image quality before OCR.
    """

    # Convert to grayscale
    image = ImageOps.grayscale(image)

    # Improve contrast
    image = ImageOps.autocontrast(image)

    # Slightly increase sharpness
    image = ImageEnhance.Sharpness(image).enhance(1.5)

    # Apply light noise reduction
    image = image.filter(
        ImageFilter.MedianFilter(size=3)
    )

    # Upscale small images
    if image.width < 1500:
        scale = 1500 / image.width

        image = image.resize(
            (
                1500,
                int(image.height * scale)
            ),
            Image.Resampling.LANCZOS
        )

    return image


def extract_text_from_image(
    image: Image.Image
) -> str:
    """
    Extract text using Tesseract OCR.
    """

    processed = preprocess_image(image)

    config = "--oem 3 --psm 3"

    text = pytesseract.image_to_string(
        processed,
        config=config,
        lang="eng"
    )

    return text.strip()
