import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "nz_payroll_migration.db"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "01_schema.sql"

def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.executescript(schema_sql)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
        tables = [row[0] for row in cursor.fetchall()]

    print(f"Database initialized at: {DB_PATH}")
    print("Verified tables:", ", ".join(tables))

if __name__ == "__main__":
    initialize_database()