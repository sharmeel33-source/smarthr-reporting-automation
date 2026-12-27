# Interview preparation

**What problem does it solve?**
It turns a monthly HR spreadsheet into checked data, KPIs, a dashboard and reports.

**Walk me through what happens on upload.**
`loader.py` checks the file type, sheets and columns. `cleaning.py` validates each row and logs problems with row numbers. The clean tables go into an in-memory SQLite database. `kpis.py` runs named SQL queries.

**How is attrition calculated?**
Exits in the last 12 months divided by the average of the last 12 month-end headcounts.

**And retention? Why is it not 100% minus attrition?**
Retention follows the people employed 12 months ago and asks who is still here. Attrition also counts people who joined and left within the year.

**How do you know the figures are right?**
A four-person company checked by hand, and a second implementation in plain Python compared with the SQL for both synthetic samples.

**What happens with bad data?**
The value is blanked or the row removed, and it is listed. Nothing is guessed.

**What did you do about privacy?**
A warning on every screen, processing in memory, no shared cache, no logging of file contents. It still has no login, so it is a demo.

**How are the insights produced?**
By fixed rules, not a trained model: for example, a month more than two standard deviations from the previous eleven is called unusual. The app says so.

**What security issue did you handle?**
Spreadsheet formula injection: text from an upload is written to Excel as text.

**Why are some real-data KPIs missing?**
The public data has no person IDs, departments, attendance or recruitment. Showing numbers would mean inventing them.

**What would you add next?**
Login and roles, column mapping for different HR systems, stored history, and tests with larger files.
