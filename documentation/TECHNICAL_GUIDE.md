# Technical guide: SmartHR Reporting Automation

Every example below is copied from the project files. Sample results use the SYNTHETIC clean sample unless marked.

## Skills map

| Skill | Business question | Where |
|---|---|---|
| Named parameters, CASE, SUM | Who joined and left? | `sql/analysis_queries.sql` joiners_and_leavers |
| CTE, LEFT JOIN, COALESCE | How much leave is used? | leave_utilisation |
| INNER JOIN, GROUP BY, date filters | How is absence moving? | absence, absence_trend |
| Date arithmetic (julianday) | Tenure and days to fill | tenure, recruitment |
| Input validation | Can this file be used? | `src/loader.py` |
| Cleaning and issue logging | What is wrong, and where? | `src/cleaning.py` |
| Rules and statistics | What deserves attention? | `src/insights.py` |
| Excel and PDF automation | Monthly report | `src/exports.py` |
| Web app | Self-service reporting | `app.py`, `dashboard/views.py` |
| Testing | Are the figures right? | `tests/` |

## SQL

### Joiners and leavers

`sql/analysis_queries.sql`

```sql
-- Question: how many joined and left in the month and in the last 12 months?
SELECT
    SUM(CASE WHEN hire_date >= :month AND hire_date <= :as_of THEN 1 ELSE 0 END) AS new_month,
    SUM(CASE WHEN hire_date > :start AND hire_date <= :as_of THEN 1 ELSE 0 END) AS new_12m,
    SUM(CASE WHEN exit_date >= :month AND exit_date <= :as_of THEN 1 ELSE 0 END) AS exits_month,
    SUM(CASE WHEN exit_date > :start AND exit_date <= :as_of THEN 1 ELSE 0 END) AS exits_12m,
    SUM(CASE WHEN exit_date > :start AND exit_date <= :as_of AND exit_type = 'Voluntary' THEN 1 ELSE 0 END)
        AS voluntary_12m
FROM employees
WHERE status <> 'Left, date missing' AND (:department IS NULL OR department = :department);
```

**What it does:** Counts hires and exits for the month and 12 months.

**Why this way:** One pass over the table with conditional sums.

**Sample result:** 10 joined and 17 left in November 2026.

### Retention

`sql/analysis_queries.sql`

```sql
-- Question: of the people employed 12 months ago, how many are still here?
SELECT COUNT(*) AS employed_then,
       SUM(CASE WHEN exit_date IS NULL OR exit_date > :as_of THEN 1 ELSE 0 END) AS still_here
FROM employees
WHERE status <> 'Left, date missing' AND hire_date <= :start AND (exit_date IS NULL OR exit_date > :start)
  AND (:department IS NULL OR department = :department);
```

**What it does:** Staff employed a year ago, and how many remain.

**Why this way:** Follows the same group of people.

**Sample result:** 81.2%.

### Leave utilisation

`sql/analysis_queries.sql`

```sql
-- Question: how much of the yearly leave entitlement was used (staff employed all 12 months)?
WITH eligible AS (
    SELECT employee_id, annual_leave_days FROM employees
    WHERE status <> 'Left, date missing' AND annual_leave_days IS NOT NULL AND hire_date <= :start
      AND (exit_date IS NULL OR exit_date > :as_of) AND (:department IS NULL OR department = :department)
),
taken AS (
    SELECT e.employee_id, e.annual_leave_days, COALESCE(SUM(a.leave_days), 0) AS used
    FROM eligible e LEFT JOIN attendance a
      ON a.employee_id = e.employee_id AND a.month > :start AND a.month <= :as_of
    GROUP BY e.employee_id
)
SELECT SUM(used) / SUM(annual_leave_days) FROM taken;
```

**What it does:** Days taken against entitlement for staff employed all year.

**Why this way:** LEFT JOIN keeps people who took no leave.

**Sample result:** 93.4%.

## Python

### Reading an upload

`src/loader.py`

```python
def read_tables(filename: str, content: bytes) -> tuple[str, dict[str, pd.DataFrame]]:
    """Return (format, {sheet: table}). format is "company" or "opm"."""
    if not content:
        raise UploadError("The file is empty.")
    lower = filename.lower()
    try:
        if lower.endswith(".csv"):
            sheets = {"Employees": _read_csv(content)}
        elif lower.endswith(".xlsx"):
            book = pd.read_excel(io.BytesIO(content), sheet_name=None, dtype=object, nrows=MAX_ROWS + 1)
            sheets = dict(book)
        else:
            raise UploadError("Please upload an Excel (.xlsx) or CSV (.csv) file.")
    except UploadError:
        raise
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, pd.errors.ParserError,
            pd.errors.EmptyDataError) as error:
        raise UploadError("This file could not be opened. Check that it is a real .xlsx or .csv file.") from error

    named = {}
    for name, frame in sheets.items():
        frame = frame.rename(columns=_normalise)
        match = next((n for n in ("Employees", "Attendance", "Recruitment", "Separations", "Accessions")
                      if n.lower() == str(name).strip().lower()), None)
        if match:
            named[match] = frame
    if "Employees" not in named and len(sheets) == 1:
        named["Employees"] = next(iter(sheets.values())).rename(columns=_normalise)
    if "Employees" not in named:
        raise UploadError("No sheet called 'Employees' was found. Download the template to see the layout.")
    for name, frame in named.items():
        if len(frame) > MAX_ROWS:
            raise UploadError(f"The '{name}' sheet has more than {MAX_ROWS:,} rows.")

    is_opm = "snapshot_yyyymm" in named["Employees"].columns
    for name, frame in named.items():
        required = OPM.get(name, []) if is_opm else COMPANY.get(name, ([], []))[0]
        missing = [c for c in required if c not in frame.columns]
        if missing:
            raise UploadError(f"The '{name}' sheet is missing the column(s): {', '.join(missing)}.")
    if named["Employees"].dropna(how="all").empty:
        raise UploadError("The 'Employees' sheet has headings but no rows.")
    return ("opm" if is_opm else "company"), named
```

**What it does:** Opens the file and checks sheets and columns.

**Why this way:** Errors are sentences a user can act on.

**Sample result:** 'The Employees sheet is missing the column(s): hire_date.'

### Cleaning employees

`src/cleaning.py`

```python
def clean_employees(frame: pd.DataFrame, result: Result) -> pd.DataFrame:
    rows, ids = [], set()
    for number, r in _rows(frame, "Employees", result):
        def flag(column, problem, action):
            result.issue("Employees", number, column, r.get(column), problem, action)

        employee_id = clean_id(r.get("employee_id"))
        if not ID_PATTERN.match(employee_id):
            flag("employee_id", "missing or invalid employee ID", "row removed")
            continue
        if employee_id in ids:
            flag("employee_id", "employee ID used twice", "later row removed")
            continue
        hire = parse_date(r.get("hire_date"))
        if hire is None:
            flag("hire_date", "missing or unreadable hire date", "row removed")
            continue
        ids.add(employee_id)
        leave = parse_date(r.get("exit_date"))
        if not blank(r.get("exit_date")) and leave is None:
            flag("exit_date", "unreadable exit date", "date blanked")
        if leave and leave < hire:
            flag("exit_date", "exit date before hire date", "date blanked")
            leave = None
        said_left = text(r.get("status")).lower() in {"left", "exited", "terminated", "inactive", "resigned"}
        status = "Left" if leave else ("Left, date missing" if said_left else "Active")
        if status == "Left, date missing":
            flag("exit_date", "marked as left but no usable exit date", "not counted in headcount or exits")
        if blank(r.get("department")):
            flag("department", "missing department", "set to Unknown")
        salary = parse_number(r.get("annual_salary"))
        if not blank(r.get("annual_salary")) and (salary is None or salary <= 0):
            flag("annual_salary", "salary is not a positive number", "value blanked")
            salary = None
        leave_days = parse_number(r.get("annual_leave_days"))
        rows.append({"employee_id": employee_id, "full_name": text(r.get("full_name")),
                     "department": label(r.get("department")), "job_title": text(r.get("job_title")),
                     "location": label(r.get("location")), "status": status,
                     "hire_date": hire.isoformat(), "exit_date": leave.isoformat() if leave else None,
                     "exit_type": label(r.get("exit_type"), "Not recorded") if leave else None,
                     "annual_salary": salary,
                     "annual_leave_days": leave_days if leave_days and leave_days > 0 else None})
    return pd.DataFrame(rows, columns=["employee_id", "full_name", "department", "job_title", "location", "status",
                                       "hire_date", "exit_date", "exit_type", "annual_salary", "annual_leave_days"])
```

**What it does:** Validates every row and logs each problem.

**Why this way:** Nothing is filled in.

**Sample result:** Messy sample: 630 rows in, 608 out.

### Date parsing

`src/cleaning.py`

```python
def parse_date(value) -> date | None:
    """Return a date, or None if the value cannot be read. Slashed dates are day/month/year."""
    if blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for pattern in DATE_FORMATS:
        try:
            parsed = datetime.strptime(text, pattern).date()
        except ValueError:
            continue
        return parsed if 1950 <= parsed.year <= 2100 else None
    return None
```

**What it does:** Reads several formats, rejects impossible dates.

**Why this way:** Day-first is stated, not guessed per row.

**Sample result:** 31/02/2025 is rejected.

### KPI engine

`src/kpis.py`

```python
def compute(connection: sqlite3.Connection, as_of: date, department: str | None = None) -> dict:
    """All KPIs for one report month, optionally for one department."""
    start = shift(as_of, -12)
    params = {"as_of": as_of.isoformat(), "start": start.isoformat(),
              "month": as_of.replace(day=1).isoformat(), "department": department}
    one = lambda name, **extra: connection.execute(QUERIES[name], {**params, **extra}).fetchone()
    heads = lambda day: one("headcount", day=day.isoformat())[0]

    k: dict = dict.fromkeys(KPIS)
    k["headcount"] = heads(as_of)
    k["new_month"], k["new_12m"], k["exits_month"], k["exits_12m"], voluntary = (
        v or 0 for v in one("joiners_and_leavers"))
    k["average_headcount"] = sum(heads(shift(as_of, -i)) for i in range(12)) / 12
    k["attrition_12m"] = _divide(k["exits_12m"], k["average_headcount"])
    has_type = connection.execute(
        "SELECT COUNT(*) FROM employees WHERE exit_type IS NOT NULL AND exit_type <> 'Not recorded'").fetchone()[0]
    k["voluntary_attrition_12m"] = _divide(voluntary, k["average_headcount"]) if has_type else None
    then, still = one("retention")
    k["retention_12m"] = _divide(still, then)
    k["avg_tenure_years"] = one("tenure")[0]
    before = heads(start)
    k["headcount_growth"] = _divide(k["headcount"] - before, before)

    if connection.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]:
        k["absence_month"], k["absence_12m"] = one("absence")
        k["leave_utilisation"] = one("leave_utilisation")[0]
    if connection.execute("SELECT COUNT(*) FROM recruitment").fetchone()[0]:
        opened, filled, k["avg_days_to_fill"], k["applicants_per_hire"] = one("recruitment")
        k["open_positions"], k["filled_12m"] = opened or 0, filled or 0
    return k
```

**What it does:** Runs the queries for one month and department.

**Why this way:** A KPI without data stays None.

**Sample result:** 18 KPIs.

### Safe Excel export

`src/exports.py`

```python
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
```

**What it does:** Writes a formatted sheet.

**Why this way:** Text is never treated as a formula.

**Sample result:** Filters, frozen header, widths.

### Unusual movement rule

`src/insights.py`

```python
def unusual(history: list[float], latest: float) -> float | None:
    """z-score of the latest value against history, or None if it cannot be judged."""
    if len(history) < 6:
        return None
    spread = pstdev(history)
    if spread == 0:
        return None
    return (latest - mean(history)) / spread
```

**What it does:** z-score of the latest month.

**Why this way:** Needs enough history and some spread.

**Sample result:** 17 exits flagged against an average of 7.9.
