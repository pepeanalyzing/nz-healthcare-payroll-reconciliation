import json
from pathlib import Path
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
RECON_CSV = REPORTS_DIR / "master_reconciliation_results.csv"
DEFECT_INSTANCES_CSV = REPORTS_DIR / "defect_instances.csv"
EXCEL_OUT = REPORTS_DIR / "Payroll_Migration_Exception_Report.xlsx"
HTML_OUT = REPORTS_DIR / "Payroll_Signoff_Dashboard.html"

SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def build_excel_workbook(
    df_recon: pd.DataFrame,
    df_summary: pd.DataFrame,
    df_exceptions: pd.DataFrame,
    df_long: pd.DataFrame,
):
    with pd.ExcelWriter(EXCEL_OUT, engine="openpyxl") as writer:
        df_summary.to_excel(writer, sheet_name="Executive_Summary", index=False, startrow=4)
        df_exceptions.to_excel(writer, sheet_name="Flagged_Exceptions", index=False)
        df_long.to_excel(writer, sheet_name="Defect_Instances", index=False)
        df_recon.to_excel(writer, sheet_name="Full_PayRun_Reconciliation", index=False)

        wb = writer.book
        header_fill = PatternFill(start_color="111827", end_color="111827", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=10)
        title_font = Font(color="111827", bold=True, size=14)
        subtitle_font = Font(color="4B5563", italic=True, size=10)

        # Style Executive Summary Banner
        ws_exec = wb["Executive_Summary"]
        ws_exec["A1"] = "NZ HEALTHCARE PAYROLL MIGRATION — PARALLEL RUN RECONCILIATION (SYNTHETIC DATASET)"
        ws_exec["A1"].font = title_font
        ws_exec["A2"] = (
            f"Pay Period End: 2026-11-15 | Total Staff Reconciled: {len(df_recon):,} | "
            f"Pass Rate: {(df_recon['test_status'] == 'PASS').mean() * 100:.2f}% | "
            f"Affected Staff: {len(df_exceptions):,} ({len(df_long):,} Defect Instances)"
        )
        ws_exec["A2"].font = subtitle_font

        sheets = [
            ("Executive_Summary", 5),
            ("Flagged_Exceptions", 1),
            ("Defect_Instances", 1),
            ("Full_PayRun_Reconciliation", 1),
        ]
        currency_keywords = ["gross", "paye", "kiwisaver", "net", "variance", "exposure", "impact", "overpayment"]

        for sheet_name, start_r in sheets:
            ws = wb[sheet_name]
            ws.views.sheetView[0].showGridLines = True
            for cell in ws[start_r]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="left", vertical="center")

            # Format currency columns and auto-fit widths
            for col_idx, col_cells in enumerate(ws.iter_cols(min_row=start_r), start=1):
                col_letter = get_column_letter(col_idx)
                header_val = str(col_cells[0].value or "")
                max_len = len(header_val) + 4
                is_currency = any(k in header_val.lower() for k in currency_keywords)

                for cell in col_cells[1:]:
                    if is_currency and isinstance(cell.value, (int, float)):
                        cell.number_format = "$#,##0.00;($#,##0.00);\"-\""
                    max_len = max(max_len, len(str(cell.value or "")) + 3)

                ws.column_dimensions[col_letter].width = min(max_len, 42)


def build_html_dashboard(
    df_recon: pd.DataFrame,
    df_summary: pd.DataFrame,
    df_exceptions: pd.DataFrame,
    df_long: pd.DataFrame,
):
    total_staff = len(df_recon)
    passed_staff = int((df_recon["test_status"] == "PASS").sum())
    failed_staff = total_staff - passed_staff
    multi_defect_staff = int((df_recon["defect_count"] > 1).sum())
    total_defects = len(df_long)
    pass_rate = round((passed_staff / total_staff) * 100, 2)
    abs_gross_exposure = round(df_exceptions["gross_variance"].abs().sum(), 2)
    duplicate_exposure = round(df_exceptions["duplicate_overpayment"].sum(), 2)
    abs_net_exposure = round(df_exceptions["net_variance"].abs().sum(), 2)

    site_breakdown = (
        df_exceptions.groupby("hospital_site", as_index=False)
        .agg(exceptions=("employee_id", "count"), abs_net_var=("net_variance", lambda s: round(s.abs().sum(), 2)))
        .sort_values("exceptions", ascending=False)
    )

    summary_records = df_summary.to_dict(orient="records")
    site_records = site_breakdown.to_dict(orient="records")
    exception_records = df_long[
        [
            "employee_id",
            "full_name",
            "hospital_site",
            "agreement_type",
            "severity",
            "test_status",
            "impact_basis",
            "attributed_impact",
            "net_variance",
        ]
    ].to_dict(orient="records")

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NZ Healthcare Payroll Migration | UAT Sign-Off Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
  :root {{
    --bg: #f8f7f4;
    --card: #ffffff;
    --ink: #141414;
    --muted: #5c5c5c;
    --accent: #8c6d46;
    --border: #e5e2dc;
    --crit: #991b1b;
    --high: #b45309;
    --med: #1d4ed8;
    --low: #4b5563;
  }}
  html, *, *::before, *::after {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  body {{ margin: 0; background: var(--bg); color: var(--ink); padding: 32px; }}
  .container {{ max-width: 1240px; margin: 0 auto; }}
  header {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; border-bottom: 2px solid var(--ink); padding-bottom: 16px; margin-bottom: 24px; }}
  h1 {{ margin: 0; font-size: 24px; letter-spacing: -0.02em; }}
  .sub {{ color: var(--muted); font-size: 13px; margin-top: 4px; }}
  .badges {{ display: flex; gap: 8px; align-items: center; flex-shrink: 0; }}
  .badge {{ background: var(--ink); color: #fff; padding: 6px 12px; font-size: 12px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; }}
  .badge-outline {{ background: #fff; color: var(--muted); border: 1px solid var(--border); padding: 5px 10px; font-size: 11px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); padding: 20px; }}
  .kpi-label {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
  .kpi-val {{ font-size: 28px; font-weight: 700; margin-top: 8px; }}
  .kpi-note {{ font-size: 12px; color: var(--accent); margin-top: 4px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1.25fr 0.75fr; gap: 16px; margin-bottom: 24px; }}
  h2 {{ font-size: 15px; text-transform: uppercase; letter-spacing: 0.04em; margin: 0 0 14px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); }}
  th {{ background: #f2efe9; font-weight: 600; font-size: 12px; text-transform: uppercase; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .pill {{ padding: 3px 8px; font-size: 11px; font-weight: 600; border-radius: 3px; white-space: nowrap; }}
  .Critical {{ background: #fee2e2; color: var(--crit); }}
  .High {{ background: #fef3c7; color: var(--high); }}
  .Medium {{ background: #dbeafe; color: var(--med); }}
  .Low {{ background: #f3f4f6; color: var(--low); }}
  .controls {{ display: flex; gap: 12px; margin-bottom: 12px; }}
  select, input {{ padding: 8px 10px; border: 1px solid var(--border); background: #fff; font-size: 13px; }}
  input {{ min-width: 280px; }}
  .footnote {{ font-size: 11px; color: var(--muted); margin-top: 10px; line-height: 1.4; }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>NZ Healthcare Payroll Migration — Parallel Pay-Run Reconciliation</h1>
      <div class="sub">Cycle End: 2026-11-15 • Scope: 8 Hospital Sites • MECA & IEA Agreements • Holidays Act 2003 • Synthetic Dataset</div>
    </div>
    <div class="badges">
      <div class="badge-outline">Synthetic Dataset</div>
      <div class="badge">UAT Status: Conditional Hold ({failed_staff} Employees / {total_defects} Defects)</div>
    </div>
  </header>

  <div class="kpis">
    <div class="card">
      <div class="kpi-label">Employees Reconciled</div>
      <div class="kpi-val">{total_staff:,}</div>
      <div class="kpi-note">100% of active fortnightly roster</div>
    </div>
    <div class="card">
      <div class="kpi-label">Parallel Run Pass Rate</div>
      <div class="kpi-val">{pass_rate}%</div>
      <div class="kpi-note">{passed_staff:,} passed within ±$0.05 tolerance</div>
    </div>
    <div class="card">
      <div class="kpi-label">Absolute Gross Exposure</div>
      <div class="kpi-val">${abs_gross_exposure:,.2f}</div>
      <div class="kpi-note">Includes ${duplicate_exposure:,.2f} ETL duplicate run</div>
    </div>
    <div class="card">
      <div class="kpi-label">Absolute Net Variance</div>
      <div class="kpi-val">${abs_net_exposure:,.2f}</div>
      <div class="kpi-note">{failed_staff} staff queued ({multi_defect_staff} with >1 defect)</div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>Defect Root-Cause Breakdown & Remediation Plan</h2>
      <table>
        <thead>
          <tr>
            <th>Defect Category</th>
            <th>Severity</th>
            <th>Basis</th>
            <th class="num">Staff</th>
            <th class="num">Attributed Impact</th>
            <th>Recommended Fix</th>
          </tr>
        </thead>
        <tbody id="summary-body"></tbody>
      </table>
      <div class="footnote">
        Multi-label reconciliation: {multi_defect_staff} staff are affected by multiple defects, so staff counts sum to {total_defects} defect instances across {failed_staff} unique employees. Attributed Impact reflects each defect's specific line-item variance (Gross, PAYE, or Deduction) rather than employee net variance.
      </div>
    </div>
    <div class="card">
      <h2>Affected Staff by Hospital Site</h2>
      <canvas id="siteChart" height="220"></canvas>
    </div>
  </div>

  <div class="card">
    <h2>Employee-Level Defect Audit Log</h2>
    <div class="controls">
      <select id="defectFilter">
        <option value="ALL">All Defect Categories ({total_defects})</option>
      </select>
      <input type="text" id="searchInput" placeholder="Search Employee ID, Name, or Hospital..." />
    </div>
    <table>
      <thead>
        <tr>
          <th>Employee ID</th>
          <th>Full Name</th>
          <th>Hospital Site</th>
          <th>Agreement</th>
          <th>Severity</th>
          <th>Defect Category</th>
          <th>Basis</th>
          <th class="num">Attributed Impact</th>
          <th class="num">Employee Net Var</th>
        </tr>
      </thead>
      <tbody id="exception-body"></tbody>
    </table>
  </div>
</div>

<script>
const summaryData = {json.dumps(summary_records)};
const siteData = {json.dumps(site_records)};
const exceptionData = {json.dumps(exception_records)};

const fmt = v => {{
  const abs = Math.abs(v).toLocaleString('en-NZ', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
  return v < 0 ? '-$' + abs : '$' + abs;
}};

const sumBody = document.getElementById('summary-body');
const filterSelect = document.getElementById('defectFilter');
summaryData.forEach(r => {{
  sumBody.innerHTML += `<tr>
    <td><strong>${{r.defect_category}}</strong></td>
    <td><span class="pill ${{r.severity}}">${{r.severity}}</span></td>
    <td>${{r.impact_basis}}</td>
    <td class="num">${{r.affected_staff}}</td>
    <td class="num">${{fmt(r.attributed_impact)}}</td>
    <td>${{r.recommended_action}}</td>
  </tr>`;
  const opt = document.createElement('option');
  opt.value = r.defect_category;
  opt.textContent = `${{r.defect_category}} (${{r.affected_staff}})`;
  filterSelect.appendChild(opt);
}});

new Chart(document.getElementById('siteChart'), {{
  type: 'bar',
  data: {{
    labels: siteData.map(d => d.hospital_site.replace(' Hospital', '')),
    datasets: [{{ label: 'Affected Staff', data: siteData.map(d => d.exceptions), backgroundColor: '#141414' }}]
  }},
  options: {{ responsive: true, plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true }} }} }}
}});

function renderExceptions() {{
  const cat = filterSelect.value;
  const q = document.getElementById('searchInput').value.toLowerCase();
  const filtered = exceptionData.filter(r =>
    (cat === 'ALL' || r.test_status === cat) &&
    (r.employee_id.toLowerCase().includes(q) || r.full_name.toLowerCase().includes(q) || r.hospital_site.toLowerCase().includes(q))
  );
  const tbody = document.getElementById('exception-body');
  tbody.innerHTML = filtered.map(r => `<tr>
    <td><strong>${{r.employee_id}}</strong></td>
    <td>${{r.full_name}}</td>
    <td>${{r.hospital_site}}</td>
    <td>${{r.agreement_type}}</td>
    <td><span class="pill ${{r.severity}}">${{r.severity}}</span></td>
    <td>${{r.test_status}}</td>
    <td>${{r.impact_basis}}</td>
    <td class="num">${{fmt(r.attributed_impact)}}</td>
    <td class="num">${{fmt(r.net_variance)}}</td>
  </tr>`).join('');
}}

filterSelect.addEventListener('change', renderExceptions);
document.getElementById('searchInput').addEventListener('input', renderExceptions);
renderExceptions();
</script>
</body>
</html>"""

    HTML_OUT.write_text(html_content, encoding="utf-8")


def main():
    df_recon = pd.read_csv(RECON_CSV)
    df_exceptions = df_recon[df_recon["test_status"] != "PASS"].copy()
    df_long = pd.read_csv(DEFECT_INSTANCES_CSV)

    df_summary = (
        df_long.groupby(["test_status", "severity", "impact_basis", "recommended_action"], as_index=False)
        .agg(
            affected_staff=("employee_id", "count"),
            attributed_impact=("attributed_impact", "sum"),
        )
        .rename(columns={"test_status": "defect_category"})
    )
    df_summary["attributed_impact"] = df_summary["attributed_impact"].round(2)
    df_summary["_sev_rank"] = df_summary["severity"].map(lambda s: SEVERITY_ORDER.get(s, 99))
    df_summary = (
        df_summary.sort_values(["_sev_rank", "affected_staff"], ascending=[True, False])
        .drop(columns=["_sev_rank"])
        .reset_index(drop=True)
    )

    build_excel_workbook(df_recon, df_summary, df_exceptions, df_long)
    build_html_dashboard(df_recon, df_summary, df_exceptions, df_long)

    print("Stage 4 Deliverables Generated Successfully:")
    print(f"  1. Excel Exception Workbook : {EXCEL_OUT}")
    print(f"  2. Interactive HTML Report  : {HTML_OUT}")


if __name__ == "__main__":
    main()