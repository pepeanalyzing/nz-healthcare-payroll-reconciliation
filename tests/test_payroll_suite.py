import sqlite3
from pathlib import Path
import sys
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import run_sql_tests as runner  # noqa: E402

DB_PATH = PROJECT_ROOT / "data" / "nz_payroll_migration.db"


@pytest.fixture()
def mem_conn():
    """Creates an isolated in-memory copy of the SQLite database for safe negative testing."""
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(":memory:")
    src.backup(dst)
    src.close()
    yield dst
    dst.close()


def test_py001_reproducible_roster_and_2026_kiwisaver_rules(mem_conn):
    emp = pd.read_sql_query("SELECT * FROM employee_master", mem_conn)
    assert len(emp) == 1550
    assert emp["employee_id"].is_unique
    assert (emp["kiwisaver_rate"] == 0.035).any(), "Default 3.5% KiwiSaver rate (1 Apr 2026) missing"
    assert (emp["kiwisaver_rate"] == 0.03).any(), "Temporary rate reduction (3%) missing"


def test_py002_no_terminated_staff_in_active_pay_runs(mem_conn):
    q = """
    SELECT COUNT(*) AS cnt
    FROM new_system_pay_run n
    JOIN employee_master e ON n.employee_id = e.employee_id
    WHERE e.status = 'Terminated'
    """
    assert pd.read_sql_query(q, mem_conn).iloc[0, 0] == 0


def test_py003_run01_detects_all_seeded_defects_and_overlaps(mem_conn):
    res = runner.execute_run(mem_conn, "new_system_pay_run", "TEST RUN 01", export_csvs=False)
    assert res["defect_instances"] == 137
    assert res["multi"] > 0
    assert res["all_sets_match"] is True


def test_py004_run01_employee_id_sets_match_exactly(mem_conn):
    df_dups, df_tax, df_missing, _, _ = runner.run_file(mem_conn, "02_data_integrity_checks.sql")
    df_meca, df_holidays, df_kiwisaver = runner.run_file(mem_conn, "03_compliance_and_meca_tests.sql")
    df_recon = runner.run_file(mem_conn, "05_multilabel_reconciliation.sql")[0]

    expected = {
        "flag_def001": set(df_meca["employee_id"]),
        "flag_def002": set(df_holidays["employee_id"]),
        "flag_def003": set(df_tax["employee_id"]),
        "flag_def004": set(df_dups["employee_id"]),
        "flag_def005": set(df_kiwisaver["employee_id"]),
        "flag_def006": set(df_missing["employee_id"]),
    }
    for col, ind_ids in expected.items():
        recon_ids = set(df_recon.loc[df_recon[col] == 1, "employee_id"])
        assert recon_ids == ind_ids, f"ID set mismatch on {col}"


def test_py005_negative_missing_target_employee_caught_as_def006(mem_conn):
    victim = pd.read_sql_query("SELECT employee_id FROM new_system_pay_run_run02 LIMIT 1", mem_conn).iloc[0, 0]
    mem_conn.execute("DELETE FROM new_system_pay_run_run02 WHERE employee_id = ?", (victim,))
    mem_conn.commit()

    _, _, df_missing, _, _ = runner.run_file(mem_conn, "02_data_integrity_checks.sql", "new_system_pay_run_run02")
    df_recon = runner.run_file(mem_conn, "05_multilabel_reconciliation.sql", "new_system_pay_run_run02")[0]

    assert set(df_missing["employee_id"]) == {victim}
    row = df_recon[df_recon["employee_id"] == victim].iloc[0]
    assert row["flag_def006"] == 1
    assert row["max_severity"] == "Critical"
    assert row["test_status"] == "FAIL: Missing in Target"


def test_py006_negative_ghost_and_terminated_target_records_caught(mem_conn):
    terminated_id = pd.read_sql_query(
        "SELECT employee_id FROM employee_master WHERE status = 'Terminated' LIMIT 1", mem_conn
    ).iloc[0, 0]
    mem_conn.execute(
        """INSERT INTO new_system_pay_run_run02
           VALUES (99991, 'HNZ-999999', '2026-11-15', 'M', 1000, 0, 0, 0, 1000, 175, 35, 790),
                  (99992, ?, '2026-11-15', 'M', 1000, 0, 0, 0, 1000, 175, 35, 790)""",
        (terminated_id,),
    )
    mem_conn.commit()

    _, _, _, df_ghosts, _ = runner.run_file(mem_conn, "02_data_integrity_checks.sql", "new_system_pay_run_run02")
    assert set(df_ghosts["employee_id"]) == {"HNZ-999999", terminated_id}


def test_py007_negative_conflicting_duplicate_distinguished_from_exact(mem_conn):
    sample = pd.read_sql_query("SELECT * FROM new_system_pay_run_run02 LIMIT 1", mem_conn).iloc[0]
    mem_conn.execute(
        """INSERT INTO new_system_pay_run_run02
           VALUES (99993, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            sample["employee_id"], sample["pay_period_end"], sample["tax_code"],
            sample["regular_pay"], sample["penal_and_ot_pay"], sample["allowance_pay"],
            sample["annual_leave_pay"], round(sample["gross_pay"] - 100.0, 2),
            sample["paye_tax"], sample["kiwisaver_employee"], round(sample["net_pay"] - 100.0, 2),
        ),
    )
    mem_conn.commit()

    df_dups, *_ = runner.run_file(mem_conn, "02_data_integrity_checks.sql", "new_system_pay_run_run02")
    assert len(df_dups) == 1
    assert df_dups.iloc[0]["duplicate_type"] == "Conflicting Duplicate"


def test_py008_negative_null_financial_value_flagged_as_failure(mem_conn):
    victim = pd.read_sql_query("SELECT employee_id FROM new_system_pay_run_run02 LIMIT 1", mem_conn).iloc[0, 0]
    mem_conn.execute("UPDATE new_system_pay_run_run02 SET kiwisaver_employee = NULL WHERE employee_id = ?", (victim,))
    mem_conn.commit()

    _, _, _, _, df_nulls = runner.run_file(mem_conn, "02_data_integrity_checks.sql", "new_system_pay_run_run02")
    df_recon = runner.run_file(mem_conn, "05_multilabel_reconciliation.sql", "new_system_pay_run_run02")[0]

    assert set(df_nulls["employee_id"]) == {victim}
    row = df_recon[df_recon["employee_id"] == victim].iloc[0]
    assert row["flag_null"] == 1
    assert row["test_status"] == "FAIL: NULL Financial Field"


def test_py009_run02_clean_regression_passes_100_percent(mem_conn):
    res = runner.execute_run(mem_conn, "new_system_pay_run_run02", "TEST RUN 02", export_csvs=False)
    assert res["total"] == res["passed"]
    assert res["failed_emps"] == 0
    assert res["defect_instances"] == 0
    assert res["ghosts"] == 0
    assert res["nulls"] == 0
    assert res["conflicting_dups"] == 0
    assert res["all_sets_match"] is True
