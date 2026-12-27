"""The upload format: which sheets and columns SmartHR understands."""
from __future__ import annotations

# sheet -> (required columns, optional columns)
COMPANY = {
    "Employees": (["employee_id", "department", "hire_date"],
                  ["full_name", "job_title", "location", "status", "exit_date", "exit_type",
                   "annual_salary", "annual_leave_days"]),
    "Attendance": (["employee_id", "month", "working_days", "absent_days", "leave_days"], []),
    "Recruitment": (["requisition_id", "department", "opened_date"], ["filled_date", "applicants"]),
}
# Real public OPM records keep their original column names; the only added field is generated_row_id.
OPM = {
    "Employees": ["generated_row_id", "snapshot_yyyymm", "occupational_group", "length_of_service_years"],
    "Separations": ["generated_row_id", "personnel_action_effective_date_yyyymm", "separation_category",
                    "drp_indicator"],
    "Accessions": ["generated_row_id", "personnel_action_effective_date_yyyymm", "accession_category"],
}
MAX_ROWS = 100_000
