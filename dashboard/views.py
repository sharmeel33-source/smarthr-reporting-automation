"""The screens of the Streamlit app. Calculations live in src/; this file only shows them."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import exports
import insights
import kpis
import real_opm

PAGES = ["HR Dashboard", "Employee Management", "Data Cleaning", "Attendance Analytics", "HR KPI Engine",
         "Automated Reporting", "Insights (rule-based)"]
ACCENT, SECOND = "#0F4C5C", "#E36414"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
REPO = "https://github.com/sharmeel33-source/smarthr-reporting-automation"
PREVIEW = Path(__file__).resolve().parents[1] / "screenshots" / "dashboard_preview.png"


def style() -> None:
    st.markdown("""<style>
    [data-testid="stMetric"] {background:#FFFFFF; border:1px solid #DDE5E8; border-left:5px solid #0F4C5C;
        border-radius:10px; padding:14px 16px;}
    h1, h2, h3 {color:#0F4C5C;}
    .block-container {padding-top:2.2rem;}
    </style>""", unsafe_allow_html=True)


def welcome(try_sample: Callable[[], None]) -> None:
    st.title("Monthly HR reporting")
    st.write("Turn a monthly HR spreadsheet into checked data, KPIs, charts and Excel and PDF reports.")
    left, right, _ = st.columns([2, 1, 2])
    left.button("Try with sample data", key="home_sample", type="primary", width="stretch", on_click=try_sample)
    right.link_button("View on GitHub", REPO, width="stretch")
    st.caption("Or upload your own file in the sidebar. This is a public demo: do not upload real employee data.")
    steps = st.columns(4)
    for column, (title, body) in zip(steps, [
            ("1. Upload", "Excel or CSV in the template layout."), ("2. Validate", "Problems are found and listed."),
            ("3. Review", "KPIs, departments and attendance."), ("4. Download", "Excel and PDF reports.")]):
        column.subheader(title)
        column.write(body)
    st.image(str(PREVIEW), caption="Preview: the HR dashboard with the messy sample (SYNTHETIC data)", width=900)


LABELS = {"month": "Month", "headcount": "Headcount", "department": "", "attrition_12m": "Attrition (12 months)",
          "absence_rate": "Absence rate", "absence_12m": "Absence rate (12 months)",
          "leave_utilisation": "Leave utilisation", "separations": "Separations", "employees": "Employees",
          "occupational_group": "", "value": "People"}


def chart(figure, height: int = 330) -> None:
    figure.for_each_xaxis(lambda a: a.update(title_text=LABELS.get(a.title.text, a.title.text)))
    figure.for_each_yaxis(lambda a: a.update(title_text=LABELS.get(a.title.text, a.title.text)))
    figure.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), legend_title_text="")
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def labelled_bars(table: pd.DataFrame, key: str, title: str, colour: str, number: str) -> None:
    """One horizontal bar per department with its value written at the end."""
    figure = px.bar(table.sort_values(key), x=key, y="department", orientation="h", title=title, text_auto=number,
                    color_discrete_sequence=[colour])
    figure.update_traces(textposition="outside", cliponaxis=False)
    figure.update_xaxes(range=[0, float(table[key].max() or 0) * 1.15 or 1],
                        tickformat=".0%" if "%" in number else None)
    chart(figure)


def cards(values: dict, keys: list[str]) -> None:
    for column, key in zip(st.columns(len(keys)), keys):
        label, kind, definition = kpis.KPIS[key]
        shown = kpis.fmt(values[key], kind)
        column.metric(label, "N/A" if values[key] is None else shown, help=definition)


def show(page: str, data: dict) -> None:
    st.caption(f"{data['origin']} | File: {data['name']}")
    if data["kind"] == "opm":
        _opm(page, data["tables"])
        return
    db, result = data["db"], data["result"]
    months = kpis.report_months(result.tables)
    if not months:
        st.error("The file has no dates to report on.")
        return
    as_of = st.sidebar.selectbox("Report month", months, format_func=lambda d: d.strftime("%B %Y"))
    st.title(page)
    if result.issues:
        st.info(f"{len(result.issues)} data problem(s) were found. See **Data Cleaning**.")
    {"HR Dashboard": _dashboard, "Employee Management": _employees, "Data Cleaning": _cleaning,
     "Attendance Analytics": _attendance, "HR KPI Engine": _engine, "Automated Reporting": _reporting,
     "Insights (rule-based)": _insights}[page](db, result, as_of)


def _dashboard(db, result, as_of: date) -> None:
    values = kpis.compute(db, as_of)
    cards(values, ["headcount", "new_month", "exits_month", "attrition_12m"])
    trend = kpis.trend(db, as_of)
    departments = kpis.department_table(db, as_of)
    left, right = st.columns(2)
    with left:
        figure = px.line(trend, x="month", y="headcount", text="headcount", markers=True, title="Headcount by month (axis does not start at zero)",
                         color_discrete_sequence=[ACCENT])
        figure.update_traces(textposition="top center", cliponaxis=False)
        chart(figure)
        labelled_bars(departments, "headcount", "Employees by department", ACCENT, "d")
    with right:
        moves = trend.rename(columns={"joiners": "Joiners", "leavers": "Leavers"})
        chart(px.bar(moves, x="month", y=["Joiners", "Leavers"], barmode="group", title="Joiners and leavers",
                     color_discrete_sequence=[ACCENT, SECOND]))
        labelled_bars(departments, "attrition_12m", "12-month attrition by department", SECOND, ".1%")


def _employees(db, result, as_of: date) -> None:
    people = result.tables["Employees"]
    a, b, c = st.columns([2, 1, 1])
    search = a.text_input("Search by ID, name or job title")
    department = b.multiselect("Department", sorted(people.department.unique()))
    status = c.multiselect("Status", sorted(people.status.unique()))
    view = people
    if search:
        found = view[["employee_id", "full_name", "job_title"]].apply(
            lambda col: col.str.contains(search, case=False, regex=False, na=False))
        view = view[found.any(axis=1)]
    if department:
        view = view[view.department.isin(department)]
    if status:
        view = view[view.status.isin(status)]
    st.write(f"**{len(view):,}** of {len(people):,} records (status as recorded in the file)")
    st.dataframe(view, width="stretch", hide_index=True)


def _cleaning(db, result, as_of: date) -> None:
    st.subheader("Before and after")
    st.dataframe(pd.DataFrame(result.summary), width="stretch", hide_index=True)
    if not result.issues:
        st.success("No problems were found in this file.")
    else:
        issues = pd.DataFrame(result.issues)
        st.subheader("Validation summary")
        st.dataframe(issues.groupby(["sheet", "problem", "action"]).size().rename("rows").reset_index(),
                     width="stretch", hide_index=True)
        st.subheader("Every problem, with its row number in your file")
        st.dataframe(issues, width="stretch", hide_index=True, height=320)
    st.download_button("Download cleaned data (Excel)", exports.cleaned_data(result.tables), "cleaned_data.xlsx",
                       XLSX, on_click="ignore")


def _attendance(db, result, as_of: date) -> None:
    if "Attendance" not in result.tables or result.tables["Attendance"].empty:
        st.info("Attendance: **Not available in this file**. Add an Attendance sheet (see the template).")
        return
    values = kpis.compute(db, as_of)
    cards(values, ["absence_month", "absence_12m", "leave_utilisation"])
    history = pd.read_sql_query(kpis.QUERIES["absence_trend"], db,
                                params={"as_of": as_of.isoformat(), "department": None})
    figure = px.line(history, x="month", y="absence_rate", markers=True, title="Absence rate by month",
                     color_discrete_sequence=[ACCENT])
    figure.update_yaxes(tickformat=".1%", rangemode="tozero")
    chart(figure)
    departments = kpis.department_table(db, as_of)
    left, right = st.columns(2)
    for column, key, title in ((left, "absence_12m", "Absence rate by department"),
                               (right, "leave_utilisation", "Leave utilisation by department")):
        with column:
            labelled_bars(departments, key, title, ACCENT, ".1%")


def _engine(db, result, as_of: date) -> None:
    choice = st.selectbox("Department", ["All departments", *kpis.departments(db)])
    values = kpis.compute(db, as_of, None if choice == "All departments" else choice)
    st.dataframe(exports.kpi_frame(values), width="stretch", hide_index=True, height=670)
    st.caption("Calculated by SQL in sql/analysis_queries.sql from the cleaned records.")


def _reporting(db, result, as_of: date) -> None:
    stamp = as_of.strftime("%Y-%m")
    st.write(f"Reports for **{as_of:%B %Y}**.")
    a, b = st.columns(2)
    a.subheader("Monthly HR report")
    a.download_button("PDF", exports.monthly_pdf(db, as_of), f"hr_report_{stamp}.pdf", "application/pdf",
                      key="monthly_pdf", on_click="ignore")
    a.download_button("Formatted Excel", exports.excel_report(db, result, as_of), f"hr_report_{stamp}.xlsx", XLSX,
                      key="monthly_xlsx", on_click="ignore")
    b.subheader("Department report")
    department = b.selectbox("Department", kpis.departments(db))
    b.download_button("PDF", exports.department_pdf(db, as_of, department), f"department_{stamp}.pdf",
                      "application/pdf", key="department_pdf", on_click="ignore")
    a.subheader("Employee summary")
    a.download_button("Excel", exports.employee_summary(result.tables["Employees"]), "employee_summary.xlsx", XLSX,
                      key="employees_xlsx", on_click="ignore")


def _insights(db, result, as_of: date) -> None:
    st.warning(insights.NOTICE)
    for key, lines in insights.build(db, as_of).items():
        st.subheader(insights.TITLES[key])
        for line in lines:
            st.write(f"- {line}")


def _opm(page: str, tables: dict) -> None:
    st.title(page)
    st.warning(real_opm.NOTICE)
    info = real_opm.summary(tables)
    missing = "**Not available in this file.**"
    if page == "HR Dashboard":
        values = dict(real_opm.rows(info))
        for column, name in zip(st.columns(4), ["Headcount (latest snapshot)", "Hires",
                                                 "of which deferred resignations", "of which other exits"]):
            column.metric(name.replace("of which ", "").capitalize(), values[name])
        left, right = st.columns(2)
        with left:
            if "Separations" in tables:
                figure = px.bar(real_opm.by_month(tables), x="month", y="separations", color="kind",
                                title="Separations by month", color_discrete_sequence=[SECOND, ACCENT])
                figure.update_xaxes(type="category", categoryorder="category ascending")
                chart(figure, 420)
        with right:
            chart(px.bar(real_opm.by_group(tables).head(10).iloc[::-1], x="employees", y="occupational_group",
                         orientation="h", title="Largest occupational groups", color_discrete_sequence=[ACCENT]), 420)
    elif page == "Employee Management":
        sheet = st.selectbox("Records", [s for s in ("Employees", "Separations", "Accessions") if s in tables])
        view = tables[sheet]
        group = st.multiselect("Occupational group", sorted(view.occupational_group.astype(str).unique()))
        if group:
            view = view[view.occupational_group.isin(group)]
        st.write(f"**{len(view):,}** anonymous rows. The source has no names, person IDs, departments or status.")
        st.dataframe(view, width="stretch", hide_index=True, height=450)
    elif page == "Data Cleaning":
        st.info("The rows are used as published. Identical rows are **not** removed: with no person ID they can be "
                "different people. Redacted values stay redacted.")
        st.dataframe(pd.DataFrame([{"sheet": s, "rows": len(f)} for s, f in tables.items()]), hide_index=True)
    elif page == "Attendance Analytics":
        st.info(f"Attendance and leave: {missing}")
    elif page == "HR KPI Engine":
        st.dataframe(pd.DataFrame(real_opm.rows(info), columns=["Measure", "Value"]), width="stretch",
                     hide_index=True, height=530)
        st.caption(f"Snapshots {info['first']} and {info['last']}. The rate uses the average of those two "
                   "snapshots, not of twelve month ends.")
    elif page == "Automated Reporting":
        st.download_button("Summary (PDF)", exports.opm_pdf(tables), "opm_summary.pdf", "application/pdf", on_click="ignore")
        st.download_button("Summary (Excel)", exports.opm_excel(tables), "opm_summary.xlsx", XLSX, on_click="ignore")
        st.caption(f"Department report and employee summary: {missing}")
    else:
        st.info(f"Rule-based insights need monthly, dated employee records: {missing}")
