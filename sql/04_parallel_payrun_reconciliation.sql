-- 04_parallel_payrun_reconciliation.sql
-- Master Parallel Pay-Run Gross-to-Net Reconciliation & Root-Cause Classification

WITH new_agg AS (
    SELECT
        employee_id,
        pay_period_end,
        COUNT(*) AS row_count,
        MIN(tax_code) AS tax_code,
        SUM(regular_pay) AS regular_pay,
        SUM(penal_and_ot_pay) AS penal_and_ot_pay,
        SUM(allowance_pay) AS allowance_pay,
        SUM(annual_leave_pay) AS annual_leave_pay,
        SUM(gross_pay) AS gross_pay,
        SUM(paye_tax) AS paye_tax,
        SUM(kiwisaver_employee) AS kiwisaver_employee,
        SUM(net_pay) AS net_pay
    FROM new_system_pay_run
    GROUP BY employee_id, pay_period_end
),
reconciliation AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.hospital_site,
        e.role_title,
        e.agreement_type,
        l.gross_pay AS legacy_gross,
        n.gross_pay AS new_gross,
        ROUND(n.gross_pay - l.gross_pay, 2) AS gross_variance,
        l.paye_tax AS legacy_paye,
        n.paye_tax AS new_paye,
        ROUND(n.paye_tax - l.paye_tax, 2) AS paye_variance,
        l.kiwisaver_employee AS legacy_kiwisaver,
        n.kiwisaver_employee AS new_kiwisaver,
        ROUND(n.kiwisaver_employee - l.kiwisaver_employee, 2) AS kiwisaver_variance,
        l.net_pay AS legacy_net,
        n.net_pay AS new_net,
        ROUND(n.net_pay - l.net_pay, 2) AS net_variance,
        CASE
            WHEN n.row_count > 1 THEN 'DEF-004: Duplicate Pay-Run Record'
            WHEN ABS(n.penal_and_ot_pay - l.penal_and_ot_pay) > 0.05 THEN 'DEF-001: MECA Night Penal Rate Error'
            WHEN ABS(n.annual_leave_pay - l.annual_leave_pay) > 0.05 THEN 'DEF-002: Holidays Act Leave Calculation'
            WHEN COALESCE(n.tax_code, '') <> COALESCE(l.tax_code, '') THEN 'DEF-003: Tax Code Conversion Drop'
            WHEN ABS(n.kiwisaver_employee - l.kiwisaver_employee) > 0.05 THEN 'DEF-005: KiwiSaver Rounding Drift'
            WHEN ABS(n.net_pay - l.net_pay) > 0.05 THEN 'OTHER: Unclassified Variance'
            ELSE 'PASS'
        END AS test_status
    FROM legacy_pay_run l
    JOIN new_agg n ON l.employee_id = n.employee_id AND l.pay_period_end = n.pay_period_end
    JOIN employee_master e ON l.employee_id = e.employee_id
)
SELECT *
FROM reconciliation
ORDER BY
    CASE WHEN test_status = 'PASS' THEN 1 ELSE 0 END,
    ABS(net_variance) DESC,
    employee_id;-- 04_parallel_payrun_reconciliation.sql
-- Master Parallel Pay-Run Gross-to-Net Reconciliation & Root-Cause Classification

WITH new_agg AS (
    SELECT
        employee_id,
        pay_period_end,
        COUNT(*) AS row_count,
        MIN(tax_code) AS tax_code,
        SUM(regular_pay) AS regular_pay,
        SUM(penal_and_ot_pay) AS penal_and_ot_pay,
        SUM(allowance_pay) AS allowance_pay,
        SUM(annual_leave_pay) AS annual_leave_pay,
        SUM(gross_pay) AS gross_pay,
        SUM(paye_tax) AS paye_tax,
        SUM(kiwisaver_employee) AS kiwisaver_employee,
        SUM(net_pay) AS net_pay
    FROM new_system_pay_run
    GROUP BY employee_id, pay_period_end
),
reconciliation AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.hospital_site,
        e.role_title,
        e.agreement_type,
        l.gross_pay AS legacy_gross,
        n.gross_pay AS new_gross,
        ROUND(n.gross_pay - l.gross_pay, 2) AS gross_variance,
        l.paye_tax AS legacy_paye,
        n.paye_tax AS new_paye,
        ROUND(n.paye_tax - l.paye_tax, 2) AS paye_variance,
        l.kiwisaver_employee AS legacy_kiwisaver,
        n.kiwisaver_employee AS new_kiwisaver,
        ROUND(n.kiwisaver_employee - l.kiwisaver_employee, 2) AS kiwisaver_variance,
        l.net_pay AS legacy_net,
        n.net_pay AS new_net,
        ROUND(n.net_pay - l.net_pay, 2) AS net_variance,
        CASE
            WHEN n.row_count > 1 THEN 'DEF-004: Duplicate Pay-Run Record'
            WHEN ABS(n.penal_and_ot_pay - l.penal_and_ot_pay) > 0.05 THEN 'DEF-001: MECA Night Penal Rate Error'
            WHEN ABS(n.annual_leave_pay - l.annual_leave_pay) > 0.05 THEN 'DEF-002: Holidays Act Leave Calculation'
            WHEN COALESCE(n.tax_code, '') <> COALESCE(l.tax_code, '') THEN 'DEF-003: Tax Code Conversion Drop'
            WHEN ABS(n.kiwisaver_employee - l.kiwisaver_employee) > 0.05 THEN 'DEF-005: KiwiSaver Rounding Drift'
            WHEN ABS(n.net_pay - l.net_pay) > 0.05 THEN 'OTHER: Unclassified Variance'
            ELSE 'PASS'
        END AS test_status
    FROM legacy_pay_run l
    JOIN new_agg n ON l.employee_id = n.employee_id AND l.pay_period_end = n.pay_period_end
    JOIN employee_master e ON l.employee_id = e.employee_id
)
SELECT *
FROM reconciliation
ORDER BY
    CASE WHEN test_status = 'PASS' THEN 1 ELSE 0 END,
    ABS(net_variance) DESC,
    employee_id;