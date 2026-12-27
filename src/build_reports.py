"""Write example reports to reports/ from the SYNTHETIC clean sample and the REAL sample.

Run:  python src/build_reports.py
"""
from __future__ import annotations

from datetime import date

import cleaning
import exports
import kpis
from loader import read_tables


def main() -> None:
    raw, out, end = kpis.ROOT / "data" / "raw", kpis.ROOT / "reports", date(2026, 11, 30)
    out.mkdir(exist_ok=True)
    result = cleaning.clean(read_tables("a.xlsx", (raw / "clean_sample.xlsx").read_bytes())[1])
    db = kpis.database(result.tables)
    real = read_tables("a.xlsx", (raw / "real_opm_sample.xlsx").read_bytes())[1]
    files = {"example_monthly_report_SYNTHETIC.pdf": exports.monthly_pdf(db, end),
             "example_monthly_report_SYNTHETIC.xlsx": exports.excel_report(db, result, end),
             "example_department_report_SYNTHETIC.pdf": exports.department_pdf(db, end, "Sales"),
             "example_workforce_summary_REAL.pdf": exports.opm_pdf(real)}
    for name, content in files.items():
        (out / name).write_bytes(content)
        print("written", name)


if __name__ == "__main__":
    main()
