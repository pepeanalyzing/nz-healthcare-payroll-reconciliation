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


def build_excel_workbook(df_recon, df_summary, df_exceptions, df_long):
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
        ws_exec = wb["Executive_Summary"]
        ws_exec["A1"] = "NZ HEALTHCARE PAYROLL MIGRATION — PARALLEL RUN RECONCILIATION (SYNTHETIC DATASET)"
        ws_exec["A1"].font = title_font
        ws_exec["A2"] = f"Pay Period End: 2026-11-15 | Total Staff Reconciled: {len(df_recon):,} | Pass Rate: {(df_recon['test_status'] == 'PASS').mean() * 100:.2f}% | Affected Staff: {len(df_exceptions):,} ({len(df_long):,} Defect Instances)"
        ws_exec["A2"].font = subtitle_font
        for sheet_name, start_r in [("Executive_Summary", 5), ("Flagged_Exceptions", 1), ("Defect_Instances", 1), ("Full_PayRun_Reconciliation", 1)]:
            ws = wb[sheet_name]
            ws.freeze_panes = ws[start_r]
            ws.auto_filter.ref = ws.dimensions
            ws.views.sheetView[0].showGridLines = True
            for cell in ws[start_r]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="left", vertical="center")
            for col_idx, col_cells in enumerate(ws.iter_cols(min_row=start_r, max_row=min(start_r + 500, ws.max_row)), start=1):
                col_letter = get_column_letter(col_idx)
                header_val = str(col_cells[0].value or "")
                max_len = len(header_val) + 4
                is_currency = any(k in header_val.lower() for k in ["gross", "paye", "kiwisaver", "net", "variance", "impact", "overpayment"])
                for cell in col_cells[1:]:
                    if is_currency and isinstance(cell.value, (int, float)):
                        cell.number_format = '$#,##0.00;($#,##0.00);"-"'
                    max_len = max(max_len, len(str(cell.value or "")) + 3)
                ws.column_dimensions[col_letter].width = min(max_len, 42)


def build_html_dashboard(df_recon, df_summary, df_exceptions, df_long):
    total_staff = len(df_recon)
    passed_staff = int((df_recon["test_status"] == "PASS").sum())
    failed_staff = total_staff - passed_staff
    multi_defect_staff = int((df_recon["defect_count"] > 1).sum())
    total_defects = len(df_long)
    pass_rate = round(passed_staff / total_staff * 100, 2) if total_staff else 0.0
    abs_gross_exposure = round(df_exceptions["gross_variance"].abs().sum(), 2)
    duplicate_exposure = round(df_exceptions["duplicate_overpayment"].sum(), 2)
    abs_net_exposure = round(df_exceptions["net_variance"].abs().sum(), 2)
    site_breakdown = df_exceptions.groupby("hospital_site", as_index=False).agg(exceptions=("employee_id", "count"), abs_net_var=("net_variance", lambda s: round(s.abs().sum(), 2))).sort_values("exceptions", ascending=False)
    summary_records = df_summary.to_dict(orient="records")
    site_records = site_breakdown.to_dict(orient="records")
    exception_records = df_long[["employee_id", "full_name", "hospital_site", "agreement_type", "severity", "test_status", "impact_basis", "attributed_impact", "net_variance"]].to_dict(orient="records")
    html_content = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NZ Healthcare Payroll Migration | UAT Sign-Off Dashboard</title>
<style>:root{{--bg:#f8f7f4;--card:#fff;--ink:#141414;--muted:#5c5c5c;--accent:#8c6d46;--border:#e5e2dc}}*{{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}body{{margin:0;background:var(--bg);color:var(--ink);padding:32px}}.container{{max-width:1240px;margin:auto}}header{{display:flex;justify-content:space-between;border-bottom:2px solid var(--ink);padding-bottom:16px;margin-bottom:24px}}h1{{font-size:24px;margin:0}}.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:24px}}.card{{background:var(--card);border:1px solid var(--border);padding:20px}}.kpi-val{{font-size:28px;font-weight:700;margin-top:8px}}.grid-2{{display:grid;grid-template-columns:1.25fr .75fr;gap:16px;margin-bottom:24px}}table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{text-align:left;padding:10px 12px;border-bottom:1px solid var(--border)}}th{{background:#f2efe9}}.num{{text-align:right;font-variant-numeric:tabular-nums}}.controls{{display:flex;gap:12px;margin-bottom:12px}}select,input{{padding:8px;border:1px solid var(--border)}}input{{min-width:280px}}.pager{{display:flex;justify-content:flex-end;gap:8px;margin-top:10px}}.pill{{padding:3px 8px;font-size:11px;font-weight:600}}.Critical{{background:#fee2e2;color:#991b1b}}.High{{background:#fef3c7;color:#b45309}}.Medium{{background:#dbeafe;color:#1d4ed8}}.Low{{background:#f3f4f6;color:#4b5563}}</style></head><body><div class="container">
<header><div><h1>NZ Healthcare Payroll Migration — Parallel Pay-Run Reconciliation</h1><p>Cycle End: 2026-11-15 • Synthetic Dataset</p></div><strong>UAT Status: Conditional Hold ({failed_staff} Employees / {total_defects} Defects)</strong></header>
<div class="kpis"><div class="card"><small>Employees Reconciled</small><div class="kpi-val">{total_staff:,}</div></div><div class="card"><small>Parallel Run Pass Rate</small><div class="kpi-val">{pass_rate}%</div></div><div class="card"><small>Absolute Gross Exposure</small><div class="kpi-val">${abs_gross_exposure:,.2f}</div></div><div class="card"><small>Absolute Net Variance</small><div class="kpi-val">${abs_net_exposure:,.2f}</div></div></div>
<div class="grid-2"><div class="card"><h2>Defect Root-Cause Breakdown</h2><table><thead><tr><th>Defect</th><th>Severity</th><th>Staff</th><th>Impact</th><th>Recommended Fix</th></tr></thead><tbody id="summary-body"></tbody></table></div><div class="card"><h2>Affected Staff by Hospital Site</h2><table><thead><tr><th>Hospital</th><th>Exceptions</th><th>Net Variance</th></tr></thead><tbody>{''.join(f'<tr><td>{r["hospital_site"]}</td><td class="num">{r["exceptions"]}</td><td class="num">${r["abs_net_var"]:,.2f}</td></tr>' for r in site_records)}</tbody></table></div></div>
<div class="card"><h2>Employee-Level Defect Audit Log</h2><div class="controls"><select id="defectFilter"><option value="ALL">All Defect Categories ({total_defects})</option></select><input id="searchInput" placeholder="Search Employee ID, Name, or Hospital..."></div><table><thead><tr><th>Employee ID</th><th>Full Name</th><th>Hospital</th><th>Agreement</th><th>Severity</th><th>Defect</th><th>Impact</th><th class="num">Net Var</th></tr></thead><tbody id="exception-body"></tbody></table><div class="pager"><button id="prevPage">Previous</button><span id="pageInfo"></span><button id="nextPage">Next</button></div></div>
</div><script>
const summaryData={json.dumps(summary_records)};const exceptionData={json.dumps(exception_records)};const pageSize=50;let page=0;
const fmt=v=>{{const a=Math.abs(v).toLocaleString('en-NZ',{{minimumFractionDigits:2,maximumFractionDigits:2}});return v<0?'-$'+a:'$'+a}};
summaryData.forEach(r=>{{document.getElementById('summary-body').innerHTML+=`<tr><td><strong>${{r.defect_category}}</strong></td><td><span class="pill ${{r.severity}}">${{r.severity}}</span></td><td>${{r.affected_staff}}</td><td>${{fmt(r.attributed_impact)}}</td><td>${{r.recommended_action}}</td></tr>`;const o=document.createElement('option');o.value=r.defect_category;o.textContent=`${{r.defect_category}} (${{r.affected_staff}})`;document.getElementById('defectFilter').appendChild(o)}});
function renderExceptions(){{const cat=document.getElementById('defectFilter').value;const q=document.getElementById('searchInput').value.toLowerCase();const filtered=exceptionData.filter(r=>(cat==='ALL'||r.test_status===cat)&&(r.employee_id.toLowerCase().includes(q)||r.full_name.toLowerCase().includes(q)||r.hospital_site.toLowerCase().includes(q)));const pages=Math.max(1,Math.ceil(filtered.length/pageSize));page=Math.min(page,pages-1);const rows=filtered.slice(page*pageSize,(page+1)*pageSize);document.getElementById('exception-body').innerHTML=rows.map(r=>`<tr><td><strong>${{r.employee_id}}</strong></td><td>${{r.full_name}}</td><td>${{r.hospital_site}}</td><td>${{r.agreement_type}}</td><td><span class="pill ${{r.severity}}">${{r.severity}}</span></td><td>${{r.test_status}}</td><td>${{fmt(r.attributed_impact)}}</td><td class="num">${{fmt(r.net_variance)}}</td></tr>`).join('');document.getElementById('pageInfo').textContent=`Page ${{page+1}} of ${{pages}} (${{filtered.length}} rows)`}}
document.getElementById('defectFilter').addEventListener('change',()=>{{page=0;renderExceptions()}});document.getElementById('searchInput').addEventListener('input',()=>{{page=0;renderExceptions()}});document.getElementById('prevPage').addEventListener('click',()=>{{page=Math.max(0,page-1);renderExceptions()}});document.getElementById('nextPage').addEventListener('click',()=>{{page++;renderExceptions()}});renderExceptions();
</script></body></html>"""
    HTML_OUT.write_text(html_content, encoding="utf-8")


def main():
    df_recon = pd.read_csv(RECON_CSV)
    df_exceptions = df_recon.loc[df_recon["test_status"] != "PASS"]
    df_long = pd.read_csv(DEFECT_INSTANCES_CSV)
    df_summary = df_long.groupby(["test_status", "severity", "impact_basis", "recommended_action"], as_index=False).agg(affected_staff=("employee_id", "count"), attributed_impact=("attributed_impact", "sum"))
    df_summary = df_summary.rename(columns={"test_status": "defect_category"})
    df_summary["attributed_impact"] = df_summary["attributed_impact"].round(2)
    df_summary["_sev_rank"] = df_summary["severity"].map(SEVERITY_ORDER)
    df_summary = df_summary.sort_values(["_sev_rank", "affected_staff"], ascending=[True, False]).drop(columns="_sev_rank")
    build_excel_workbook(df_recon, df_summary, df_exceptions, df_long)
    build_html_dashboard(df_recon, df_summary, df_exceptions, df_long)
    print("Stage 4 Deliverables Generated Successfully")


if __name__ == "__main__":
    main()
