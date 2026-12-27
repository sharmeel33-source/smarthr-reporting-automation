Monthly HR reporting often means hours of spreadsheet work. I built a small web app to do the repetitive part.

You upload an Excel or CSV file. The app checks it, lists every problem with its row number, calculates HR KPIs such as attrition, retention and absence, and gives you PDF and Excel reports.

Built with Python, pandas, SQL (SQLite), Streamlit, Plotly and ReportLab.

Two choices I care about:
- If the file cannot support a KPI, the app says "Not available in this file" instead of showing zero.
- The "insights" page is rule-based, not an AI model, and it says so.

The demo uses synthetic data, plus a sample of real public U.S. federal workforce data (OPM). 2025 was not a normal year there, so deferred resignations are shown separately.

Code and screenshots: https://github.com/sharmeel33-source/smarthr-reporting-automation

#HRAnalytics #PeopleAnalytics #Python #Streamlit
