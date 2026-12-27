# Data dictionary

## Company layout (SYNTHETIC samples and the template)
| Sheet | Column | Required | Meaning |
|---|---|---|---|
| Employees | employee_id | yes | Up to 4 letters, optional dash, 3 to 8 digits (EMP00001) |
| Employees | department | yes | Blank becomes "Unknown" |
| Employees | hire_date | yes | Date; row left out if unreadable |
| Employees | full_name, job_title, location | no | Text |
| Employees | status | no | "Left" with no exit date is flagged |
| Employees | exit_date, exit_type | no | exit_type "Voluntary" feeds voluntary attrition |
| Employees | annual_salary, annual_leave_days | no | Positive numbers; leave entitlement per year |
| Attendance | employee_id, month, working_days, absent_days, leave_days | all | One row per employee per month |
| Recruitment | requisition_id, department, opened_date | yes | One row per position |
| Recruitment | filled_date, applicants | no | Blank filled_date = still open |

A CSV file is read as the Employees sheet.

## Real sample (REAL, OPM)
Original OPM column names. Added: `generated_row_id` only.

| Sheet | Rows are | Key columns |
|---|---|---|
| Employees | people on the payroll in a monthly snapshot | snapshot_yyyymm (202412 or 202610), occupational_group, length_of_service_years |
| Separations | separation actions | personnel_action_effective_date_yyyymm, separation_category, drp_indicator (Y = deferred resignation) |
| Accessions | hiring actions | personnel_action_effective_date_yyyymm, accession_category |

Other columns: agency_code, agency, age_bracket, annualized_adjusted_basic_pay, occupational_category, duty_station_state, work_schedule, supervisory_status, education_level_bracket, grade, pay_plan_code, appointment_type.

## KPIs
Definitions are in `src/kpis.py` and shown in the app; SQL is in `sql/analysis_queries.sql`.
