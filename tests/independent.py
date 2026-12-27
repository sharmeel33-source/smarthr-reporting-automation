"""Every company KPI again, with plain Python loops instead of SQL."""
from __future__ import annotations

from datetime import date

from kpis import month_end


def _d(value) -> date | None:
    return date.fromisoformat(value) if isinstance(value, str) and value else None


def compute(tables: dict) -> dict:
    """KPIs for November 2026 from cleaned (or error-free) tables."""
    end, start, first = date(2026, 11, 30), date(2025, 11, 30), date(2026, 11, 1)
    staff = [{"id": r.employee_id, "hired": _d(r.hire_date), "left": _d(r.exit_date), "type": r.exit_type,
              "leave": r.annual_leave_days} for r in tables["Employees"].itertuples()]
    employed = lambda p, day: p["hired"] <= day and (p["left"] is None or p["left"] > day)
    heads = lambda day: len([p for p in staff if employed(p, day)])
    year = lambda day: day is not None and start < day <= end
    month = lambda day: day is not None and first <= day <= end

    average = sum(heads(d) for d in [month_end(2025, 12)] + [month_end(2026, m) for m in range(1, 12)]) / 12
    then = [p for p in staff if employed(p, start)]
    current = [p for p in staff if employed(p, end)]
    exits = [p for p in staff if year(p["left"])]

    absent = working = absent_month = working_month = 0
    leave_used: dict = {}
    for r in tables["Attendance"].itertuples():
        when = _d(r.month)
        if start < when <= end:
            absent += r.absent_days
            working += r.working_days
            leave_used[r.employee_id] = leave_used.get(r.employee_id, 0) + r.leave_days
            if when == first:
                absent_month += r.absent_days
                working_month += r.working_days
    all_year = [p for p in current if p["hired"] <= start]

    requisitions = [(_d(r.opened_date), _d(r.filled_date), r.applicants) for r in tables["Recruitment"].itertuples()]
    filled = [r for r in requisitions if year(r[1])]
    return {
        "headcount": len(current),
        "new_month": len([p for p in staff if month(p["hired"])]),
        "exits_month": len([p for p in staff if month(p["left"])]),
        "new_12m": len([p for p in staff if year(p["hired"])]),
        "exits_12m": len(exits),
        "average_headcount": average,
        "attrition_12m": len(exits) / average,
        "voluntary_attrition_12m": len([p for p in exits if p["type"] == "Voluntary"]) / average,
        "retention_12m": len([p for p in then if employed(p, end)]) / len(then),
        "avg_tenure_years": sum((end - p["hired"]).days / 365.25 for p in current) / len(current),
        "headcount_growth": len(current) / heads(start) - 1,
        "absence_month": absent_month / working_month,
        "absence_12m": absent / working,
        "leave_utilisation": sum(leave_used.get(p["id"], 0) for p in all_year) / sum(p["leave"] for p in all_year),
        "open_positions": len([r for r in requisitions if r[0] <= end and (r[1] is None or r[1] > end)]),
        "filled_12m": len(filled),
        "avg_days_to_fill": sum((r[1] - r[0]).days for r in filled) / len(filled),
        "applicants_per_hire": sum(r[2] for r in filled) / len(filled),
    }
