# Check it myself

Run `.venv\Scripts\python -m streamlit run app.py`.

## Clean sample (press "Try with sample data"), November 2026
Headcount 426, new employees 10, exits 17, attrition 23.8%, retention 81.2%, absence (12 months) 3.0%, leave utilisation 93.4%, open positions 12.

## Messy sample
- Headcount 420, attrition 23.7%, 261 problems listed.
- Data Cleaning: Employees 630 rows before, 608 after.
- Download the cleaned data, upload it again: no problems are listed.

## Real public sample
Headcount 4,890, hires 684, deferred resignations 1,610, other exits 2,698. Attendance Analytics says "Not available in this file".

## Things to try
1. Change **Report month** to October 2026; the figures change.
2. Employee Management: search a name, then filter a department.
3. Upload a picture renamed to `.xlsx`: you get a readable error.
4. Download each report and open it.

## Tests
`python -m pytest -q` should report 48 passed (it needs `requirements-dev.txt` and Chromium, see the README).
