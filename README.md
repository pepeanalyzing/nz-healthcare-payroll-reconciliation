# NZ Healthcare Payroll Migration & Compliance Reconciliation Engine

A synthetic parallel pay-run for **1,516** hospital staff across 8 sites, built to demonstrate how a large-scale New Zealand healthcare payroll migration is validated before go-live.

Five seeded defects—MECA night penal rates, Holidays Act 2003 annual leave, IRD student loan tax codes, duplicate ETL pay-run records, and KiwiSaver deductions—were detected using independent SQL rule tests and a multi-label gross-to-net reconciliation: **105 employees affected**, **137 defect instances**, and **25 staff with overlapping defects**. Includes a formal [Test Plan \& Requirements Traceability Matrix](https://www.google.com/search?q=test_plan_rtm.md) ([PDF version](https://www.google.com/search?q=PayrollMigrationTestPlanRTM.pdf)), a severity-ranked Excel exception workbook, and an interactive HTML UAT sign-off dashboard.

**UAT Recommendation:** Conditional Hold  
**Tech Stack:** Python · SQL · SQLite · Excel (openpyxl) · Interactive HTML Dashboard (Chart.js)

> **Synthetic Dataset Notice:** All employee records, timesheets, pay rules, and seeded defects are synthetic (fixed seed `2026`) and created solely to demonstrate payroll QA and migration testing methodology. The 1.25x night penal multiplier is a modelling assumption, not a quoted clause from any real MECA.

## Validation Results (Pay Period End: 15 November 2026)

| Metric | Value |
| :--- | ---: |
| Employees reconciled | 1,516 |
| Passed within ±$0.05 tolerance | 1,411 (93.07%) |
| Employees with ≥1 defect | 105 |
| Employees with >1 defect | 25 |
| Total defect instances | 137 |
| Absolute gross exposure | $36,534.87 |
| ETL duplicate overpayment (`DEF-004`) | $31,758.51 |
| Absolute net variance | $29,639.44 |

### Defect Summary & Independent Rule-Test Cross-Check

| Defect | Severity | Basis | Recon Flags | Rule Test | Status | Attributed Impact |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| **DEF-004:** Duplicate Pay-Run Record | Critical | Gross | 7 | 7 | OK | $31,758.51 |
| **DEF-001:** MECA Night Penal Rate Error | High | Gross | 38 | 38 | OK | -$2,954.79 |
| **DEF-002:** Holidays Act Leave Calculation | High | Gross | 29 | 29 | OK | -$2,905.79 |
| **DEF-003:** Tax Code Conversion Drop | Medium | PAYE | 18 | 18 | OK | -$3,910.19 |
| **DEF-005:** KiwiSaver Deduction Variance | Low | Deduction | 45 | 45 | OK | -$6.30 |

## Key Testing Insight (`TOOL-001`)

The first iteration of the reconciliation (`sql/04_parallel_payrun_reconciliation.sql`) classified each employee using a single first-match `CASE` statement. Because 25 employees were hit by multiple defects simultaneously, that approach masked 32 defect instances (reporting 105 instead of 137—for example, showing 12 of 29 Holidays Act leave failures and 7 of 18 tax-code drops).

Cross-checking the reconciliation flags against independent source-based SQL rule tests (`sql/02` and `sql/03`) caught the discrepancy. Rebuilding the reconciliation as a multi-label query (`sql/05_multilabel_reconciliation.sql`) with deduplicated line-item checks, summed gross/net exposure, and a `LEFT JOIN` missing-employee guard resolved the tooling bug, and all five defects now cross-check `OK`.

## Repository Structure

```text
nz-healthcare-payroll-reconciliation/
├── data/
│   ├── employee_master.csv                      # Synthetic roster (1,550 staff; 1,516 active/on-leave)
│   ├── timesheet_logs.csv                       # Fortnightly shift, penal, overtime, and leave hours
│   ├── legacy_pay_run.csv                       # Baseline legacy pay-run output
│   ├── new_system_pay_run.csv                   # Target pay-run output with 5 seeded defects
│   └── nz_payroll_migration.db                  # SQLite database (seed 2026)
├── sql/
│   ├── 01_schema.sql                            # SQLite table schema definitions
│   ├── 02_data_integrity_checks.sql             # Structural checks: duplicates (TC-04) & tax codes (TC-03)
│   ├── 03_compliance_and_meca_tests.sql         # Independent rules: MECA penal (TC-01), Holidays Act (TC-02), KiwiSaver (TC-05)
│   ├── 04_parallel_payrun_reconciliation.sql    # v1.0 first-match reconciliation (superseded — see TOOL-001)
│   └── 05_multilabel_reconciliation.sql         # v1.1 multi-label parallel pay-run reconciliation (TC-06 to TC-11)
├── scripts/
│   ├── generate_payroll_data.py                 # Generates synthetic datasets & injects seeded defects
│   ├── init_db.py                               # Loads CSVs into SQLite using sql/01_schema.sql
│   ├── run_sql_tests.py                         # Executes SQL suite, exports CSVs, runs 5-defect cross-check
│   └── build_reports.py                         # Generates Excel exception workbook & HTML sign-off dashboard
├── reports/
│   ├── dashboard_preview.png                    # Dashboard preview image
│   ├── master_reconciliation_results.csv        # 1,516 rows (employee-level wide flags)
│   ├── flagged_payroll_exceptions.csv           # 105 rows (affected employees)
│   ├── defect_instances.csv                     # 137 rows (employee x defect long table)
│   ├── Payroll_Migration_Exception_Report.xlsx  # 4-tab styled Excel reconciliation pack
│   └── Payroll_Signoff_Dashboard.html           # Interactive UAT sign-off dashboard
├── PayrollMigrationTestPlanRTM.pdf              # Printable Test Plan & Traceability Matrix (v1.1)
├── test_plan_rtm.md                             # Markdown Test Plan & Traceability Matrix (v1.1)
└── README.md
```

## How to Run

```bash
# 1. (Optional) Regenerate synthetic data and rebuild SQLite database
python scripts/generate_payroll_data.py
python scripts/init_db.py

# 2. Execute SQL rule tests, multi-label reconciliation, and automated cross-check
python scripts/run_sql_tests.py

# 3. Build the 4-tab Excel exception workbook and interactive HTML dashboard
python scripts/build_reports.py
```

Open `reports/Payroll_Signoff_Dashboard.html` in any browser to filter the 137 defect instances by category, hospital site, or employee ID, or review `reports/Payroll_Migration_Exception_Report.xlsx` for the full employee-level reconciliation pack.

## Portfolio Card Copy

> **NZ Healthcare Payroll Migration & Compliance Reconciliation Engine**  
> A synthetic parallel pay-run for 1,516 hospital staff, built to show how a payroll migration is tested before go-live. Five seeded defects (night penal rates, Holidays Act leave, student loan tax codes, duplicate pay records, KiwiSaver) were detected using independent SQL rule tests and a multi-label reconciliation: 105 employees affected, 137 defect instances, 25 staff with overlapping defects. Includes a test plan, requirements traceability matrix, severity-ranked exception report, and sign-off dashboard. Recommendation: conditional hold.  
> *Python · SQL · SQLite · Excel · HTML dashboard*