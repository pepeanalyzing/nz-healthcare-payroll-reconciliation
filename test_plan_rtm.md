# Payroll Migration Test Plan & Traceability Matrix

**Project:** NZ Healthcare Payroll Migration & Compliance Reconciliation Engine — Parallel Pay-Run UAT  
**Prepared by:** Pepe Milne-Rodrigues | **Version:** 1.2 | **Date:** 3 December 2026 | **Pay Period End:** 15 November 2026

> **Synthetic Dataset Notice:** All data in this project is synthetic (fixed seed `2026`). Pay rules, rates, and the five seeded defects are simulated to demonstrate payroll migration testing methodology. The 1.25x night penal rate is a simulated MECA assumption configured for testing purposes, not a quoted clause from any real MECA.

## 1. Purpose and Scope

This plan defines how a legacy-to-target healthcare payroll migration is validated across two parallel pay-run cycles (**Run 01 — Defect Identification** and **Run 02 — Post-Remediation Regression**) by reconciling every active employee from gross to net and executing automated `pytest` QA verification.

### In Scope
* 1,550 simulated healthcare employees across 8 hospital sites (**1,526** active/on-leave staff reconciled; 24 terminated staff verified excluded from active pay runs)
* MECA (clinical) and IEA (management/support) employment agreements
* Simulated MECA penal/overtime pay, simplified Holidays Act 2003 annual holiday pay (OWP vs. 52-week AWE), IRD tax code conversion, 2026 KiwiSaver employee deductions (3.5% default from 1 April 2026; 3.0% temporary rate reduction; voluntary 4%/6%/8%/10%), duplicate record detection (exact vs. conflicting), ETL drop-offs (`DEF-006`), ghost/terminated target records (`DEF-007`), and `NULL` financial field checks (`DQ-NULL`)
* Gross-to-net reconciliation within a ±$0.05 materiality tolerance

### Out of Scope
* Bank/EFT file generation, payslip rendering, and general ledger postings
* Statutory marginal PAYE tables, ACC earners' levy, sick leave, public holiday (Otherwise Working Day) rules, and employer KiwiSaver contributions
* Performance, security, and role-based access testing

## 2. Test Approach

| Layer | Method | Purpose |
| :--- | :--- | :--- |
| Data integrity | SQL conversion checks on target output (`sql/02_data_integrity_checks.sql`) | Detect exact vs. conflicting duplicates (`DEF-004`), dropped tax codes (`DEF-003`), missing active staff (`DEF-006`), ghost/terminated target records (`DEF-007`), and `NULL` financial fields (`DQ-NULL`) |
| Rule compliance | Source-based SQL tests reconstructing expected MECA penal, Holidays Act leave, and KiwiSaver earnings from `employee_master` and `timesheet_logs` (with base/allowance components anchored to the deduplicated pay run in `TEST 2C`) (`sql/03_compliance_and_meca_tests.sql`) | Confirm target compliance with statutory and simulated MECA rules independently of legacy pay-run totals |
| Parallel run | Multi-label legacy-vs-target reconciliation with independent per-defect flags and `LEFT JOIN` drop-off guard (`sql/05_multilabel_reconciliation.sql`) | Reconcile every employee; multi-label flagging ensures overlapping defects are all surfaced and `NULL` fields never pass as zero variance |
| Cross-check & automation | Automated employee ID-set comparison (`scripts/run_sql_tests.py`) and 9-test `pytest` suite (`tests/test_payroll_suite.py`) | Verify exact employee ID-set agreement (`recon_ids == rule_ids`) with non-zero exit on mismatch, plus negative-case fault injection and Run 02 regression verification |

### Comparison Rules
* **Deduplicated line items:** Line-item comparisons (penal/OT, annual leave, KiwiSaver, tax code) evaluate one record per employee (`MAX`/`MIN`), while `TEST 1A` independently verifies whether duplicate rows are **Exact Duplicates** or **Conflicting Duplicates**.
* **Summed financial totals:** Gross, PAYE, and net totals use `SUM`, ensuring duplicate overpayment remains visible as financial exposure (`$25,124.94` in Run 01).
* **Missing-employee & `NULL` guards:** `05_multilabel_reconciliation.sql` uses `LEFT JOIN` to classify missing target employees as `DEF-006 (Critical)` and explicitly flags `NULL` financial/tax fields as failures.
* **Materiality tolerance:** ±$0.05 per field.

## 3. Test Environment and Data

* **Stack:** Python 3.12, pandas, SQLite, pytest, openpyxl, Chart.js HTML dashboard; fixed random seed (`2026`).
* **Tables:** `employee_master`, `timesheet_logs`, `legacy_pay_run`, `new_system_pay_run` (Run 01), and `new_system_pay_run_run02` (Run 02, recalculated from source tables using remediated rules—not copied from `legacy_pay_run`—and verified against the SQL integrity and compliance tests).
* **2026 KiwiSaver Distribution (1,550 staff):** Default 3.5% (`611`), Voluntary 4% (`320`), Non-Contributing 0% (`191`), Voluntary 6% (`166`), Voluntary 10% (`91`), Voluntary 8% (`87`), and Temporary Rate Reduction 3% (`84`), aligned with Inland Revenue's 1 April 2026 contribution rate change.

## 4. Entry, Exit & Defect Lifecycle Governance

### Entry Criteria
* Source tables are loaded into SQLite and active/on-leave roster counts match the baseline pay run (`1,526` staff).
* Legacy pay run is approved as the baseline for the 15 November 2026 cycle.
* All SQL test scripts and `pytest` fixtures execute without runtime error.

### Exit Criteria (Required Before Recommending Business Sign-Off)
* Zero open **Critical** defects (no duplicates, missing active employees, or ghost/terminated target records).
* Zero open **High** statutory or collective-agreement compliance defects and zero `NULL` financial fields.
* 100% employee reconciliation within ±$0.05 on a clean post-remediation regression run (or formally accepted variances).
* Exact employee ID-set agreement (`PASS`) across all six defect categories and `9/9` automated `pytest` tests passing.

### Defect Lifecycle Tracking
Each defect raised during UAT is tracked through **Open → In Progress → Fixed → Retest → Closed** with Defect ID, Severity, Responsible Owner, Date Raised, Retest Result (`Pass`/`Fail`), and linked SQL/`pytest` evidence. QA owns **technical test completion and readiness recommendation**; the authorised **Payroll Business Owner** owns **business acceptance and final EFT release authorisation**.

## 5. Defect Severity Classification

| Severity | Definition | Examples |
| :--- | :--- | :--- |
| **Critical** | Wrong payment at scale, missing pay, unauthorised payment, or financial loss before EFT release | Duplicate pay-run rows (`DEF-004`), missing active staff (`DEF-006`), ghost/terminated staff (`DEF-007`) |
| **High** | Statutory or collective-agreement non-compliance, or missing financial values | Simulated MECA night penal rate (`DEF-001`), simplified Holidays Act leave (`DEF-002`), `NULL` financial fields (`DQ-NULL`) |
| **Medium** | Incorrect deduction that reconciles later but harms staff or IRD reporting | Student loan tax code suffix dropped (`DEF-003`) |
| **Low** | Small cent-level variance within a single deduction | KiwiSaver deduction variance (`DEF-005`) |

## 6. Requirements Traceability Matrix

| Req ID | Requirement | Source | Test Case | Test Method | Defect ID | Severity | Run 01 Status | Run 02 Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **R-01** | Simulated MECA night-shift penal rate configured at 1.25x for testing purposes | Modelled MECA assumption | TC-01 (`sql/03` 2A), TC-06 (`sql/05`) | Expected value from timesheet & base rate | DEF-001 | High | Fail: 38 staff | Pass (0) |
| **R-02** | Simplified annual holiday pay comparison — MAX(OWP, 52-week AWE) | Holidays Act 2003, s 21 (simplified) | TC-02 (`sql/03` 2B), TC-07 (`sql/05`) | Expected value from master & leave hours | DEF-002 | High | Fail: 29 staff | Pass (0) |
| **R-03** | Tax code, including student loan suffix (`M SL`), carried across unchanged | IRD tax code rules | TC-03 (`sql/02` 1B), TC-08 (`sql/05`) | Legacy vs. target field comparison | DEF-003 | Medium | Fail: 18 staff | Pass (0) |
| **R-04** | Each active employee has exactly one target pay record (no exact/conflicting duplicates, drop-offs, or ghosts) | Payroll ETL control | TC-04 (`sql/02` 1A/1C/1D), TC-09 (`sql/05`) | Signature count, `LEFT JOIN` presence, roster check | DEF-004 / 006 / 007 | Critical | Fail: 7 dups (0 missing/ghost) | Pass (0) |
| **R-05** | KiwiSaver employee deduction matches configured 2026 rate on independent eligible gross | KiwiSaver Act 2006 (1 Apr 2026 rates) | TC-05 (`sql/03` 2C), TC-10 (`sql/05`) | Rate × source-reconstructed eligible gross (partially source-independent) | DEF-005 | Low | Fail: 45 staff | Pass (0) |
| **R-06** | No `NULL` financial or tax fields in target pay run; gross-to-net reconciles within ±$0.05 | Data quality & migration criterion | TC-11 (`sql/02` 1E & `sql/05`) | Explicit `NULL` check & employee-level variance | DQ-NULL / All | High / Per defect | 1,419 pass, 107 fail (0 NULL) | 1,526 pass (100%) |
| **R-07** | Reconciliation and rule tests match on exact employee ID sets, plus negative-case automation | QA governance | TC-12 (`run_sql_tests.py` & `pytest` PY-001–PY-009) | Exact ID-set equality + fault-injection tests | TOOL-001 | n/a | Pass (6/6 sets) | Pass (9/9 pytest) |

## 7. Test Results — Run 01 vs. Run 02 Regression

### Cycle Comparison

| Measure | Run 01 (Defect Identification) | Run 02 (Post-Remediation Regression) |
| :--- | ---: | ---: |
| Employees reconciled | 1,526 | 1,526 |
| Passed within ±$0.05 tolerance | 1,419 (92.99%) | 1,526 (100.00%) |
| Employees with ≥1 defect | 107 | 0 |
| Employees with >1 defect | 25 | 0 |
| Total defect instances | 137 | 0 |
| Ghost / terminated / NULL / conflicting dups | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Absolute gross exposure (employee level) | $30,750.44 | $0.00 |
| Of which ETL duplicate overpayment (`DEF-004`) | $25,124.94 | $0.00 |
| Absolute net variance (employee level) | $24,707.68 | $0.00 |
| QA Readiness Recommendation | **Conditional Hold** | **Eligible for Business Sign-Off** |

### Run 01 Defect Breakdown & Employee ID-Set Cross-Check

| Defect | Severity | Impact Basis | Recon IDs | Rule IDs | ID-Set Match | Attributed Impact |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| **DEF-004:** Duplicate Pay-Run Record | Critical | Gross | 7 | 7 | PASS | $25,124.94 |
| **DEF-001:** MECA Night Penal Rate Error | High | Gross | 38 | 38 | PASS | -$3,196.96 |
| **DEF-002:** Holidays Act Leave Calculation | High | Gross | 29 | 29 | PASS | -$2,652.56 |
| **DEF-003:** Tax Code Conversion Drop | Medium | PAYE | 18 | 18 | PASS | -$6,190.00 |
| **DEF-005:** KiwiSaver Deduction Variance | Low | Deduction | 45 | 45 | PASS | -$6.30 |
| **DEF-006:** Missing Employee Pay-Run Record | Critical | Gross | 0 | 0 | PASS | $0.00 |

### Automated QA Verification (`pytest`)
All **9 automated tests** (`tests/test_payroll_suite.py`, `PY-001`–`PY-009`) pass in 1.54s against an isolated in-memory SQLite copy, verifying reproducible 2026 KiwiSaver rates, exclusion of terminated staff, exact employee ID-set matching, negative fault-injection detection (missing employee `DEF-006`, ghost/terminated `DEF-007`, conflicting duplicate, and `NULL` financial field `DQ-NULL`), and 100% clean Run 02 regression.

### Test Tooling Finding (`TOOL-001`) & Variance Attribution Caveat
* **`TOOL-001`:** The v1.0 reconciliation (`sql/04`) used a first-match `CASE` statement that masked 32 overlapping defects (reporting 105 instead of 137). Cross-checking against independent rule tests caught the bug, prompting the multi-label rework (`sql/05`) and exact employee ID-set verification.
* **Attribution caveat:** Where an employee carries multiple defects, net variance is shared and cannot be split exactly. **Attributed Impact** therefore measures each defect's specific line-item variance labelled by **Impact Basis** (`Gross`, `PAYE`, or `Deduction`) and is not expected to sum to employee-level Absolute Net Variance (`$24,707.68`). For `DEF-003`, PAYE variance includes knock-on tax effects from overlapping gross defects and is indicative.

## 8. Risks, Assumptions and Limitations

* **Synthetic data & seeded defects:** Real healthcare payroll migrations include additional award clauses, allowances, and unknown production defects; seeded defects prove detection logic and QA governance rather than discovery of unknown bugs.
* **Modelled pay rules:** Night penal (1.25x), weekend (1.50x), and overtime (1.50x) multipliers are simulated assumptions; OWP is modelled from contracted base hours rather than full historical regular allowances/overtime.
* **Simulated PAYE:** PAYE is a simplified band-based deduction (plus 12% student loan above $928/fortnight) excluding progressive marginal bands and ACC earners' levy.
* **Single pay period:** Production migrations validate multiple parallel cycles covering terminations, back pay, and public holidays.

## 9. Sign-Off Recommendation

* **Run 01 Status — Conditional Hold:** Do not release EFT files while `DEF-004` (Critical duplicates), `DEF-001`/`DEF-002` (High compliance), `DEF-003` (Medium tax code), and `DEF-005` (Low KiwiSaver) remain open.
* **Run 02 Status — Eligible for Business Sign-Off:** Following remediation, the source-recalculated Run 02 reconciled **1,526 / 1,526 (100.00%)** with zero defects, zero integrity anomalies, and **9/9 `pytest` checks passing**. Final release authorisation remains with the authorised Payroll Business Owner.
