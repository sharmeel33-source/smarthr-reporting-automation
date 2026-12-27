"""Verified KPI engine: cleaned tables -> in-memory SQLite -> named SQL queries.

A KPI that cannot be calculated from the file is None, never zero.
"""
from __future__ import annotations

import re
import sqlite3
from calendar import monthrange
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# key: (label, kind, definition)
KPIS = {
    "headcount": ("Headcount", "int", "Employed on the last day of the report month"),
    "new_month": ("New employees (month)", "int", "Hire date in the report month"),
    "exits_month": ("Exits (month)", "int", "Exit date in the report month"),
    "new_12m": ("Hires (12 months)", "int", "Hire date in the last 12 months"),
    "exits_12m": ("Exits (12 months)", "int", "Exit date in the last 12 months"),
    "average_headcount": ("Average headcount", "dec", "Mean of the last 12 month-end headcounts"),
    "attrition_12m": ("Attrition rate (12 months)", "pct", "Exits / average headcount"),
    "voluntary_attrition_12m": ("Voluntary attrition (12 months)", "pct", "Voluntary exits / average headcount"),
    "retention_12m": ("Retention rate (12 months)", "pct", "Share of staff employed 12 months ago who are still here"),
    "avg_tenure_years": ("Average tenure (years)", "dec", "Current employees, hire date to report date"),
    "headcount_growth": ("Headcount growth (12 months)", "pct", "Headcount now / 12 months ago - 1"),
    "absence_month": ("Absence rate (month)", "pct", "Absent days / working days"),
    "absence_12m": ("Absence rate (12 months)", "pct", "Absent days / working days"),
    "leave_utilisation": ("Leave utilisation", "pct", "Leave days used / entitlement, staff employed all year"),
    "open_positions": ("Open positions", "int", "Requisitions opened and not yet filled"),
    "filled_12m": ("Positions filled (12 months)", "int", "Filled date in the last 12 months"),
    "avg_days_to_fill": ("Average days to fill", "dec", "Opened to filled"),
    "applicants_per_hire": ("Applicants per hire", "dec", "Applicants on filled requisitions"),
}


def queries() -> dict[str, str]:
    text = (ROOT / "sql" / "analysis_queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}


QUERIES = queries()


def database(tables: dict[str, pd.DataFrame]) -> sqlite3.Connection:
    """Load cleaned tables into a private in-memory database."""
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
    for name, frame in tables.items():
        frame.to_sql(name.lower(), connection, if_exists="append", index=False)
    return connection


def month_end(year: int, month: int) -> date:
    return date(year, month, monthrange(year, month)[1])


def shift(day: date, months: int) -> date:
    """Month end that is `months` after (or before) the month of `day`."""
    index = day.year * 12 + day.month - 1 + months
    return month_end(index // 12, index % 12 + 1)


def report_months(tables: dict[str, pd.DataFrame]) -> list[date]:
    """Month ends the data can report on, newest first (at most 24)."""
    if "Attendance" in tables and len(tables["Attendance"]):
        latest = date.fromisoformat(tables["Attendance"].month.max())
        earliest = date.fromisoformat(tables["Attendance"].month.min())
    else:
        dates = pd.concat([tables["Employees"].hire_date, tables["Employees"].exit_date]).dropna()
        if dates.empty:
            return []
        latest = date.fromisoformat(dates.max())
        earliest = date.fromisoformat(dates.min())
    months, current = [], shift(latest, 0)
    while current >= earliest and len(months) < 24:
        months.append(current)
        current = shift(current, -1)
    return months


def _divide(a: float | None, b: float | None) -> float | None:
    return None if a is None or not b else a / b


def compute(connection: sqlite3.Connection, as_of: date, department: str | None = None) -> dict:
    """All KPIs for one report month, optionally for one department."""
    start = shift(as_of, -12)
    params = {"as_of": as_of.isoformat(), "start": start.isoformat(),
              "month": as_of.replace(day=1).isoformat(), "department": department}
    one = lambda name, **extra: connection.execute(QUERIES[name], {**params, **extra}).fetchone()
    heads = lambda day: one("headcount", day=day.isoformat())[0]

    k: dict = dict.fromkeys(KPIS)
    k["headcount"] = heads(as_of)
    k["new_month"], k["new_12m"], k["exits_month"], k["exits_12m"], voluntary = (
        v or 0 for v in one("joiners_and_leavers"))
    k["average_headcount"] = sum(heads(shift(as_of, -i)) for i in range(12)) / 12
    k["attrition_12m"] = _divide(k["exits_12m"], k["average_headcount"])
    has_type = connection.execute(
        "SELECT COUNT(*) FROM employees WHERE exit_type IS NOT NULL AND exit_type <> 'Not recorded'").fetchone()[0]
    k["voluntary_attrition_12m"] = _divide(voluntary, k["average_headcount"]) if has_type else None
    then, still = one("retention")
    k["retention_12m"] = _divide(still, then)
    k["avg_tenure_years"] = one("tenure")[0]
    before = heads(start)
    k["headcount_growth"] = _divide(k["headcount"] - before, before)

    if connection.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]:
        k["absence_month"], k["absence_12m"] = one("absence")
        k["leave_utilisation"] = one("leave_utilisation")[0]
    if connection.execute("SELECT COUNT(*) FROM recruitment").fetchone()[0]:
        opened, filled, k["avg_days_to_fill"], k["applicants_per_hire"] = one("recruitment")
        k["open_positions"], k["filled_12m"] = opened or 0, filled or 0
    return k


def departments(connection: sqlite3.Connection) -> list[str]:
    return [r[0] for r in connection.execute(QUERIES["departments"])]


def department_table(connection: sqlite3.Connection, as_of: date) -> pd.DataFrame:
    """One row of KPIs per department."""
    rows = [{"department": d, **compute(connection, as_of, d)} for d in departments(connection)]
    return pd.DataFrame(rows, columns=["department", *KPIS])


def trend(connection: sqlite3.Connection, as_of: date, months: int = 12) -> pd.DataFrame:
    """Headcount, joiners, leavers and absence for the months up to as_of."""
    rows = []
    for offset in range(months - 1, -1, -1):
        end = shift(as_of, -offset)
        k = compute(connection, end)
        rows.append({"month": end.strftime("%Y-%m"), "headcount": k["headcount"], "joiners": k["new_month"],
                     "leavers": k["exits_month"], "absence_rate": k["absence_month"]})
    return pd.DataFrame(rows)


def fmt(value, kind: str) -> str:
    if value is None or value != value:
        return "Not available in this file"
    if kind == "pct":
        return f"{value:.1%}"
    return f"{value:,.0f}" if kind == "int" else f"{value:,.1f}"
