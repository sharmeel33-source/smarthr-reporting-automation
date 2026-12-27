"""KPIs, cleaning, loading and exports.

The small company below can be checked by hand. The clean sample is also
checked against plain Python loops that do not use SQL.
"""
from __future__ import annotations

import io
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

import cleaning
import exports
import insights
import kpis
import real_opm
from loader import UploadError, read_tables
from make_samples import make_messy, simulate

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
END = date(2026, 11, 30)


def tiny() -> dict[str, pd.DataFrame]:
    people = [("E001", "Sales", "2020-01-01", None, None, 20),
              ("E002", "Sales", "2020-01-01", "2026-11-15", "Voluntary", 20),
              ("E003", "HR", "2024-11-30", None, None, 20),
              ("E004", "HR", "2026-11-10", None, None, 20)]
    employees = pd.DataFrame(people, columns=["employee_id", "department", "hire_date", "exit_date", "exit_type",
                                              "annual_leave_days"])
    attendance = pd.DataFrame([("E001", "2026-11-01", 20, 1, 5), ("E003", "2026-11-01", 20, 3, 3),
                               ("E001", "2026-10-01", 20, 0, 5)],
                              columns=["employee_id", "month", "working_days", "absent_days", "leave_days"])
    recruitment = pd.DataFrame([("R1", "HR", "2026-10-01", "2026-10-31", 10), ("R2", "Sales", "2026-11-01", None, 4)],
                               columns=["requisition_id", "department", "opened_date", "filled_date", "applicants"])
    return {"Employees": employees, "Attendance": attendance, "Recruitment": recruitment}


@pytest.fixture(scope="module")
def hand():
    return kpis.compute(kpis.database(cleaning.clean(tiny()).tables), END)


# 12 month ends Dec 2025..Nov 2026: E001, E002 (until Oct), E003 = 3 each for 11 months; Nov = E001, E003, E004 = 3.
EXPECTED = {
    "headcount": 3, "new_month": 1, "exits_month": 1, "new_12m": 1, "exits_12m": 1, "average_headcount": 3.0,
    "attrition_12m": 1 / 3, "voluntary_attrition_12m": 1 / 3, "retention_12m": 2 / 3, "headcount_growth": 0.0,
    "avg_tenure_years": ((END - date(2020, 1, 1)).days + (END - date(2024, 11, 30)).days + 20) / 3 / 365.25,
    "absence_month": 4 / 40, "absence_12m": 4 / 60, "leave_utilisation": 13 / 40, "open_positions": 1,
    "filled_12m": 1, "avg_days_to_fill": 30.0, "applicants_per_hire": 10.0,
}


@pytest.mark.parametrize("key", list(kpis.KPIS))
def test_kpi_on_hand_checked_company(hand, key):
    assert hand[key] == pytest.approx(EXPECTED[key])


def test_clean_sample_matches_plain_python():
    tables = simulate()
    values = kpis.compute(kpis.database(cleaning.clean(tables).tables), END)
    d = lambda v: date.fromisoformat(v) if isinstance(v, str) else None
    people = [(d(r.hire_date), d(r.exit_date), r.exit_type) for r in tables["Employees"].itertuples()]
    heads = lambda day: sum(h <= day and (x is None or x > day) for h, x, _ in people)
    ends = [date(2025, 12, 1) - timedelta(days=1)]
    ends = [kpis.month_end(2025, 12)] + [kpis.month_end(2026, m) for m in range(1, 12)]
    start = date(2025, 11, 30)
    exits = [p for p in people if p[1] and start < p[1] <= END]
    average = sum(map(heads, ends)) / 12
    assert values["headcount"] == heads(END)
    assert values["exits_12m"] == len(exits)
    assert values["average_headcount"] == pytest.approx(average)
    assert values["attrition_12m"] == pytest.approx(len(exits) / average)
    days = tables["Attendance"]
    window = days[(days.month > "2025-11-30") & (days.month <= "2026-11-30")]
    assert values["absence_12m"] == pytest.approx(sum(window.absent_days) / sum(window.working_days))


def test_messy_sample_problems_are_found():
    tables, added = make_messy(simulate())
    result = cleaning.clean(tables)
    count = lambda sheet, problem: sum(i["sheet"] == sheet and i["problem"] == problem for i in result.issues)
    assert count("Employees", "duplicate row") == added["duplicate_rows"]
    assert count("Employees", "missing or invalid employee ID") == added["bad_ids"]
    assert count("Employees", "missing or unreadable hire date") == added["bad_hire_dates"]
    assert count("Employees", "missing department") == added["missing_department"]
    assert count("Employees", "salary is not a positive number") == added["bad_salary"]
    assert count("Attendance", "duplicate row") == added["attendance_duplicates"]
    people = result.tables["Employees"]
    assert len(people) == 618 - added["bad_ids"] - added["bad_hire_dates"]
    assert set(people.department) <= {"Sales", "Customer Support", "Engineering", "Operations", "Finance", "HR",
                                      "Unknown"}
    assert not result.tables["Attendance"].duplicated(["employee_id", "month"]).any()


def test_cleaned_download_can_be_uploaded_again_without_problems():
    first = cleaning.clean(make_messy(simulate())[0])
    kind, tables = read_tables("cleaned.xlsx", exports.cleaned_data(first.tables))
    again = cleaning.clean(tables)
    # "Unknown" departments stay; nothing new is wrong.
    assert kind == "company" and again.issues == []
    assert len(again.tables["Employees"]) == len(first.tables["Employees"])


@pytest.mark.parametrize("value,expected", [
    ("2026-03-04", date(2026, 3, 4)), ("04/03/2026", date(2026, 3, 4)), ("4 Mar 2026", date(2026, 3, 4)),
    ("31/02/2025", None), ("", None), (None, None), ("soon", None), ("1900-01-01", None)])
def test_parse_date(value, expected):
    assert cleaning.parse_date(value) == expected


@pytest.mark.parametrize("name,content,message", [
    ("a.pdf", b"x", "Excel"), ("a.xlsx", b"not a zip", "could not be opened"), ("a.csv", b"", "empty"),
    ("a.csv", b"employee_id,department\nE001,HR\n", "hire_date"),
    ("a.csv", b"employee_id,department,hire_date\n", "no rows")])
def test_wrong_files_give_friendly_errors(name, content, message):
    with pytest.raises(UploadError, match=message):
        read_tables(name, content)


def test_csv_employees_only_shows_other_kpis_as_not_available():
    kind, tables = read_tables("a.csv", b"Employee ID,Department,Hire Date\nE001,it,2025-01-05\n")
    result = cleaning.clean(tables)
    values = kpis.compute(kpis.database(result.tables), date(2025, 1, 31))
    assert values["headcount"] == 1 and result.tables["Employees"].department[0] == "IT"
    assert values["absence_12m"] is None and values["open_positions"] is None
    assert values["attrition_12m"] == 0 and values["retention_12m"] is None     # nobody employed a year earlier
    assert kpis.fmt(values["absence_12m"], "pct") == "Not available in this file"


def test_exports_open_and_uploaded_text_is_never_a_formula():
    tables = tiny()
    tables["Employees"]["full_name"] = ['=HYPERLINK("x")', "<b>", "c", "d"]
    result = cleaning.clean(tables)
    db = kpis.database(result.tables)
    book = load_workbook(io.BytesIO(exports.excel_report(db, result, END)))
    assert {"KPIs", "Departments", "Employees", "Rule-based insights"} <= set(book.sheetnames)
    assert all(c.data_type != "f" for sheet in book for row in sheet.iter_rows() for c in row)
    text = PdfReader(io.BytesIO(exports.monthly_pdf(db, END))).pages[0].extract_text()
    assert "Monthly HR report, November 2026" in text
    assert PdfReader(io.BytesIO(exports.department_pdf(db, END, "HR"))).pages
    assert load_workbook(io.BytesIO(exports.employee_summary(result.tables["Employees"]))).sheetnames == [
        "By department", "Employees"]


def test_insight_rules():
    assert insights.unusual([1, 2, 3], 50) is None                  # too little history
    assert insights.unusual([5] * 8, 50) is None                    # no spread
    assert insights.unusual([4, 6, 4, 6, 4, 6], 9) == pytest.approx(4)
    notes = insights.build(kpis.database(cleaning.clean(simulate()).tables), END)
    assert any("Exits for November 2026" in n for n in notes["trends"])


def test_real_sample_is_aggregate_only_and_matches_a_direct_count():
    kind, tables = read_tables("real.xlsx", (RAW / "real_opm_sample.xlsx").read_bytes())
    assert kind == "opm"
    info = real_opm.summary(tables)
    left = tables["Separations"]
    assert info["separations"] == len(left)
    assert info["deferred"] == sum(left.drp_indicator == "Y")
    assert info["headcount"] == sum(tables["Employees"].snapshot_yyyymm.astype(str) == "202610")
    assert not {"employee_id", "full_name"} & set(tables["Employees"].columns)
    rows = dict(real_opm.rows(info))
    assert rows["Recruitment"] == "Not available in this file"
    assert exports.opm_pdf(tables)[:4] == b"%PDF" and exports.opm_excel(tables)[:2] == b"PK"


@pytest.mark.parametrize("name", ["clean_sample.xlsx", "messy_sample.xlsx"])
def test_every_kpi_matches_the_independent_calculation(name):
    import independent

    tables = cleaning.clean(read_tables(name, (RAW / name).read_bytes())[1]).tables
    engine = kpis.compute(kpis.database(tables), END)
    for key, expected in independent.compute(tables).items():
        assert engine[key] == pytest.approx(expected), key
