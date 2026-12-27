-- KPI queries. :as_of = last day of the report month, :start = same day 12 months earlier,
-- :month = first day of the report month, :department = a department name or NULL for all.

-- name: headcount
-- Question: how many people were employed on a given date?
SELECT COUNT(*) FROM employees
WHERE status <> 'Left, date missing' AND hire_date <= :day AND (exit_date IS NULL OR exit_date > :day)
  AND (:department IS NULL OR department = :department);

-- name: joiners_and_leavers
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

-- name: retention
-- Question: of the people employed 12 months ago, how many are still here?
SELECT COUNT(*) AS employed_then,
       SUM(CASE WHEN exit_date IS NULL OR exit_date > :as_of THEN 1 ELSE 0 END) AS still_here
FROM employees
WHERE status <> 'Left, date missing' AND hire_date <= :start AND (exit_date IS NULL OR exit_date > :start)
  AND (:department IS NULL OR department = :department);

-- name: tenure
-- Question: how long have current employees been with us, on average?
SELECT AVG((julianday(:as_of) - julianday(hire_date)) / 365.25) FROM employees
WHERE status <> 'Left, date missing' AND hire_date <= :as_of AND (exit_date IS NULL OR exit_date > :as_of)
  AND (:department IS NULL OR department = :department);

-- name: absence
-- Question: what share of working days were lost to absence (month and 12 months)?
SELECT SUM(CASE WHEN a.month = :month THEN a.absent_days END) / SUM(CASE WHEN a.month = :month THEN a.working_days END)
           AS absence_month,
       SUM(a.absent_days) / SUM(a.working_days) AS absence_12m
FROM attendance a INNER JOIN employees e ON e.employee_id = a.employee_id
WHERE a.month > :start AND a.month <= :as_of AND (:department IS NULL OR e.department = :department);

-- name: absence_trend
-- Question: how is absence moving month by month?
SELECT a.month, SUM(a.absent_days) / SUM(a.working_days) AS absence_rate, SUM(a.leave_days) AS leave_days
FROM attendance a INNER JOIN employees e ON e.employee_id = a.employee_id
WHERE a.month <= :as_of AND (:department IS NULL OR e.department = :department)
GROUP BY a.month ORDER BY a.month;

-- name: leave_utilisation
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

-- name: recruitment
-- Question: how is hiring going?
SELECT
    SUM(CASE WHEN opened_date <= :as_of AND (filled_date IS NULL OR filled_date > :as_of) THEN 1 ELSE 0 END)
        AS open_positions,
    SUM(CASE WHEN filled_date > :start AND filled_date <= :as_of THEN 1 ELSE 0 END) AS filled_12m,
    AVG(CASE WHEN filled_date > :start AND filled_date <= :as_of
             THEN julianday(filled_date) - julianday(opened_date) END) AS avg_days_to_fill,
    AVG(CASE WHEN filled_date > :start AND filled_date <= :as_of THEN applicants END) AS applicants_per_hire
FROM recruitment WHERE (:department IS NULL OR department = :department);

-- name: departments
-- Question: which departments exist?
SELECT DISTINCT department FROM employees ORDER BY department;
