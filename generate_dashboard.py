"""
Generates a self-contained HTML Management Information (MI) Dashboard
for the Head of Financial Operations (output/migration_mi_dashboard.html).
No external server or CDN dependencies required.
"""

from __future__ import annotations

import html
from pathlib import Path
import pandas as pd

DATA_DIR = Path("data")
OUTPUT_DIR = Path("output")
DASHBOARD_FILE = OUTPUT_DIR / "migration_mi_dashboard.html"


def fmt_gbp(val: float) -> str:
    return f"£{val:,.2f}"


def main() -> None:
    # Load data & recon outputs
    internal_depot = pd.read_csv(DATA_DIR / "internal_depot.csv")
    legacy_mt535 = pd.read_csv(DATA_DIR / "legacy_custodian_mt535.csv")
    new_mt535 = pd.read_csv(DATA_DIR / "new_custodian_mt535.csv")
    market_prices = pd.read_csv(DATA_DIR / "market_prices_t1.csv")

    icrc_df = pd.read_csv(OUTPUT_DIR / "icrc_report.csv")
    break_log_df = pd.read_csv(OUTPUT_DIR / "single_migration_break_log.csv")
    shortfall_df = pd.read_csv(OUTPUT_DIR / "shortfall_funding_t0.csv")

    as_of_date = str(internal_depot["as_of_date"].iloc[0])

    # Valuation map (T-1 close * FX to GBP)
    price_map = market_prices.set_index("isin")[["close_price_t1", "fx_to_gbp"]].to_dict("index")

    def val_gbp(df: pd.DataFrame, unit_col: str) -> float:
        total = 0.0
        for _, r in df.iterrows():
            p = price_map.get(r["isin"])
            if p:
                total += float(r[unit_col]) * float(p["close_price_t1"]) * float(p["fx_to_gbp"])
        return round(total, 2)

    # KPI Calculations
    total_assets_gbp = val_gbp(internal_depot, "depot_units")

    new_sec = new_mt535[new_mt535["record_type"] == "SECURITY"]
    legacy_sec = legacy_mt535[legacy_mt535["record_type"] == "SECURITY"]
    legacy_tails = legacy_mt535[legacy_mt535["record_type"] == "RESIDUAL_CASH_TAIL"]

    migrated_assets_gbp = val_gbp(new_sec, "units")
    pct_value_migrated = (migrated_assets_gbp / total_assets_gbp * 100.0) if total_assets_gbp > 0 else 0.0
    total_instruments = len(internal_depot)
    migrated_instruments = len(new_sec)
    pct_pos_migrated = (migrated_instruments / total_instruments * 100.0) if total_instruments > 0 else 0.0

    icrc_breaks = icrc_df[icrc_df["status"] == "BREAK"]
    icrc_break_count = len(icrc_breaks)
    ext_break_count = len(break_log_df)
    shortfall_count = len(shortfall_df)
    total_shortfall_gbp = float(shortfall_df["funding_required_gbp"].sum()) if not shortfall_df.empty else 0.0

    # Decommission Readiness Gates (Go / No-Go)
    gates = [
        ("Zero ICRC Internal Record Breaks (CASS 6.6.11R)", icrc_break_count == 0, f"{icrc_break_count} open break(s)"),
        ("Zero Unexplained Shortfalls (CASS 6.6.54R)", shortfall_count == 0, f"{shortfall_count} shortfall(s) / {fmt_gbp(total_shortfall_gbp)}"),
        ("Zero Securities Remaining at Legacy Custodian", len(legacy_sec) == 0, f"{len(legacy_sec)} instrument(s) still at Legacy"),
        ("Zero Residual Cash / Income Tails at Legacy", len(legacy_tails) == 0, f"{len(legacy_tails)} residual cash tail(s)"),
    ]
    is_go = all(passed for _, passed, _ in gates)
    readiness_label = "GO FOR DECOMMISSION" if is_go else "NO-GO (BLOCKED)"
    readiness_class = "badge-go" if is_go else "badge-nogo"

    # Owner breakdown summary
    owners = ["Broker", "Operations", "Finance Systems"]
    owner_cards_html = ""
    for owner in owners:
        sub = break_log_df[break_log_df["owner"] == owner]
        cnt = len(sub)
        max_age = int(sub["age_days"].max()) if not sub.empty else 0
        perm_fix = int(sub["permanent_fix_required"].sum()) if not sub.empty else 0
        owner_cards_html += f"""
        <div class="owner-card">
            <div class="owner-name">{html.escape(owner)}</div>
            <div class="owner-stats">
                <span><strong>{cnt}</strong> breaks</span>
                <span>Max age: <strong>{max_age}d</strong></span>
                <span>Perm fix: <strong>{perm_fix}</strong></span>
            </div>
        </div>
        """

    # Gates HTML
    gates_html = ""
    for title, passed, detail in gates:
        icon = "PASS" if passed else "FAIL"
        cls = "gate-pass" if passed else "gate-fail"
        gates_html += f"""
        <div class="gate-row">
            <span class="gate-pill {cls}">{icon}</span>
            <span class="gate-title">{html.escape(title)}</span>
            <span class="gate-detail">{html.escape(detail)}</span>
        </div>
        """

    # Shortfall T+0 Table Rows
    shortfall_rows_html = ""
    if shortfall_df.empty:
        shortfall_rows_html = '<tr><td colspan="7" class="muted">No T+0 firm cash funding required today.</td></tr>'
    else:
        for _, r in shortfall_df.iterrows():
            shortfall_rows_html += f"""
            <tr>
                <td><strong>{html.escape(str(r['break_id']))}</strong></td>
                <td>{html.escape(str(r['ticker']))} <span class="muted">({html.escape(str(r['isin']))})</span></td>
                <td>{html.escape(str(r['market']))}</td>
                <td class="num">-{float(r['shortfall_units']):,.0f}</td>
                <td class="num">{float(r['close_price_t1']):,.2f} {html.escape(str(r['currency']))}</td>
                <td class="num"><strong>{fmt_gbp(float(r['funding_required_gbp']))}</strong></td>
                <td><span class="pill pill-red">{html.escape(str(r['funding_deadline']))}</span></td>
            </tr>
            """

    # ICRC Break Banner
    icrc_html = ""
    if icrc_breaks.empty:
        icrc_html = '<div class="icrc-box icrc-ok"><strong>ICRC (CASS 6.6.11R): PASS</strong> - Client ledger reconciles 100% to internal omnibus depot.</div>'
    else:
        items = "".join(
            f"<li><strong>{html.escape(str(r['ticker']))} ({html.escape(str(r['isin']))})</strong>: "
            f"Client Total = {float(r['client_total_units']):,.0f}, Internal Depot = {float(r['depot_units']):,.0f}, "
            f"Variance = <strong>{float(r['variance_units']):+,.0f} units</strong> (Owner: Finance Systems)</li>"
            for _, r in icrc_breaks.iterrows()
        )
        icrc_html = f"""
        <div class="icrc-box icrc-fail">
            <strong>ICRC ALERT (CASS 6.6.11R / 6.6.14R): {icrc_break_count} Internal Record Break Detected</strong>
            <ul>{items}</ul>
        </div>
        """

    # Break Log Table Rows
    cat_styles = {
        "UNEXPLAINED_SHORTFALL": "pill-red",
        "SSI_PSET_ERROR": "pill-amber",
        "CA_ISIN_MISMATCH": "pill-purple",
        "FOP_IN_TRANSIT": "pill-blue",
        "RESIDUAL_INCOME": "pill-gray",
    }

    break_rows_html = ""
    for _, r in break_log_df.sort_values(["age_days", "break_id"], ascending=[False, True]).iterrows():
        cat = str(r["category"])
        pill_cls = cat_styles.get(cat, "pill-gray")
        perm_txt = "Yes" if bool(r["permanent_fix_required"]) else "No"
        age = int(r["age_days"])
        age_cls = "age-high" if age >= 5 else ("age-med" if age >= 3 else "age-low")

        break_rows_html += f"""
        <tr data-owner="{html.escape(str(r['owner']))}" data-category="{html.escape(cat)}">
            <td><strong>{html.escape(str(r['break_id']))}</strong></td>
            <td>{html.escape(str(r['ticker']))}<br><span class="muted small">{html.escape(str(r['isin']))}</span></td>
            <td><span class="pill {pill_cls}">{html.escape(cat)}</span></td>
            <td class="num">{float(r['unit_diff']):+,.0f}</td>
            <td class="num">{fmt_gbp(float(r['gbp_exposure']))}</td>
            <td class="num"><span class="age-badge {age_cls}">{age}d</span></td>
            <td>{html.escape(str(r['owner']))}</td>
            <td>{perm_txt}</td>
            <td><span class="status-text">{html.escape(str(r['status']))}</span></td>
            <td class="small">{html.escape(str(r['details']))}</td>
        </tr>
        """

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CASS 6 Custody Migration MI Dashboard</title>
<style>
    :root {{
        --bg: #f4f6f9;
        --card: #ffffff;
        --text: #1e293b;
        --muted: #64748b;
        --border: #e2e8f0;
        --navy: #0f172a;
        --red: #dc2626;
        --red-bg: #fef2f2;
        --amber: #d97706;
        --amber-bg: #fffbeb;
        --green: #16a34a;
        --green-bg: #f0fdf4;
        --blue: #2563eb;
        --blue-bg: #eff6ff;
        --purple: #7c3aed;
        --purple-bg: #f5f3ff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
        margin: 0;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        background: var(--bg);
        color: var(--text);
        line-height: 1.45;
    }}
    .container {{ max-width: 1320px; margin: 0 auto; padding: 24px; }}
    header {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 16px;
        background: var(--navy);
        color: #fff;
        padding: 20px 28px;
        border-radius: 10px;
        margin-bottom: 20px;
    }}
    header h1 {{ margin: 0; font-size: 20px; font-weight: 600; }}
    header .sub {{ color: #94a3b8; font-size: 13px; margin-top: 4px; }}
    .badge-go, .badge-nogo {{
        padding: 8px 16px;
        border-radius: 6px;
        font-weight: 700;
        font-size: 13px;
        letter-spacing: 0.4px;
    }}
    .badge-go {{ background: var(--green); color: #fff; }}
    .badge-nogo {{ background: var(--red); color: #fff; }}

    .kpi-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
        gap: 16px;
        margin-bottom: 20px;
    }}
    .kpi-card {{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 18px 20px;
    }}
    .kpi-label {{ font-size: 12px; text-transform: uppercase; color: var(--muted); font-weight: 600; letter-spacing: 0.4px; }}
    .kpi-value {{ font-size: 26px; font-weight: 700; margin: 6px 0 4px; color: var(--navy); }}
    .kpi-value.danger {{ color: var(--red); }}
    .kpi-sub {{ font-size: 12px; color: var(--muted); }}

    .icrc-box {{
        padding: 14px 18px;
        border-radius: 8px;
        margin-bottom: 20px;
        font-size: 13px;
    }}
    .icrc-fail {{ background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }}
    .icrc-ok {{ background: var(--green-bg); border: 1px solid #bbf7d0; color: #166534; }}
    .icrc-box ul {{ margin: 6px 0 0 18px; padding: 0; }}

    .two-col {{
        display: grid;
        grid-template-columns: 1fr 1.2fr;
        gap: 20px;
        margin-bottom: 20px;
    }}
    @media (max-width: 960px) {{ .two-col {{ grid-template-columns: 1fr; }} }}

    .panel {{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 20px;
        margin-bottom: 20px;
    }}
    .panel h2 {{
        margin: 0 0 14px;
        font-size: 15px;
        font-weight: 600;
        color: var(--navy);
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}

    .gate-row {{
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 9px 0;
        border-bottom: 1px solid var(--border);
        font-size: 13px;
    }}
    .gate-row:last-child {{ border-bottom: none; }}
    .gate-pill {{
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 4px;
        min-width: 46px;
        text-align: center;
    }}
    .gate-pass {{ background: var(--green-bg); color: var(--green); border: 1px solid #bbf7d0; }}
    .gate-fail {{ background: var(--red-bg); color: var(--red); border: 1px solid #fecaca; }}
    .gate-title {{ flex: 1; font-weight: 500; }}
    .gate-detail {{ color: var(--muted); font-size: 12px; }}

    .owner-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 12px;
        margin-bottom: 16px;
    }}
    .owner-card {{
        background: #f8fafc;
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 12px 14px;
    }}
    .owner-name {{ font-weight: 600; font-size: 13px; color: var(--navy); margin-bottom: 6px; }}
    .owner-stats {{ display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); }}

    .filters {{
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        margin-bottom: 14px;
    }}
    .filters select {{
        padding: 6px 10px;
        border: 1px solid var(--border);
        border-radius: 6px;
        font-size: 13px;
        background: #fff;
        color: var(--text);
    }}

    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th {{
        text-align: left;
        padding: 10px 8px;
        border-bottom: 2px solid var(--border);
        font-size: 11px;
        text-transform: uppercase;
        color: var(--muted);
        letter-spacing: 0.3px;
    }}
    td {{ padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }}
    tr:hover td {{ background: #f8fafc; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .muted {{ color: var(--muted); }}
    .small {{ font-size: 12px; }}

    .pill {{
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 11px;
        font-weight: 600;
        white-space: nowrap;
    }}
    .pill-red {{ background: var(--red-bg); color: var(--red); }}
    .pill-amber {{ background: var(--amber-bg); color: var(--amber); }}
    .pill-blue {{ background: var(--blue-bg); color: var(--blue); }}
    .pill-purple {{ background: var(--purple-bg); color: var(--purple); }}
    .pill-gray {{ background: #f1f5f9; color: #475569; }}

    .age-badge {{
        display: inline-block;
        padding: 2px 7px;
        border-radius: 10px;
        font-size: 11px;
        font-weight: 600;
    }}
    .age-high {{ background: var(--red-bg); color: var(--red); }}
    .age-med {{ background: var(--amber-bg); color: var(--amber); }}
    .age-low {{ background: #f1f5f9; color: #475569; }}
    .status-text {{ font-size: 11px; font-weight: 600; color: var(--navy); }}

    footer {{ text-align: center; font-size: 12px; color: var(--muted); margin-top: 12px; }}
</style>
</head>
<body>
<div class="container">
    <header>
        <div>
            <h1>Custody Migration MI Dashboard (FCA CASS 6)</h1>
            <div class="sub">Omnibus Share Dealing Model | Dual Reconciliation Pack | As of: {html.escape(as_of_date)}</div>
        </div>
        <div class="{readiness_class}">Legacy Decommission: {readiness_label}</div>
    </header>

    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Total Assets in Migration</div>
            <div class="kpi-value">{fmt_gbp(total_assets_gbp)}</div>
            <div class="kpi-sub">{total_instruments} instruments across UK, US, EU</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Positions Migrated</div>
            <div class="kpi-value">{pct_pos_migrated:.1f}%</div>
            <div class="kpi-sub">{migrated_instruments} / {total_instruments} instruments ({pct_value_migrated:.1f}% by GBP value)</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Open Migration Breaks</div>
            <div class="kpi-value">{ext_break_count}</div>
            <div class="kpi-sub">+ {icrc_break_count} internal ICRC break(s)</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">T+0 Shortfall Funding (CASS 6.6.54R)</div>
            <div class="kpi-value danger">{fmt_gbp(total_shortfall_gbp)}</div>
            <div class="kpi-sub">{shortfall_count} unexplained shortfall(s) requiring firm cash today</div>
        </div>
    </div>

    {icrc_html}

    <div class="two-col">
        <div class="panel" style="margin-bottom:0;">
            <h2>Legacy Custodian Decommission Gates</h2>
            {gates_html}
        </div>
        <div class="panel" style="margin-bottom:0;">
            <h2>CASS 6.6.54R Shortfall Funding Instruction (T+0)</h2>
            <table>
                <thead>
                    <tr>
                        <th>Break ID</th>
                        <th>Instrument</th>
                        <th>Mkt</th>
                        <th class="num">Shortfall</th>
                        <th class="num">T-1 Price</th>
                        <th class="num">Funding (GBP)</th>
                        <th>Deadline</th>
                    </tr>
                </thead>
                <tbody>
                    {shortfall_rows_html}
                </tbody>
            </table>
        </div>
    </div>

    <div class="panel">
        <h2>
            <span>Single Migration Break Log (CASS 6.6.37R)</span>
            <span class="muted small" id="rowCountLabel">Showing {ext_break_count} of {ext_break_count} breaks</span>
        </h2>

        <div class="owner-grid">
            {owner_cards_html}
        </div>

        <div class="filters">
            <select id="ownerFilter" onchange="filterTable()">
                <option value="ALL">All Owners</option>
                <option value="Broker">Broker</option>
                <option value="Operations">Operations</option>
                <option value="Finance Systems">Finance Systems</option>
            </select>
            <select id="categoryFilter" onchange="filterTable()">
                <option value="ALL">All Categories</option>
                <option value="UNEXPLAINED_SHORTFALL">UNEXPLAINED_SHORTFALL</option>
                <option value="SSI_PSET_ERROR">SSI_PSET_ERROR</option>
                <option value="CA_ISIN_MISMATCH">CA_ISIN_MISMATCH</option>
                <option value="FOP_IN_TRANSIT">FOP_IN_TRANSIT</option>
                <option value="RESIDUAL_INCOME">RESIDUAL_INCOME</option>
            </select>
        </div>

        <table id="breakTable">
            <thead>
                <tr>
                    <th>Break ID</th>
                    <th>Instrument</th>
                    <th>Category</th>
                    <th class="num">Unit Diff</th>
                    <th class="num">GBP Exposure</th>
                    <th class="num">Age</th>
                    <th>Owner</th>
                    <th>Perm Fix</th>
                    <th>Status</th>
                    <th>Details</th>
                </tr>
            </thead>
            <tbody>
                {break_rows_html}
            </tbody>
        </table>
    </div>

    <footer>
        Synthetic prototype data generated for demonstration purposes only. Not based on live client or firm records.
    </footer>
</div>

<script>
function filterTable() {{
    const owner = document.getElementById("ownerFilter").value;
    const category = document.getElementById("categoryFilter").value;
    const rows = document.querySelectorAll("#breakTable tbody tr");
    let visible = 0;
    rows.forEach(row => {{
        const matchOwner = owner === "ALL" || row.dataset.owner === owner;
        const matchCat = category === "ALL" || row.dataset.category === category;
        if (matchOwner && matchCat) {{
            row.style.display = "";
            visible++;
        }} else {{
            row.style.display = "none";
        }}
    }});
    document.getElementById("rowCountLabel").textContent = `Showing ${{visible}} of ${{rows.length}} breaks`;
}}
</script>
</body>
</html>
"""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DASHBOARD_FILE.write_text(html_doc, encoding="utf-8")
    print(f"Dashboard generated: {DASHBOARD_FILE.resolve()}")
    print(f"  Total Assets in Migration : {fmt_gbp(total_assets_gbp)}")
    print(f"  Positions Migrated        : {migrated_instruments}/{total_instruments} ({pct_pos_migrated:.1f}%)")
    print(f"  Legacy Decommission Status: {readiness_label}")


if __name__ == "__main__":
    main()