"""Create the sample files in data/raw.

template.xlsx       empty layout with one example row per sheet
clean_sample.xlsx   SYNTHETIC, no errors
messy_sample.xlsx   SYNTHETIC, the same company with deliberate errors
real_opm_sample.xlsx  REAL public OPM rows (Small Business Administration)

Run:  python src/make_samples.py
"""
from __future__ import annotations

import io
import logging
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from exports import cleaned_data
from kpis import month_end

log = logging.getLogger("make_samples")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SEED = 11
LAST = date(2026, 11, 30)
# The OPM extracts made for Project 1 (original source: data.opm.gov).
OPM_URL = ("https://raw.githubusercontent.com/sharmeel33-source/workforce-intelligence-dashboard/"
           "main/data/processed/real/opm_sba_{}.csv.gz")

DEPARTMENTS = {  # name: (share, monthly leaving chance, absence chance, salary)
    "Sales": (0.24, 0.022, 0.028, 52000), "Customer Support": (0.20, 0.027, 0.045, 38000),
    "Engineering": (0.22, 0.008, 0.020, 74000), "Operations": (0.18, 0.012, 0.032, 46000),
    "Finance": (0.09, 0.010, 0.022, 61000), "HR": (0.07, 0.011, 0.025, 50000),
}
FIRST = ["Alex", "Sam", "Jordan", "Taylor", "Noor", "Priya", "Mateo", "Lena", "Omar", "Mei", "Ivan", "Zara"]
SURNAMES = ["Ashford", "Brook", "Carver", "Dale", "Ellery", "Fenwick", "Garner", "Hollis", "Ingram", "Kestrel"]
LOCATIONS = ["London", "Manchester", "Dubai", "Remote"]


def months_between(first: date, last: date) -> list[date]:
    """First day of each month from first to last."""
    result, current = [], first
    while current <= last:
        result.append(current)
        current = month_end(current.year, current.month) + timedelta(days=1)
    return result


def simulate(seed: int = SEED) -> dict[str, pd.DataFrame]:
    """SYNTHETIC company: employees, 24 months of attendance, and requisitions."""
    rng = random.Random(seed)
    names = list(DEPARTMENTS)
    weights = [DEPARTMENTS[n][0] for n in names]
    employees, attendance, requisitions = [], [], []

    def person(hired: date) -> dict:
        department = rng.choices(names, weights)[0]
        return {"employee_id": f"EMP{len(employees) + 1:05d}",
                "full_name": f"{rng.choice(FIRST)} {rng.choice(SURNAMES)}", "department": department,
                "job_title": rng.choice(["Associate", "Associate", "Senior", "Lead", "Manager"]),
                "location": rng.choice(LOCATIONS), "status": "Active", "hire_date": hired, "exit_date": None,
                "exit_type": None, "annual_salary": int(DEPARTMENTS[department][3] * rng.uniform(0.8, 1.4)),
                "annual_leave_days": rng.choice([22, 25, 28])}

    for _ in range(420):
        employees.append(person(date(2024, 11, 30) - timedelta(days=rng.randint(10, 2200))))
    for month in months_between(date(2024, 12, 1), LAST):
        end = month_end(month.year, month.month)
        for _ in range(rng.randint(5, 11)):
            joiner = person(month + timedelta(days=rng.randint(0, 27)))
            employees.append(joiner)
            opened = joiner["hire_date"] - timedelta(days=rng.randint(20, 80))
            requisitions.append({"requisition_id": f"REQ{len(requisitions) + 1:04d}",
                                 "department": joiner["department"], "opened_date": opened,
                                 "filled_date": joiner["hire_date"] - timedelta(days=rng.randint(0, 10)),
                                 "applicants": rng.randint(6, 60)})
        for e in employees:
            if e["exit_date"] or e["hire_date"] > end:
                continue
            chance = DEPARTMENTS[e["department"]][1] * (1.6 if (end - e["hire_date"]).days < 365 else 1.0)
            if month == date(2026, 11, 1) and e["department"] == "Sales":
                chance *= 4                                   # a visible spike for the insights
            if rng.random() < chance:
                earliest = max(month, e["hire_date"] + timedelta(days=1))
                e["exit_date"] = min(earliest + timedelta(days=rng.randint(0, 20)), end)
                e["exit_type"] = "Voluntary" if rng.random() < 0.75 else "Involuntary"
                e["status"] = "Left"
                if e["exit_date"] <= month:
                    continue
            winter = 1.35 if month.month in (12, 1, 2) else 1.0
            working = 21 if e["hire_date"] < month else max(1, (end - e["hire_date"]).days * 5 // 7)
            absent = sum(rng.random() < DEPARTMENTS[e["department"]][2] * winter for _ in range(working))
            leave = min(working - absent, rng.choices([0, 1, 2, 3, 5, 8], [30, 22, 20, 12, 11, 5])[0])
            attendance.append({"employee_id": e["employee_id"], "month": month, "working_days": working,
                               "absent_days": absent, "leave_days": leave})
    for number in range(12):                                   # still open
        requisitions.append({"requisition_id": f"REQ{len(requisitions) + 1:04d}", "department": rng.choice(names),
                             "opened_date": LAST - timedelta(days=rng.randint(3, 90)), "filled_date": None,
                             "applicants": rng.randint(0, 40)})
    frames = {"Employees": pd.DataFrame(employees), "Attendance": pd.DataFrame(attendance),
              "Recruitment": pd.DataFrame(requisitions)}
    for frame in frames.values():
        for column in ("hire_date", "exit_date", "month", "opened_date", "filled_date"):
            if column in frame:
                frame[column] = [d.isoformat() if isinstance(d, date) else None for d in frame[column]]
    return frames


def make_messy(clean: dict[str, pd.DataFrame], seed: int = SEED + 1) -> tuple[dict, dict]:
    """Damage a copy of the clean tables. Returns (tables, number of each error added)."""
    rng = random.Random(seed)
    tables = {name: frame.astype(object).copy() for name, frame in clean.items()}
    people, days = tables["Employees"], tables["Attendance"]
    counts = {"duplicate_rows": 12, "bad_ids": 6, "slash_dates": 60, "bad_hire_dates": 4,
              "missing_department": 9, "messy_department": 40, "bad_salary": 5,
              "attendance_duplicates": 25, "attendance_missing": 30, "attendance_too_high": 8}
    chosen = rng.sample(list(people.index), 6 + 60 + 4 + 9 + 40 + 5)
    take = lambda n: [chosen.pop() for _ in range(n)]
    for i in take(60):
        y, m, d = people.at[i, "hire_date"].split("-")
        people.at[i, "hire_date"] = f"{d}/{m}/{y}"
    for i in take(4):
        people.at[i, "hire_date"] = "31/02/2025"
    for i in take(9):
        people.at[i, "department"] = None
    for i in take(40):
        people.at[i, "department"] = f"  {people.at[i, 'department'].upper()} "
    for i in take(5):
        people.at[i, "annual_salary"] = "n/a"
    for n, i in enumerate(take(6)):
        people.at[i, "employee_id"] = None if n % 2 else "??-" + str(n)
    good = [i for i in people.index if str(people.at[i, "employee_id"]).startswith("EMP")]
    tables["Employees"] = pd.concat([people, people.loc[rng.sample(good, 12)]], ignore_index=True)

    chosen = rng.sample(list(days.index), 30 + 8)
    for i in [chosen.pop() for _ in range(30)]:
        days.at[i, "absent_days"] = None
    for i in chosen:
        days.at[i, "absent_days"] = 40
    untouched = days[days.absent_days.map(lambda v: v is not None and v != 40)]
    tables["Attendance"] = pd.concat([days, untouched.sample(25, random_state=seed)], ignore_index=True)
    return tables, counts


def template() -> dict[str, pd.DataFrame]:
    return {
        "Employees": pd.DataFrame([{"employee_id": "EMP00001", "full_name": "Example Person", "department": "Sales",
                                    "job_title": "Associate", "location": "London", "status": "Active",
                                    "hire_date": "2025-03-01", "exit_date": None, "exit_type": None,
                                    "annual_salary": 45000, "annual_leave_days": 25}]),
        "Attendance": pd.DataFrame([{"employee_id": "EMP00001", "month": "2026-11-01", "working_days": 21,
                                     "absent_days": 1, "leave_days": 2}]),
        "Recruitment": pd.DataFrame([{"requisition_id": "REQ0001", "department": "Sales",
                                      "opened_date": "2026-09-01", "filled_date": None, "applicants": 14}]),
    }


def opm_tables(extracts: Path | None = None) -> dict[str, pd.DataFrame]:
    """REAL rows: snapshots Dec 2024 and Oct 2026 and the actions between them."""
    def read(kind: str) -> pd.DataFrame:
        if extracts:
            source = extracts / f"opm_sba_{kind}.csv.gz"
        else:
            response = requests.get(OPM_URL.format(kind), timeout=120, headers={"User-Agent": "portfolio-project"})
            response.raise_for_status()
            source = io.BytesIO(response.content)
        return pd.read_csv(source, dtype=str, compression="gzip", keep_default_na=False).drop(columns="file_month")

    people = read("employment")
    out = {"Employees": people[people.snapshot_yyyymm.isin(["202412", "202610"])]}
    for sheet, kind in (("Separations", "separations"), ("Accessions", "accessions")):
        frame = read(kind)
        month = frame.personnel_action_effective_date_yyyymm
        out[sheet] = frame[(month > "202412") & (month <= "202610")]
    for sheet, frame in out.items():
        frame = frame.reset_index(drop=True)
        frame.insert(0, "generated_row_id", [f"{sheet[:3].upper()}-{i:05d}" for i in range(1, len(frame) + 1)])
        out[sheet] = frame
    return out


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    clean = simulate()
    messy, _ = make_messy(clean)
    for name, tables in (("template", template()), ("clean_sample", clean), ("messy_sample", messy),
                         ("real_opm_sample", opm_tables())):
        (RAW / f"{name}.xlsx").write_bytes(cleaned_data(tables))
        log.info("%s: %s", name, ", ".join(f"{k} {len(v):,}" for k, v in tables.items()))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
