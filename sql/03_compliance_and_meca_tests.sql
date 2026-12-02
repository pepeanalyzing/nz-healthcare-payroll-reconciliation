-- 03_compliance_and_meca_tests.sql
-- NZ Employment Legislation (Holidays Act 2003) & MECA Penal Rate Validation

-- TEST 2A: MECA Night Penal Rate Compliance (8:00 PM - 6:00 AM must pay 1.25x base rate)
WITH deduplicated_new AS (
    SELECT DISTINCT
        employee_id, pay_period_end, penal_and_ot_pay, annual_leave_pay, kiwisaver_employee, gross_pay, net_pay
    FROM new_system_pay_run
)
SELECT
    'MECA_COMPLIANCE' AS test_category,
    'DEF-001: MECA Night Penal Multiplier Mismatch' AS defect_code,
    e.employee_id,
    e.full_name,
    e.hospital_site,
    e.role_title,
    t.night_penal_hours,
    e.base_hourly_rate,
    ROUND(
        (t.night_penal_hours * e.base_hourly_rate * 1.25)
        + (t.weekend_penal_hours * e.base_hourly_rate * 1.50)
        + (t.overtime_hours * e.base_hourly_rate * 1.50),
        2
    ) AS expected_penal_ot_pay,
    n.penal_and_ot_pay AS actual_new_penal_ot_pay,
    ROUND(
        n.penal_and_ot_pay - (
            (t.night_penal_hours * e.base_hourly_rate * 1.25)
            + (t.weekend_penal_hours * e.base_hourly_rate * 1.50)
            + (t.overtime_hours * e.base_hourly_rate * 1.50)
        ),
        2
    ) AS variance_amount
FROM deduplicated_new n
JOIN employee_master e ON n.employee_id = e.employee_id
JOIN timesheet_logs t ON n.employee_id = t.employee_id AND n.pay_period_end = t.pay_period_end
WHERE e.agreement_type = 'MECA'
  AND t.night_penal_hours > 0
  AND ABS(
      n.penal_and_ot_pay - (
          (t.night_penal_hours * e.base_hourly_rate * 1.25)
          + (t.weekend_penal_hours * e.base_hourly_rate * 1.50)
          + (t.overtime_hours * e.base_hourly_rate * 1.50)
      )
  ) > 0.05;

-- TEST 2B: Holidays Act 2003 Annual Leave Test (Must pay GREATER of OWP vs 52-Week AWE)
WITH deduplicated_new AS (
    SELECT DISTINCT
        employee_id, pay_period_end, annual_leave_pay
    FROM new_system_pay_run
)
SELECT
    'HOLIDAYS_ACT_2003' AS test_category,
    'DEF-002: Annual Leave Paid Below 52-Wk AWE' AS defect_code,
    e.employee_id,
    e.full_name,
    e.hospital_site,
    e.agreement_type,
    t.annual_leave_hours,
    e.ordinary_weekly_pay,
    e.avg_weekly_earnings_52wk,
    ROUND(
        t.annual_leave_hours * (
            CASE
                WHEN e.avg_weekly_earnings_52wk > e.ordinary_weekly_pay THEN e.avg_weekly_earnings_52wk
                ELSE e.ordinary_weekly_pay
            END / (40.0 * e.fte)
        ),
        2
    ) AS statutory_leave_pay,
    n.annual_leave_pay AS actual_new_leave_pay,
    ROUND(
        n.annual_leave_pay - (
            t.annual_leave_hours * (
                CASE
                    WHEN e.avg_weekly_earnings_52wk > e.ordinary_weekly_pay THEN e.avg_weekly_earnings_52wk
                    ELSE e.ordinary_weekly_pay
                END / (40.0 * e.fte)
            )
        ),
        2
    ) AS leave_underpayment
FROM deduplicated_new n
JOIN employee_master e ON n.employee_id = e.employee_id
JOIN timesheet_logs t ON n.employee_id = t.employee_id AND n.pay_period_end = t.pay_period_end
WHERE t.annual_leave_hours > 0
  AND ABS(
      n.annual_leave_pay - (
          t.annual_leave_hours * (
              CASE
                  WHEN e.avg_weekly_earnings_52wk > e.ordinary_weekly_pay THEN e.avg_weekly_earnings_52wk
                  ELSE e.ordinary_weekly_pay
              END / (40.0 * e.fte)
          )
      )
  ) > 0.05;

-- TEST 2C: KiwiSaver Act 2006 Employee Deduction Test (TC-05)
-- Compares actual KiwiSaver deduction against configured rate x independent statutory gross
WITH deduplicated_new AS (
    SELECT DISTINCT
        employee_id, pay_period_end, regular_pay, penal_and_ot_pay, allowance_pay, kiwisaver_employee
    FROM new_system_pay_run
),
expected_calc AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.hospital_site,
        e.agreement_type,
        e.kiwisaver_rate,
        n.kiwisaver_employee AS actual_new_kiwisaver,
        ROUND(
            (
                n.regular_pay
                + n.allowance_pay
                + CASE
                      WHEN e.agreement_type = 'MECA' THEN
                          ROUND(
                              (t.night_penal_hours * e.base_hourly_rate * 1.25)
                              + (t.weekend_penal_hours * e.base_hourly_rate * 1.50)
                              + (t.overtime_hours * e.base_hourly_rate * 1.50),
                              2
                          )
                      ELSE n.penal_and_ot_pay
                  END
                + CASE
                      WHEN t.annual_leave_hours > 0 THEN
                          ROUND(
                              t.annual_leave_hours * (
                                  CASE
                                      WHEN e.avg_weekly_earnings_52wk > e.ordinary_weekly_pay THEN e.avg_weekly_earnings_52wk
                                      ELSE e.ordinary_weekly_pay
                                  END / (40.0 * e.fte)
                              ),
                              2
                          )
                      ELSE 0.0
                  END
            ) * e.kiwisaver_rate,
            2
        ) AS expected_kiwisaver
    FROM deduplicated_new n
    JOIN employee_master e ON n.employee_id = e.employee_id
    JOIN timesheet_logs t ON n.employee_id = t.employee_id AND n.pay_period_end = t.pay_period_end
)
SELECT
    'KIWISAVER_ACT_2006' AS test_category,
    'DEF-005: KiwiSaver Deduction Variance' AS defect_code,
    employee_id,
    full_name,
    hospital_site,
    agreement_type,
    kiwisaver_rate,
    expected_kiwisaver,
    actual_new_kiwisaver,
    ROUND(actual_new_kiwisaver - expected_kiwisaver, 2) AS kiwisaver_variance
FROM expected_calc
WHERE ABS(actual_new_kiwisaver - expected_kiwisaver) > 0.05;