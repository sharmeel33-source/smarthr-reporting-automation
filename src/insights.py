"""Rule-based insights. No AI model and no paid service: every sentence comes from a rule below.

The text is kept apart from the verified KPI figures and is only as good as these rules.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from statistics import mean, pstdev

import kpis

NOTICE = ("These notes are produced by fixed rules and simple statistics, not by an AI model. "
          "They point to things worth checking. They do not explain causes.")

# rule settings
UNUSUAL_Z = 2.0          # standard deviations from the previous 11 months
ABSENCE_CHANGE = 0.005   # half a percentage point
ATTRITION_CHANGE = 0.02  # two percentage points
DEPARTMENT_FACTOR = 1.3  # department attrition against the company
MIN_DEPARTMENT = 10      # ignore very small departments


def unusual(history: list[float], latest: float) -> float | None:
    """z-score of the latest value against history, or None if it cannot be judged."""
    if len(history) < 6:
        return None
    spread = pstdev(history)
    if spread == 0:
        return None
    return (latest - mean(history)) / spread


def build(connection: sqlite3.Connection, as_of: date) -> dict[str, list[str]]:
    """Return four lists: trends, changes, summary, attention."""
    now = kpis.compute(connection, as_of)
    before = kpis.compute(connection, kpis.shift(as_of, -12))
    trend = kpis.trend(connection, as_of, 12)
    month = as_of.strftime("%B %Y")
    out: dict[str, list[str]] = {"trends": [], "changes": [], "summary": [], "attention": []}

    for column, name in (("leavers", "Exits"), ("joiners", "New employees"), ("absence_rate", "Absence rate")):
        series = trend[column].dropna().tolist()
        if len(series) != len(trend):
            continue
        score = unusual(series[:-1], series[-1])
        if score is not None and abs(score) >= UNUSUAL_Z:
            shown = f"{series[-1]:.1%}" if column == "absence_rate" else f"{series[-1]:.0f}"
            usual = mean(series[:-1])
            usual_text = f"{usual:.1%}" if column == "absence_rate" else f"{usual:.1f}"
            out["trends"].append(f"{name} for {month}: {shown}, unusually {'high' if score > 0 else 'low'} "
                                 f"against a previous monthly average of {usual_text}.")
    if not out["trends"]:
        out["trends"].append(f"No unusual monthly movement was found in {month} by the {UNUSUAL_Z:.0f}-standard-"
                             "deviation rule.")

    a, b = now["attrition_12m"], before["attrition_12m"]
    if a is not None and b is not None and before["headcount"] and abs(a - b) >= ATTRITION_CHANGE:
        out["changes"].append(f"12-month attrition {'rose' if a > b else 'fell'} from {b:.1%} to {a:.1%}: exits "
                              f"went from {before['exits_12m']} to {now['exits_12m']} and average headcount from "
                              f"{before['average_headcount']:.0f} to {now['average_headcount']:.0f}.")
    a, b = now["absence_12m"], before["absence_12m"]
    if a is not None and b is not None and abs(a - b) >= ABSENCE_CHANGE:
        out["changes"].append(f"12-month absence {'rose' if a > b else 'fell'} from {b:.1%} to {a:.1%}.")
    if now["headcount_growth"] is not None and abs(now["headcount_growth"]) >= 0.05:
        out["changes"].append(f"Headcount changed by {now['headcount_growth']:+.1%} in 12 months "
                              f"({now['new_12m']} hires, {now['exits_12m']} exits).")
    if not out["changes"]:
        out["changes"].append("No KPI moved enough against a year earlier to pass the change rules.")

    parts = [f"At the end of {month} there were {now['headcount']:,} employees."]
    parts.append(f"In the month {now['new_month']} joined and {now['exits_month']} left.")
    if now["attrition_12m"] is not None:
        parts.append(f"12-month attrition was {now['attrition_12m']:.1%}.")
    if now["absence_12m"] is not None:
        parts.append(f"12-month absence was {now['absence_12m']:.1%}.")
    out["summary"].append(" ".join(parts))

    for row in kpis.department_table(connection, as_of).itertuples():
        if row.headcount < MIN_DEPARTMENT:
            continue
        if now["attrition_12m"] and row.attrition_12m is not None \
                and row.attrition_12m >= DEPARTMENT_FACTOR * now["attrition_12m"]:
            out["attention"].append(f"{row.department}: attrition {row.attrition_12m:.1%} against "
                                    f"{now['attrition_12m']:.1%} for the company.")
        if now["absence_12m"] and row.absence_12m is not None and row.absence_12m == row.absence_12m \
                and row.absence_12m >= DEPARTMENT_FACTOR * now["absence_12m"]:
            out["attention"].append(f"{row.department}: absence {row.absence_12m:.1%} against "
                                    f"{now['absence_12m']:.1%} for the company.")
    if not out["attention"]:
        out["attention"].append("No department passed the attention rules.")
    return out


TITLES = {"summary": "Management summary", "trends": "Unusual trends", "changes": "KPI changes",
          "attention": "Attention areas"}
