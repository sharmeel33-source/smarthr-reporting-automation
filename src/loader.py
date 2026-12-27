"""Read an uploaded Excel or CSV file into named tables, with friendly errors.

Files are read from memory. Nothing is written to disk.
"""
from __future__ import annotations

import io
import zipfile

import pandas as pd

from schema import COMPANY, MAX_ROWS, OPM


class UploadError(ValueError):
    """A problem the person uploading can understand and fix."""


def _normalise(name: str) -> str:
    return "_".join(str(name).strip().lower().split())


def _read_csv(content: bytes) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(content), dtype=str, encoding=encoding, nrows=MAX_ROWS + 1)
        except UnicodeDecodeError:
            continue
    raise UploadError("The CSV file uses a text encoding that cannot be read. Save it as UTF-8 and try again.")


def read_tables(filename: str, content: bytes) -> tuple[str, dict[str, pd.DataFrame]]:
    """Return (format, {sheet: table}). format is "company" or "opm"."""
    if not content:
        raise UploadError("The file is empty.")
    lower = filename.lower()
    try:
        if lower.endswith(".csv"):
            sheets = {"Employees": _read_csv(content)}
        elif lower.endswith(".xlsx"):
            book = pd.read_excel(io.BytesIO(content), sheet_name=None, dtype=object, nrows=MAX_ROWS + 1)
            sheets = dict(book)
        else:
            raise UploadError("Please upload an Excel (.xlsx) or CSV (.csv) file.")
    except UploadError:
        raise
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, pd.errors.ParserError,
            pd.errors.EmptyDataError) as error:
        raise UploadError("This file could not be opened. Check that it is a real .xlsx or .csv file.") from error

    named = {}
    for name, frame in sheets.items():
        frame = frame.rename(columns=_normalise)
        match = next((n for n in ("Employees", "Attendance", "Recruitment", "Separations", "Accessions")
                      if n.lower() == str(name).strip().lower()), None)
        if match:
            named[match] = frame
    if "Employees" not in named and len(sheets) == 1:
        named["Employees"] = next(iter(sheets.values())).rename(columns=_normalise)
    if "Employees" not in named:
        raise UploadError("No sheet called 'Employees' was found. Download the template to see the layout.")
    for name, frame in named.items():
        if len(frame) > MAX_ROWS:
            raise UploadError(f"The '{name}' sheet has more than {MAX_ROWS:,} rows.")

    is_opm = "snapshot_yyyymm" in named["Employees"].columns
    for name, frame in named.items():
        required = OPM.get(name, []) if is_opm else COMPANY.get(name, ([], []))[0]
        missing = [c for c in required if c not in frame.columns]
        if missing:
            raise UploadError(f"The '{name}' sheet is missing the column(s): {', '.join(missing)}.")
    if named["Employees"].dropna(how="all").empty:
        raise UploadError("The 'Employees' sheet has headings but no rows.")
    return ("opm" if is_opm else "company"), named
