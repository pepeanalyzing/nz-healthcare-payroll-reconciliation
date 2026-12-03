-- 01_schema.sql
-- NZ Healthcare Payroll Migration & Compliance Reconciliation Schema (v1.2)

DROP TABLE IF EXISTS new_system_pay_run_run02;
DROP TABLE IF EXISTS new_system_pay_run;
DROP TABLE IF EXISTS legacy_pay_run;
DROP TABLE IF EXISTS timesheet_logs;
DROP TABLE IF EXISTS employee_master;

-- 1. Employee Master (1,500+ Healthcare Staff across Hospital Sites)
CREATE TABLE employee_master (
    employee_id VARCHAR(12) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    hospital_site VARCHAR(60) NOT NULL,
    role_title VARCHAR(60) NOT NULL,
    agreement_type VARCHAR(10) NOT NULL,
    fte DECIMAL(3, 2) NOT NULL,
    base_hourly_rate DECIMAL(8, 2) NOT NULL,
    tax_code VARCHAR(10) NOT NULL,
    kiwisaver_rate DECIMAL(5, 3) NOT NULL,
    kiwisaver_rate_type VARCHAR(40) NOT NULL,
    avg_weekly_earnings_52wk DECIMAL(10, 2) NOT NULL,
    ordinary_weekly_pay DECIMAL(10, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

-- 2. Timesheet & Shift Roster Logs
CREATE TABLE timesheet_logs (
    timesheet_id INTEGER PRIMARY KEY,
    employee_id VARCHAR(12) NOT NULL,
    pay_period_end DATE NOT NULL,
    regular_hours DECIMAL(6, 2) NOT NULL,
    night_penal_hours DECIMAL(6, 2) NOT NULL,
    weekend_penal_hours DECIMAL(6, 2) NOT NULL,
    overtime_hours DECIMAL(6, 2) NOT NULL,
    annual_leave_hours DECIMAL(6, 2) NOT NULL,
    on_call_allowances INTEGER NOT NULL,
    FOREIGN KEY (employee_id) REFERENCES employee_master(employee_id)
);

-- 3. Legacy Payroll System Output (Baseline)
CREATE TABLE legacy_pay_run (
    pay_run_id INTEGER PRIMARY KEY,
    employee_id VARCHAR(12) NOT NULL,
    pay_period_end DATE NOT NULL,
    tax_code VARCHAR(10),
    regular_pay DECIMAL(10, 2) NOT NULL,
    penal_and_ot_pay DECIMAL(10, 2) NOT NULL,
    allowance_pay DECIMAL(10, 2) NOT NULL,
    annual_leave_pay DECIMAL(10, 2) NOT NULL,
    gross_pay DECIMAL(10, 2) NOT NULL,
    paye_tax DECIMAL(10, 2) NOT NULL,
    kiwisaver_employee DECIMAL(10, 2) NOT NULL,
    net_pay DECIMAL(10, 2) NOT NULL
);

-- 4. New Payroll System Output — Run 01 (System Under Test, Seeded Defects)
CREATE TABLE new_system_pay_run (
    pay_run_id INTEGER PRIMARY KEY,
    employee_id VARCHAR(12) NOT NULL,
    pay_period_end DATE NOT NULL,
    tax_code VARCHAR(10),
    regular_pay DECIMAL(10, 2) NOT NULL,
    penal_and_ot_pay DECIMAL(10, 2) NOT NULL,
    allowance_pay DECIMAL(10, 2) NOT NULL,
    annual_leave_pay DECIMAL(10, 2) NOT NULL,
    gross_pay DECIMAL(10, 2) NOT NULL,
    paye_tax DECIMAL(10, 2) NOT NULL,
    kiwisaver_employee DECIMAL(10, 2) NOT NULL,
    net_pay DECIMAL(10, 2) NOT NULL
);

-- 5. New Payroll System Output — Run 02 (Clean Post-Remediation Regression)
CREATE TABLE new_system_pay_run_run02 (
    pay_run_id INTEGER PRIMARY KEY,
    employee_id VARCHAR(12) NOT NULL,
    pay_period_end DATE NOT NULL,
    tax_code VARCHAR(10),
    regular_pay DECIMAL(10, 2) NOT NULL,
    penal_and_ot_pay DECIMAL(10, 2) NOT NULL,
    allowance_pay DECIMAL(10, 2) NOT NULL,
    annual_leave_pay DECIMAL(10, 2) NOT NULL,
    gross_pay DECIMAL(10, 2) NOT NULL,
    paye_tax DECIMAL(10, 2) NOT NULL,
    kiwisaver_employee DECIMAL(10, 2) NOT NULL,
    net_pay DECIMAL(10, 2) NOT NULL
);