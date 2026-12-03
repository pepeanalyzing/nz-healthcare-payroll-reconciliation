import sqlite3
import sys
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
    "DEF-006": ("DEF-006: Missing Employee Pay-Run Record", "Critical", "gross_variance", "Gross",
                "Investigate ETL drop-off and reload missing active employees before EFT release."),
}


def split_sql_statements(sql_text: str) -> list[str]:
    statements = []
    for raw in sql_text.split(";"):
        cleaned = "\n".join(l for l in raw.splitlines() if not l.strip().startswith("--")).strip()
        if cleaned:
            statements.append(cleaned)
    return statements


def run_file(conn: sqlite3.Connection, name: str, target_table: str = "new_system_pay_run") -> list[pd.DataFrame]:
    sql_text = (SQL_DIR / name).read_text(encoding="utf-8")
    if target_table != "new_system_pay_run":
        sql_text = sql_text.replace("new_system_pay_run", target_table)
    return [pd.read_sql_query(s, conn) for s in split_sql_statements(sql_text)]


def execute_run(conn: sqlite3.Connection, target_table: str, label: str, export_csvs: bool = False) -> dict:
    df_dups, df_tax, df_missing, df_ghosts, df_nulls = run_file(conn, "02_data_integrity_checks.sql", target_table)
    df_meca, df_holidays, df_kiwisaver = run_file(conn, "03_compliance_and_meca_tests.sql", target_table)
    df_recon = run_file(conn, "05_multilabel_reconciliation.sql", target_table)[0]

    long_rows = []
    for code, (d_label, severity, impact_col, impact_basis, action) in DEFECTS.items():
        sub = df_recon[df_recon[f"flag_{code.lower().replace('-', '')}"] == 1].copy()
        if not sub.empty:
            sub["test_status"] = d_label
            sub["severity"] = severity
            sub["impact_basis"] = impact_basis
            sub["recommended_action"] = action
            sub["attributed_impact"] = sub[impact_col]
            long_rows.append(sub)
    df_long = pd.concat(long_rows, ignore_index=True) if long_rows else pd.DataFrame(
        columns=list(df_recon.columns) + ["severity", "impact_basis", "recommended_action", "attributed_impact"]
    )

    if export_csvs:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        df_recon.to_csv(REPORTS_DIR / "master_reconciliation_results.csv", index=False)
        df_recon[df_recon["test_status"] != "PASS"].to_csv(REPORTS_DIR / "flagged_payroll_exceptions.csv", index=False)
        df_long.to_csv(REPORTS_DIR / "defect_instances.csv", index=False)

    independent_sets = {
        "DEF-001": set(df_meca["employee_id"]),
        "DEF-002": set(df_holidays["employee_id"]),
        "DEF-003": set(df_tax["employee_id"]),
        "DEF-004": set(df_dups["employee_id"]),
        "DEF-005": set(df_kiwisaver["employee_id"]),
        "DEF-006": set(df_missing["employee_id"]),
    }

    total = len(df_recon)
    passed = int((df_recon["test_status"] == "PASS").sum())
    failed_emps = total - passed
    multi = int((df_recon["defect_count"] > 1).sum())
    conflicting_dups = int((df_dups["duplicate_type"] == "Conflicting Duplicate").sum()) if not df_dups.empty else 0

    print("=" * 78)
    print(f"NZ HEALTHCARE PAYROLL MIGRATION - {label}")
    print("=" * 78)
    print(f"Employees reconciled          : {total:,}")
    print(f"Passed (<= $0.05 tolerance)   : {passed:,} ({passed / total * 100:.2f}%)")
    print(f"Employees with >=1 defect     : {failed_emps:,}")
    print(f"Employees with >1 defect      : {multi:,}")
    print(f"Total defect instances        : {len(df_long):,}")
    print(f"Ghost / terminated in target  : {len(df_ghosts):,} | NULL field rows: {len(df_nulls):,} | Conflicting dups: {conflicting_dups:,}")
    print("-" * 78)
    print(f"{'Defect':<42}{'Recon IDs':>11}{'Rule IDs':>11}{'Set Match':>14}")

    all_sets_match = True
    for code, (d_label, *_rest) in DEFECTS.items():
        recon_ids = set(df_recon.loc[df_recon[f"flag_{code.lower().replace('-', '')}"] == 1, "employee_id"])
        ind_ids = independent_sets[code]
        matched = recon_ids == ind_ids
        if not matched:
            all_sets_match = False
        print(f"{d_label:<42}{len(recon_ids):>11}{len(ind_ids):>11}{'PASS' if matched else 'MISMATCH':>14}")
    print("=" * 78)

    return {
        "total": total,
        "passed": passed,
        "failed_emps": failed_emps,
        "multi": multi,
        "defect_instances": len(df_long),
        "ghosts": len(df_ghosts),
        "nulls": len(df_nulls),
        "conflicting_dups": conflicting_dups,
        "all_sets_match": all_sets_match,
    }


def run_validation_suite():
    with sqlite3.connect(DB_PATH) as conn:
        r1 = execute_run(conn, "new_system_pay_run", "RUN 01 (DEFECT IDENTIFICATION)", export_csvs=True)
        print()
        r2 = execute_run(conn, "new_system_pay_run_run02", "RUN 02 (POST-REMEDIATION REGRESSION)", export_csvs=False)

    ok = r1["all_sets_match"] and r2["all_sets_match"] and r2["failed_emps"] == 0 and r2["ghosts"] == 0 and r2["nulls"] == 0
    if not ok:
        print("VALIDATION GATE FAILED: Cross-check mismatch or Run 02 regression failure detected.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    run_validation_suite()