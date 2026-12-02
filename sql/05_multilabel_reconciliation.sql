-- 05_multilabel_reconciliation.sql
-- Multi-label parallel pay-run reconciliation: every defect is tested independently,
-- so an employee affected by several defects is flagged for ALL of them.
--
-- Design notes
--  * Line-item comparisons (penal, leave, KiwiSaver, tax code) use ONE record per employee
--    (MAX/MIN), assuming duplicate rows are exact clones so a duplicated pay-run row
--    cannot create false DEF-001/002/005 flags.
--  * Gross / PAYE / net totals use SUM, so duplicate overpayment still shows as exposure.
--  * LEFT JOIN ensures any employee missing from new_system_pay_run is flagged as Critical
--    rather than silently dropped from reconciliation.
--  * Tolerance: 0.05 (materiality).

WITH new_agg AS (
    SELECT
        employee_id,
        pay_period_end,
        COUNT(*)                   AS row_count,
        MIN(tax_code)              AS tax_code,
        MAX(penal_and_ot_pay)      AS penal_and_ot_pay,
        MAX(annual_leave_pay)      AS annual_leave_pay,
        MAX(kiwisaver_employee)    AS kiwisaver_employee,
        MAX(gross_pay)             AS single_gross,
        SUM(gross_pay)             AS gross_pay,
        SUM(paye_tax)              AS paye_tax,
        SUM(net_pay)               AS net_pay
    FROM new_system_pay_run
    GROUP BY employee_id, pay_period_end
),
flags AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.hospital_site,
        e.role_title,
        e.agreement_type,
        l.gross_pay AS legacy_gross,
        COALESCE(n.gross_pay, 0) AS new_gross,
        ROUND(COALESCE(n.gross_pay, 0) - l.gross_pay, 2) AS gross_variance,
        ROUND(COALESCE(n.paye_tax, 0) - l.paye_tax, 2)   AS paye_variance,
        ROUND(COALESCE(n.net_pay, 0) - l.net_pay, 2)     AS net_variance,
        ROUND(COALESCE(n.penal_and_ot_pay, 0) - l.penal_and_ot_pay, 2)   AS penal_variance,
        ROUND(COALESCE(n.annual_leave_pay, 0) - l.annual_leave_pay, 2)   AS leave_variance,
        ROUND(COALESCE(n.kiwisaver_employee, 0) - l.kiwisaver_employee, 2) AS kiwisaver_variance,
        ROUND(COALESCE(n.gross_pay - n.single_gross, 0), 2)              AS duplicate_overpayment,
        COALESCE(n.row_count, 0) AS row_count,
        CASE WHEN n.employee_id IS NULL THEN 1 ELSE 0 END                                                          AS flag_missing,
        CASE WHEN COALESCE(n.row_count, 0) > 1 THEN 1 ELSE 0 END                                                   AS flag_def004,
        CASE WHEN n.employee_id IS NOT NULL AND ABS(n.penal_and_ot_pay - l.penal_and_ot_pay) > 0.05 THEN 1 ELSE 0 END AS flag_def001,
        CASE WHEN n.employee_id IS NOT NULL AND ABS(n.annual_leave_pay - l.annual_leave_pay) > 0.05 THEN 1 ELSE 0 END AS flag_def002,
        CASE WHEN n.employee_id IS NOT NULL AND COALESCE(n.tax_code, '') <> COALESCE(l.tax_code, '') THEN 1 ELSE 0 END AS flag_def003,
        CASE WHEN n.employee_id IS NOT NULL AND ABS(n.kiwisaver_employee - l.kiwisaver_employee) > 0.05 THEN 1 ELSE 0 END AS flag_def005,
        CASE WHEN ABS(COALESCE(n.net_pay, 0) - l.net_pay) > 0.05 THEN 1 ELSE 0 END                                 AS flag_net_variance
    FROM legacy_pay_run l
    LEFT JOIN new_agg n ON l.employee_id = n.employee_id AND l.pay_period_end = n.pay_period_end
    JOIN employee_master e ON l.employee_id = e.employee_id
),
labelled AS (
    SELECT
        f.*,
        (flag_def001 + flag_def002 + flag_def003 + flag_def004 + flag_def005) AS defect_count
    FROM flags f
)
SELECT
    employee_id, full_name, hospital_site, role_title, agreement_type,
    legacy_gross, new_gross, gross_variance, paye_variance, net_variance,
    penal_variance, leave_variance, kiwisaver_variance, duplicate_overpayment,
    flag_def001, flag_def002, flag_def003, flag_def004, flag_def005,
    defect_count,
    RTRIM(
        CASE WHEN flag_def004 = 1 THEN 'DEF-004,' ELSE '' END ||
        CASE WHEN flag_def001 = 1 THEN 'DEF-001,' ELSE '' END ||
        CASE WHEN flag_def002 = 1 THEN 'DEF-002,' ELSE '' END ||
        CASE WHEN flag_def003 = 1 THEN 'DEF-003,' ELSE '' END ||
        CASE WHEN flag_def005 = 1 THEN 'DEF-005,' ELSE '' END,
        ','
    ) AS defect_codes,
    CASE
        WHEN flag_missing = 1 OR flag_def004 = 1 THEN 'Critical'
        WHEN flag_def001 = 1 OR flag_def002 = 1 THEN 'High'
        WHEN flag_def003 = 1 THEN 'Medium'
        WHEN flag_def005 = 1 THEN 'Low'
        WHEN flag_net_variance = 1 THEN 'Medium'
        ELSE NULL
    END AS max_severity,
    CASE
        WHEN flag_missing = 1 THEN 'FAIL: Missing in Target'
        WHEN defect_count > 0 THEN 'FAIL'
        WHEN flag_net_variance = 1 THEN 'FAIL: Unclassified Variance'
        ELSE 'PASS'
    END AS test_status
FROM labelled
ORDER BY
    CASE WHEN flag_missing = 0 AND defect_count = 0 AND flag_net_variance = 0 THEN 1 ELSE 0 END,
    defect_count DESC,
    ABS(net_variance) DESC,
    employee_id;-- 05_multilabel_reconciliation.sql
-- Multi-label parallel pay-run reconciliation: every defect is tested independently,
-- so an employee affected by several defects is flagged for ALL of them.
--
-- Design notes
--  * Line-item comparisons (penal, leave, KiwiSaver, tax code) use ONE record per employee
--    (MAX/MIN), assuming duplicate rows are exact clones so a duplicated pay-run row
--    cannot create false DEF-001/002/005 flags.
--  * Gross / PAYE / net totals use SUM, so duplicate overpayment still shows as exposure.
--  * LEFT JOIN ensures any employee missing from new_system_pay_run is flagged as Critical
--    rather than silently dropped from reconciliation.
--  * Tolerance: 0.05 (materiality).

WITH new_agg AS (
    SELECT
        employee_id,
        pay_period_end,
        COUNT(*)                   AS row_count,
        MIN(tax_code)              AS tax_code,
        MAX(penal_and_ot_pay)      AS penal_and_ot_pay,
        MAX(annual_leave_pay)      AS annual_leave_pay,
        MAX(kiwisaver_employee)    AS kiwisaver_employee,
        MAX(gross_pay)             AS single_gross,
        SUM(gross_pay)             AS gross_pay,
        SUM(paye_tax)              AS paye_tax,
        SUM(net_pay)               AS net_pay
    FROM new_system_pay_run
    GROUP BY employee_id, pay_period_end
),
flags AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.hospital_site,
        e.role_title,
        e.agreement_type,
        l.gross_pay AS legacy_gross,
        COALESCE(n.gross_pay, 0) AS new_gross,
        ROUND(COALESCE(n.gross_pay, 0) - l.gross_pay, 2) AS gross_variance,
        ROUND(COALESCE(n.paye_tax, 0) - l.paye_tax, 2)   AS paye_variance,
        ROUND(COALESCE(n.net_pay, 0) - l.net_pay, 2)     AS net_variance,
        ROUND(COALESCE(n.penal_and_ot_pay, 0) - l.penal_and_ot_pay, 2)   AS penal_variance,
        ROUND(COALESCE(n.annual_leave_pay, 0) - l.annual_leave_pay, 2)   AS leave_variance,
        ROUND(COALESCE(n.kiwisaver_employee, 0) - l.kiwisaver_employee, 2) AS kiwisaver_variance,
        ROUND(COALESCE(n.gross_pay - n.single_gross, 0), 2)              AS duplicate_overpayment,
        COALESCE(n.row_count, 0) AS row_count,
        CASE WHEN n.employee_id IS NULL THEN 1 ELSE 0 END                                                          AS flag_missing,
        CASE WHEN COALESCE(n.row_count, 0) > 1 THEN 1 ELSE 0 END                                                   AS flag_def004,
        CASE WHEN n.employee_id IS NOT NULL AND ABS(n.penal_and_ot_pay - l.penal_and_ot_pay) > 0.05 THEN 1 ELSE 0 END AS flag_def001,
        CASE WHEN n.employee_id IS NOT NULL AND ABS(n.annual_leave_pay - l.annual_leave_pay) > 0.05 THEN 1 ELSE 0 END AS flag_def002,
        CASE WHEN n.employee_id IS NOT NULL AND COALESCE(n.tax_code, '') <> COALESCE(l.tax_code, '') THEN 1 ELSE 0 END AS flag_def003,
        CASE WHEN n.employee_id IS NOT NULL AND ABS(n.kiwisaver_employee - l.kiwisaver_employee) > 0.05 THEN 1 ELSE 0 END AS flag_def005,
        CASE WHEN ABS(COALESCE(n.net_pay, 0) - l.net_pay) > 0.05 THEN 1 ELSE 0 END                                 AS flag_net_variance
    FROM legacy_pay_run l
    LEFT JOIN new_agg n ON l.employee_id = n.employee_id AND l.pay_period_end = n.pay_period_end
    JOIN employee_master e ON l.employee_id = e.employee_id
),
labelled AS (
    SELECT
        f.*,
        (flag_def001 + flag_def002 + flag_def003 + flag_def004 + flag_def005) AS defect_count
    FROM flags f
)
SELECT
    employee_id, full_name, hospital_site, role_title, agreement_type,
    legacy_gross, new_gross, gross_variance, paye_variance, net_variance,
    penal_variance, leave_variance, kiwisaver_variance, duplicate_overpayment,
    flag_def001, flag_def002, flag_def003, flag_def004, flag_def005,
    defect_count,
    RTRIM(
        CASE WHEN flag_def004 = 1 THEN 'DEF-004,' ELSE '' END ||
        CASE WHEN flag_def001 = 1 THEN 'DEF-001,' ELSE '' END ||
        CASE WHEN flag_def002 = 1 THEN 'DEF-002,' ELSE '' END ||
        CASE WHEN flag_def003 = 1 THEN 'DEF-003,' ELSE '' END ||
        CASE WHEN flag_def005 = 1 THEN 'DEF-005,' ELSE '' END,
        ','
    ) AS defect_codes,
    CASE
        WHEN flag_missing = 1 OR flag_def004 = 1 THEN 'Critical'
        WHEN flag_def001 = 1 OR flag_def002 = 1 THEN 'High'
        WHEN flag_def003 = 1 THEN 'Medium'
        WHEN flag_def005 = 1 THEN 'Low'
        WHEN flag_net_variance = 1 THEN 'Medium'
        ELSE NULL
    END AS max_severity,
    CASE
        WHEN flag_missing = 1 THEN 'FAIL: Missing in Target'
        WHEN defect_count > 0 THEN 'FAIL'
        WHEN flag_net_variance = 1 THEN 'FAIL: Unclassified Variance'
        ELSE 'PASS'
    END AS test_status
FROM labelled
ORDER BY
    CASE WHEN flag_missing = 0 AND defect_count = 0 AND flag_net_variance = 0 THEN 1 ELSE 0 END,
    defect_count DESC,
    ABS(net_variance) DESC,
    employee_id;