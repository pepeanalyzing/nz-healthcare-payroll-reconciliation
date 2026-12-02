# Payroll Migration Test Plan & Traceability Matrix

**Project:** NZ Healthcare Payroll Migration & Compliance Reconciliation Engine — Parallel Pay-Run UAT  
**Prepared by:** Pepe Milne-Rodrigues | **Version:** 1.1 | **Date:** 2 December 2026 | **Pay Period End:** 15 November 2026

> **Synthetic Dataset Notice:** All data in this project is synthetic. Pay rules, rates, and the five seeded defects are simulated to demonstrate payroll migration testing methodology. The 1.25x night penal rate is a modelling assumption, not a quoted clause from any real MECA.

## 1. Purpose and Scope

This plan defines how a legacy-to-target payroll migration is validated by running both systems in parallel for one fortnightly pay period and reconciling every employee from gross to net.

### In Scope
* 1,516 non-terminated employees across 8 hospital sites
* MECA (clinical) and IEA (management/support) employment agreements
* Penal and overtime pay, annual leave pay, tax code conversion, KiwiSaver employee deductions, duplicate pay-run record detection, and missing-employee (ETL drop-off) detection
* Gross-to-net reconciliation within a ±$0.05 materiality tolerance

### Out of Scope
* Bank/EFT file generation, payslip rendering, and general ledger postings
* Sick leave, public holiday (Otherwise Working Day) rules, ACC levy, and employer KiwiSaver contributions
* Performance, security, and access testing

## 2. Test Approach

| Layer | Method | Purpose |
| :--- | :--- | :--- |
| Data integrity | SQL checks on target system output (`sql/02_data_integrity_checks.sql`) | Detect structural defects: duplicate pay-run rows and tax codes lost in ETL conversion |
| Rule compliance | Independent SQL tests computing expected pay from source tables (`employee_master`, `timesheet_logs`) (`sql/03_compliance_and_meca_tests.sql`) | Confirm the target system follows statutory and MECA rules even where legacy could also be wrong |
| Parallel run | Employee-level legacy-vs-target comparison with an independent flag per defect (`sql/05_multilabel_reconciliation.sql`) | Confirm every employee reconciles; multi-label flagging ensures overlapping defects are all reported |
| Cross-check | Automated comparison of reconciliation flag counts against independent rule-test counts (`scripts/run_sql_tests.py`) | Detect defects or under-counting inside the testing tooling itself |

### Comparison Rules
* **Deduplicated line items:** Line-item comparisons (penal/OT, annual leave, KiwiSaver, tax code) evaluate one record per employee (`MAX`/`MIN`), assuming duplicate rows are exact clones so a duplicate pay-run record cannot trigger false `DEF-001`, `DEF-002`, or `DEF-005` flags.
* **Summed financial totals:** Gross, PAYE, and net totals use `SUM`, ensuring duplicate overpayment remains visible as financial exposure (`$31,758.51`).
* **Missing-employee guard:** `05_multilabel_reconciliation.sql` uses a `LEFT JOIN` from `legacy_pay_run` to `new_system_pay_run` (`flag_missing`) so any employee dropped during ETL is flagged as `Critical` rather than silently omitted.
* **Materiality tolerance:** ±$0.05 per field.

## 3. Test Environment and Data

* **Stack:** Python 3, pandas, SQLite, openpyxl, Chart.js HTML dashboard; fixed random seed (`2026`) for reproducible runs.
* **Tables:** `employee_master`, `timesheet_logs`, `legacy_pay_run`, `new_system_pay_run`.
* **Defect isolation:** Defects are injected into `new_system_pay_run` only. Independent rule tests never read expected values from the target system.
* **Overlapping defects:** Seeded defects intentionally overlap on early roster records (25 employees carry more than one defect). This is handled by the multi-label reconciliation design and documented under `TOOL-001` in Section 7.

## 4. Entry and Exit Criteria

### Entry Criteria
* Source data is loaded into SQLite and row counts match the expected non-terminated roster (1,516 staff).
* Legacy pay run is approved as the baseline for the 15 November 2026 fortnightly cycle.
* All SQL validation scripts execute without runtime error.

### Exit Criteria (Sign-Off Recommended Only If All Hold)
* Zero open **Critical** defects (no duplicate pay-run rows or missing employees).
* Zero open **High** defects affecting statutory or collective-agreement compliance (Holidays Act 2003, MECA penal rates).
* Parallel-run pass rate meets or exceeds the agreed threshold, with every remaining variance explained and accepted.
* Independent rule-test counts and multi-label reconciliation flag counts agree across all five defect categories.

## 5. Defect Severity Classification

| Severity | Definition | Examples |
| :--- | :--- | :--- |
| **Critical** | Wrong payment to staff at scale, missing pay, or financial loss before pay release | Duplicate pay-run rows (`DEF-004`), missing target employees |
| **High** | Statutory or collective-agreement non-compliance | MECA night penal rate (`DEF-001`), Holidays Act annual leave (`DEF-002`) |
| **Medium** | Incorrect deduction that reconciles later but harms staff or IRD reporting | Student loan tax code suffix dropped (`DEF-003`) |
| **Low** | Small cent-level variance within a single deduction | KiwiSaver deduction variance (`DEF-005`) |

## 6. Requirements Traceability Matrix

| Req ID | Requirement | Source | Test Case | Test Method | Defect ID | Severity | Status (This Run) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **R-01** | MECA night shifts (20:00–06:00) paid at 1.25x base rate | Modelled MECA rule (assumption) | TC-01 (`sql/03` Test 2A), TC-06 (`sql/05` flag) | Expected value from timesheet and base rate | DEF-001 | High | Fail: 38 staff |
| **R-02** | Annual leave paid at greater of OWP and 52-week AWE | Holidays Act 2003, s 21 | TC-02 (`sql/03` Test 2B), TC-07 (`sql/05` flag) | Expected value from employee master and leave hours | DEF-002 | High | Fail: 29 staff |
| **R-03** | Tax code, including student loan suffix (`M SL`), carried across unchanged | IRD tax code rules | TC-03 (`sql/02` Test 1B), TC-08 (`sql/05` flag) | Legacy vs. target field comparison | DEF-003 | Medium | Fail: 18 staff |
| **R-04** | Each employee has exactly one pay record per pay period (no duplicates or drop-offs) | Payroll control | TC-04 (`sql/02` Test 1A), TC-09 (`sql/05` flag & `LEFT JOIN`) | Row count per employee and target presence check | DEF-004 | Critical | Fail: 7 staff (0 missing) |
| **R-05** | KiwiSaver employee deduction matches configured rate on statutory gross pay | KiwiSaver Act 2006 (rate per employee) | TC-05 (`sql/03` Test 2C), TC-10 (`sql/05` flag) | Expected deduction from configured rate × independent statutory gross | DEF-005 | Low | Fail: 45 staff |
| **R-06** | Every employee reconciles gross to net within ±$0.05 | Migration acceptance criterion | TC-11 (`sql/05` master reconciliation) | Employee-level gross-to-net variance | All | Per defect | 1,411 pass, 105 fail |
| **R-07** | Reconciliation flags and independent rule tests agree on defect counts | Test governance | TC-12 (`run_sql_tests.py` cross-check) | Automated count comparison per defect | TOOL-001 | n/a | Pass (5/5 OK) |

*Note (v1.1 update):* The `R-05` coverage gap identified in v1.0 has been closed. `TC-05` (`sql/03_compliance_and_meca_tests.sql`, Test 2C) now independently calculates statutory gross from `employee_master` and `timesheet_logs` before applying `kiwisaver_rate`, isolating true KiwiSaver variances (`45`) without false positives from upstream `DEF-001`/`DEF-002` gross-pay errors.

## 7. Test Results for This Run

### Summary Metrics

| Measure | Result |
| :--- | ---: |
| Employees reconciled | 1,516 |
| Passed within ±$0.05 tolerance | 1,411 (93.07%) |
| Employees with ≥1 defect | 105 |
| Employees with >1 defect | 25 |
| Total defect instances | 137 |
| Absolute gross exposure (employee level) | $36,534.87 |
| Of which ETL duplicate overpayment (`DEF-004`) | $31,758.51 |
| Absolute net variance (employee level) | $29,639.44 |

### Defect Breakdown & Independent Cross-Check

| Defect | Severity | Impact Basis | Recon Flags | Independent Test | Cross-Check | Attributed Impact |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| **DEF-004:** Duplicate Pay-Run Record | Critical | Gross | 7 | 7 | OK | $31,758.51 |
| **DEF-001:** MECA Night Penal Rate Error | High | Gross | 38 | 38 | OK | -$2,954.79 |
| **DEF-002:** Holidays Act Leave Calculation | High | Gross | 29 | 29 | OK | -$2,905.79 |
| **DEF-003:** Tax Code Conversion Drop | Medium | PAYE | 18 | 18 | OK | -$3,910.19 |
| **DEF-005:** KiwiSaver Deduction Variance | Low | Deduction | 45 | 45 | OK | -$6.30 |

### Test Tooling Finding (`TOOL-001`)
The initial version of the reconciliation query assigned a single defect label per employee using a first-match `CASE` statement. That version reported **105** defects against **137** injected (`DEF-001` showed 34 of 38, `DEF-002` showed 12 of 29, and `DEF-003` showed 7 of 18) because the 25 employees affected by multiple defects were only counted once. Cross-checking the reconciliation counts against the independent SQL rule tests (`02` and `03`) exposed the masking bug. Rewriting the reconciliation as a multi-label query (`05_multilabel_reconciliation.sql`) resolved `TOOL-001`, and all five defects now cross-check `OK`.

### Variance Attribution Caveat
Where an employee carries multiple defects, total net variance is shared across those defects and cannot be cleanly split. Defect-level **Attributed Impact** therefore measures each defect's specific line-item variance, labelled by **Impact Basis** (`Gross`, `PAYE`, or `Deduction`). Because these bases mix pre-tax gross, tax, and deductions, they are not expected to sum to the employee-level Absolute Net Variance (`$29,639.44`). For `DEF-003`, the PAYE variance also reflects knock-on effects from other defects on overlapping employees and should be treated as indicative.

## 8. Risks, Assumptions and Limitations

* **Synthetic data:** Real healthcare payroll migrations involve additional award clauses, allowances, and legacy configuration quirks.
* **Modelled pay rules:** Night penal (1.25x), weekend (1.50x), and overtime (1.50x) multipliers are modelling assumptions.
* **Simplified tax engine:** PAYE uses simplified band rates plus a 12% student loan repayment above the fortnightly threshold and excludes ACC earners' levy.
* **Single pay cycle:** Production migrations run multiple parallel pay cycles covering terminations, back pay, public holidays, and leave adjustments.
* **Seeded defects:** Because defects were seeded by the author, this suite demonstrates detection logic and QA governance rather than discovery of unknown production bugs.

## 9. Sign-Off Recommendation

**Recommendation: Do not sign off — Conditional Hold.**

1. Resolve **DEF-004 (Critical)** and purge duplicate pay-run IDs before any EFT/bank file is generated.
2. Fix **DEF-001 (High)** and **DEF-002 (High)** to restore MECA penal-rate and Holidays Act 2003 compliance, then re-run the parallel cycle.
3. Fix **DEF-003 (Medium)** (restore `M SL` suffix mapping in ETL staging) and **DEF-005 (Low)** (correct KiwiSaver calculation), then execute full regression testing.
4. Reconsider go-live sign-off once all Section 4 exit criteria are met on a clean re-run.
