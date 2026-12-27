"""Validate and clean the company-format tables, and record every problem found.

Nothing is filled in with made-up values: a bad value is blanked or its row is
left out, and the issue log says which.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd

log = logging.getLogger("cleaning")

ID_PATTERN = re.compile(r"^[A-Z]{0,4}-?\d{3,8}$")
DATE_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y")


@dataclass
class Result:
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    issues: list[dict] = field(default_factory=list)
    summary: list[dict] = field(default_factory=list)

    def issue(self, sheet: str, row: int, column: str, value, problem: str, action: str) -> None:
        self.issues.append({"sheet": sheet, "row": row, "column": column,
                            "value": "" if blank(value) else str(value), "problem": problem, "action": action})


def blank(value) -> bool:
    return value is None or (not isinstance(value, str) and pd.isna(value)) or str(value).strip() == ""


def parse_date(value) -> date | None:
    """Return a date, or None if the value cannot be read. Slashed dates are day/month/year."""
    if blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for pattern in DATE_FORMATS:
        try:
            parsed = datetime.strptime(text, pattern).date()
        except ValueError:
            continue
        return parsed if 1950 <= parsed.year <= 2100 else None
    return None


def parse_number(value) -> float | None:
    if blank(value):
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except ValueError:
        return None
    return number if number == number and abs(number) != float("inf") else None


def clean_id(value) -> str:
    return "" if blank(value) else str(value).strip().upper()


CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def text(value, default: str = "") -> str:
    if blank(value):
        return default
    return " ".join(CONTROL_CHARS.sub("", str(value)).split()) or default


def label(value, default: str = "Unknown") -> str:
    """Tidy a category: 'SALES ' -> 'Sales'. Short all-capital words such as HR and IT are kept."""
    words = text(value, default).split()
    return " ".join(w.upper() if w.upper() in {"HR", "IT", "QA", "UK", "US"} else w.capitalize() for w in words)


def _rows(frame: pd.DataFrame, sheet: str, result: Result):
    """Yield (excel row number, record) without fully blank or exactly repeated rows."""
    seen = set()
    for position, record in enumerate(frame.to_dict("records")):
        number = position + 2                     # row 1 is the heading
        if all(blank(v) for v in record.values()):
            continue
        key = tuple("" if blank(v) else str(v).strip() for v in record.values())
        if key in seen:
            result.issue(sheet, number, "(all)", "", "duplicate row", "removed")
            continue
        seen.add(key)
        yield number, record


def clean_employees(frame: pd.DataFrame, result: Result) -> pd.DataFrame:
    rows, ids = [], set()
    for number, r in _rows(frame, "Employees", result):
        def flag(column, problem, action):
            result.issue("Employees", number, column, r.get(column), problem, action)

        employee_id = clean_id(r.get("employee_id"))
        if not ID_PATTERN.match(employee_id):
            flag("employee_id", "missing or invalid employee ID", "row removed")
            continue
        if employee_id in ids:
            flag("employee_id", "employee ID used twice", "later row removed")
            continue
        hire = parse_date(r.get("hire_date"))
        if hire is None:
            flag("hire_date", "missing or unreadable hire date", "row removed")
            continue
        ids.add(employee_id)
        leave = parse_date(r.get("exit_date"))
        if not blank(r.get("exit_date")) and leave is None:
            flag("exit_date", "unreadable exit date", "date blanked")
        if leave and leave < hire:
            flag("exit_date", "exit date before hire date", "date blanked")
            leave = None
        said_left = text(r.get("status")).lower() in {"left", "exited", "terminated", "inactive", "resigned"}
        status = "Left" if leave else ("Left, date missing" if said_left else "Active")
        if status == "Left, date missing":
            flag("exit_date", "marked as left but no usable exit date", "not counted in headcount or exits")
        if blank(r.get("department")):
            flag("department", "missing department", "set to Unknown")
        salary = parse_number(r.get("annual_salary"))
        if not blank(r.get("annual_salary")) and (salary is None or salary <= 0):
            flag("annual_salary", "salary is not a positive number", "value blanked")
            salary = None
        leave_days = parse_number(r.get("annual_leave_days"))
        rows.append({"employee_id": employee_id, "full_name": text(r.get("full_name")),
                     "department": label(r.get("department")), "job_title": text(r.get("job_title")),
                     "location": label(r.get("location")), "status": status,
                     "hire_date": hire.isoformat(), "exit_date": leave.isoformat() if leave else None,
                     "exit_type": label(r.get("exit_type"), "Not recorded") if leave else None,
                     "annual_salary": salary,
                     "annual_leave_days": leave_days if leave_days and leave_days > 0 else None})
    return pd.DataFrame(rows, columns=["employee_id", "full_name", "department", "job_title", "location", "status",
                                       "hire_date", "exit_date", "exit_type", "annual_salary", "annual_leave_days"])


def clean_attendance(frame: pd.DataFrame, known: set, result: Result) -> pd.DataFrame:
    rows, keys = [], set()
    for number, r in _rows(frame, "Attendance", result):
        def flag(column, problem):
            result.issue("Attendance", number, column, r.get(column), problem, "row removed")

        employee_id = clean_id(r.get("employee_id"))
        if employee_id not in known:
            flag("employee_id", "ID not in the Employees sheet")
            continue
        month = parse_date(r.get("month"))
        if month is None:
            flag("month", "missing or unreadable month")
            continue
        month = month.replace(day=1).isoformat()
        values = {c: parse_number(r.get(c)) for c in ("working_days", "absent_days", "leave_days")}
        bad = next((c for c, v in values.items() if v is None or v < 0), None)
        if bad:
            flag(bad, "missing or negative number of days")
            continue
        if values["working_days"] == 0 or values["absent_days"] + values["leave_days"] > values["working_days"]:
            flag("absent_days", "absence and leave exceed working days")
            continue
        if (employee_id, month) in keys:
            flag("month", "second record for the same employee and month")
            continue
        keys.add((employee_id, month))
        rows.append({"employee_id": employee_id, "month": month, **values})
    return pd.DataFrame(rows, columns=["employee_id", "month", "working_days", "absent_days", "leave_days"])


def clean_recruitment(frame: pd.DataFrame, result: Result) -> pd.DataFrame:
    rows, ids = [], set()
    for number, r in _rows(frame, "Recruitment", result):
        def flag(column, problem, action):
            result.issue("Recruitment", number, column, r.get(column), problem, action)

        requisition = clean_id(r.get("requisition_id"))
        if not requisition or requisition in ids:
            flag("requisition_id", "missing or repeated requisition ID", "row removed")
            continue
        opened = parse_date(r.get("opened_date"))
        if opened is None:
            flag("opened_date", "missing or unreadable date", "row removed")
            continue
        ids.add(requisition)
        filled = parse_date(r.get("filled_date"))
        if not blank(r.get("filled_date")) and (filled is None or filled < opened):
            flag("filled_date", "unreadable or before opening", "date blanked")
            filled = None
        applicants = parse_number(r.get("applicants"))
        rows.append({"requisition_id": requisition, "department": label(r.get("department")),
                     "opened_date": opened.isoformat(), "filled_date": filled.isoformat() if filled else None,
                     "applicants": applicants if applicants is not None and applicants >= 0 else None})
    return pd.DataFrame(rows, columns=["requisition_id", "department", "opened_date", "filled_date", "applicants"])


def clean(tables: dict[str, pd.DataFrame]) -> Result:
    """Clean every sheet and build the before/after summary."""
    result = Result()
    result.tables["Employees"] = clean_employees(tables["Employees"], result)
    if "Attendance" in tables:
        known = set(result.tables["Employees"].employee_id)
        result.tables["Attendance"] = clean_attendance(tables["Attendance"], known, result)
    if "Recruitment" in tables:
        result.tables["Recruitment"] = clean_recruitment(tables["Recruitment"], result)
    for name, table in result.tables.items():
        raw = tables[name]
        result.summary.append({
            "sheet": name, "rows_before": len(raw), "rows_after": len(table),
            "rows_removed": len(raw) - len(table),
            "blank_cells_before": int(raw.map(blank).sum().sum()),
            "blank_cells_after": int(table.map(blank).sum().sum()),
            "issues": sum(i["sheet"] == name for i in result.issues)})
    log.info("Cleaned: %s issues", len(result.issues))
    return result
