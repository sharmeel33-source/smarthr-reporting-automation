-- In-memory SQLite used for one user session. Nothing is stored on disk.
CREATE TABLE employees (
    employee_id TEXT PRIMARY KEY, full_name TEXT, department TEXT NOT NULL, job_title TEXT, location TEXT,
    status TEXT NOT NULL, hire_date TEXT NOT NULL, exit_date TEXT, exit_type TEXT,
    annual_salary REAL, annual_leave_days REAL
);
CREATE TABLE attendance (
    employee_id TEXT NOT NULL, month TEXT NOT NULL, working_days REAL NOT NULL,
    absent_days REAL NOT NULL, leave_days REAL NOT NULL, PRIMARY KEY (employee_id, month)
);
CREATE TABLE recruitment (
    requisition_id TEXT PRIMARY KEY, department TEXT NOT NULL, opened_date TEXT NOT NULL,
    filled_date TEXT, applicants REAL
);
