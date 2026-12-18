"""Checking uploaded marketing data (CONTRACT.md section 4).

`validate_marketing_data` never crashes on bad user data. It collects all problems
into a list of plain-language messages, so the user can fix the whole file at once.

- errors   -> the data cannot be analysed until they are fixed (is_valid = False)
- warnings -> the data can be analysed, but the user should know about something
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

import numpy as np
import pandas as pd

from data.schema import (COLUMN_ALIASES, INTEGER_COLUMNS, MONEY_COLUMNS, NUMERIC_COLUMNS, OPTIONAL_COLUMN_DEFAULTS,
                         REQUIRED_COLUMNS, TEXT_COLUMNS)

# Date formats we accept in text cells, tried in this order.
_DATE_FORMATS = ["%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d-%m-%Y", "%Y.%m.%d"]
_MAX_ROWS_IN_MESSAGE = 5


@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    clean_df: pd.DataFrame | None = None


def normalize_column_name(name) -> str:
    """' Ad Spend ' -> 'ad_spend', 'Cost' -> 'ad_spend', 'Amount spent (USD)' -> 'ad_spend', 'Расход, ₸' -> 'ad_spend'.

    Steps: lowercase, drop text in brackets (usually a currency), turn spaces and punctuation into "_",
    then look the result up in COLUMN_ALIASES.
    """
    text = str(name).strip().lower()
    text = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text)   # "amount spent (usd)" -> "amount spent "
    text = re.sub(r"[^\w]+", "_", text).strip("_")       # \w keeps Latin and Cyrillic letters and digits
    return COLUMN_ALIASES.get(text, text)


def suggest_column_mapping(columns) -> dict[str, str | None]:
    """For every required column, the first column of the file that is recognised as it (or None).

    Used by the app to pre-fill the "Match columns" panel, so the user only fixes what was not recognised.
    """
    suggestion: dict[str, str | None] = {col: None for col in REQUIRED_COLUMNS}
    for name in columns:
        target = normalize_column_name(name)
        if target in suggestion and suggestion[target] is None:
            suggestion[target] = str(name)
    return suggestion


def validate_marketing_data(df: pd.DataFrame, column_mapping: dict[str, str | None] | None = None,
                            fill_empty_numbers: bool = False) -> ValidationResult:
    """Check a raw table and return a ValidationResult with a clean DataFrame if everything is fine.

    column_mapping     -- optional choice made by the user: {our column: column of the file, or None for
                          "not in my file"}. Columns not mentioned are still recognised by their names.
    fill_empty_numbers -- optional choice made by the user: treat empty number cells as 0 (with a warning)
                          instead of reporting them as errors. Off by default: we never invent numbers silently.
    """
    if not isinstance(df, pd.DataFrame):
        return ValidationResult(False, ["The data could not be read as a table."])

    errors: list[str] = []
    warnings: list[str] = []

    # 1. Column names --------------------------------------------------------------
    work = df.copy()  # never change the user's original table
    original_names = [str(col) for col in work.columns]
    mapping_error = _check_column_mapping(column_mapping, original_names)
    if mapping_error:
        return ValidationResult(False, [mapping_error], warnings)
    work.columns = _target_names(original_names, column_mapping or {})

    duplicated = sorted({col for col in work.columns if col in REQUIRED_COLUMNS and list(work.columns).count(col) > 1})
    if duplicated:
        errors.append(
            "Some columns appear more than once: " + ", ".join(duplicated)
            + ". Keep only one column for each of them, or choose the right one in 'Match columns' («Сопоставление колонок»)."
        )
        return ValidationResult(False, errors, warnings)

    absent_optional = [col for col in OPTIONAL_COLUMN_DEFAULTS if col not in work.columns]
    for col in absent_optional:
        default = OPTIONAL_COLUMN_DEFAULTS[col]
        warnings.append(
                f"The file has no '{col}' column, so all rows are treated as one {col} called '{default}'. "
                f"Comparisons by {col} are not possible with this file."
            )

    missing = [col for col in REQUIRED_COLUMNS if col not in work.columns and col not in absent_optional]
    if missing:
        errors.append(
            "The file is missing required columns: " + ", ".join(missing) + ". "
            "Found columns: " + (", ".join(original_names) or "none") + ". "
            "Required columns: " + ", ".join(REQUIRED_COLUMNS) + ". "
            "If your file calls them differently, choose the matching columns in 'Match columns' («Сопоставление колонок»)."
        )
        return ValidationResult(False, errors, warnings)

    extra = [name for name, target in zip(original_names, work.columns) if target not in REQUIRED_COLUMNS]
    if extra:
        warnings.append("These columns are not used and were ignored: " + ", ".join(extra) + ".")

    present = [col for col in REQUIRED_COLUMNS if col in work.columns]
    work = work.loc[:, ~work.columns.duplicated()][present]

    # 2. Empty cells and empty rows ------------------------------------------------
    work = work.replace(r"^\s*$", np.nan, regex=True)  # a cell with only spaces counts as empty
    empty_rows = work.isna().all(axis=1)
    if empty_rows.any():
        warnings.append(f"{int(empty_rows.sum())} completely empty row(s) were skipped.")
        work = work.loc[~empty_rows]

    if work.empty:
        errors.append("The file has column names but no data rows. Add at least one row of campaign data.")
        return ValidationResult(False, errors, warnings)

    for col in absent_optional:   # added after the empty-row check, so a blank row stays blank
        work[col] = OPTIONAL_COLUMN_DEFAULTS[col]
    work = work[REQUIRED_COLUMNS]

    # 3. Text columns ----------------------------------------------------------------
    for col in TEXT_COLUMNS:
        empty = work[col].isna()
        if empty.any():
            errors.append(f"Column '{col}' has empty cells in {_rows(work, empty)}. Every row needs a {col} name.")
        work[col] = work[col].where(empty, work[col].astype(str).str.strip())

    # 4. Dates -----------------------------------------------------------------------
    dates, date_warning = _parse_dates(work["date"])
    if date_warning:
        warnings.append(date_warning)
    empty_dates = work["date"].isna()
    bad_dates = dates.isna() & ~empty_dates
    if empty_dates.any():
        errors.append(f"Column 'date' has empty cells in {_rows(work, empty_dates)}. Every row needs a date.")
    if bad_dates.any():
        example = work.loc[bad_dates, "date"].iloc[0]
        errors.append(
            f"Column 'date' has values that are not valid dates in {_rows(work, bad_dates)} "
            f"(for example '{example}'). Use a format like 2026-01-31 or 31.01.2026."
        )
    work["date"] = dates

    # 5. Numeric columns -------------------------------------------------------------
    for col in NUMERIC_COLUMNS:
        values = pd.to_numeric(work[col].map(_clean_number_text), errors="coerce")
        empty = work[col].isna()
        not_numbers = values.isna() & ~empty

        if empty.any() and fill_empty_numbers:
            values = values.mask(empty, 0)
            warnings.append(
                f"Column '{col}' had empty cells in {_rows(work, empty)}. "
                f"As you chose, they were counted as 0. Check that 0 is right for these rows."
            )
        elif empty.any():
            errors.append(
                f"Column '{col}' has empty cells in {_rows(work, empty)}. "
                f"Fill them in (write 0 if there was nothing), or switch on 'Count empty number cells as 0' "
                f"(«Считать пустые числовые ячейки нулём») in the sidebar."
            )
        if not_numbers.any():
            example = work.loc[not_numbers, col].iloc[0]
            errors.append(
                f"Column '{col}' has values that are not numbers in {_rows(work, not_numbers)} "
                f"(for example '{example}')."
            )
        negative = values < 0
        if negative.any():
            errors.append(f"Column '{col}' has negative values in {_rows(work, negative)}. Marketing numbers cannot be negative.")
        if col in INTEGER_COLUMNS:
            fractional = values.notna() & (values % 1 != 0)
            if fractional.any():
                example = values[fractional].iloc[0]
                errors.append(
                    f"Column '{col}' must contain whole numbers, but {_rows(work, fractional)} "
                    f"contain fractions (for example {example:g})."
                )
        work[col] = values

    # 6. Values that cannot be true together ----------------------------------------
    # Rows with an empty or broken number are skipped here (a comparison with NaN is False).
    too_many_clicks = work["clicks"] > work["impressions"]
    if too_many_clicks.any():
        errors.append(
            f"Clicks are greater than impressions in {_rows(work, too_many_clicks)}. "
            "An ad cannot be clicked more times than it was shown — please check these rows."
        )
    too_many_conversions = work["conversions"] > work["clicks"]
    if too_many_conversions.any():
        errors.append(
            f"Conversions are greater than clicks in {_rows(work, too_many_conversions)}. "
            "Please check these rows."
        )
    revenue_without_sales = (work["revenue"] > 0) & (work["conversions"] == 0)
    if revenue_without_sales.any():
        warnings.append(
            f"Revenue is above 0 but conversions are 0 in {_rows(work, revenue_without_sales)}. "
            "This is possible, but please check that the numbers are correct."
        )

    if errors:
        return ValidationResult(False, errors, warnings)

    # 7. Duplicates and final clean table -------------------------------------------
    duplicate_rows = work.duplicated(subset=["date", "channel", "campaign"], keep=False)
    if duplicate_rows.any():
        warnings.append(
            f"The same date, channel and campaign appear more than once in {_rows(work, duplicate_rows)}. "
            "These rows will be added together in the analysis. Remove them if they are copies."
        )

    for col in INTEGER_COLUMNS:
        work[col] = work[col].astype("int64")
    for col in MONEY_COLUMNS:
        work[col] = work[col].astype("float64")
    for col in TEXT_COLUMNS:
        work[col] = work[col].astype(str)
    work["date"] = work["date"].astype("datetime64[ns]")

    clean = work.sort_values(["date", "channel", "campaign"], kind="stable").reset_index(drop=True)
    return ValidationResult(True, errors, warnings, clean)


# ---------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------

def _check_column_mapping(column_mapping, original_names: list[str]) -> str | None:
    """Return a plain-language error if the user's column choice cannot be used, else None."""
    if not column_mapping:
        return None
    unknown_targets = [target for target in column_mapping if target not in REQUIRED_COLUMNS]
    if unknown_targets:
        return "Unknown column in the matching: " + ", ".join(map(str, unknown_targets)) + "."
    chosen = [str(source) for source in column_mapping.values() if source]
    not_in_file = [source for source in chosen if source not in original_names]
    if not_in_file:
        return "These chosen columns are not in the file: " + ", ".join(not_in_file) + ". Choose them again."
    twice = sorted({source for source in chosen if chosen.count(source) > 1})
    if twice:
        return ("The same file column was chosen for more than one field: " + ", ".join(twice)
                + ". Each field needs its own column.")
    return None


def _target_names(original_names: list[str], column_mapping: dict) -> list[str]:
    """Our name for every column of the file.

    The user's choice wins. A column the user did not choose keeps its recognised name, unless that name
    is already decided by the user (then the column is ignored, so it cannot replace the user's choice).
    """
    chosen = {str(source): target for target, source in column_mapping.items() if source}
    decided = set(column_mapping)
    names = []
    for name in original_names:
        if name in chosen:
            names.append(chosen[name])
            continue
        target = normalize_column_name(name)
        names.append(f"ignored: {name}" if target in decided else target)
    return names


def _rows(df: pd.DataFrame, mask: pd.Series) -> str:
    """Describe problem rows by their number in the file: row 1 is the header, data starts at row 2."""
    labels = df.index[mask.to_numpy()]
    if pd.api.types.is_integer_dtype(labels):
        numbers = [int(label) + 2 for label in labels]
    else:
        numbers = [int(pos) + 2 for pos in np.flatnonzero(mask.to_numpy())]
    shown = ", ".join(str(n) for n in numbers[:_MAX_ROWS_IN_MESSAGE])
    rest = len(numbers) - _MAX_ROWS_IN_MESSAGE
    word = "row" if len(numbers) == 1 else "rows"
    return f"{word} {shown}" + (f" and {rest} more" if rest > 0 else "")


def _to_timestamp(value):
    """Turn a date/datetime object from Excel into a Timestamp without time and timezone."""
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_localize(None)
    return stamp.normalize()


def _parse_dates(series: pd.Series) -> tuple[pd.Series, str | None]:
    """Parse a column with dates. Returns (dates with NaT for invalid values, optional warning)."""
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    is_date_object = series.map(lambda v: isinstance(v, (datetime, date, pd.Timestamp)) and not pd.isna(v))
    if is_date_object.any():
        result[is_date_object] = series[is_date_object].map(_to_timestamp).astype("datetime64[ns]")

    is_text = series.map(lambda v: isinstance(v, str))
    if not is_text.any():
        return result, None

    texts = series[is_text].str.strip().str.split(" ").str[0]  # "2026-01-05 00:00:00" -> "2026-01-05"
    best_format, best_parsed = None, None
    fitting_formats = []
    for fmt in _DATE_FORMATS:
        parsed = pd.to_datetime(texts, format=fmt, errors="coerce")
        if parsed.notna().all():
            fitting_formats.append(fmt)
        if best_parsed is None or parsed.notna().sum() > best_parsed.notna().sum():
            best_format, best_parsed = fmt, parsed

    result[is_text] = best_parsed.astype("datetime64[ns]")

    warning = None
    if best_format == "%d/%m/%Y" and "%m/%d/%Y" in fitting_formats:
        warning = (
            "Dates like 03/04/2026 can mean 3 April or 4 March. "
            "They were read as day/month/year (3 April). Use the format 2026-04-03 to avoid confusion."
        )
    return result, warning


def _clean_number_text(value):
    """Prepare a cell for number conversion: '1 200,50' -> '1200.50', '$1,200' -> '1200'."""
    if pd.isna(value) or isinstance(value, (int, float, np.number)):
        return value
    text = str(value).strip().replace(" ", "").replace(" ", "")
    text = re.sub(r"[$€£₸₽]", "", text)
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text):   # 1,200 or 1,200.50 -> thousands separator
        return text.replace(",", "")
    return text.replace(",", ".")                            # 12,5 -> decimal comma
