"""Excel and PDF reports, built in memory and returned as bytes."""
from __future__ import annotations

import io
from datetime import date
from xml.sax.saxutils import escape

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import insights
import kpis
import real_opm
from cleaning import CONTROL_CHARS

ACCENT = "0F4C5C"
PDF_CELL_LIMIT = 300      # a longer value would not fit on a page


# ----------------------------------------------------------------------- Excel
def add_sheet(book: Workbook, title: str, frame: pd.DataFrame, note: str = "") -> None:
    """A formatted sheet. Text is always written as text, never as a formula."""
    sheet = book.create_sheet(title[:31])
    if note:
        sheet.append([note])
        sheet["A1"].font = Font(italic=True, color="8A3B12")
    head = sheet.max_row + 1 if note else 1
    for column, name in enumerate(frame.columns, 1):
        cell = sheet.cell(head, column, str(name))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT)
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
    for r, row in enumerate(frame.itertuples(index=False), head + 1):
        for c, value in enumerate(row, 1):
            missing = value is None or (not isinstance(value, str) and pd.isna(value))
            if isinstance(value, str):
                value = CONTROL_CHARS.sub("", value)[:32_767]     # what an Excel cell can hold
            cell = sheet.cell(r, c, None if missing else value)
            if isinstance(value, str):
                cell.data_type = "s"       # "=HYPERLINK(...)" in an upload stays plain text
    for column, name in enumerate(frame.columns, 1):
        width = max([len(str(name))] + [len(str(v)) for v in frame.iloc[:200, column - 1]])
        sheet.column_dimensions[get_column_letter(column)].width = min(width + 3, 45)
    sheet.freeze_panes = sheet.cell(head + 1, 1)
    sheet.auto_filter.ref = f"A{head}:{get_column_letter(max(len(frame.columns), 1))}{head + len(frame)}"


def _save(book: Workbook) -> bytes:
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _new_book() -> Workbook:
    book = Workbook()
    book.remove(book.active)
    return book


def kpi_frame(values: dict) -> pd.DataFrame:
    return pd.DataFrame([{"KPI": label, "Value": kpis.fmt(values[key], kind), "Definition": definition}
                         for key, (label, kind, definition) in kpis.KPIS.items()])


def department_frame(table: pd.DataFrame) -> pd.DataFrame:
    """Department KPIs as readable text, with readable headings."""
    shown = {"Department": table.department}
    for key, (label, kind, _) in kpis.KPIS.items():
        shown[label] = [kpis.fmt(v, kind) for v in table[key]]
    return pd.DataFrame(shown)


def excel_report(connection, result, as_of: date) -> bytes:
    """Monthly HR pack: KPIs, departments, employees, validation and insights."""
    book = _new_book()
    period = f"Report month: {as_of:%B %Y}"
    add_sheet(book, "KPIs", kpi_frame(kpis.compute(connection, as_of)), period)
    add_sheet(book, "Departments", department_frame(kpis.department_table(connection, as_of)), period)
    add_sheet(book, "Monthly trend", kpis.trend(connection, as_of), period)
    add_sheet(book, "Employees", result.tables["Employees"], "Cleaned records")
    add_sheet(book, "Validation summary", pd.DataFrame(result.summary))
    add_sheet(book, "Issues", pd.DataFrame(result.issues, columns=["sheet", "row", "column", "value", "problem",
                                                                  "action"]))
    notes = insights.build(connection, as_of)
    add_sheet(book, "Rule-based insights",
              pd.DataFrame([(insights.TITLES[k], line) for k, lines in notes.items() for line in lines],
                           columns=["Section", "Note"]), insights.NOTICE)
    return _save(book)


def employee_summary(employees: pd.DataFrame) -> bytes:
    """Employee list plus counts by department and status."""
    book = _new_book()
    counts = employees.groupby(["department", "status"]).size().unstack(fill_value=0).reset_index()
    add_sheet(book, "By department", counts)
    add_sheet(book, "Employees", employees)
    return _save(book)


def cleaned_data(tables: dict[str, pd.DataFrame]) -> bytes:
    """The cleaned sheets, in the same layout as the template, so they can be uploaded again."""
    book = _new_book()
    for name, frame in tables.items():
        add_sheet(book, name, frame)
    return _save(book)


def opm_excel(tables: dict[str, pd.DataFrame]) -> bytes:
    book = _new_book()
    info = real_opm.summary(tables)
    add_sheet(book, "Summary", pd.DataFrame(real_opm.rows(info), columns=["Measure", "Value"]), real_opm.NOTICE)
    add_sheet(book, "Separations by month", real_opm.by_month(tables), real_opm.NOTICE)
    add_sheet(book, "Occupational groups", real_opm.by_group(tables), real_opm.NOTICE)
    return _save(book)


# ------------------------------------------------------------------------- PDF
def _table(data: list[list[str]], widths: list[int] | None = None) -> Table:
    styles = getSampleStyleSheet()["BodyText"].clone("cell", fontSize=8, leading=10)
    head = styles.clone("head", textColor=colors.white, fontName="Helvetica-Bold")
    cells = [[Paragraph(escape(str(v)[:PDF_CELL_LIMIT]), head if i == 0 else styles) for v in row] for i, row in enumerate(data)]
    table = Table(cells, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + ACCENT)),
                               ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return table


def _bars(labels: list[str], values: list[float]) -> Drawing:
    drawing = Drawing(480, 160)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 40, 30, 430, 115
    chart.data = [values or [0]]
    chart.categoryAxis.categoryNames = labels or [""]
    chart.categoryAxis.labels.fontSize = 7
    chart.categoryAxis.labels.angle = 30
    chart.categoryAxis.labels.boxAnchor = "ne"
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labels.fontSize = 7
    chart.bars[0].fillColor = colors.HexColor("#" + ACCENT)
    drawing.add(chart)
    return drawing


def _build(story: list, title: str) -> bytes:
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=title).build(story)
    return buffer.getvalue()


def _p(text: str, style: str = "BodyText") -> Paragraph:
    return Paragraph(escape(text), getSampleStyleSheet()[style])


def monthly_pdf(connection, as_of: date) -> bytes:
    values = kpis.compute(connection, as_of)
    trend = kpis.trend(connection, as_of)
    notes = insights.build(connection, as_of)
    departments = kpis.department_table(connection, as_of)
    story = [_p(f"Monthly HR report, {as_of:%B %Y}", "Title"), _p("Verified figures", "Heading2")]
    story.append(_table([["KPI", "Value", "Definition"]] + [
        [label, kpis.fmt(values[key], kind), definition]
        for key, (label, kind, definition) in kpis.KPIS.items()], [150, 100, 230]))
    story += [Spacer(1, 10), _p("Headcount by month", "Heading2"),
              _bars(trend.month.tolist(), trend.headcount.tolist()), _p("Departments", "Heading2"),
              _department_pdf_table(departments)]
    story += [Spacer(1, 12), _p("Rule-based notes (separate from the verified figures)", "Heading2"),
              _p(insights.NOTICE, "Italic")]
    for key, lines in notes.items():
        story.append(_p(insights.TITLES[key], "Heading3"))
        story += [_p(line) for line in lines]
    return _build(story, f"Monthly HR report {as_of:%Y-%m}")


def _department_pdf_table(table: pd.DataFrame) -> Table:
    keys = ["headcount", "new_12m", "exits_12m", "attrition_12m", "avg_tenure_years", "absence_12m"]
    head = ["Department"] + [kpis.KPIS[k][0] for k in keys]
    body = [[row["department"]] + [kpis.fmt(row[k], kpis.KPIS[k][1]) for k in keys]
            for row in table.to_dict("records")]
    return _table([head] + body, [110] + [62] * len(keys))


def department_pdf(connection, as_of: date, department: str) -> bytes:
    values = kpis.compute(connection, as_of, department)
    story = [_p(f"Department report: {department}, {as_of:%B %Y}", "Title"),
             _table([["KPI", "Value", "Definition"]] + [
                 [label, kpis.fmt(values[key], kind), definition]
                 for key, (label, kind, definition) in kpis.KPIS.items()], [150, 100, 230])]
    return _build(story, f"Department report {department}")


def opm_pdf(tables: dict[str, pd.DataFrame]) -> bytes:
    info = real_opm.summary(tables)
    story = [_p("Workforce summary (REAL OPM data)", "Title"), _p(real_opm.NOTICE),
             _p(f"Snapshots {info['first']} to {info['last']}", "Heading2"),
             _table([["Measure", "Value"]] + [list(r) for r in real_opm.rows(info)], [250, 200])]
    return _build(story, "Workforce summary (REAL OPM data)")
