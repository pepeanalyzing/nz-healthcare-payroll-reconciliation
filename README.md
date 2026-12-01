# NZ Healthcare Payroll Migration & Compliance Reconciliation Engine

An end-to-end **Payroll System Migration & UAT Reconciliation** pipeline simulating a parallel pay-run across **1,550 healthcare staff** and **8 hospital sites** in Aotearoa New Zealand. Built to validate data conversion integrity, Multi-Employer Collective Agreement (**MECA**) / Individual Employment Agreement (**IEA**) rules, and *Holidays Act 2003* compliance prior to system cutover.

![UAT Sign-Off Dashboard Preview](reports/dashboard_preview.png)

---

## Business Context & Objectives
Migrating a large healthcare workforce from a legacy payroll platform to a modern HRIS/payroll system carries high compliance and financial risk. This project demonstrates how a **Payroll Test Analyst** designs automated SQL validation suites and stakeholder exception reports to:
1. **Verify Data Conversion Integrity:** Detect duplicate ETL pay-run records, orphaned keys, and dropped IRD tax code suffixes (e.g., `'M SL'` downgraded to `'M'`).
2. **Enforce NZ Payroll Legislation & Collective Agreements:** Programmatically verify *Holidays Act 2003* annual leave calculations (`MAX(Ordinary Weekly Pay, 52-Week Average Weekly Earnings)`) and MECA night/weekend penal shift multipliers (`1.25x` / `1.50x`).
3. **Quantify Parallel Pay-Run Variances:** Reconcile legacy vs. new system Gross-to-Net outputs within a `±$0.05` materiality threshold and classify root causes for configuration sign-off.

---

## Architecture & Repository Structure

```text
nz-healthcare-payroll-reconciliation/
├── data/
│   ├── employee_master.csv              # 1,550 staff across 8 NZ hospital sites (MECA & IEA)
│   ├── timesheet_logs.csv               # Fortnightly shift logs (regular, night, weekend, OT, leave)
│   ├── legacy_pay_run.csv               # Baseline gross-to-net calculations
│   └── new_system_pay_run.csv           # Target system output under UAT
├── scripts/
│   ├── init_db.py                       # Initializes SQLite relational schema
│   ├── generate_payroll_data.py         # Generates synthetic NZ workforce & injects 5 realistic defects
│   ├── run_sql_tests.py                 # Executes SQL validation suite & exports exception CSVs
│   └── build_reports.py                 # Generates Excel exception workbook & HTML UAT dashboard
├── sql/
│   ├── 01_schema.sql                    # 4-table relational payroll schema
│   ├── 02_data_integrity_checks.sql     # Duplicate ETL rows & IRD tax code conversion checks
│   ├── 03_compliance_and_meca_tests.sql # MECA night penal rates & Holidays Act 2003 leave assertions
│   └── 04_parallel_payrun_reconciliation.sql # Master Gross-to-Net variance & root-cause engine
└── reports/
    ├── Payroll_Migration_Exception_Report.xlsx # Multi-tab Excel reconciliation pack
    ├── Payroll_Signoff_Dashboard.html          # Interactive UAT Sign-Off Dashboard
    ├── master_reconciliation_results.csv
    └── flagged_payroll_exceptions.csv