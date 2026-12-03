# NZ Healthcare Payroll Migration & Compliance Reconciliation Engine

A synthetic parallel pay-run QA suite for **1,526** active/on-leave hospital staff across 8 sites (from a 1,550-employee roster), built to demonstrate the full payroll migration testing lifecycle: **test, detect, classify, remediate, retest, and recommend sign-off**.

* **Run 01 (Defect Identification):** Five seeded defects—simulated MECA night penal rates, simplified Holidays Act 2003 annual leave, IRD student loan tax codes, duplicate ETL pay-run records, and 2026 KiwiSaver deductions—detected via source-based SQL rule tests and multi-label reconciliation (**107 staff affected**, **137 defect instances**, **25 overlapping**, **6/6 exact employee ID-set matches**). **Recommendation: Conditional Hold.**
* **Run 02 (Post-Remediation Regression):** Source-table recalculated clean target pay run (remediated rules, verified by SQL tests) reconciled **1,526 / 1,526 (100.00%)** with zero defects, zero ghost/missing/NULL anomalies, and **9/9 automated `pytest` tests passing** (including negative fault-injection tests). **Recommendation: Eligible for Business Sign-Off.**

Includes a formal [Test Plan \& Requirements Traceability Matrix](https://www.google.com/search?q=test_plan_rtm.md) ([PDF version](https://www.google.com/search?q=PayrollMigrationTestPlanRTM.pdf)), a 4-tab Excel exception workbook, an interactive HTML UAT sign-off dashboard, and a `pytest` regression suite.

**Tech Stack:** Python · SQL · SQLite · pytest · Excel (openpyxl) · Interactive HTML Dashboard (Chart.js)

> **Synthetic Dataset Notice:** All employee records, timesheets, pay rules, and seeded defects are synthetic (fixed seed `2026`). The 1.25x night penal multiplier, simplified OWP/AWE leave comparison, and band-based PAYE deduction are modelling assumptions configured for testing—not real MECA clauses or a statutory IRD tax engine. KiwiSaver contribution rates reflect Inland Revenue's 1 April 2026 rules (**3.5% default**; **3.0% temporary rate reduction**; voluntary 4%/6%/8%/10%).

## Validation Results — Run 01 vs. Run 02 (Pay Period End: 15 November 2026)

| Metric | Run 01 (Defect ID) | Run 02 (Regression) |
| :--- | ---: | ---: |
| Employees reconciled | 1,526 | 1,526 |
| Passed within ±$0.05 tolerance | 1,419 (92.99%) | 1,526 (100.00%) |
| Employees with ≥1 defect | 107 | 0 |
| Employees with >1 defect | 25 | 0 |
| Total defect instances | 137 | 0 |
| Ghost / terminated / NULL / conflicting dups | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Absolute gross exposure | $30,750.44 | $0.00 |
| ETL duplicate overpayment (`DEF-004`) | $25,124.94 | $0.00 |
| Absolute net variance | $24,707.68 | $0.00 |
| QA Readiness Recommendation | **Conditional Hold** | **Eligible for Sign-Off** |

### Run 01 Defect Summary & Employee ID-Set Cross-Check

| Defect | Severity | Basis | Recon IDs | Rule IDs | ID-Set Match | Attributed Impact |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| **DEF-004:** Duplicate Pay-Run Record | Critical | Gross | 7 | 7 | PASS | $25,124.94 |
| **DEF-001:** MECA Night Penal Rate Error | High | Gross | 38 | 38 | PASS | -$3,196.96 |
| **DEF-002:** Holidays Act Leave Calculation | High | Gross | 29 | 29 | PASS | -$2,652.56 |
| **DEF-003:** Tax Code Conversion Drop | Medium | PAYE | 18 | 18 | PASS | -$6,190.00 |
| **DEF-005:** KiwiSaver Deduction Variance | Low | Deduction | 45 | 45 | PASS | -$6.30 |
| **DEF-006:** Missing Employee Pay-Run Record | Critical | Gross | 0 | 0 | PASS | $0.00 |

## Key Testing Insight (`TOOL-001`)

The v1.0 reconciliation (`sql/04_parallel_payrun_reconciliation.sql`) classified each employee using a single first-match `CASE` statement, masking 32 overlapping defects across 25 multi-defect employees. Cross-checking against independent source-based SQL rule tests exposed the masking bug. Rebuilding as a multi-label query (`sql/05_multilabel_reconciliation.sql`) with exact **employee ID-set** comparison (`recon_ids == rule_ids`), `LEFT JOIN` missing-employee detection (`DEF-006`), ghost-employee and conflicting-duplicate integrity checks (`sql/02`), explicit `NULL` guards, and negative `pytest` fault-injection tests resolved `TOOL-001`.

## Repository Structure

```text
nz-healthcare-payroll-reconciliation/
├── data/
│   ├── employee_master.csv                      # 1,550 staff (2026 KiwiSaver 3.5% default & 3% temp reduction)
│   ├── timesheet_logs.csv                       # Fortnightly shift, penal, overtime, and leave hours
│   ├── legacy_pay_run.csv                       # Baseline legacy pay-run output (1,526 active/on-leave)
│   ├── new_system_pay_run.csv                   # Run 01 target output with 5 seeded defects (1,533 rows)
│   ├── new_system_pay_run_run02.csv             # Run 02 source-recalculated clean target output (1,526 rows)
│   └── nz_payroll_migration.db                  # SQLite database (seed 2026)
├── sql/
│   ├── 01_schema.sql                            # SQLite table schema definitions (v1.2)
│   ├── 02_data_integrity_checks.sql             # Exact/conflicting dups, tax drops, DEF-006, DEF-007, DQ-NULL
│   ├── 03_compliance_and_meca_tests.sql         # Source-based MECA, Holidays Act & KiwiSaver compliance tests
│   ├── 04_parallel_payrun_reconciliation.sql    # v1.0 first-match reconciliation (superseded — see TOOL-001)
│   └── 05_multilabel_reconciliation.sql         # v1.2 multi-label reconciliation with DEF-006 & NULL guards
├── scripts/
│   ├── generate_payroll_data.py                 # Generates Run 01 (seeded defects) & source-recalculated Run 02
│   ├── init_db.py                               # Loads CSVs into SQLite using sql/01_schema.sql
│   ├── run_sql_tests.py                         # Runs Run 01 & Run 02, exports CSVs, enforces ID-set equality
│   └── build_reports.py                         # Generates 4-tab Excel workbook & HTML sign-off dashboard
├── tests/
│   └── test_payroll_suite.py                    # 9 pytest tests (positive, negative fault injection & Run 02)
├── reports/
│   ├── dashboard_preview.png                    # Dashboard preview image
│   ├── master_reconciliation_results.csv        # 1,526 rows (employee-level wide flags)
│   ├── flagged_payroll_exceptions.csv           # 107 rows (affected employees)
│   ├── defect_instances.csv                     # 137 rows (employee x defect long table)
│   ├── Payroll_Migration_Exception_Report.xlsx  # 4-tab styled Excel reconciliation pack
│   └── Payroll_Signoff_Dashboard.html           # Interactive UAT sign-off dashboard
├── PayrollMigrationTestPlanRTM.pdf              # Printable Test Plan & Traceability Matrix (v1.2)
├── test_plan_rtm.md                             # Markdown Test Plan & Traceability Matrix (v1.2)
└── README.md
```

## How to Run

```bash
# 1. Regenerate synthetic Run 01 & clean Run 02 datasets into SQLite
python scripts/generate_payroll_data.py

# 2. Execute Run 01 & Run 02 SQL validation with exact employee ID-set cross-checks
python scripts/run_sql_tests.py

# 3. Run the 9-test automated pytest QA suite (positive + negative fault injection)
python -m pytest -v

# 4. Build the 4-tab Excel exception workbook and interactive HTML dashboard
python scripts/build_reports.py
```

## Portfolio Card Copy

> **NZ Healthcare Payroll Migration & Compliance Reconciliation Engine**  
> A synthetic two-cycle parallel pay-run QA suite for 1,526 hospital staff across 8 sites, built to demonstrate end-to-end payroll migration testing before go-live. In Run 01, source-based SQL rule tests and a multi-label reconciliation detected 137 defect instances across 107 staff (25 overlapping; 6/6 exact employee ID-set matches; Conditional Hold) covering simulated MECA night penal rates, simplified Holidays Act leave, IRD student loan tax codes, duplicate ETL records, and 2026 KiwiSaver rates (3.5% default / 3% temporary reduction). A Run 02 post-remediation cycle (recalculated from source tables with remediated rules and verified against SQL tests) reconciled 1,526/1,526 (100%) alongside a 9-test `pytest` suite covering negative fault-injection scenarios. Includes a v1.2 Test Plan & RTM, 4-tab Excel exception pack, and interactive UAT sign-off dashboard.  
> *Python · SQL · SQLite · pytest · Excel · HTML dashboard*