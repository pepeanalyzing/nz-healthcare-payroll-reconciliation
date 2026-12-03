-- 02_data_integrity_checks.sql
-- Pre-Reconciliation Data Conversion & Integrity Validation (v1.2)

-- TEST 1A: Detect Duplicate Employee Pay-Run Rows (Exact vs. Conflicting Duplicates)
WITH dup_check AS (
    SELECT
        n.employee_id,
        n.pay_period_end,
        e.full_name,
        e.hospital_site,
        e.agreement_type,
        COUNT(*) AS record_count,
        COUNT(DISTINCT
            COALESCE(n.tax_code, '<NULL>') || '|' ||
            COALESCE(CAST(n.regular_pay AS TEXT), '<NULL>') || '|' ||
            COALESCE(CAST(n.penal_and_ot_pay AS TEXT), '<NULL>') || '|' ||
            COALESCE(CAST(n.annual_leave_pay AS TEXT), '<NULL>') || '|' ||
            COALESCE(CAST(n.gross_pay AS TEXT), '<NULL>') || '|' ||
            COALESCE(CAST(n.paye_tax AS TEXT), '<NULL>') || '|' ||
            COALESCE(CAST(n.kiwisaver_employee AS TEXT), '<NULL>') || '|' ||
            COALESCE(CAST(n.net_pay AS TEXT), '<NULL>')
        ) AS distinct_signatures,
        ROUND(SUM(n.gross_pay) - MAX(n.gross_pay), 2) AS overpaid_gross_exposure
    FROM new_system_pay_run n
    LEFT JOIN employee_master e ON n.employee_id = e.employee_id
    GROUP BY n.employee_id, n.pay_period_end, e.full_name, e.hospital_site, e.agreement_type
    HAVING COUNT(*) > 1
)
SELECT
    'DATA_INTEGRITY' AS test_category,
    'DEF-004: Duplicate Pay-Run Record' AS defect_code,
    employee_id,
    full_name,
    hospital_site,
    agreement_type,
    record_count,
    distinct_signatures,
    CASE
        WHEN distinct_signatures > 1 THEN 'Conflicting Duplicate'
        ELSE 'Exact Duplicate'
    END AS duplicate_type,
    overpaid_gross_exposure
FROM dup_check;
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

-- TEST 1C: Detect Missing Active Employees in Target Pay Run (ETL Drop-Offs / DEF-006)
SELECT
    'DATA_INTEGRITY' AS test_category,
    'DEF-006: Missing Employee Pay-Run Record' AS defect_code,
    e.employee_id,
    e.full_name,
    e.hospital_site,
    e.agreement_type,
    e.status,
    l.gross_pay AS legacy_gross
FROM employee_master e
JOIN legacy_pay_run l ON e.employee_id = l.employee_id
LEFT JOIN (SELECT DISTINCT employee_id, pay_period_end FROM new_system_pay_run) n
    ON l.employee_id = n.employee_id AND l.pay_period_end = n.pay_period_end
WHERE e.status <> 'Terminated'
  AND n.employee_id IS NULL;

-- TEST 1D: Detect Ghost or Terminated Employees Appearing in Target Pay Run (DEF-007)
SELECT
    'DATA_INTEGRITY' AS test_category,
    'DEF-007: Unauthorised or Ghost Target Record' AS defect_code,
    n.employee_id,
    COALESCE(e.full_name, '<UNKNOWN EMPLOYEE>') AS full_name,
    COALESCE(e.status, 'Not in Employee Master') AS roster_status,
    n.gross_pay AS unauthorised_gross
FROM (SELECT DISTINCT employee_id, pay_period_end, gross_pay FROM new_system_pay_run) n
LEFT JOIN employee_master e ON n.employee_id = e.employee_id
WHERE e.employee_id IS NULL
   OR e.status = 'Terminated';

-- TEST 1E: Detect NULL Financial or Tax Code Fields in Target Pay Run (DQ-NULL)
SELECT
    'DATA_QUALITY' AS test_category,
    'DQ-NULL: Missing Financial or Tax Field' AS defect_code,
    n.pay_run_id,
    n.employee_id,
    n.tax_code,
    n.regular_pay,
    n.penal_and_ot_pay,
    n.annual_leave_pay,
    n.gross_pay,
    n.paye_tax,
    n.kiwisaver_employee,
    n.net_pay
FROM new_system_pay_run n
WHERE n.tax_code IS NULL
   OR n.regular_pay IS NULL
   OR n.penal_and_ot_pay IS NULL
   OR n.annual_leave_pay IS NULL
   OR n.gross_pay IS NULL
   OR n.paye_tax IS NULL
   OR n.kiwisaver_employee IS NULL
   OR n.net_pay IS NULL;