# Decisions

| Decision | Reason |
|---|---|
| Streamlit | A working web app in Python with upload and download built in |
| SQLite in memory, one per session | KPIs are readable SQL, and nothing is left on disk |
| No caching of uploaded data | Streamlit's cache is shared between visitors |
| Bad values are blanked or rows left out, never filled | Filling would invent data |
| Real sample duplicates are kept | No person ID: identical rows can be different people |
| Deferred resignations shown apart | A one-off programme; mixing them would mislead |
| Real rate uses the two snapshots in the file | Twelve month ends are not in the sample; the label says it covers the whole period |
| Rule-based notes, no AI model | No cost, no data leaving the app, and every sentence can be traced to a rule |
| Uploaded text is written to Excel as text | A cell starting with "=" must not run as a formula |
| 10 MB and 100,000 row limits | Keeps a public demo responsive |
| PDF charts drawn with ReportLab | Exporting Plotly images needs an extra browser-based tool |
| No Power BI, no machine learning, no login | Not needed for the monthly report; a real deployment would need a login |
