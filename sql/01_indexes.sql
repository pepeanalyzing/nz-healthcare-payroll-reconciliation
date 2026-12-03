CREATE INDEX IF NOT EXISTS idx_employee_employee_id ON employee_master(employee_id);
CREATE INDEX IF NOT EXISTS idx_timesheet_employee_period ON timesheet_logs(employee_id, pay_period_end);
CREATE INDEX IF NOT EXISTS idx_legacy_period_employee ON legacy_pay_run(pay_period_end, employee_id);
CREATE INDEX IF NOT EXISTS idx_new_period_employee ON new_system_pay_run(pay_period_end, employee_id);
