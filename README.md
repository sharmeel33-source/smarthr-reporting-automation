# SmartHR Reporting Automation

**Live demo: <https://smarthr-sharmeel.streamlit.app>**

## Project overview
A Streamlit web app that turns a monthly HR spreadsheet into validated data, KPIs, charts and Excel and PDF reports.

> **Data notice.** The template, clean sample and messy sample are **SYNTHETIC**. `real_opm_sample.xlsx` is **REAL** public data from the U.S. Office of Personnel Management. The app never mixes them.
> **Do not upload real employee data to a public copy of this app.**

## Business problem
An HR team builds the same monthly report by hand: clean the spreadsheet, count joiners and leavers, work out attrition and absence, format tables. This web app does that from one upload.

## Project objectives
- Replace a hand-built monthly HR report with one upload
- List every data problem with its row number and never fill in missing values
- Calculate each KPI from one definition, shown next to the figure
- Produce reports that open in Excel and any PDF reader

## Main features
| Module | What it does |
|---|---|
| HR Dashboard | Headcount, joiners, leavers, attrition, departments |
| Employee Management | Search and filter records by department and status |
| Data Cleaning | Duplicates, missing values, date formats, invalid IDs, before and after, row numbers |
| Attendance Analytics | Absence rate, trend, leave utilisation, department comparison |
| HR KPI Engine | 18 KPIs with definitions, for the company or one department |
| Automated Reporting | Monthly report (PDF, Excel), department report, employee summary |
| Insights (rule-based) | Unusual movements, KPI changes, summary and attention areas from fixed rules, kept apart from the verified figures |

A KPI that the file cannot support is shown as "Not available in this file", never as zero.

## Technology stack
Python, pandas, NumPy, SQLite, Streamlit, Plotly, OpenPyXL, ReportLab; pytest and Playwright for tests.

## Technical architecture
```mermaid
flowchart LR
  U[Excel or CSV upload<br>or sample button] --> L[loader.py<br>friendly errors]
  L --> C[cleaning.py<br>validation and issue log]
  C --> DB[(SQLite in memory)]
  DB --> K[SQL KPI engine]
  K --> S[Streamlit dashboard]
  K --> R[rule-based notes]
  K --> E[Excel and PDF reports]
  R --> S
  R --> E
```

## Data sources
| File in `data/raw` | Type | Source |
|---|---|---|
| template.xlsx, clean_sample.xlsx, messy_sample.xlsx | SYNTHETIC | `src/make_samples.py`, fixed seed |
| real_opm_sample.xlsx | REAL | U.S. Office of Personnel Management, [data.opm.gov](https://data.opm.gov), Small Business Administration: snapshots December 2024 and October 2026, and the hires and separations between them. Original columns are kept; the only added field is `generated_row_id`. No licence or terms page was found on the pages read; OPM is credited as the source. |

## Methodology
1. `loader.py` reads the upload and explains unreadable files in plain language.
2. `cleaning.py` validates dates, IDs, duplicates and numbers, and logs each problem.
3. The cleaned tables go into an in-memory SQLite database, and named SQL queries calculate the KPIs.
4. Fixed rules add notes: a month more than two standard deviations from the previous eleven, large year-on-year changes, and departments well above the company rate.
5. Excel and PDF reports are built in memory for download.

## Screenshots
![HR dashboard](screenshots/2_dashboard.png)
![Real public data](screenshots/10_real_opm_dashboard.png)
![Data cleaning](screenshots/4_data_cleaning.png)
![Attendance](screenshots/5_attendance.png)
![Insights](screenshots/8_insights.png)

## Installation (Windows)
Needs Python 3.10+ and Git.

```powershell
git clone https://github.com/sharmeel33-source/smarthr-reporting-automation.git
cd smarthr-reporting-automation
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## How to run
```powershell
.venv\Scripts\python -m streamlit run app.py
```
Then press **Try with sample data**.

Other scripts: `src\make_samples.py` rebuilds the sample files (needs internet for the real one); `src\build_reports.py` writes the example reports in `reports\`.

## Testing and validation
```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python src\verify.py
.venv\Scripts\python -m pytest -q
```

- Automated tests cover cleaning, KPI calculations, awkward uploads and a browser run from upload to download.
- `src\verify.py` compares the KPIs with independently computed values: [KPI verification](documentation/KPI_VERIFICATION.md).

## Results and outputs
### Key findings: SYNTHETIC (clean sample, November 2026)
The patterns were built into the simulation.
- 426 employees; 12-month attrition **23.8%**, up from 20.7% a year earlier.
- Sales (47.8%) and Customer Support (36.8%) have the highest attrition.
- 17 exits in November against a previous monthly average of 7.9.

### Key findings: REAL (SBA sample)
**Not a normal period.**
- Headcount 8,611 (December 2024) to 4,890 (October 2026).
- 4,308 separations: **1,610 deferred resignations**, 2,698 other exits.

### Outputs
- [Example monthly report (PDF)](reports/example_monthly_report_SYNTHETIC.pdf) and [Excel](reports/example_monthly_report_SYNTHETIC.xlsx)
- [Example department report](reports/example_department_report_SYNTHETIC.pdf)
- [Example REAL-data summary](reports/example_workforce_summary_REAL.pdf)

## Documentation
[Technical guide](documentation/TECHNICAL_GUIDE.md) · [Data dictionary](documentation/DATA_DICTIONARY.md) · [Decisions](documentation/DECISIONS.md) · [KPI verification](documentation/KPI_VERIFICATION.md) · [Check it myself](documentation/CHECK_IT_MYSELF.md)

## Limitations
- There is no login. A public deployment is a demo, not a place for real employee records.
- Uploads are held in the server's memory for the browser session and are not written to disk by the app. The hosting provider is outside the app's control.
- The layout must match the template; other column names are not guessed.
- Slashed dates are read as day/month/year.
- Departments with very few people can show extreme rates.
- The rule-based notes point at things to check; they do not explain causes.
- The real sample has no names, IDs, departments, attendance or recruitment, so those modules say so.
- The [live demo](https://smarthr-sharmeel.streamlit.app) runs on the free Streamlit Community Cloud, so it may take a moment to wake after a quiet period ([deployment notes](documentation/DEPLOY.md)).

## Project ownership
Owner and maintainer: Mohammed Sharmeel
