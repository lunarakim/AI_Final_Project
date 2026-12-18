"""Loading marketing data from CSV and Excel files (CONTRACT.md section 4).

The loader only *reads* the table. It does not check columns or types —
that is the job of `data/validator.py`.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pandas as pd

SUPPORTED_EXTENSIONS = (".csv", ".xlsx")

# Encodings we try for CSV files: UTF-8 (also with Excel's BOM) and Windows Cyrillic.
_CSV_ENCODINGS = ("utf-8-sig", "cp1251")


class DataLoadError(Exception):
    """The file could not be read. The message can be shown to the user as is."""


def load_marketing_data(source) -> pd.DataFrame:
    """Read a CSV or XLSX file and return the raw table.

    `source` is a path (str or pathlib.Path) or a Streamlit UploadedFile
    (any object with `.name` and `.getvalue()` or `.read()`).
    Raises DataLoadError with a user-friendly message if the file cannot be used.
    """
    file_name = _get_file_name(source)
    extension = Path(file_name).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        shown = extension or "no extension"
        raise DataLoadError(
            f"The file '{file_name}' has an unsupported format ({shown}). "
            "Please upload a CSV (.csv) or Excel (.xlsx) file."
        )

    content = _read_bytes(source, file_name)
    if not content.strip():
        raise DataLoadError(f"The file '{file_name}' is empty. Please upload a file with your campaign data.")

    if extension == ".csv":
        table = _read_csv(content, file_name)
    else:
        table = _read_excel(content, file_name)

    # Remove columns and rows that are completely empty (common in Excel exports).
    # The row index is kept, so the validator can still name the original row numbers.
    table = table.dropna(axis="columns", how="all").dropna(axis="index", how="all")

    if table.shape[1] == 0 or table.empty:
        raise DataLoadError(
            f"The file '{file_name}' has no data rows. "
            "The first row should contain column names and the next rows should contain your data."
        )
    return table


def _get_file_name(source) -> str:
    if isinstance(source, (str, Path)):
        return Path(source).name
    name = getattr(source, "name", None)
    if not name:
        raise DataLoadError("Could not read the file: its name is unknown. Please upload a .csv or .xlsx file.")
    return Path(str(name)).name


def _read_bytes(source, file_name: str) -> bytes:
    """Get the file content as bytes from a path or an uploaded file."""
    try:
        if isinstance(source, (str, Path)):
            return Path(source).read_bytes()
        if hasattr(source, "getvalue"):          # Streamlit UploadedFile, io.BytesIO
            return bytes(source.getvalue())
        if hasattr(source, "seek"):
            source.seek(0)
        return bytes(source.read())
    except FileNotFoundError:
        raise DataLoadError(f"The file '{file_name}' was not found.") from None
    except OSError as error:
        raise DataLoadError(f"The file '{file_name}' could not be opened ({error.strerror}).") from None


def _read_csv(content: bytes, file_name: str) -> pd.DataFrame:
    text = None
    for encoding in _CSV_ENCODINGS:
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise DataLoadError(
            f"The file '{file_name}' uses an unknown text encoding. Please save it as 'CSV UTF-8' and upload it again."
        )

    separator = _detect_separator(text)
    # In files that use ";" between columns (European/Russian Excel), "," is the decimal mark: 12,5 = 12.5
    decimal = "," if separator == ";" else "."
    try:
        return pd.read_csv(io.StringIO(text), sep=separator, decimal=decimal, skipinitialspace=True)
    except pd.errors.EmptyDataError:
        raise DataLoadError(f"The file '{file_name}' is empty. Please upload a file with your campaign data.") from None
    except (pd.errors.ParserError, ValueError) as error:
        raise DataLoadError(
            f"The file '{file_name}' could not be read as a table. Check that every row has the same number of "
            f"columns. Details: {error}"
        ) from None


def _detect_separator(text: str) -> str:
    """Guess the column separator from the first lines: comma, semicolon or tab.

    The right separator splits every line into the same number of columns (more than one).
    If several do, the one giving the most columns wins. Example: in "Дата;Расход, ₸" with rows like
    "01.09.2026;120,5" the comma also appears on every line, but ";" gives the real columns.
    """
    lines = [line for line in text.splitlines()[:20] if line.strip()]
    best, best_columns = None, 1
    for separator in [",", ";", "\t"]:
        counts = {len(row) for row in csv.reader(lines, delimiter=separator)}   # csv.reader respects "quotes"
        if len(counts) == 1 and counts.pop() > best_columns:
            best, best_columns = separator, len(next(csv.reader(lines[:1], delimiter=separator)))
    if best is not None:
        return best
    try:
        return csv.Sniffer().sniff("\n".join(lines), delimiters=",;\t").delimiter
    except csv.Error:
        header = lines[0] if lines else ""
        return max([",", ";", "\t"], key=header.count)


def _read_excel(content: bytes, file_name: str) -> pd.DataFrame:
    try:
        # Only the first sheet is used.
        return pd.read_excel(io.BytesIO(content), sheet_name=0, engine="openpyxl")
    except Exception:  # openpyxl raises many different errors for broken files
        raise DataLoadError(
            f"The file '{file_name}' could not be opened as an Excel workbook. It may be damaged or password-protected. "
            "Open it in Excel, save it again as .xlsx (or CSV) and upload it again."
        ) from None
