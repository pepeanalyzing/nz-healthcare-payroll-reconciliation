import sqlite3
import random
from pathlib import Path
import numpy as np
import pandas as pd
from faker import Faker

# Reproducible seed for consistent portfolio results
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

HOSPITAL_SITES = [
    "Auckland City Hospital",
    "Wellington Regional Hospital",
    "Christchurch Hospital",
    "Waikato Hospital",
    "Middlemore Hospital",
    "North Shore Hospital",
    "Dunedin Hospital",
    "Tauranga Hospital",
]

ROLES = [
    ("Registered Nurse", "MECA", 42.50, 56.80),
    ("Senior Medical Officer", "MECA", 95.00, 145.00),
    ("Allied Health Clinician", "MECA", 38.00, 52.00),
    ("Midwife", "MECA", 44.00, 58.50),
    ("Healthcare Assistant", "MECA", 27.50, 33.20),
    ("Clinical Nurse Specialist", "MECA", 58.00, 68.00),
    ("Health Service Manager", "IEA", 55.00, 82.00),
    ("HR & Payroll Advisor", "IEA", 40.00, 54.00),
    ("ICT Systems Analyst", "IEA", 48.00, 72.00),
]

TAX_CODES = ["M", "M SL", "S", "SH"]
TAX_WEIGHTS = [0.68, 0.22, 0.07, 0.03]

# Effective 1 April 2026 (IRD): 3.5% default; 3.0% via approved temporary rate reduction
KIWISAVER_OPTIONS = [
    (0.00,  "Non-Contributing"),
    (0.035, "Default (3.5%)"),
    (0.03,  "Temporary Rate Reduction (3%)"),
    (0.04,  "Voluntary (4%)"),
    (0.06,  "Voluntary (6%)"),
    (0.08,  "Voluntary (8%)"),
    (0.10,  "Voluntary (10%)"),
]
KS_WEIGHTS = [0.12, 0.38, 0.07, 0.20, 0.12, 0.06, 0.05]


def generate_employees() -> pd.DataFrame:
    records = []
    for i in range(1, NUM_EMPLOYEES + 1):
        emp_id = f"HNZ-{100000 + i}"
        role, agreement, min_rate, max_rate = random.choice(ROLES)
        base_rate = round(random.uniform(min_rate, max_rate), 2)
        fte = random.choice([0.50, 0.60, 0.75, 0.80, 0.90, 1.00, 1.00, 1.00])
        owp = round(base_rate * 40.0 * fte, 2)
        # 52-week average is often higher for shift workers due to historical overtime/penal shifts
        uplift = random.uniform(0.98, 1.18) if agreement == "MECA" else random.uniform(0.99, 1.04)
        awe_52wk = round(owp * uplift, 2)

        tax_code = random.choices(TAX_CODES, weights=TAX_WEIGHTS, k=1)[0]
        ks_rate, ks_rate_type = random.choices(KIWISAVER_OPTIONS, weights=KS_WEIGHTS, k=1)[0]
        status = random.choices(["Active", "On Leave", "Terminated"], weights=[0.93, 0.05, 0.02], k=1)[0]

        records.append({
            "employee_id": emp_id,
            "full_name": fake.name(),
            "hospital_site": random.choice(HOSPITAL_SITES),
            "role_title": role,
            "agreement_type": agreement,
            "fte": fte,
            "base_hourly_rate": base_rate,
            "tax_code": tax_code,
            "kiwisaver_rate": ks_rate,
            "kiwisaver_rate_type": ks_rate_type,
            "avg_weekly_earnings_52wk": awe_52wk,
            "ordinary_weekly_pay": owp,
            "status": status,
        })
    return pd.DataFrame(records)


def generate_timesheets(emp_df: pd.DataFrame) -> pd.DataFrame:
    active_df = emp_df[emp_df["status"] != "Terminated"].copy()
    logs = []
    for idx, row in enumerate(active_df.itertuples(), start=1):
        fortnight_contract_hours = round(80.0 * row.fte, 2)
        leave_hours = random.choice([0.0, 0.0, 0.0, 8.0, 16.0, 24.0])
        if row.status == "On Leave":
            leave_hours = fortnight_contract_hours

        worked_base = max(0.0, fortnight_contract_hours - leave_hours)

        if row.agreement_type == "MECA" and worked_base > 0:
            night_hrs = round(worked_base * random.choice([0.0, 0.15, 0.25, 0.35]), 2)
            weekend_hrs = round(worked_base * random.choice([0.0, 0.10, 0.20]), 2)
            regular_hrs = round(max(0.0, worked_base - night_hrs - weekend_hrs), 2)
            ot_hrs = random.choice([0.0, 0.0, 0.0, 4.0, 8.0])
            on_call = random.choice([0, 0, 0, 1, 2])
        else:
            night_hrs = 0.0
            weekend_hrs = 0.0
            regular_hrs = worked_base
            ot_hrs = 0.0
            on_call = 0

        logs.append({
            "timesheet_id": 50000 + idx,
            "employee_id": row.employee_id,
            "pay_period_end": PAY_PERIOD_END,
            "regular_hours": regular_hrs,
            "night_penal_hours": night_hrs,
            "weekend_penal_hours": weekend_hrs,
            "overtime_hours": ot_hrs,
            "annual_leave_hours": leave_hours,
            "on_call_allowances": on_call,
        })
    return pd.DataFrame(logs)


def calculate_paye(gross: float, tax_code: str) -> float:
    # Simulated PAYE deduction (band-based approximation) + Student Loan (12% over fortnightly threshold $928)
    annualized = gross * 26
    if annualized <= 15600:
        tax = gross * 0.105
    elif annualized <= 53500:
        tax = gross * 0.175
    elif annualized <= 78100:
        tax = gross * 0.30
    else:
        tax = gross * 0.33

    if "SL" in tax_code and gross > 928:
        tax += (gross - 928) * 0.12
    return round(tax, 2)


def _compute_pay_run(emp_df: pd.DataFrame, ts_df: pd.DataFrame, id_offset: int) -> pd.DataFrame:
    """Computes fortnightly pay independently from employee_master and timesheet_logs."""
    merged = ts_df.merge(emp_df, on="employee_id", how="inner")
    rows = []

    for idx, r in enumerate(merged.itertuples(), start=1):
        rate = r.base_hourly_rate
        reg_pay = round(r.regular_hours * rate, 2)

        # Simulated MECA penal rates: Night = 1.25x, Weekend = 1.50x, OT = 1.50x
        night_mult = 1.25 if r.agreement_type == "MECA" else 1.00
        wknd_mult = 1.50 if r.agreement_type == "MECA" else 1.00
        penal_ot = round(
            (r.night_penal_hours * rate * night_mult)
            + (r.weekend_penal_hours * rate * wknd_mult)
            + (r.overtime_hours * rate * 1.50),
            2,
        )

        allowance = round(r.on_call_allowances * 45.00, 2)

        # Simplified Holidays Act 2003 annual holiday pay: MAX(OWP, 52-week AWE)
        weekly_hours = 40.0 * r.fte
        effective_weekly_leave_rate = max(r.ordinary_weekly_pay, r.avg_weekly_earnings_52wk)
        leave_hourly_rate = (effective_weekly_leave_rate / weekly_hours) if weekly_hours > 0 else rate
        leave_pay = round(r.annual_leave_hours * leave_hourly_rate, 2)

        gross = round(reg_pay + penal_ot + allowance + leave_pay, 2)
        paye = calculate_paye(gross, r.tax_code)
        ks = round(gross * r.kiwisaver_rate, 2)
        net = round(gross - paye - ks, 2)

        rows.append({
            "pay_run_id": id_offset + idx,
            "employee_id": r.employee_id,
            "pay_period_end": PAY_PERIOD_END,
            "tax_code": r.tax_code,
            "regular_pay": reg_pay,
            "penal_and_ot_pay": penal_ot,
            "allowance_pay": allowance,
            "annual_leave_pay": leave_pay,
            "gross_pay": gross,
            "paye_tax": paye,
            "kiwisaver_employee": ks,
            "net_pay": net,
        })
    return pd.DataFrame(rows)


def build_legacy_pay_run(emp_df: pd.DataFrame, ts_df: pd.DataFrame) -> pd.DataFrame:
    return _compute_pay_run(emp_df, ts_df, id_offset=70000)


def build_clean_target_pay_run(emp_df: pd.DataFrame, ts_df: pd.DataFrame) -> pd.DataFrame:
    """Run 02: Independently calculates remediated target pay directly from source tables."""
    return _compute_pay_run(emp_df, ts_df, id_offset=90000)


def build_new_system_with_defects(emp_df: pd.DataFrame, ts_df: pd.DataFrame, legacy_df: pd.DataFrame) -> pd.DataFrame:
    new_df = legacy_df.copy()
    new_df["pay_run_id"] = range(80001, 80001 + len(new_df))

    full_ctx = new_df.merge(emp_df, on="employee_id").merge(ts_df, on=["employee_id", "pay_period_end"])

    # DEFECT 1: Simulated MECA Night Penal Rate configured at 1.15x instead of 1.25x (38 employees)
    night_candidates = full_ctx[(full_ctx["agreement_type"] == "MECA") & (full_ctx["night_penal_hours"] > 0)].index[:38]
    for idx in night_candidates:
        r = full_ctx.loc[idx]
        wrong_penal = round(
            (r["night_penal_hours"] * r["base_hourly_rate"] * 1.15)
            + (r["weekend_penal_hours"] * r["base_hourly_rate"] * 1.50)
            + (r["overtime_hours"] * r["base_hourly_rate"] * 1.50),
            2,
        )
        new_df.loc[idx, "penal_and_ot_pay"] = wrong_penal

    # DEFECT 2: Holidays Act 2003 Failure - uses Ordinary Weekly Pay even when 52-wk AWE is higher (29 employees)
    leave_candidates = full_ctx[
        (full_ctx["annual_leave_hours"] > 0)
        & (full_ctx["avg_weekly_earnings_52wk"] > full_ctx["ordinary_weekly_pay"] + 25)
    ].index[:29]
    for idx in leave_candidates:
        r = full_ctx.loc[idx]
        weekly_hours = 40.0 * r["fte"]
        wrong_leave_rate = r["ordinary_weekly_pay"] / weekly_hours
        new_df.loc[idx, "annual_leave_pay"] = round(r["annual_leave_hours"] * wrong_leave_rate, 2)

    # DEFECT 3: Student Loan Tax Code ('M SL') dropped to 'M' during data conversion (18 employees)
    sl_candidates = new_df[new_df["tax_code"] == "M SL"].index[:18]
    new_df.loc[sl_candidates, "tax_code"] = "M"

    # DEFECT 5: KiwiSaver deduction variance of -$0.14 (45 employees)
    ks_candidates = full_ctx[full_ctx["kiwisaver_rate"] > 0].index[-45:]
    for idx in ks_candidates:
        new_df.loc[idx, "kiwisaver_employee"] = round(new_df.loc[idx, "kiwisaver_employee"] - 0.14, 2)

    # Recalculate Gross, PAYE, and Net after injecting line-item defects
    for idx in new_df.index:
        row = new_df.loc[idx]
        gross = round(row["regular_pay"] + row["penal_and_ot_pay"] + row["allowance_pay"] + row["annual_leave_pay"], 2)
        paye = calculate_paye(gross, row["tax_code"])
        net = round(gross - paye - row["kiwisaver_employee"], 2)
        new_df.loc[idx, "gross_pay"] = gross
        new_df.loc[idx, "paye_tax"] = paye
        new_df.loc[idx, "net_pay"] = net

    # DEFECT 4: Duplicate pay-run rows injected for 7 employees (batch ETL retry bug)
    duplicates = new_df.iloc[10:17].copy()
    duplicates["pay_run_id"] = range(89001, 89001 + len(duplicates))
    new_df = pd.concat([new_df, duplicates], ignore_index=True)

    return new_df


def main():
    emp_df = generate_employees()
    ts_df = generate_timesheets(emp_df)
    legacy_df = build_legacy_pay_run(emp_df, ts_df)
    new_df_run01 = build_new_system_with_defects(emp_df, ts_df, legacy_df)
    new_df_run02 = build_clean_target_pay_run(emp_df, ts_df)

    # Export CSVs for portfolio transparency & Excel reporting
    emp_df.to_csv(DATA_DIR / "employee_master.csv", index=False)
    ts_df.to_csv(DATA_DIR / "timesheet_logs.csv", index=False)
    legacy_df.to_csv(DATA_DIR / "legacy_pay_run.csv", index=False)
    new_df_run01.to_csv(DATA_DIR / "new_system_pay_run.csv", index=False)
    new_df_run02.to_csv(DATA_DIR / "new_system_pay_run_run02.csv", index=False)

    # Load into SQLite database
    with sqlite3.connect(DB_PATH) as conn:
        emp_df.to_sql("employee_master", conn, if_exists="replace", index=False)
        ts_df.to_sql("timesheet_logs", conn, if_exists="replace", index=False)
        legacy_df.to_sql("legacy_pay_run", conn, if_exists="replace", index=False)
        new_df_run01.to_sql("new_system_pay_run", conn, if_exists="replace", index=False)
        new_df_run02.to_sql("new_system_pay_run_run02", conn, if_exists="replace", index=False)

    print("Synthetic NZ Healthcare Payroll Data Generated Successfully (v1.2):")
    print(f"  - employee_master:          {len(emp_df):,} records")
    print(f"  - timesheet_logs:           {len(ts_df):,} records")
    print(f"  - legacy_pay_run:           {len(legacy_df):,} records")
    print(f"  - new_system_pay_run (R1):  {len(new_df_run01):,} records (includes 7 duplicate ETL records)")
    print(f"  - new_system_pay_run_run02: {len(new_df_run02):,} records (clean post-remediation run)")
    print("\nKiwiSaver Rate Breakdown (2026 Rules):")
    print(emp_df["kiwisaver_rate_type"].value_counts().to_string())


if __name__ == "__main__":
    main()