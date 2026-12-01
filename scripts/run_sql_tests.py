import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "nz_payroll_migration.db"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"


def split_sql_statements(sql_text: str) -> list[str]:
    statements = []
    for raw in sql_text.split(";"):
        cleaned = "\n".join(
            line for line in raw.splitlines() if not line.strip().startswith("--")
        ).strip()
        if cleaned:
            statements.append(cleaned)
    return statements


def run_validation_suite():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        # 1. Data Integrity Checks
        integrity_sql = split_sql_statements((SQL_DIR / "02_data_integrity_checks.sql").read_text(encoding="utf-8"))
        df_dups = pd.read_sql_query(integrity_sql[0], conn)
        df_tax = pd.read_sql_query(integrity_sql[1], conn)

        # 2. Compliance & MECA Checks
        compliance_sql = split_sql_statements((SQL_DIR / "03_compliance_and_meca_tests.sql").read_text(encoding="utf-8"))
        df_meca = pd.read_sql_query(compliance_sql[0], conn)
        df_holidays = pd.read_sql_query(compliance_sql[1], conn)

        # 3. Master Parallel Pay-Run Reconciliation
        recon_sql = split_sql_statements((SQL_DIR / "04_parallel_payrun_reconciliation.sql").read_text(encoding="utf-8"))
        df_recon = pd.read_sql_query(recon_sql[0], conn)

    # Save exported test results
    df_recon.to_csv(REPORTS_DIR / "master_reconciliation_results.csv", index=False)
    exceptions_df = df_recon[df_recon["test_status"] != "PASS"].copy()
    exceptions_df.to_csv(REPORTS_DIR / "flagged_payroll_exceptions.csv", index=False)

    total_tested = len(df_recon)
    total_passed = int((df_recon["test_status"] == "PASS").sum())
    total_failed = total_tested - total_passed
    pass_rate = (total_passed / total_tested) * 100

    print("\n" + "=" * 68)
    print("NZ HEALTHCARE PAYROLL MIGRATION - SQL VALIDATION SUMMARY")
    print("=" * 68)
    print(f"Total Employees Reconciled : {total_tested:,}")
    print(f"Passed (<=$0.05 tolerance)  : {total_passed:,} ({pass_rate:.2f}%)")
    print(f"Flagged Exceptions         : {total_failed:,}")
    print("-" * 68)
    print("Breakdown by Defect Category:")
    summary = (
        exceptions_df.groupby("test_status", as_index=False)
        .agg(
            affected_staff=("employee_id", "count"),
            gross_variance_sum=("gross_variance", "sum"),
            net_variance_sum=("net_variance", "sum"),
        )
        .sort_values("affected_staff", ascending=False)
    )
    for row in summary.itertuples():
        print(
            f"  - {row.test_status:<38} | Staff: {row.affected_staff:>3} | "
            f"Gross Var: ${row.gross_variance_sum:>10,.2f} | Net Var: ${row.net_variance_sum:>10,.2f}"
        )
    print("=" * 68)
    print(f"Exported full reconciliation to: {REPORTS_DIR / 'master_reconciliation_results.csv'}")
    print(f"Exported exception log to      : {REPORTS_DIR / 'flagged_payroll_exceptions.csv'}\n")


if __name__ == "__main__":
    run_validation_suite()