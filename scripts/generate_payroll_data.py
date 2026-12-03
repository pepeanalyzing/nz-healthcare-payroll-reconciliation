import sqlite3
import random
from pathlib import Path
import numpy as np
import pandas as pd
from faker import Faker

SEED = 2026
random.seed(SEED)
np.random.seed(SEED)
fake = Faker("en_NZ")
Faker.seed(SEED)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "nz_payroll_migration.db"
DATA_DIR = PROJECT_ROOT / "data"

NUM_EMPLOYEES = 1550
PAY_PERIOD_END = "2026-11-15"

HOSPITAL_SITES = ["Auckland City Hospital", "Wellington Regional Hospital", "Christchurch Hospital", "Waikato Hospital", "Middlemore Hospital", "North Shore Hospital", "Dunedin Hospital", "Tauranga Hospital"]
ROLES = [("Registered Nurse", "MECA", 42.50, 56.80), ("Senior Medical Officer", "MECA", 95.00, 145.00), ("Allied Health Clinician", "MECA", 38.00, 52.00), ("Midwife", "MECA", 44.00, 58.50), ("Healthcare Assistant", "MECA", 27.50, 33.20), ("Clinical Nurse Specialist", "MECA", 58.00, 68.00), ("Health Service Manager", "IEA", 55.00, 82.00), ("HR & Payroll Advisor", "IEA", 40.00, 54.00), ("ICT Systems Analyst", "IEA", 48.00, 72.00)]
TAX_CODES = ["M", "M SL", "S", "SH"]
TAX_WEIGHTS = [0.68, 0.22, 0.07, 0.03]
KIWISAVER_RATES = [0.00, 0.03, 0.04, 0.06, 0.08, 0.10]
KS_WEIGHTS = [0.12, 0.45, 0.20, 0.12, 0.06, 0.05]


def calculate_paye(gross: pd.Series | float, tax_code: pd.Series | str):
    gross_array = np.asarray(gross, dtype=float)
    annualized = gross_array * 26
    tax = np.select(
        [annualized <= 15600, annualized <= 53500, annualized <= 78100],
        [gross_array * 0.105, gross_array * 0.175, gross_array * 0.30],
        default=gross_array * 0.33,
    )
    if isinstance(tax_code, pd.Series):
        tax = np.where(tax_code.str.contains("SL", na=False).to_numpy() & (gross_array > 928), tax + (gross_array - 928) * 0.12, tax)
    elif "SL" in str(tax_code) and gross_array > 928:
        tax = tax + (gross_array - 928) * 0.12
    result = np.round(tax, 2)
    return result.item() if np.asarray(result).ndim == 0 else pd.Series(result)


def generate_employees() -> pd.DataFrame:
    records = []
    for i in range(1, NUM_EMPLOYEES + 1):
        emp_id = f"HNZ-{100000 + i}"
        role, agreement, min_rate, max_rate = random.choice(ROLES)
        base_rate = round(random.uniform(min_rate, max_rate), 2)
        fte = random.choice([0.50, 0.60, 0.75, 0.80, 0.90, 1.00, 1.00, 1.00])
        owp = round(base_rate * 40.0 * fte, 2)
        uplift = random.uniform(0.98, 1.18) if agreement == "MECA" else random.uniform(0.99, 1.04)
        records.append({"employee_id": emp_id, "full_name": fake.name(), "hospital_site": random.choice(HOSPITAL_SITES), "role_title": role, "agreement_type": agreement, "fte": fte, "base_hourly_rate": base_rate, "tax_code": random.choices(TAX_CODES, weights=TAX_WEIGHTS, k=1)[0], "kiwisaver_rate": random.choices(KIWISAVER_RATES, weights=KS_WEIGHTS, k=1)[0], "avg_weekly_earnings_52wk": round(owp * uplift, 2), "ordinary_weekly_pay": owp, "status": random.choices(["Active", "On Leave", "Terminated"], weights=[0.93, 0.05, 0.02], k=1)[0]})
    return pd.DataFrame(records)


def generate_timesheets(emp_df: pd.DataFrame) -> pd.DataFrame:
    active_df = emp_df.loc[emp_df["status"] != "Terminated", ["employee_id", "fte", "status", "agreement_type"]].copy()
    active_df["fortnight_contract_hours"] = (80.0 * active_df["fte"]).round(2)
    active_df["leave_hours"] = np.array([random.choice([0.0, 0.0, 0.0, 8.0, 16.0, 24.0]) for _ in range(len(active_df))])
    on_leave = active_df["status"] == "On Leave"
    active_df.loc[on_leave, "leave_hours"] = active_df.loc[on_leave, "fortnight_contract_hours"]
    active_df["worked_base"] = (active_df["fortnight_contract_hours"] - active_df["leave_hours"]).clip(lower=0)
    is_meca = (active_df["agreement_type"] == "MECA") & (active_df["worked_base"] > 0)
    active_df["night_penal_hours"] = 0.0
    active_df["weekend_penal_hours"] = 0.0
    active_df["overtime_hours"] = 0.0
    active_df["on_call_allowances"] = 0
    active_df.loc[is_meca, "night_penal_hours"] = (active_df.loc[is_meca, "worked_base"] * np.array([random.choice([0.0, 0.15, 0.25, 0.35]) for _ in range(is_meca.sum())])).round(2)
    active_df.loc[is_meca, "weekend_penal_hours"] = (active_df.loc[is_meca, "worked_base"] * np.array([random.choice([0.0, 0.10, 0.20]) for _ in range(is_meca.sum())])).round(2)
    active_df.loc[is_meca, "overtime_hours"] = [random.choice([0.0, 0.0, 0.0, 4.0, 8.0]) for _ in range(is_meca.sum())]
    active_df.loc[is_meca, "on_call_allowances"] = [random.choice([0, 0, 0, 1, 2]) for _ in range(is_meca.sum())]
    active_df["regular_hours"] = (active_df["worked_base"] - active_df["night_penal_hours"] - active_df["weekend_penal_hours"]).clip(lower=0).round(2)
    result = active_df[["employee_id"]].copy()
    result["timesheet_id"] = np.arange(50001, 50001 + len(result))
    result["pay_period_end"] = PAY_PERIOD_END
    result["regular_hours"] = active_df["regular_hours"]
    result["night_penal_hours"] = active_df["night_penal_hours"]
    result["weekend_penal_hours"] = active_df["weekend_penal_hours"]
    result["overtime_hours"] = active_df["overtime_hours"]
    result["annual_leave_hours"] = active_df["leave_hours"]
    result["on_call_allowances"] = active_df["on_call_allowances"]
    return result


def build_legacy_pay_run(emp_df: pd.DataFrame, ts_df: pd.DataFrame) -> pd.DataFrame:
    merged = ts_df.merge(emp_df, on="employee_id", how="inner", sort=False)
    night_mult = np.where(merged["agreement_type"] == "MECA", 1.25, 1.0)
    wknd_mult = np.where(merged["agreement_type"] == "MECA", 1.50, 1.0)
    weekly_hours = 40.0 * merged["fte"]
    effective_leave = merged[["ordinary_weekly_pay", "avg_weekly_earnings_52wk"]].max(axis=1)
    leave_hourly = np.divide(effective_leave, weekly_hours, out=merged["base_hourly_rate"].to_numpy(dtype=float), where=weekly_hours.to_numpy() > 0)
    gross_base = (merged["regular_hours"] * merged["base_hourly_rate"])
    penal_ot = merged["night_penal_hours"] * merged["base_hourly_rate"] * night_mult + merged["weekend_penal_hours"] * merged["base_hourly_rate"] * wknd_mult + merged["overtime_hours"] * merged["base_hourly_rate"] * 1.50
    allowance = merged["on_call_allowances"] * 45.00
    leave_pay = merged["annual_leave_hours"] * leave_hourly
    gross = (gross_base + penal_ot + allowance + leave_pay).round(2)
    paye = calculate_paye(gross, merged["tax_code"])
    result = pd.DataFrame({"pay_run_id": np.arange(70001, 70001 + len(merged)), "employee_id": merged["employee_id"].to_numpy(), "pay_period_end": PAY_PERIOD_END, "tax_code": merged["tax_code"].to_numpy(), "regular_pay": gross_base.round(2), "penal_and_ot_pay": penal_ot.round(2), "allowance_pay": allowance.round(2), "annual_leave_pay": leave_pay.round(2), "gross_pay": gross, "paye_tax": np.asarray(paye), "kiwisaver_employee": (gross * merged["kiwisaver_rate"]).round(2)})
    result["net_pay"] = (result["gross_pay"] - result["paye_tax"] - result["kiwisaver_employee"]).round(2)
    return result


def build_new_system_with_defects(emp_df: pd.DataFrame, ts_df: pd.DataFrame, legacy_df: pd.DataFrame) -> pd.DataFrame:
    new_df = legacy_df.copy()
    new_df["pay_run_id"] = np.arange(80001, 80001 + len(new_df))
    ctx = new_df.merge(emp_df, on="employee_id", validate="many_to_one").merge(ts_df, on=["employee_id", "pay_period_end"], validate="one_to_one")

    night_candidates = ctx.index[(ctx["agreement_type"] == "MECA") & (ctx["night_penal_hours"] > 0)][:38]
    ctx_night = ctx.loc[night_candidates]
    new_df.loc[night_candidates, "penal_and_ot_pay"] = (ctx_night["night_penal_hours"] * ctx_night["base_hourly_rate"] * 1.15 + ctx_night["weekend_penal_hours"] * ctx_night["base_hourly_rate"] * 1.50 + ctx_night["overtime_hours"] * ctx_night["base_hourly_rate"] * 1.50).round(2)

    leave_mask = (ctx["annual_leave_hours"] > 0) & (ctx["avg_weekly_earnings_52wk"] > ctx["ordinary_weekly_pay"] + 25)
    leave_candidates = ctx.index[leave_mask][:29]
    ctx_leave = ctx.loc[leave_candidates]
    wrong_leave_rate = ctx_leave["ordinary_weekly_pay"] / (40.0 * ctx_leave["fte"])
    new_df.loc[leave_candidates, "annual_leave_pay"] = (ctx_leave["annual_leave_hours"] * wrong_leave_rate).round(2)

    sl_candidates = new_df.index[new_df["tax_code"] == "M SL"][:18]
    new_df.loc[sl_candidates, "tax_code"] = "M"
    ks_candidates = ctx.index[ctx["kiwisaver_rate"] > 0][-45:].to_numpy()
    new_df.loc[ks_candidates, "kiwisaver_employee"] = (new_df.loc[ks_candidates, "kiwisaver_employee"] - 0.14).round(2)

    new_df["gross_pay"] = (new_df["regular_pay"] + new_df["penal_and_ot_pay"] + new_df["allowance_pay"] + new_df["annual_leave_pay"]).round(2)
    new_df["paye_tax"] = np.asarray(calculate_paye(new_df["gross_pay"], new_df["tax_code"]))
    new_df["net_pay"] = (new_df["gross_pay"] - new_df["paye_tax"] - new_df["kiwisaver_employee"]).round(2)

    duplicates = new_df.iloc[10:17].copy()
    duplicates["pay_run_id"] = np.arange(89001, 89001 + len(duplicates))
    return pd.concat([new_df, duplicates], ignore_index=True)


def main():
    emp_df = generate_employees()
    ts_df = generate_timesheets(emp_df)
    legacy_df = build_legacy_pay_run(emp_df, ts_df)
    new_df = build_new_system_with_defects(emp_df, ts_df, legacy_df)
    emp_df.to_csv(DATA_DIR / "employee_master.csv", index=False)
    ts_df.to_csv(DATA_DIR / "timesheet_logs.csv", index=False)
    legacy_df.to_csv(DATA_DIR / "legacy_pay_run.csv", index=False)
    new_df.to_csv(DATA_DIR / "new_system_pay_run.csv", index=False)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        emp_df.to_sql("employee_master", conn, if_exists="replace", index=False, chunksize=500)
        ts_df.to_sql("timesheet_logs", conn, if_exists="replace", index=False, chunksize=500)
        legacy_df.to_sql("legacy_pay_run", conn, if_exists="replace", index=False, chunksize=500)
        new_df.to_sql("new_system_pay_run", conn, if_exists="replace", index=False, chunksize=500)
        conn.executescript("CREATE INDEX IF NOT EXISTS idx_timesheet_employee_period ON timesheet_logs(employee_id, pay_period_end); CREATE INDEX IF NOT EXISTS idx_legacy_period_employee ON legacy_pay_run(pay_period_end, employee_id); CREATE INDEX IF NOT EXISTS idx_new_period_employee ON new_system_pay_run(pay_period_end, employee_id);")
    print(f"Synthetic NZ Healthcare Payroll Data Generated Successfully:\n  - employee_master: {len(emp_df):,}\n  - timesheet_logs: {len(ts_df):,}\n  - legacy_pay_run: {len(legacy_df):,}\n  - new_system_pay_run: {len(new_df):,} (includes 7 duplicate ETL records)")


if __name__ == "__main__":
    main()
