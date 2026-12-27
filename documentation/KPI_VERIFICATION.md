# KPI verification

SQL = the app's engine (`sql/analysis_queries.sql`). Python = loops in `tests/independent.py`.

## clean_sample.xlsx (SYNTHETIC), November 2026

| KPI | Definition | Python | SQL | Result |
|---|---|---|---|---|
| Headcount | Employed on the last day of the report month | 426 | 426 | PASS |
| New employees (month) | Hire date in the report month | 10 | 10 | PASS |
| Exits (month) | Exit date in the report month | 17 | 17 | PASS |
| Hires (12 months) | Hire date in the last 12 months | 94 | 94 | PASS |
| Exits (12 months) | Exit date in the last 12 months | 104 | 104 | PASS |
| Average headcount | Mean of the last 12 month-end headcounts | 436.833333 | 436.833333 | PASS |
| Attrition rate (12 months) | Exits / average headcount | 0.238077 | 0.238077 | PASS |
| Voluntary attrition (12 months) | Voluntary exits / average headcount | 0.187715 | 0.187715 | PASS |
| Retention rate (12 months) | Share of staff employed 12 months ago who are still here | 0.811927 | 0.811927 | PASS |
| Average tenure (years) | Current employees, hire date to report date | 3.603089 | 3.603089 | PASS |
| Headcount growth (12 months) | Headcount now / 12 months ago - 1 | -0.022936 | -0.022936 | PASS |
| Absence rate (month) | Absent days / working days | 0.024932 | 0.024932 | PASS |
| Absence rate (12 months) | Absent days / working days | 0.029947 | 0.029947 | PASS |
| Leave utilisation | Leave days used / entitlement, staff employed all year | 0.934234 | 0.934234 | PASS |
| Open positions | Requisitions opened and not yet filled | 12 | 12 | PASS |
| Positions filled (12 months) | Filled date in the last 12 months | 94 | 94 | PASS |
| Average days to fill | Opened to filled | 42.351064 | 42.351064 | PASS |
| Applicants per hire | Applicants on filled requisitions | 35.680851 | 35.680851 | PASS |

## messy_sample.xlsx (SYNTHETIC), November 2026

| KPI | Definition | Python | SQL | Result |
|---|---|---|---|---|
| Headcount | Employed on the last day of the report month | 420 | 420 | PASS |
| New employees (month) | Hire date in the report month | 10 | 10 | PASS |
| Exits (month) | Exit date in the report month | 17 | 17 | PASS |
| Hires (12 months) | Hire date in the last 12 months | 93 | 93 | PASS |
| Exits (12 months) | Exit date in the last 12 months | 102 | 102 | PASS |
| Average headcount | Mean of the last 12 month-end headcounts | 430.500000 | 430.500000 | PASS |
| Attrition rate (12 months) | Exits / average headcount | 0.236934 | 0.236934 | PASS |
| Voluntary attrition (12 months) | Voluntary exits / average headcount | 0.185830 | 0.185830 | PASS |
| Retention rate (12 months) | Share of staff employed 12 months ago who are still here | 0.813520 | 0.813520 | PASS |
| Average tenure (years) | Current employees, hire date to report date | 3.586982 | 3.586982 | PASS |
| Headcount growth (12 months) | Headcount now / 12 months ago - 1 | -0.020979 | -0.020979 | PASS |
| Absence rate (month) | Absent days / working days | 0.025011 | 0.025011 | PASS |
| Absence rate (12 months) | Absent days / working days | 0.029932 | 0.029932 | PASS |
| Leave utilisation | Leave days used / entitlement, staff employed all year | 0.929550 | 0.929550 | PASS |
| Open positions | Requisitions opened and not yet filled | 12 | 12 | PASS |
| Positions filled (12 months) | Filled date in the last 12 months | 94 | 94 | PASS |
| Average days to fill | Opened to filled | 42.351064 | 42.351064 | PASS |
| Applicants per hire | Applicants on filled requisitions | 35.680851 | 35.680851 | PASS |

## real_opm_sample.xlsx (REAL)

| Measure | Row count | App | Result |
|---|---|---|---|
| Headcount, October 2026 | 4,890 | 4,890 | PASS |
| Headcount, December 2024 | 8,611 | 8,611 | PASS |
| Separations | 4,308 | 4,308 | PASS |
| Deferred resignations | 1,610 | 1,610 | PASS |
| Hires | 684 | 684 | PASS |

Failures: 0. This project has no DAX.
