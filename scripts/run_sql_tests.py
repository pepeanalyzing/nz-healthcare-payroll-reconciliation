import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "nz_payroll_migration.db"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"

DEFECTS = {
    "DEF-001": ("DEF-001: MECA Night Penal Rate Error", "High", "penal_variance", "Gross",
                "Update night shift rule (20:00-06:00) from 1.15x to 1.25x for MECA agreements."),
    "DEF-002": ("DEF-002: Holidays Act Leave Calculation", "High", "leave_variance", "Gross",
                "Configure Annual Leave formula to evaluate MAX(OWP, 52-Week AWE)."),
    "DEF-003": ("DEF-003: Tax Code Conversion Drop", "Medium", "paye_variance", "PAYE",
                "Re-map IRD Student Loan suffix ('M SL') in ETL staging table."),
    "DEF-004": ("DEF-004: Duplicate Pay-Run Record", "Critical", "duplicate_overpayment", "Gross",
                "Halt batch retry; purge duplicate pay-run IDs before EFT file generation."),
    "DEF-005": ("DEF-005: KiwiSaver Deduction Variance", "Low", "kiwisaver_variance", "Deduction",
                "Correct KiwiSaver deduction calculation so it matches statutory rate x gross to the cent."),
}


def split_sql_statements(sql_text: str) -> list[str]:
    statements = []
    for raw in sql_text.split(";"):
        cleaned = "\n".join(l for l in raw.splitlines() if not l.strip().startswith("--")).strip()
        if cleaned:
            statements.append(cleaned)
    return statements


def run_file(conn, name):
    return [pd.read_sql_query(s, conn) for s in split_sql_statements((SQL_DIR / name).read_text(encoding="utf-8"))]


def run_validation_suite():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        df_dups, df_tax = run_file(conn, "02_data_integrity_checks.sql")
        df_meca, df_holidays, df_kiwisaver = run_file(conn, "03_compliance_and_meca_tests.sql")
        df_recon = run_file(conn, "05_multilabel_reconciliation.sql")[0]

    # Wide file: one row per employee, one flag column per defect
    df_recon.to_csv(REPORTS_DIR / "master_reconciliation_results.csv", index=False)
    wide_fail = df_recon[df_recon["test_status"] != "PASS"].copy()
    wide_fail.to_csv(REPORTS_DIR / "flagged_payroll_exceptions.csv", index=False)

    # Long file: one row per employee per defect (used by summary table & audit log)
    long_rows = []
    for code, (label, severity, impact_col, impact_basis, action) in DEFECTS.items():
        sub = df_recon[df_recon[f"flag_{code.lower().replace('-', '')}"] == 1].copy()
        sub["test_status"] = label
        sub["severity"] = severity
        sub["impact_basis"] = impact_basis
        sub["recommended_action"] = action
        sub["attributed_impact"] = sub[impact_col]
        long_rows.append(sub)
    df_long = pd.concat(long_rows, ignore_index=True)
    df_long.to_csv(REPORTS_DIR / "defect_instances.csv", index=False)

    # Cross-check: reconciliation flags vs. independent rule-based tests (02 / 03)
    independent = {
        "DEF-001": df_meca["employee_id"].nunique(),
        "DEF-002": df_holidays["employee_id"].nunique(),
        "DEF-003": df_tax["employee_id"].nunique(),
        "DEF-004": df_dups["employee_id"].nunique(),
        "DEF-005": df_kiwisaver["employee_id"].nunique(),
    }

    total = len(df_recon)
    passed = int((df_recon["test_status"] == "PASS").sum())
    failed_emps = total - passed
    multi = int((df_recon["defect_count"] > 1).sum())

    print("=" * 74)
    print("NZ HEALTHCARE PAYROLL MIGRATION - MULTI-LABEL VALIDATION SUMMARY")
    print("=" * 74)
    print(f"Employees reconciled          : {total:,}")
    print(f"Passed (<= $0.05 tolerance)   : {passed:,} ({passed / total * 100:.2f}%)")
    print(f"Employees with >=1 defect     : {failed_emps:,}")
    print(f"Employees with >1 defect      : {multi:,}")
    print(f"Total defect instances        : {len(df_long):,}")
    print("-" * 74)
    print(f"{'Defect':<42}{'Recon flags':>12}{'Independent test':>18}")
    for code, (label, *_rest) in DEFECTS.items():
        flags = int(df_recon[f"flag_{code.lower().replace('-', '')}"].sum())
        ind = independent.get(code, "n/a")
        status = "" if ind == "n/a" else ("  OK" if ind == flags else "  MISMATCH")
        print(f"{label:<42}{flags:>12}{str(ind):>18}{status}")
    print("=" * 74)


if __name__ == "__main__":
    run_validation_suite()