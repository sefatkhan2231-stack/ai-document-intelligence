
import hashlib
import os
import uuid

from pathlib import Path, PureWindowsPath

import pymupdf
import pandas as pd
import xlrd

from PIL import Image, UnidentifiedImageError
from openpyxl import load_workbook

from fastapi import UploadFile

from app.core.config import settings


ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".tif",
    ".tiff",
    ".xlsx",
    ".xls",
    ".csv"
}


def get_safe_filename(filename: str) -> str:
    """
    Remove path traversal and keep only the filename.
    """

    filename = filename.replace("\\", "/")
    filename = Path(filename).name.strip()

    if not filename or filename in {".", ".."}:
        raise ValueError("Invalid filename")

    if len(filename) > 255:
        raise ValueError("Filename is too long")

    return filename


def validate_extension(filename: str) -> str:
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension: {extension}"
        )

    return extension


async def save_upload_file(
    file: UploadFile,
    upload_dir: str | None = None
):
    """
    Save uploaded files in chunks.
    Calculate SHA256 without loading the entire
    document into memory.
    """

    upload_dir = upload_dir or settings.UPLOAD_DIR

    os.makedirs(upload_dir, exist_ok=True)

    original_filename = get_safe_filename(
        file.filename or ""
    )

    extension = validate_extension(original_filename)

    stored_filename = (
        f"{uuid.uuid4().hex}{extension}"
    )

    file_path = Path(upload_dir) / stored_filename

    max_size = (
        settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    )

    total_size = 0
    sha256 = hashlib.sha256()

    try:
        with open(file_path, "wb") as output:

            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > max_size:
                    raise ValueError(
                        "File exceeds maximum upload size"
                    )

                sha256.update(chunk)
                output.write(chunk)

        if total_size == 0:
            raise ValueError("Empty file")

        return {
            "original_filename": original_filename,
            "stored_filename": stored_filename,
            "file_path": str(file_path),
            "extension": extension,
            "file_size": total_size,
            "sha256": sha256.hexdigest(),
            "content_type": file.content_type
        }

    except Exception:
        if file_path.exists():
            file_path.unlink()

        raise


def validate_file_integrity(
    file_path: str,
    extension: str
):
    """
    Verify that the uploaded file is readable
    and its contents match its extension.
    """

    path = Path(file_path)

    if not path.exists() or path.stat().st_size == 0:
        raise ValueError("File is missing or empty")

    with open(path, "rb") as f:
        signature = f.read(8)

    # PDF
    if extension == ".pdf":

        if not signature.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF signature")

        try:
            with pymupdf.open(file_path) as pdf:

                if pdf.is_encrypted:
                    raise ValueError(
                        "Password-protected PDFs are not supported"
                    )

                if pdf.page_count == 0:
                    raise ValueError("PDF contains no pages")

        except Exception as exc:
            raise ValueError(
                f"Corrupted or unreadable PDF: {exc}"
            )

    # Images
    elif extension in {
        ".jpg", ".jpeg", ".png", ".tif", ".tiff"
    }:

        try:
            with Image.open(file_path) as image:

                expected_formats = {
                    ".jpg": "JPEG",
                    ".jpeg": "JPEG",
                    ".png": "PNG",
                    ".tif": "TIFF",
                    ".tiff": "TIFF"
                }

                if image.format != expected_formats[extension]:
                    raise ValueError(
                        "Image content does not match extension"
                    )

                image.verify()

        except (
            UnidentifiedImageError,
            OSError
        ) as exc:
            raise ValueError(
                f"Invalid or corrupted image: {exc}"
            )

    # XLSX
    elif extension == ".xlsx":

        try:
            workbook = load_workbook(
                file_path,
                read_only=True,
                data_only=True
            )

            if not workbook.sheetnames:
                raise ValueError(
                    "Excel workbook has no worksheets"
                )

            workbook.close()

        except Exception as exc:
            raise ValueError(
                f"Invalid XLSX file: {exc}"
            )

    # XLS
    elif extension == ".xls":

        try:
            workbook = xlrd.open_workbook(
                file_path,
                on_demand=True
            )

            if workbook.nsheets == 0:
                raise ValueError(
                    "Excel workbook has no worksheets"
                )

            workbook.release_resources()

        except Exception as exc:
            raise ValueError(
                f"Invalid XLS file: {exc}"
            )

    # CSV
    elif extension == ".csv":

        try:
            pd.read_csv(
                file_path,
                nrows=5,
                encoding="utf-8-sig",
                on_bad_lines="error"
            )

        except UnicodeDecodeError:
            try:
                pd.read_csv(
                    file_path,
                    nrows=5,
                    encoding="latin-1",
                    on_bad_lines="error"
                )
            except Exception as exc:
                raise ValueError(
                    f"Invalid CSV file: {exc}"
                )

        except Exception as exc:
            raise ValueError(
                f"Invalid CSV file: {exc}"
            )

    return True
