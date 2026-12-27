"""KPIs for the REAL public OPM sample (aggregate counts of anonymous rows).

The file has no person ID, department, attendance or recruitment data, so those
KPIs are reported as not available. No value is filled in.
"""
from __future__ import annotations

import pandas as pd

NOTICE = ("REAL public data: U.S. Office of Personnel Management (data.opm.gov), Small Business Administration. "
          "The period includes the 2025 deferred resignation programme and a workforce reduction, so it is not a "
          "normal year. Deferred resignations are shown separately. The only added field is a generated row ID.")


def months(tables: dict[str, pd.DataFrame]) -> list[str]:
    return sorted(tables["Employees"].snapshot_yyyymm.astype(str).unique())


def summary(tables: dict[str, pd.DataFrame]) -> dict:
    """Headline figures between the first and last snapshot in the file."""
    people = tables["Employees"].copy()
    people["snapshot_yyyymm"] = people.snapshot_yyyymm.astype(str)
    snapshots = months(tables)
    first, last = snapshots[0], snapshots[-1]
    now, then = people[people.snapshot_yyyymm == last], people[people.snapshot_yyyymm == first]
    result: dict = {"first": first, "last": last, "headcount": len(now),
                    "headcount_then": len(then) if first != last else None, "headcount_growth": None,
                    "hires": None, "separations": None, "deferred": None, "other": None,
                    "rate_all": None, "rate_excluding_deferred": None,
                    "avg_tenure_years": pd.to_numeric(now.length_of_service_years, errors="coerce").mean(),
                    "avg_pay": pd.to_numeric(now.get("annualized_adjusted_basic_pay"), errors="coerce").mean()
                    if "annualized_adjusted_basic_pay" in now else None}
    if first != last:
        result["headcount_growth"] = len(now) / len(then) - 1

    def in_window(frame: pd.DataFrame) -> pd.DataFrame:
        month = frame.personnel_action_effective_date_yyyymm.astype(str)
        return frame[(month > first) & (month <= last)]

    if "Accessions" in tables:
        result["hires"] = len(in_window(tables["Accessions"]))
    if "Separations" in tables:
        left = in_window(tables["Separations"])
        result["separations"] = len(left)
        result["deferred"] = int((left.drp_indicator.astype(str).str.upper() == "Y").sum())
        result["other"] = result["separations"] - result["deferred"]
        if first != last:
            average = (len(now) + len(then)) / 2
            result["rate_all"] = result["separations"] / average
            result["rate_excluding_deferred"] = result["other"] / average
    return result


def by_month(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Separations per month, deferred resignations apart."""
    if "Separations" not in tables:
        return pd.DataFrame(columns=["month", "kind", "separations"])
    left = tables["Separations"]
    kind = left.drp_indicator.astype(str).str.upper().eq("Y").map({True: "Deferred resignation", False: "Other exit"})
    month = left.personnel_action_effective_date_yyyymm.astype(str)
    return (left.assign(month=month.str[:4] + "-" + month.str[4:], kind=kind)
            .groupby(["month", "kind"]).size().rename("separations").reset_index())


def by_group(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Latest headcount by occupational group (the file has no department field)."""
    people = tables["Employees"]
    latest = people[people.snapshot_yyyymm.astype(str) == months(tables)[-1]]
    return (latest.groupby("occupational_group").size().rename("employees").reset_index()
            .sort_values("employees", ascending=False))


def rows(info: dict) -> list[tuple[str, str]]:
    """(label, shown value) for the screen and the reports."""
    missing = "Not available in this file"
    number = lambda v: missing if v is None else f"{v:,.0f}"
    percent = lambda v: missing if v is None else f"{v:.1%}"
    return [("Headcount (latest snapshot)", number(info["headcount"])),
            ("Headcount (first snapshot)", number(info["headcount_then"])),
            ("Headcount change", percent(info["headcount_growth"])),
            ("Hires", number(info["hires"])), ("Separations", number(info["separations"])),
            ("of which deferred resignations", number(info["deferred"])),
            ("of which other exits", number(info["other"])),
            ("Separations / average of the two snapshots (whole period, not annual)", percent(info["rate_all"])),
            ("Excluding deferred resignations", percent(info["rate_excluding_deferred"])),
            ("Average length of service (years)",
             missing if pd.isna(info["avg_tenure_years"]) else f"{info['avg_tenure_years']:.1f}"),
            ("Department attrition", missing), ("Attendance and leave", missing), ("Recruitment", missing),
            ("Retention rate", missing)]
