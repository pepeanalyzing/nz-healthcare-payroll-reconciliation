-- 02_data_integrity_checks.sql
-- Pre-Reconciliation Data Conversion & Integrity Validation

-- TEST 1A: Detect Duplicate Employee Pay-Run Rows in New System (ETL Retry Defect)
SELECT
    'DATA_INTEGRITY' AS test_category,
    'DEF-004: Duplicate Pay-Run Record' AS defect_code,
    n.employee_id,
    e.full_name,
    e.hospital_site,
    e.agreement_type,
    COUNT(*) AS record_count,
    ROUND(SUM(n.gross_pay) - MAX(n.gross_pay), 2) AS overpaid_gross_exposure
FROM new_system_pay_run n
JOIN employee_master e ON n.employee_id = e.employee_id
GROUP BY n.employee_id, e.full_name, e.hospital_site, e.agreement_type
HAVING COUNT(*) > 1;

-- TEST 1B: Detect Tax Code Conversion Drops (e.g., 'M SL' downgraded to 'M')
SELECT
    'DATA_INTEGRITY' AS test_category,
    'DEF-003: Tax Code Conversion Drop' AS defect_code,
    e.employee_id,
    e.full_name,
    e.hospital_site,
    e.agreement_type,
    l.tax_code AS legacy_tax_code,
    n.tax_code AS new_system_tax_code,
    ROUND(l.paye_tax - n.paye_tax, 2) AS paye_under_deduction
FROM (SELECT DISTINCT employee_id, pay_period_end, tax_code, paye_tax FROM new_system_pay_run) n
JOIN legacy_pay_run l
    ON n.employee_id = l.employee_id AND n.pay_period_end = l.pay_period_end
JOIN employee_master e
    ON n.employee_id = e.employee_id
WHERE COALESCE(l.tax_code, '') <> COALESCE(n.tax_code, '');