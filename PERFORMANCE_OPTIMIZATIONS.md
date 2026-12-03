# Performance Optimizations

This branch includes the full optimization plan:

- Vectorized pandas payroll calculations
- Chunked CSV/SQLite writes
- SQLite reconciliation indexes
- Bounded Excel formatting and filtering
- Paginated, CDN-free HTML exception reporting

Run the normal workflow:

```bash
python scripts/generate_payroll_data.py
python scripts/run_sql_tests.py
python scripts/build_reports.py
```
