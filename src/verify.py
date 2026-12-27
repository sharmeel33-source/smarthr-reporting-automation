"""Write documentation/KPI_VERIFICATION.md: SQL engine against plain Python loops.

Run:  python src/verify.py
"""
from __future__ import annotations

import math
import sys
from datetime import date

import cleaning
import kpis
import real_opm
from loader import read_tables

sys.path.insert(0, str(kpis.ROOT / "tests"))
import independent  # noqa: E402


def sample(name: str):
    return read_tables(name, (kpis.ROOT / "data" / "raw" / name).read_bytes())[1]


def show(value: float) -> str:
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.6f}"


def main() -> int:
    end, failures = date(2026, 11, 30), 0
    lines = ["# KPI verification", "",
             "SQL = the app's engine (`sql/analysis_queries.sql`). Python = loops in `tests/independent.py`.", ""]
    for file in ("clean_sample.xlsx", "messy_sample.xlsx"):
        tables = cleaning.clean(sample(file)).tables
        engine = kpis.compute(kpis.database(tables), end)
        expected = independent.compute(tables)
        lines += [f"## {file} (SYNTHETIC), November 2026", "",
                  "| KPI | Definition | Python | SQL | Result |", "|---|---|---|---|---|"]
        for key, (label, _, definition) in kpis.KPIS.items():
            ok = math.isclose(engine[key], expected[key], rel_tol=1e-9, abs_tol=1e-9)
            failures += not ok
            lines.append(f"| {label} | {definition} | {show(expected[key])} | {show(engine[key])} | "
                         f"{'PASS' if ok else 'FAIL'} |")
        lines.append("")
    tables = sample("real_opm_sample.xlsx")
    info = real_opm.summary(tables)
    month = lambda f: f.personnel_action_effective_date_yyyymm.astype(int)
    left, joined = tables["Separations"], tables["Accessions"]
    checks = [("Headcount, October 2026", sum(str(v) == "202610" for v in tables["Employees"].snapshot_yyyymm),
               info["headcount"]),
              ("Headcount, December 2024", sum(str(v) == "202412" for v in tables["Employees"].snapshot_yyyymm),
               info["headcount_then"]),
              ("Separations", sum(202412 < m <= 202610 for m in month(left)), info["separations"]),
              ("Deferred resignations", sum(str(v) == "Y" for v in left.drp_indicator), info["deferred"]),
              ("Hires", sum(202412 < m <= 202610 for m in month(joined)), info["hires"])]
    lines += ["## real_opm_sample.xlsx (REAL)", "", "| Measure | Row count | App | Result |", "|---|---|---|---|"]
    for label, expected_value, shown in checks:
        failures += expected_value != shown
        lines.append(f"| {label} | {expected_value:,} | {shown:,} | {'PASS' if expected_value == shown else 'FAIL'} |")
    lines += ["", f"Failures: {failures}. This project has no DAX."]
    (kpis.ROOT / "documentation" / "KPI_VERIFICATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8",
                                                                     newline="\n")
    print(lines[-1])
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
