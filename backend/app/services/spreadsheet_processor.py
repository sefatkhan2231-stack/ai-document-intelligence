
import csv

import pandas as pd

from openpyxl import load_workbook
import xlrd


def extract_xlsx(file_path: str) -> dict:
    """
    Extract all worksheets from XLSX files.
    """

    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    sheets = []
    all_text = []

    try:
        for worksheet in workbook.worksheets:

            rows = []
            sheet_text = []

            for row in worksheet.iter_rows(
                values_only=True
            ):

                values = [
                    str(value).strip()
                    if value is not None else ""
                    for value in row
                ]

                if not any(values):
                    continue

                rows.append(values)

                line = " | ".join(values)

                sheet_text.append(line)

            text = "\n".join(sheet_text)

            sheets.append({
                "sheet_name": worksheet.title,
                "row_count": len(rows),
                "text": text
            })

            all_text.append(
                f"--- SHEET: {worksheet.title} ---\n{text}"
            )

    finally:
        workbook.close()

    return {
        "document_type": "xlsx",
        "sheet_count": len(sheets),
        "extraction_method": "openpyxl",
        "sheets": sheets,
        "text": "\n\n".join(all_text)
    }


def extract_xls(file_path: str) -> dict:
    """
    Extract all worksheets from XLS files.
    """

    workbook = xlrd.open_workbook(
        file_path,
        on_demand=True
    )

    sheets = []
    all_text = []

    try:
        for worksheet in workbook.sheets():

            rows = []

            for row_index in range(worksheet.nrows):

                values = [
                    str(value).strip()
                    if value is not None else ""
                    for value in worksheet.row_values(
                        row_index
                    )
                ]

                if not any(values):
                    continue

                rows.append(values)

            text = "\n".join(
                " | ".join(row)
                for row in rows
            )

            sheets.append({
                "sheet_name": worksheet.name,
                "row_count": len(rows),
                "text": text
            })

            all_text.append(
                f"--- SHEET: {worksheet.name} ---\n{text}"
            )

    finally:
        workbook.release_resources()

    return {
        "document_type": "xls",
        "sheet_count": len(sheets),
        "extraction_method": "xlrd",
        "sheets": sheets,
        "text": "\n\n".join(all_text)
    }


def extract_csv(file_path: str) -> dict:
    """
    Extract CSV contents with encoding detection
    and chunked reading.
    """

    encodings = [
        "utf-8-sig",
        "utf-8",
        "cp1252",
        "latin-1"
    ]

    last_error = None

    for encoding in encodings:

        try:
            chunks = []
            total_rows = 0

            for chunk in pd.read_csv(
                file_path,
                encoding=encoding,
                chunksize=1000,
                on_bad_lines="error",
                dtype=str
            ):

                chunks.append(
                    chunk.fillna("").to_csv(
                        index=False
                    )
                )

                total_rows += len(chunk)

            return {
                "document_type": "csv",
                "row_count": total_rows,
                "encoding": encoding,
                "extraction_method": "pandas",
                "text": "\n".join(chunks)
            }

        except Exception as exc:
            last_error = exc

    raise ValueError(
        f"Unable to parse CSV: {last_error}"
    )
