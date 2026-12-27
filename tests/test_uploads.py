"""Uploads that are valid but awkward must still produce every report."""
import io

import pandas as pd
import pytest

import cleaning
import exports
import kpis
from loader import read_tables


def employees(**changes) -> pd.DataFrame:
    frame = pd.DataFrame({"employee_id": ["E001", "E002"], "full_name": ["A", "B"], "department": ["HR", "IT"],
                          "hire_date": ["2024-01-01", "2024-02-01"]})
    return frame.assign(**changes)


@pytest.mark.parametrize("changes", [{"full_name": ["A\x07", "B\x01"], "department": ["H\x0bR", "IT"]},
                                     {"department": ["x" * 3000, "IT"]}], ids=["control characters", "long text"])
def test_awkward_text_still_exports(changes):
    _, tables = read_tables("a.csv", employees(**changes).to_csv(index=False).encode())
    result = cleaning.clean(tables)
    database = kpis.database(result.tables)
    month = kpis.report_months(result.tables)[0]
    assert exports.excel_report(database, result, month)
    assert exports.monthly_pdf(database, month)
    assert exports.employee_summary(result.tables["Employees"])
    for department in kpis.departments(database):
        assert exports.department_pdf(database, month, department)


def test_real_format_with_employees_only():
    buffer = io.BytesIO()
    pd.DataFrame({"generated_row_id": [1, 2], "snapshot_yyyymm": [202412, 202412],
                  "occupational_group": ["A", "B"], "length_of_service_years": ["REDACTED", "REDACTED"]}
                 ).to_excel(buffer, sheet_name="Employees", index=False)
    _, tables = read_tables("o.xlsx", buffer.getvalue())
    assert exports.opm_pdf(tables)
    assert exports.opm_excel(tables)
