"""
Generates a self-contained HTML Management Information (MI) Dashboard
with IG Group-inspired corporate styling, Dark/Light mode toggle,
interactive KPI cards, 5-day migration trend SVG chart, Corporate Actions
lifecycle tab, drill-down tables, deterministic CASS 6 Playbook modal,
and a cross-linked ISO 15022 / ISO 20022 / FCA CASS / CA Glossary.
Output: output/migration_mi_dashboard.html
"""

from __future__ import annotations

import html
import json
from pathlib import Path
import pandas as pd

DATA_DIR = Path("data")
OUTPUT_DIR = Path("output")
DASHBOARD_FILE = OUTPUT_DIR / "migration_mi_dashboard.html"


def fmt_gbp(val: float) -> str:
    return f"£{val:,.2f}"


def esc(val: object) -> str:
    return html.escape(str(val))


def ref_link(term: str, label: str | None = None) -> str:
    """Create a subtle clickable link that jumps straight to the Glossary tab."""
    display = label if label is not None else term
    return (
        f'<span class="ref-link" title="View {esc(term)} in Reference Glossary" '
        f"onclick=\"event.stopPropagation(); jumpToGlossary('{esc(term)}')\">{esc(display)}</span>"
    )


# Static Reference Data for Reference & Glossary Tab
MT_GLOSSARY = [
    (
        "MT535",
        "semt.002",
        "Statement of Holdings",
        "End-of-day custody balance statement from custodian (units held per ISIN). Primary external input for CASS 6.6.37R dual reconciliation.",
    ),
    (
        "MT536",
        "semt.017",
        "Statement of Transactions",
        "Lists all settled security movements for the day. Used by Broker/Ops to investigate unexplained shortfalls (CASS 6.6.54R).",
    ),
    (
        "MT537",
        "semt.018",
        "Statement of Pending Transactions",
        "Reports open, unsettled FOP and DvP instructions. Used to verify FOP_IN_TRANSIT items and separate them from true shortfalls.",
    ),
    (
        "MT540 / MT542",
        "sese.023",
        "Receive / Deliver Free of Payment",
        "Settlement instructions moving stock between custodians without cash exchange (MT540 Receive Free, MT542 Deliver Free). Core migration messages.",
    ),
    (
        "MT548",
        "sese.024",
        "Settlement Status & Processing Advice",
        "Real-time status update on an instruction (MACH, PEND, REJT) with ISO reason codes. Flags SSI/PSET blockers before decommission.",
    ),
    (
        "MT564",
        "seev.031",
        "Corporate Action Notification",
        "Official notice of upcoming events (e.g. 10:1 reverse split, ISIN change, ex-date). Authoritative source for CA_ISIN_MISMATCH mapping.",
    ),
    (
        "MT566",
        "seev.036",
        "Corporate Action Confirmation",
        "Confirms posted stock/cash entitlement after a corporate action (including fractional cash-in-lieu and dividend payouts).",
    ),
    (
        "MT940 / MT950",
        "camt.053",
        "Cash Account Statement",
        "End-of-day cash statement. Production source for detecting RESIDUAL_INCOME dividend cash tails on Legacy accounts (CASS 7 boundary).",
    ),
]

ISO_STATUS_GLOSSARY = [
    (
        "PEND",
        "MT548 / sese.024 Status",
        "Pending Settlement",
        "Instruction is open at custodian/CSD and awaiting settlement. Acceptable for FOP_IN_TRANSIT within T+3 (UK/US) or T+5 (EU) SLA.",
    ),
    (
        "REJT",
        "MT548 / sese.024 Status",
        "Rejected Instruction",
        "Instruction failed validation or was rejected by custodian/CSD. Stock remains stranded at Legacy Custodian; requires cancel and re-instruct.",
    ),
    (
        "MACH",
        "MT548 / sese.024 Status",
        "Matched",
        "Delivering and receiving instructions agree on quantity, ISIN, and settlement date at CSD level. Normal state for future-dated DvP trades.",
    ),
    (
        "ICAG",
        "ISO 15022 Reason Code",
        "Incorrect Agent",
        "Receiving or delivering sub-custodian BIC does not match counterparty SSI. Common cause of migration FOP rejections.",
    ),
    (
        "PSET",
        "ISO 15022 Qualifier",
        "Place of Settlement",
        "BIC of the Central Securities Depository (CSD) where settlement occurs (e.g. CREST, DTC, Euroclear). Mismatch triggers REJT.",
    ),
]

CASS_AND_TERMS_GLOSSARY = [
    (
        "CASS 6.6.11R",
        "FCA Handbook (CASS 6)",
        "Internal Custody Record Check (ICRC)",
        "Requires firms to check internal records regularly to ensure aggregate client entitlements match internal omnibus depot balances.",
    ),
    (
        "CASS 6.6.14R",
        "FCA Handbook (CASS 6)",
        "ICRC Independence Requirement",
        "Mandates that ICRC must compare internal client records against internal depot records ONLY, without relying on external custodian statements.",
    ),
    (
        "CASS 6.6.37R",
        "FCA Handbook (CASS 6)",
        "External Custody Reconciliation",
        "Requires reconciling internal custody records against external third-party custodian statements (in migration: Legacy + New vs Internal Depot).",
    ),
    (
        "CASS 6.6.54R",
        "FCA Handbook (CASS 6)",
        "Shortfall Resolution & Funding",
        "If an unexplained custody shortfall is found, the firm must make it good immediately (T+0) by segregating firm cash into Client Money at T-1 market value.",
    ),
    (
        "CASS 7",
        "FCA Handbook (CASS 7)",
        "Client Money Rules",
        "Governs protection and reconciliation of client cash. Intersects CASS 6 on T+0 shortfall cash cover and residual dividend cash tails.",
    ),
    (
        "ICRC",
        "Control Acronym",
        "Internal Custody Record Check",
        "Daily internal control (CASS 6.6.11R). An ICRC break does not prove which ledger is wrong; if unresolved by cut-off, precautionary T+0 funding applies.",
    ),
    (
        "FOP",
        "Settlement Method",
        "Free of Payment",
        "Transfer of securities between custodians without an associated cash payment. Used for bulk custody migrations.",
    ),
    (
        "DvP",
        "Settlement Method",
        "Delivery versus Payment",
        "Standard client trade settlement where securities and cash exchange simultaneously. Future-dated matched DvP trades are excluded from migration breaks.",
    ),
    (
        "SSI",
        "Static Data",
        "Standard Settlement Instructions",
        "Standing delivery/receipt routing data (account numbers, custodian BICs, PSET). Misconfigured SSIs cause MT548 REJT failures.",
    ),
    (
        "CSD",
        "Market Infrastructure",
        "Central Securities Depository",
        "National or international depository holding securities (e.g. Euroclear UK / CREST, DTC in US, Clearstream/Euroclear in EU).",
    ),
    (
        "ISIN",
        "ISO 6166",
        "International Securities ID Number",
        "12-character unique identifier for a security. Corporate actions like reverse splits issue a new ISIN, creating mapping gaps if static data lags.",
    ),
    (
        "Omnibus",
        "Custody Model",
        "Omnibus Client Account",
        "Single pooled account at the external custodian holding multiple clients' shares together; individual ownership is maintained in the broker's client ledger.",
    ),
    (
        "CF10a",
        "FCA Governance",
        "CASS Operational Oversight Function",
        "Senior individual accountable to the FCA for CASS compliance, approving shortfall funding escalations and legacy custodian decommission sign-off.",
    ),
]

CA_GLOSSARY = [
    (
        "Ex-Date",
        "CA Lifecycle Date",
        "Ex-Dividend / Ex-Entitlement Date",
        "First trading day on which a security trades without the corporate action entitlement. FOP transfers crossing Ex-Date require careful tracking.",
    ),
    (
        "Record Date",
        "CA Lifecycle Date",
        "Entitlement Snapshot Date",
        "Cut-off date on which the CSD/issuer determines which custodian holds the stock and therefore receives the dividend or split entitlement.",
    ),
    (
        "Pay Date",
        "CA Lifecycle Date",
        "Payment / Distribution Date",
        "Date on which cash dividends or new post-split shares are credited to the custodian account (confirmed via MT566).",
    ),
    (
        "Reverse Split",
        "Mandatory CA",
        "Share Consolidation (e.g. 10:1)",
        "Reduces share count by a fixed ratio and increases price proportionally, typically issuing a new ISIN. Creates CA_ISIN_MISMATCH if internal static data lags.",
    ),
    (
        "Market Claim",
        "CA / Settlement",
        "CSD Entitlement Claim",
        "Automated or bilateral adjustment redirecting a dividend/entitlement when a pending FOP or DvP instruction settles after Record Date.",
    ),
    (
        "Scrip Dividend",
        "Voluntary CA",
        "Optional Stock vs Cash Dividend",
        "Corporate action allowing shareholders to elect new shares instead of cash. Best practice: freeze FOP migration at Legacy until post-Pay Date.",
    ),
    (
        "Fractional Entitlement",
        "CA Edge Case",
        "Cash-in-Lieu of Fractional Shares",
        "When a reverse split produces non-integer shares per client, custodians pay cash-in-lieu (MT566), creating a CASS 6 to CASS 7 reconciliation touchpoint.",
    ),
]


def build_trend_svg(history_df: pd.DataFrame) -> str:
    """Build a crisp, responsive inline SVG chart for 5-day migration progress and breaks."""
    w, h = 680, 210
    pad_l, pad_r, pad_t, pad_b = 44, 44, 24, 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    n = len(history_df)
    if n == 0:
        return ""

    x_step = plot_w / max(1, n - 1)
    max_breaks = max(12, int(history_df["open_breaks"].max()) + 2)

    grid_lines = ""
    for pct in (0, 25, 50, 75, 100):
        y = pad_t + plot_h - (pct / 100.0) * plot_h
        grid_lines += (
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" '
            f'stroke="var(--border)" stroke-dasharray="3,3" stroke-width="1"/>'
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" fill="var(--muted)" font-size="10">{pct}%</text>'
        )

    bars_svg = ""
    line_pts = []
    dots_svg = ""
    x_labels = ""

    for i, (_, r) in enumerate(history_df.iterrows()):
        cx = pad_l + i * x_step
        pct = float(r["pct_migrated"])
        brks = int(r["open_breaks"])
        dt_lbl = str(r["as_of_date"])[5:]  # MM-DD

        # Bar for Open Breaks (scaled to max_breaks)
        bar_h = (brks / max_breaks) * plot_h
        bar_y = pad_t + plot_h - bar_h
        bars_svg += (
            f'<rect x="{cx - 14:.1f}" y="{bar_y:.1f}" width="28" height="{bar_h:.1f}" '
            f'rx="3" fill="var(--blue-bg)" stroke="var(--blue)" stroke-width="1"/>'
            f'<text x="{cx:.1f}" y="{bar_y - 5:.1f}" text-anchor="middle" fill="var(--blue)" '
            f'font-size="10" font-weight="700">{brks} brk</text>'
        )

        # Line point for % Migrated
        ly = pad_t + plot_h - (pct / 100.0) * plot_h
        line_pts.append(f"{cx:.1f},{ly:.1f}")
        dots_svg += (
            f'<circle cx="{cx:.1f}" cy="{ly:.1f}" r="4.5" fill="var(--ig-red)" stroke="var(--card)" stroke-width="2"/>'
            f'<text x="{cx:.1f}" y="{ly - 10:.1f}" text-anchor="middle" fill="var(--text)" '
            f'font-size="10.5" font-weight="700">{pct:.1f}%</text>'
        )
        x_labels += (
            f'<text x="{cx:.1f}" y="{h - 10}" text-anchor="middle" fill="var(--muted)" '
            f'font-size="10.5" class="mono">{esc(dt_lbl)}</text>'
        )

    polyline = f'<polyline fill="none" stroke="var(--ig-red)" stroke-width="2.5" points="{" ".join(line_pts)}"/>'

    return f"""
    <svg viewBox="0 0 {w} {h}" style="width:100%; height:auto; display:block;" role="img" aria-label="5-Day Migration Progress and Breaks Trend">
        {grid_lines}
        {bars_svg}
        {polyline}
        {dots_svg}
        {x_labels}
    </svg>
    """


def main() -> None:
    # Load all source datasets & recon outputs
    client_ledger = pd.read_csv(DATA_DIR / "client_ledger.csv")
    internal_depot = pd.read_csv(DATA_DIR / "internal_depot.csv")
    legacy_mt535 = pd.read_csv(DATA_DIR / "legacy_custodian_mt535.csv")
    new_mt535 = pd.read_csv(DATA_DIR / "new_custodian_mt535.csv")
    pending_mt537 = pd.read_csv(DATA_DIR / "pending_instructions_mt537.csv")
    market_prices = pd.read_csv(DATA_DIR / "market_prices_t1.csv")
    history_5d = pd.read_csv(DATA_DIR / "migration_history_5d.csv")
    ca_calendar = pd.read_csv(DATA_DIR / "corporate_actions_calendar.csv")

    icrc_df = pd.read_csv(OUTPUT_DIR / "icrc_report.csv")
    break_log_df = pd.read_csv(OUTPUT_DIR / "single_migration_break_log.csv")
    shortfall_df = pd.read_csv(OUTPUT_DIR / "shortfall_funding_t0.csv")

    as_of_date = str(internal_depot["as_of_date"].iloc[0])

    # Valuation lookup
    price_map = market_prices.set_index("isin")[["close_price_t1", "fx_to_gbp"]].to_dict("index")
    fx_by_ccy = market_prices.drop_duplicates("currency").set_index("currency")["fx_to_gbp"].to_dict()

    def val_gbp(df: pd.DataFrame, unit_col: str) -> float:
        total = 0.0
        for _, r in df.iterrows():
            p = price_map.get(r["isin"])
            if p:
                total += float(r[unit_col]) * float(p["close_price_t1"]) * float(p["fx_to_gbp"])
        return round(total, 2)

    def unit_val_gbp(isin: str, units: float) -> float:
        p = price_map.get(isin)
        if not p:
            return 0.0
        return round(abs(units) * float(p["close_price_t1"]) * float(p["fx_to_gbp"]), 2)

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

    # Decommission Readiness Gates
    gates = [
        (
            f"Zero {ref_link('ICRC')} Internal Record Breaks ({ref_link('CASS 6.6.11R')})",
            icrc_break_count == 0,
            f"{icrc_break_count} open break(s)",
        ),
        (
            f"Zero Unexplained Shortfalls ({ref_link('CASS 6.6.54R')})",
            shortfall_count == 0,
            f"{shortfall_count} shortfall(s) / {fmt_gbp(total_shortfall_gbp)}",
        ),
        (
            f"Zero Securities Remaining at Legacy Custodian ({ref_link('MT535')})",
            len(legacy_sec) == 0,
            f"{len(legacy_sec)} instrument(s) still at Legacy",
        ),
        (
            f"Zero Residual Cash / Income Tails at Legacy ({ref_link('CASS 7')})",
            len(legacy_tails) == 0,
            f"{len(legacy_tails)} residual cash tail(s)",
        ),
    ]
    is_go = all(passed for _, passed, _ in gates)
    readiness_label = "GO FOR DECOMMISSION" if is_go else "NO-GO (BLOCKED)"
    readiness_class = "badge-go" if is_go else "badge-nogo"

    playbook_data: dict[str, dict] = {}

    # --- TAB 1: EXECUTIVE OVERVIEW ---
    if icrc_breaks.empty:
        icrc_banner_html = (
            f'<div class="icrc-box icrc-ok">'
            f"<strong>{ref_link('ICRC')} ({ref_link('CASS 6.6.11R')}): PASS</strong>: "
            f"Client ledger reconciles 100% to internal omnibus depot."
            f"</div>"
        )
    else:
        items_list = []
        for _, r in icrc_breaks.iterrows():
            isin = str(r["isin"])
            ticker = str(r["ticker"])
            var_u = float(r["variance_units"])
            c_tot = float(r["client_total_units"])
            d_tot = float(r["depot_units"])
            precautionary_gbp = unit_val_gbp(isin, var_u)
            pb_key = f"ICRC-{isin}"

            playbook_data[pb_key] = {
                "title": f"ICRC Internal Record Break: {ticker} ({isin})",
                "rule": "CASS 6.6.11R",
                "rule_label": "FCA CASS 6.6.11R / 6.6.14R / 6.6.54R",
                "related_terms": ["CASS 6.6.11R", "CASS 6.6.14R", "CASS 6.6.54R", "ICRC", "CF10a"],
                "owner": "Finance Systems (Escalation: CASS Oversight / CF10a)",
                "impact": f"Potential T+0 Precautionary Funding: {fmt_gbp(precautionary_gbp)} ({abs(var_u):,.0f} units at T-1 close)",
                "summary": (
                    f"Client sub-ledger shows {c_tot:,.0f} units while internal omnibus depot holds {d_tot:,.0f} units "
                    f"(variance: {var_u:+,.0f}). External dual recon shows zero variance because New Custodian matches the depot ({d_tot:,.0f}). "
                    "ICRC alone does not prove which internal ledger is wrong."
                ),
                "hypotheses": [
                    f"Hypothesis A (Client Ledger Error): Duplicate client trade posting or missed reversal in client_ledger. True client entitlement is {d_tot:,.0f} units. Custodian holds {d_tot:,.0f}. Result: Zero shortfall, no T+0 cash required.",
                    f"Hypothesis B (Depot / Settlement Gap): Clients genuinely bought {c_tot:,.0f} units, but {abs(var_u):,.0f} units failed to book into internal depot and were never settled at custodian. Result: Real custody shortfall of {fmt_gbp(precautionary_gbp)}."
                ],
                "steps": [
                    "1. Finance Systems to run trade-to-ledger audit on affected client accounts before T+0 Treasury cut-off.",
                    f"2. Conservative CASS 6.6.54R Rule: If root cause is not proven to be Hypothesis A before cut-off, instruct Treasury to segregate {fmt_gbp(precautionary_gbp)} of firm cash into Client Money bank account on T+0.",
                    "3. Once resolved, post permanent ledger correction and release precautionary funding on T+1 recon sign-off."
                ],
            }

            items_list.append(
                f"<li>"
                f"<span class='mono'><strong>{esc(ticker)}</strong> ({esc(isin)})</span>: "
                f"Client Total = <strong>{c_tot:,.0f}</strong>, "
                f"Internal Depot = <strong>{d_tot:,.0f}</strong>, "
                f"Variance = <strong>{var_u:+,.0f} units</strong> "
                f"(Owner: Finance Systems) "
                f"<button class='btn-inline' onclick=\"drillDown('tab-icrc', '{esc(isin)}')\">Inspect Ledger &rarr;</button>"
                f"<button class='btn-inline btn-playbook' onclick=\"openPlaybook('{esc(pb_key)}')\">Playbook &amp; T+0 Rule</button>"
                f"</li>"
            )

        icrc_banner_html = f"""
        <div class="icrc-box icrc-fail">
            <div class="icrc-header">
                <strong>{ref_link('ICRC')} ALERT ({ref_link('CASS 6.6.11R')} / {ref_link('CASS 6.6.14R')}): {icrc_break_count} Internal Record Break Detected</strong>
            </div>
            <ul>{"".join(items_list)}</ul>
        </div>
        """

    # 5-Day Trend SVG & Compact Table
    trend_svg = build_trend_svg(history_5d)
    history_rows_html = "".join(
        f"""
        <tr>
            <td class="mono small"><strong>{esc(r['as_of_date'])}</strong></td>
            <td class="small">{esc(r['wave'])}</td>
            <td class="num mono">{float(r['pct_migrated']):.1f}%</td>
            <td class="num mono">{int(r['open_breaks'])}</td>
            <td class="num mono">{int(r['fop_in_transit'])}</td>
            <td class="num mono">{fmt_gbp(float(r['shortfall_gbp']))}</td>
            <td class="small muted">{esc(r['key_event'])}</td>
        </tr>
        """
        for _, r in history_5d.iterrows()
    )

    gates_html = "".join(
        f"""
        <div class="gate-row">
            <span class="gate-pill {'gate-pass' if passed else 'gate-fail'}">{'PASS' if passed else 'FAIL'}</span>
            <span class="gate-title">{title_html}</span>
            <span class="gate-detail">{esc(detail)}</span>
        </div>
        """
        for title_html, passed, detail in gates
    )

    if shortfall_df.empty:
        shortfall_rows_html = '<tr><td colspan="7" class="muted">No T+0 firm cash funding required today.</td></tr>'
    else:
        shortfall_rows_html = "".join(
            f"""
            <tr>
                <td class="mono"><strong>{esc(r['break_id'])}</strong></td>
                <td>
                    <strong>{esc(r['ticker'])}</strong>
                    <br><span class="muted small mono">{esc(r['isin'])}</span>
                </td>
                <td>{esc(r['market'])}</td>
                <td class="num mono">-{float(r['shortfall_units']):,.0f}</td>
                <td class="num mono">{float(r['close_price_t1']):,.2f} {esc(r['currency'])}</td>
                <td class="num mono"><strong>{fmt_gbp(float(r['funding_required_gbp']))}</strong></td>
                <td>
                    <span class="pill pill-red">{esc(r['funding_deadline'])}</span>
                    <button class="btn-xs" style="margin-left:6px;" onclick="drillDown('tab-dual', '{esc(r['isin'])}')">Inspect</button>
                </td>
            </tr>
            """
            for _, r in shortfall_df.iterrows()
        )

    owners = ["Broker", "Operations", "Finance Systems"]
    owner_cards_html = ""
    for owner in owners:
        sub = break_log_df[break_log_df["owner"] == owner]
        cnt = len(sub)
        max_age = int(sub["age_days"].max()) if not sub.empty else 0
        perm_fix = int(sub["permanent_fix_required"].sum()) if not sub.empty else 0
        owner_cards_html += f"""
        <div class="owner-card">
            <div class="owner-name">{esc(owner)}</div>
            <div class="owner-stats">
                <span><strong>{cnt}</strong> breaks</span>
                <span>Max age: <strong>{max_age}d</strong></span>
                <span>Perm fix: <strong>{perm_fix}</strong></span>
            </div>
        </div>
        """

    cat_styles = {
        "UNEXPLAINED_SHORTFALL": "pill-red",
        "SSI_PSET_ERROR": "pill-amber",
        "CA_ISIN_MISMATCH": "pill-purple",
        "FOP_IN_TRANSIT": "pill-blue",
        "RESIDUAL_INCOME": "pill-gray",
    }

    break_rows_html = ""
    for _, r in break_log_df.sort_values(["age_days", "break_id"], ascending=[False, True]).iterrows():
        bid = str(r["break_id"])
        isin = str(r["isin"])
        ticker = str(r["ticker"])
        cat = str(r["category"])
        age = int(r["age_days"])
        exp_gbp = float(r["gbp_exposure"])
        pill_cls = cat_styles.get(cat, "pill-gray")
        perm_txt = "Yes" if bool(r["permanent_fix_required"]) else "No"
        age_cls = "age-high" if age >= 5 else ("age-med" if age >= 3 else "age-low")

        if cat == "UNEXPLAINED_SHORTFALL":
            playbook_data[bid] = {
                "title": f"{bid}: Unexplained Custody Shortfall ({ticker} / {isin})",
                "rule": "CASS 6.6.54R",
                "rule_label": "FCA CASS 6.6.54R (Mandatory T+0 Firm Cash Cover)",
                "related_terms": ["CASS 6.6.54R", "MT536", "MT535", "CASS 7"],
                "owner": "Broker & Treasury",
                "impact": f"Mandatory T+0 Funding: {fmt_gbp(exp_gbp)} (No discretion to defer)",
                "summary": str(r["details"]),
                "hypotheses": [
                    "Partial FOP migration settled short at New Custodian without a corresponding open MT537 instruction.",
                    "Unbooked corporate action, stock loan/recall mismatch, or failed market settlement not reflected in internal depot."
                ],
                "steps": [
                    f"1. Trigger immediate T+0 transfer of {fmt_gbp(exp_gbp)} firm cash to Client Money bank account.",
                    "2. Broker to request full transaction audit trail (MT536) from both Legacy and New Custodian.",
                    "3. Keep shortfall funded until physical units are restored and verified on next-day MT535."
                ],
            }
        elif cat == "CA_ISIN_MISMATCH":
            playbook_data[bid] = {
                "title": f"{bid}: Corporate Action ISIN Mapping Gap ({ticker})",
                "rule": "CASS 6.6.37R",
                "rule_label": "FCA CASS 6.6.37R (Reference Data & CA Processing)",
                "related_terms": ["CASS 6.6.37R", "Reverse Split", "Fractional Entitlement", "MT564", "MT566", "ISIN"],
                "owner": "Finance Systems & Corporate Actions",
                "impact": f"Economic GBP Diff: {fmt_gbp(exp_gbp)} (No T+0 funding, but high client trading risk)",
                "summary": str(r["details"]),
                "hypotheses": [
                    "New Custodian processed the 10:1 reverse split and booked the new ISIN, while internal security master still maps client holdings to the old ISIN.",
                    "Production Risk: Reverse splits frequently generate fractional share entitlements (cash-in-lieu) that must be reconciled separately under CASS 7."
                ],
                "steps": [
                    "1. Verify official CA notification (MT564/MT566) rather than relying solely on ticker/market matching.",
                    "2. Confirm whether client selling is temporarily restricted on the old ISIN to prevent short-sale settlement fails.",
                    "3. Finance Systems to execute permanent ISIN conversion and ratio update in internal depot and client sub-ledger."
                ],
            }
        elif cat == "FOP_IN_TRANSIT":
            playbook_data[bid] = {
                "title": f"{bid}: FOP Migration In-Transit ({ticker} / {isin})",
                "rule": "CASS 6.6.37R",
                "rule_label": "FCA CASS 6.6.37R / CASS 6.6.54R Escalation Threshold",
                "related_terms": ["FOP", "MT537", "PEND", "CSD", "Market Claim", "CASS 6.6.54R", "CF10a"],
                "owner": "Operations (Settlements)",
                "impact": f"Value in transit: {fmt_gbp(exp_gbp)} | Current Age: {age} day(s)",
                "summary": str(r["details"]),
                "hypotheses": [
                    "Normal CSD settlement lag during cross-border FOP transfer (CREST/DTC/Euroclear).",
                    "Escalation Risk: If instruction remains PEND past T+3 (UK/US) or T+5 (EU) without matched CSD confirmation, it can no longer be treated as routine transit."
                ],
                "steps": [
                    "1. Confirm matching status at CSD level with both Legacy and New Custodian (check for active Market Claims if crossing Record Date).",
                    "2. Escalation Gate: If unresolved past T+5 or counterparty denies receipt, reclassify as Unexplained Shortfall.",
                    "3. CASS Oversight Officer (CF10a) signs off on mandatory T+0 firm cash cover if transit status breaks."
                ],
            }
        elif cat == "SSI_PSET_ERROR":
            playbook_data[bid] = {
                "title": f"{bid}: SSI / PSET Rejection ({ticker} / {isin})",
                "rule": "CASS 6.6.37R",
                "rule_label": "FCA CASS 6.6.37R (Decommission Blocker)",
                "related_terms": ["MT548", "REJT", "ICAG", "PSET", "SSI", "MT540 / MT542"],
                "owner": "Broker & Static Data",
                "impact": f"Stranded Value at Legacy: {fmt_gbp(exp_gbp)} | Zero unit shortfall (held safely at Legacy)",
                "summary": str(r["details"]),
                "hypotheses": [
                    "Place of Settlement (PSET) or receiving agent BIC (ICAG) mismatch between Legacy and New Custodian instructions.",
                    "No client asset shortfall exists because units remain segregated at Legacy, but Legacy account cannot be closed."
                ],
                "steps": [
                    "1. Cancel rejected FOP instruction (MT542/MT540) to clear queue.",
                    "2. Align PSET/SSI static data with New Custodian sub-custodian matrix.",
                    "3. Re-instruct FOP transfer and monitor MT548 for MACH/SETT status."
                ],
            }
        else:  # RESIDUAL_INCOME
            playbook_data[bid] = {
                "title": f"{bid}: Residual Dividend Cash Tail ({ticker} / {isin})",
                "rule": "CASS 7",
                "rule_label": "FCA CASS 6 / CASS 7 Boundary (Account Closure Gate)",
                "related_terms": ["CASS 7", "Ex-Date", "Record Date", "Pay Date", "MT940 / MT950", "MT566"],
                "owner": "Operations (Income & Cash)",
                "impact": f"Residual Cash at Legacy: {fmt_gbp(exp_gbp)} | Age: {age} day(s) | Blocks Decommission",
                "summary": str(r["details"]),
                "hypotheses": [
                    "Ex-date occurred prior to FOP migration; dividend paid onto Legacy Custodian cash account after stock moved to New Custodian.",
                    "Production Note: Sourced from MT940/MT566 cash statements under CASS 7 Client Money rules, not MT535."
                ],
                "steps": [
                    "1. Reconcile dividend entitlement against record-date client holdings.",
                    "2. Sweep residual cash from Legacy Custodian to firm Client Money bank account (CASS 7).",
                    "3. Confirm zero balance on Legacy cash and stock accounts to pass Decommission Gate #4."
                ],
            }

        if cat in ("FOP_IN_TRANSIT", "SSI_PSET_ERROR"):
            target_tab = "tab-mt537"
            target_query = isin
        elif cat == "CA_ISIN_MISMATCH":
            target_tab = "tab-dual"
            target_query = ticker
        else:
            target_tab = "tab-dual"
            target_query = isin

        break_rows_html += f"""
        <tr data-owner="{esc(r['owner'])}" data-category="{esc(cat)}">
            <td class="mono"><strong>{esc(bid)}</strong></td>
            <td><strong>{esc(ticker)}</strong><br><span class="muted small mono">{esc(isin)}</span></td>
            <td><span class="pill {pill_cls}">{esc(cat)}</span></td>
            <td class="num mono">{float(r['unit_diff']):+,.0f}</td>
            <td class="num mono">{fmt_gbp(exp_gbp)}</td>
            <td class="num"><span class="age-badge {age_cls}">{age}d</span></td>
            <td>{esc(r['owner'])}</td>
            <td>{perm_txt}</td>
            <td><span class="status-text">{esc(r['status'])}</span></td>
            <td class="small">{esc(r['details'])}</td>
            <td style="white-space:nowrap;">
                <button class="btn-xs" onclick="drillDown('{target_tab}', '{esc(target_query)}')">Inspect</button>
                <button class="btn-xs btn-playbook" style="margin-left:4px;" onclick="openPlaybook('{esc(bid)}')">Playbook</button>
            </td>
        </tr>
        """

    # --- TAB 2: ICRC & CLIENT LEDGER ---
    icrc_rows_html = ""
    for _, r in icrc_df.iterrows():
        is_brk = str(r["status"]) == "BREAK"
        row_cls = "row-highlight-red" if is_brk else ""
        pill = '<span class="pill pill-red">BREAK</span>' if is_brk else '<span class="pill pill-green">PASS</span>'
        icrc_rows_html += f"""
        <tr class="{row_cls}" data-search="{esc(r['isin'])} {esc(r['ticker'])} {esc(r['status'])}">
            <td class="mono">{esc(r['isin'])}</td>
            <td><strong>{esc(r['ticker'])}</strong></td>
            <td>{esc(r['market'])}</td>
            <td class="num mono">{float(r['client_total_units']):,.0f}</td>
            <td class="num mono">{float(r['depot_units']):,.0f}</td>
            <td class="num mono"><strong>{float(r['variance_units']):+,.0f}</strong></td>
            <td>{pill}</td>
            <td><button class="btn-xs" onclick="filterClientByIsin('{esc(r['isin'])}')">Show Clients</button></td>
        </tr>
        """

    client_rows_html = ""
    for _, r in client_ledger.iterrows():
        client_rows_html += f"""
        <tr data-isin="{esc(r['isin'])}" data-client="{esc(r['client_id'])}" data-ticker="{esc(r['ticker'])}" data-units="{float(r['units'])}">
            <td class="mono">{esc(r['client_id'])}</td>
            <td class="mono">{esc(r['isin'])}</td>
            <td><strong>{esc(r['ticker'])}</strong></td>
            <td>{esc(r['market'])}</td>
            <td>{esc(r['currency'])}</td>
            <td class="num mono">{float(r['units']):,.0f}</td>
            <td class="mono small muted">{esc(r['as_of_date'])}</td>
        </tr>
        """

    # --- TAB 3: DEPOT VS CUSTODIANS ---
    leg_agg = legacy_sec.groupby("isin", as_index=False)["units"].sum().rename(columns={"units": "legacy_units"})
    new_agg = new_sec.groupby("isin", as_index=False).agg(
        new_units=("units", "sum"),
        new_ticker=("ticker", "first"),
        new_market=("market", "first"),
        new_ccy=("currency", "first"),
    )

    dual_df = (
        internal_depot[["isin", "ticker", "market", "currency", "depot_units"]]
        .merge(leg_agg, on="isin", how="outer")
        .merge(new_agg, on="isin", how="outer")
    )
    dual_df["ticker"] = dual_df["ticker"].fillna(dual_df["new_ticker"])
    dual_df["market"] = dual_df["market"].fillna(dual_df["new_market"])
    dual_df["currency"] = dual_df["currency"].fillna(dual_df["new_ccy"])
    dual_df["depot_units"] = dual_df["depot_units"].fillna(0.0)
    dual_df["legacy_units"] = dual_df["legacy_units"].fillna(0.0)
    dual_df["new_units"] = dual_df["new_units"].fillna(0.0)
    dual_df["cust_total"] = dual_df["legacy_units"] + dual_df["new_units"]
    dual_df["diff"] = dual_df["cust_total"] - dual_df["depot_units"]
    dual_df = dual_df.sort_values(["ticker", "isin"]).reset_index(drop=True)

    dual_rows_html = ""
    for _, r in dual_df.iterrows():
        p = price_map.get(r["isin"], {"close_price_t1": 0.0, "fx_to_gbp": 1.0})
        unit_basis = r["depot_units"] if r["depot_units"] > 0 else r["cust_total"]
        gbp_val = round(float(unit_basis) * float(p["close_price_t1"]) * float(p["fx_to_gbp"]), 2)
        has_diff = abs(float(r["diff"])) > 1e-6
        is_migrated = float(r["new_units"]) > 0
        row_cls = "row-highlight-amber" if has_diff else ""
        dual_rows_html += f"""
        <tr class="{row_cls}" data-migrated="{'yes' if is_migrated else 'no'}" data-search="{esc(r['isin'])} {esc(r['ticker'])} {esc(r['market'])}">
            <td class="mono">{esc(r['isin'])}</td>
            <td><strong>{esc(r['ticker'])}</strong></td>
            <td>{esc(r['market'])}</td>
            <td class="num mono">{float(r['depot_units']):,.0f}</td>
            <td class="num mono">{float(r['legacy_units']):,.0f}</td>
            <td class="num mono">{float(r['new_units']):,.0f}</td>
            <td class="num mono">{float(r['cust_total']):,.0f}</td>
            <td class="num mono"><strong>{float(r['diff']):+,.0f}</strong></td>
            <td class="num mono">{float(p['close_price_t1']):,.2f} {esc(r['currency'])}</td>
            <td class="num mono">{fmt_gbp(gbp_val)}</td>
        </tr>
        """

    tails_rows_html = ""
    for _, r in legacy_tails.iterrows():
        ccy = str(r["currency"])
        gbp_amt = round(float(r["cash_amount"]) * float(fx_by_ccy.get(ccy, 1.0)), 2)
        tails_rows_html += f"""
        <tr data-search="{esc(r['isin'])} {esc(r['ticker'])}">
            <td class="mono">{esc(r['account_id'])}</td>
            <td class="mono">{esc(r['isin'])}</td>
            <td><strong>{esc(r['ticker'])}</strong></td>
            <td>{esc(r['market'])}</td>
            <td class="num mono">{float(r['cash_amount']):,.2f} {esc(ccy)}</td>
            <td class="num mono"><strong>{fmt_gbp(gbp_amt)}</strong></td>
            <td class="mono small">{esc(r['first_detected_date'])}</td>
            <td class="small">{esc(r['narrative'])}</td>
        </tr>
        """

    # --- TAB 4: PENDING INSTRUCTIONS MT537 / MT548 ---
    status_pill_map = {"PEND": "pill-blue", "REJT": "pill-amber", "MACH": "pill-green"}
    mt537_rows_html = ""
    for _, r in pending_mt537.iterrows():
        st = str(r["mt548_status"])
        st_cls = status_pill_map.get(st, "pill-gray")
        reason = str(r["mt548_reason"])
        reason_html = (
            f"{ref_link('ICAG')} / {ref_link('PSET')} MISMATCH"
            if reason == "ICAG_PSET_MISMATCH"
            else esc(reason)
        )
        mt537_rows_html += f"""
        <tr data-search="{esc(r['isin'])} {esc(r['ticker'])} {esc(r['instruction_ref'])} {esc(st)}">
            <td class="mono"><strong>{esc(r['instruction_ref'])}</strong></td>
            <td>{esc(r['instruction_type'])}</td>
            <td class="mono">{esc(r['isin'])}</td>
            <td><strong>{esc(r['ticker'])}</strong></td>
            <td>{esc(r['market'])}</td>
            <td class="num mono">{float(r['units']):,.0f}</td>
            <td class="mono small">{esc(r['instruction_date'])}</td>
            <td class="mono small">{esc(r['intended_settlement_date'])}</td>
            <td><span class="pill {st_cls} clickable-pill" title="View {esc(st)} in Glossary" onclick="jumpToGlossary('{esc(st)}')">{esc(st)}</span></td>
            <td class="mono small">{reason_html}</td>
        </tr>
        """

    # --- TAB 5: CORPORATE ACTIONS LIFECYCLE ---
    ca_stage_styles = {
        "POST_PAY_MAPPING_GAP": "pill-purple",
        "RESIDUAL_TAIL_AT_LEGACY": "pill-gray",
        "IN_FLIGHT_MARKET_CLAIM": "pill-blue",
        "MIGRATION_FROZEN_AT_LEGACY": "pill-amber",
    }
    ca_event_links = {
        "REVERSE_SPLIT_10_1": ref_link("Reverse Split", "REVERSE_SPLIT (10:1)"),
        "CASH_DIVIDEND_MARKET_CLAIM": f"CASH_DIVIDEND ({ref_link('Market Claim')})",
        "SCRIP_DIVIDEND_OPTIONAL": ref_link("Scrip Dividend", "SCRIP_DIVIDEND (Optional)"),
        "CASH_DIVIDEND": "CASH_DIVIDEND",
    }
    ca_rows_html = ""
    for _, r in ca_calendar.iterrows():
        ev = str(r["event_type"])
        stg = str(r["stage"])
        stg_cls = ca_stage_styles.get(stg, "pill-gray")
        ev_html = ca_event_links.get(ev, esc(ev))
        target_tab = "tab-mt537" if stg == "IN_FLIGHT_MARKET_CLAIM" else "tab-dual"
        ca_rows_html += f"""
        <tr data-search="{esc(r['ca_ref'])} {esc(r['isin'])} {esc(r['ticker'])} {esc(ev)} {esc(stg)}">
            <td class="mono"><strong>{esc(r['ca_ref'])}</strong></td>
            <td><strong>{esc(r['ticker'])}</strong><br><span class="muted small mono">{esc(r['isin'])}</span></td>
            <td>{esc(r['market'])}</td>
            <td class="small"><strong>{ev_html}</strong></td>
            <td class="mono small">{esc(r['ex_date'])}</td>
            <td class="mono small">{esc(r['record_date'])}</td>
            <td class="mono small">{esc(r['pay_date'])}</td>
            <td><span class="pill {stg_cls}">{esc(stg)}</span></td>
            <td class="small">{esc(r['cass_impact'])}</td>
            <td class="small">{esc(r['details'])}</td>
            <td><button class="btn-xs" onclick="drillDown('{target_tab}', '{esc(r['ticker'])}')">Inspect</button></td>
        </tr>
        """

    # --- TAB 6: REFERENCE & GLOSSARY ---
    mt_glossary_rows = "".join(
        f"""
        <tr class="glossary-row" data-term="{esc(code)}" data-search="{esc(code)} {esc(iso20022)} {esc(name)} {esc(desc)}">
            <td class="mono"><strong>{esc(code)}</strong></td>
            <td class="mono"><span class="pill pill-blue">{esc(iso20022)}</span></td>
            <td><strong>{esc(name)}</strong></td>
            <td class="small">{esc(desc)}</td>
        </tr>
        """
        for code, iso20022, name, desc in MT_GLOSSARY
    )

    iso_status_rows = "".join(
        f"""
        <tr class="glossary-row" data-term="{esc(code)}" data-search="{esc(code)} {esc(source)} {esc(name)} {esc(desc)}">
            <td class="mono"><strong>{esc(code)}</strong></td>
            <td class="small muted">{esc(source)}</td>
            <td><strong>{esc(name)}</strong></td>
            <td class="small">{esc(desc)}</td>
        </tr>
        """
        for code, source, name, desc in ISO_STATUS_GLOSSARY
    )

    cass_glossary_rows = "".join(
        f"""
        <tr class="glossary-row" data-term="{esc(code)}" data-search="{esc(code)} {esc(cat)} {esc(name)} {esc(desc)}">
            <td class="mono"><strong>{esc(code)}</strong></td>
            <td><span class="pill pill-gray">{esc(cat)}</span></td>
            <td><strong>{esc(name)}</strong></td>
            <td class="small">{esc(desc)}</td>
        </tr>
        """
        for code, cat, name, desc in CASS_AND_TERMS_GLOSSARY
    )

    ca_glossary_rows = "".join(
        f"""
        <tr class="glossary-row" data-term="{esc(code)}" data-search="{esc(code)} {esc(cat)} {esc(name)} {esc(desc)}">
            <td class="mono"><strong>{esc(code)}</strong></td>
            <td><span class="pill pill-purple">{esc(cat)}</span></td>
            <td><strong>{esc(name)}</strong></td>
            <td class="small">{esc(desc)}</td>
        </tr>
        """
        for code, cat, name, desc in CA_GLOSSARY
    )

    total_glossary_terms = len(MT_GLOSSARY) + len(ISO_STATUS_GLOSSARY) + len(CASS_AND_TERMS_GLOSSARY) + len(CA_GLOSSARY)
    playbook_json = json.dumps(playbook_data).replace("</", "<\\/")

    html_template = """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CASS 6 Custody Migration MI Dashboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
    :root {
        --ig-red: #E01B1C;
        --ig-red-hover: #B91516;
        --bg: #F4F4F6;
        --card: #FFFFFF;
        --card-subtle: #F9F9FB;
        --header-bg: #111113;
        --header-text: #FFFFFF;
        --text: #141416;
        --muted: #5F6368;
        --border: #E2E4E9;
        --row-hover: #F7F7F9;

        --red: #D91A1B;
        --red-bg: #FEF2F2;
        --red-border: #FECACA;
        --amber: #B45309;
        --amber-bg: #FFFBEB;
        --green: #15803D;
        --green-bg: #F0FDF4;
        --green-border: #BBF7D0;
        --blue: #1D4ED8;
        --blue-bg: #EFF6FF;
        --purple: #6D28D9;
        --purple-bg: #F5F3FF;
        --gray-pill-bg: #ECEEF2;
        --gray-pill-txt: #3F444E;
        --hl-red: rgba(224, 27, 28, 0.06);
        --hl-amber: rgba(217, 119, 6, 0.06);
        --modal-backdrop: rgba(15, 15, 18, 0.65);
    }

    [data-theme="dark"] {
        --ig-red: #EE2425;
        --ig-red-hover: #FF3B3C;
        --bg: #0B0B0D;
        --card: #151518;
        --card-subtle: #1C1C21;
        --header-bg: #0F0F12;
        --header-text: #F8F9FA;
        --text: #F1F3F5;
        --muted: #9AA0A6;
        --border: #27272E;
        --row-hover: #1E1E24;

        --red: #FF5A5B;
        --red-bg: rgba(238, 36, 37, 0.14);
        --red-border: rgba(238, 36, 37, 0.35);
        --amber: #FBBF24;
        --amber-bg: rgba(251, 191, 36, 0.14);
        --green: #4ADE80;
        --green-bg: rgba(74, 222, 128, 0.12);
        --green-border: rgba(74, 222, 128, 0.3);
        --blue: #60A5FA;
        --blue-bg: rgba(96, 165, 250, 0.14);
        --purple: #A78BFA;
        --purple-bg: rgba(167, 139, 250, 0.14);
        --gray-pill-bg: #27272E;
        --gray-pill-txt: #D1D5DB;
        --hl-red: rgba(238, 36, 37, 0.12);
        --hl-amber: rgba(251, 191, 36, 0.10);
        --modal-backdrop: rgba(0, 0, 0, 0.78);
    }

    * { box-sizing: border-box; }
    body {
        margin: 0;
        font-family: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        background: var(--bg);
        color: var(--text);
        line-height: 1.45;
        transition: background 0.2s ease, color 0.2s ease;
    }
    .mono { font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    .container { max-width: 1380px; margin: 0 auto; padding: 20px 24px 36px; }

    .ref-link { border-bottom: 1.5px dotted currentColor; cursor: pointer; transition: color 0.15s, border-color 0.15s; }
    .ref-link:hover { color: var(--ig-red); border-bottom-color: var(--ig-red); }
    .clickable-pill { cursor: pointer; }
    .clickable-pill:hover { opacity: 0.85; text-decoration: underline; }

    header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 16px;
        background: var(--header-bg);
        color: var(--header-text);
        padding: 18px 26px;
        border-radius: 10px;
        border-top: 4px solid var(--ig-red);
        border-bottom: 1px solid var(--border);
        margin-bottom: 18px;
    }
    .brand-title { display: flex; align-items: center; gap: 12px; }
    .brand-mark { width: 10px; height: 28px; background: var(--ig-red); border-radius: 2px; flex-shrink: 0; }
    header h1 { margin: 0; font-size: 19px; font-weight: 700; letter-spacing: -0.2px; }
    header .sub { color: #9AA0A6; font-size: 12.5px; margin-top: 3px; }
    .header-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }

    .badge-go, .badge-nogo {
        padding: 7px 14px;
        border-radius: 6px;
        font-weight: 700;
        font-size: 12px;
        letter-spacing: 0.4px;
        text-transform: uppercase;
    }
    .badge-go { background: #16A34A; color: #FFFFFF; }
    .badge-nogo { background: var(--ig-red); color: #FFFFFF; }

    .theme-btn {
        background: transparent;
        color: #E5E7EB;
        border: 1px solid #3F3F46;
        padding: 7px 12px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: 600;
        cursor: pointer;
        font-family: inherit;
    }
    .theme-btn:hover { border-color: var(--ig-red); background: rgba(255,255,255,0.06); }

    .tabs {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        border-bottom: 1px solid var(--border);
        margin-bottom: 20px;
        padding-bottom: 2px;
    }
    .tab-btn {
        background: transparent;
        border: none;
        border-bottom: 3px solid transparent;
        color: var(--muted);
        padding: 10px 13px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
        font-family: inherit;
    }
    .tab-btn:hover { color: var(--text); }
    .tab-btn.active { color: var(--text); border-bottom-color: var(--ig-red); }
    .tab-count {
        background: var(--card-subtle);
        border: 1px solid var(--border);
        color: var(--muted);
        font-size: 11px;
        padding: 1px 6px;
        border-radius: 10px;
        margin-left: 5px;
    }
    .tab-pane { display: none; }
    .tab-pane.active { display: block; }

    /* Interactive KPI Cards */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
        gap: 16px;
        margin-bottom: 18px;
    }
    .kpi-card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 18px 20px;
        cursor: pointer;
        transition: border-color 0.15s, transform 0.15s, box-shadow 0.15s;
        position: relative;
    }
    .kpi-card:hover {
        border-color: var(--ig-red);
        transform: translateY(-2px);
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.08);
    }
    .kpi-label { font-size: 11.5px; text-transform: uppercase; color: var(--muted); font-weight: 700; letter-spacing: 0.4px; }
    .kpi-value { font-size: 26px; font-weight: 800; margin: 6px 0 4px; color: var(--text); letter-spacing: -0.5px; }
    .kpi-value.danger { color: var(--ig-red); }
    .kpi-sub { font-size: 12px; color: var(--muted); }
    .kpi-hint { font-size: 11px; color: var(--ig-red); font-weight: 600; margin-top: 8px; opacity: 0.85; }

    .icrc-box { padding: 14px 18px; border-radius: 8px; margin-bottom: 18px; font-size: 13px; }
    .icrc-fail { background: var(--red-bg); border: 1px solid var(--red-border); color: var(--red); }
    .icrc-ok { background: var(--green-bg); border: 1px solid var(--green-border); color: var(--green); }
    .icrc-box ul { margin: 8px 0 0 18px; padding: 0; }
    .icrc-box li { margin-bottom: 6px; }

    .two-col { display: grid; grid-template-columns: 1fr 1.25fr; gap: 18px; margin-bottom: 18px; }
    .trend-grid { display: grid; grid-template-columns: 1fr 1.35fr; gap: 20px; align-items: center; }
    @media (max-width: 980px) { .two-col, .trend-grid { grid-template-columns: 1fr; } }

    .panel {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 20px;
        margin-bottom: 18px;
        overflow-x: auto;
    }
    .panel h2 {
        margin: 0 0 14px;
        font-size: 15px;
        font-weight: 700;
        color: var(--text);
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
    }

    .gate-row { display: flex; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid var(--border); font-size: 13px; }
    .gate-row:last-child { border-bottom: none; }
    .gate-pill { font-size: 10.5px; font-weight: 700; padding: 2px 8px; border-radius: 4px; min-width: 48px; text-align: center; }
    .gate-pass { background: var(--green-bg); color: var(--green); border: 1px solid var(--green-border); }
    .gate-fail { background: var(--red-bg); color: var(--red); border: 1px solid var(--red-border); }
    .gate-title { flex: 1; font-weight: 500; }
    .gate-detail { color: var(--muted); font-size: 12px; }

    .owner-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 16px; }
    .owner-card { background: var(--card-subtle); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; }
    .owner-name { font-weight: 700; font-size: 13px; color: var(--text); margin-bottom: 6px; }
    .owner-stats { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); }

    .filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
    .filters select, .filters input {
        padding: 7px 11px;
        border: 1px solid var(--border);
        border-radius: 6px;
        font-size: 13px;
        background: var(--card-subtle);
        color: var(--text);
        font-family: inherit;
    }
    .filters input { min-width: 260px; }
    .filters input:focus, .filters select:focus { outline: 2px solid var(--ig-red); border-color: transparent; }

    .btn-xs, .btn-inline {
        background: var(--card-subtle);
        color: var(--text);
        border: 1px solid var(--border);
        padding: 3px 9px;
        border-radius: 5px;
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
        font-family: inherit;
        white-space: nowrap;
        transition: all 0.15s;
    }
    .btn-xs:hover, .btn-inline:hover { background: var(--ig-red); border-color: var(--ig-red); color: #FFFFFF; }
    .btn-inline { margin-left: 8px; }
    .btn-playbook { border-color: var(--ig-red); color: var(--ig-red); }
    .btn-playbook:hover { background: var(--ig-red); color: #FFFFFF; }

    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th {
        text-align: left;
        padding: 10px 8px;
        border-bottom: 2px solid var(--border);
        font-size: 11px;
        text-transform: uppercase;
        color: var(--muted);
        letter-spacing: 0.35px;
        white-space: nowrap;
    }
    td { padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }
    tr:hover td { background: var(--row-hover); }
    .row-highlight-red td { background: var(--hl-red); }
    .row-highlight-amber td { background: var(--hl-amber); }
    .glossary-focus td { background: var(--red-bg) !important; transition: background 0.3s ease; }
    .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
    .muted { color: var(--muted); }
    .small { font-size: 12px; }

    .pill { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; white-space: nowrap; }
    .pill-red { background: var(--red-bg); color: var(--red); }
    .pill-amber { background: var(--amber-bg); color: var(--amber); }
    .pill-green { background: var(--green-bg); color: var(--green); }
    .pill-blue { background: var(--blue-bg); color: var(--blue); }
    .pill-purple { background: var(--purple-bg); color: var(--purple); }
    .pill-gray { background: var(--gray-pill-bg); color: var(--gray-pill-txt); }

    .age-badge { display: inline-block; padding: 2px 7px; border-radius: 10px; font-size: 11px; font-weight: 700; }
    .age-high { background: var(--red-bg); color: var(--red); }
    .age-med { background: var(--amber-bg); color: var(--amber); }
    .age-low { background: var(--gray-pill-bg); color: var(--gray-pill-txt); }
    .status-text { font-size: 11px; font-weight: 700; color: var(--text); }

    .subtotal-bar {
        background: var(--card-subtle);
        border: 1px solid var(--border);
        border-radius: 6px;
        padding: 8px 12px;
        font-size: 12.5px;
        margin-bottom: 12px;
        display: flex;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
    }

    .legend { display: flex; gap: 16px; font-size: 12px; color: var(--muted); margin-top: 8px; }
    .legend-dot { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: middle; }

    /* Playbook Modal */
    .modal-overlay {
        display: none;
        position: fixed;
        inset: 0;
        background: var(--modal-backdrop);
        z-index: 1000;
        align-items: center;
        justify-content: center;
        padding: 20px;
    }
    .modal-overlay.open { display: flex; }
    .modal-card {
        background: var(--card);
        color: var(--text);
        border: 1px solid var(--border);
        border-top: 4px solid var(--ig-red);
        border-radius: 10px;
        max-width: 700px;
        width: 100%;
        max-height: 88vh;
        overflow-y: auto;
        padding: 22px 26px;
        box-shadow: 0 20px 45px rgba(0, 0, 0, 0.35);
    }
    .modal-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 12px; }
    .modal-top h3 { margin: 0; font-size: 17px; font-weight: 700; }
    .modal-close {
        background: transparent;
        border: 1px solid var(--border);
        color: var(--muted);
        border-radius: 6px;
        padding: 4px 10px;
        cursor: pointer;
        font-weight: 700;
        font-size: 13px;
    }
    .modal-close:hover { border-color: var(--ig-red); color: var(--ig-red); }
    .modal-meta { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
    .modal-impact {
        background: var(--red-bg);
        border: 1px solid var(--red-border);
        color: var(--red);
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 13px;
        font-weight: 600;
        margin-bottom: 14px;
    }
    .modal-section-title {
        font-size: 11.5px;
        text-transform: uppercase;
        letter-spacing: 0.4px;
        color: var(--muted);
        font-weight: 700;
        margin: 14px 0 6px;
    }
    .modal-card p { margin: 0 0 10px; font-size: 13.5px; }
    .modal-card ul { margin: 0 0 10px 18px; padding: 0; font-size: 13.5px; }
    .modal-card li { margin-bottom: 6px; }
    .modal-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }

    footer { text-align: center; font-size: 12px; color: var(--muted); margin-top: 16px; }
</style>
</head>
<body>
<div class="container">
    <header>
        <div class="brand-title">
            <div class="brand-mark"></div>
            <div>
                <h1>Custody Migration MI Dashboard (FCA CASS 6)</h1>
                <div class="sub">__OMNIBUS_LINK__ Share Dealing Model | Dual Reconciliation Pack | As of: __AS_OF_DATE__</div>
            </div>
        </div>
        <div class="header-actions">
            <div class="__READINESS_CLASS__">Legacy Decommission: __READINESS_LABEL__</div>
            <button class="theme-btn" id="themeToggle" onclick="toggleTheme()">Dark Mode</button>
        </div>
    </header>

    <nav class="tabs">
        <button class="tab-btn active" data-tab="tab-exec" onclick="switchTab('tab-exec')">
            Executive Overview <span class="tab-count">__EXT_BREAK_COUNT__</span>
        </button>
        <button class="tab-btn" data-tab="tab-icrc" onclick="switchTab('tab-icrc')">
            ICRC &amp; Client Ledger <span class="tab-count">__CLIENT_ROW_COUNT__</span>
        </button>
        <button class="tab-btn" data-tab="tab-dual" onclick="switchTab('tab-dual')">
            Depot vs Custodians <span class="tab-count">__DUAL_ROW_COUNT__</span>
        </button>
        <button class="tab-btn" data-tab="tab-mt537" onclick="switchTab('tab-mt537')">
            Pending MT537 / MT548 <span class="tab-count">__MT537_ROW_COUNT__</span>
        </button>
        <button class="tab-btn" data-tab="tab-ca" onclick="switchTab('tab-ca')">
            Corporate Actions <span class="tab-count">__CA_ROW_COUNT__</span>
        </button>
        <button class="tab-btn" data-tab="tab-glossary" onclick="switchTab('tab-glossary')">
            Reference &amp; Glossary <span class="tab-count">__GLOSSARY_COUNT__</span>
        </button>
    </nav>

    <!-- TAB 1: EXECUTIVE OVERVIEW -->
    <section id="tab-exec" class="tab-pane active">
        <div class="kpi-grid">
            <div class="kpi-card" onclick="openDualView('ALL')">
                <div class="kpi-label">Total Assets in Migration</div>
                <div class="kpi-value">__TOTAL_ASSETS_GBP__</div>
                <div class="kpi-sub">__TOTAL_INSTRUMENTS__ instruments across UK, US, EU</div>
                <div class="kpi-hint">View full depot &rarr;</div>
            </div>
            <div class="kpi-card" onclick="openDualView('MIGRATED')">
                <div class="kpi-label">Positions Migrated</div>
                <div class="kpi-value">__PCT_POS_MIGRATED__%</div>
                <div class="kpi-sub">__MIGRATED_INSTRUMENTS__ / __TOTAL_INSTRUMENTS__ instruments (__PCT_VAL_MIGRATED__% by GBP value)</div>
                <div class="kpi-hint">Filter migrated positions &rarr;</div>
            </div>
            <div class="kpi-card" onclick="focusBreakLog('ALL')">
                <div class="kpi-label">Open Migration Breaks</div>
                <div class="kpi-value">__EXT_BREAK_COUNT__</div>
                <div class="kpi-sub">+ __ICRC_BREAK_COUNT__ internal __ICRC_LINK__ break(s)</div>
                <div class="kpi-hint">Jump to all 11 breaks &rarr;</div>
            </div>
            <div class="kpi-card" onclick="focusBreakLog('UNEXPLAINED_SHORTFALL')">
                <div class="kpi-label">T+0 Shortfall Funding (__CASS_6654_LINK__)</div>
                <div class="kpi-value danger">__TOTAL_SHORTFALL_GBP__</div>
                <div class="kpi-sub">__SHORTFALL_COUNT__ unexplained shortfall(s) requiring firm cash today</div>
                <div class="kpi-hint">Filter T+0 shortfalls &rarr;</div>
            </div>
        </div>

        __ICRC_BANNER_HTML__

        <!-- 5-Day Migration Trend Panel -->
        <div class="panel">
            <h2>
                <span>5-Day Migration Velocity &amp; Break Trend (T-4 to T0)</span>
                <span class="muted small">Wave 1A-1C progression across pending settlements and corporate actions</span>
            </h2>
            <div class="trend-grid">
                <div>
                    __TREND_SVG__
                    <div class="legend">
                        <span><span class="legend-dot" style="background:var(--ig-red);"></span>% Positions Migrated</span>
                        <span><span class="legend-dot" style="background:var(--blue-bg); border:1px solid var(--blue);"></span>Open Migration Breaks</span>
                    </div>
                </div>
                <div>
                    <table>
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>Wave</th>
                                <th class="num">Migrated</th>
                                <th class="num">Breaks</th>
                                <th class="num">FOP Pend</th>
                                <th class="num">Shortfall</th>
                                <th>Key Operational Event</th>
                            </tr>
                        </thead>
                        <tbody>
                            __HISTORY_ROWS_HTML__
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <div class="two-col">
            <div class="panel" style="margin-bottom:0;">
                <h2>Legacy Custodian Decommission Gates</h2>
                __GATES_HTML__
            </div>
            <div class="panel" style="margin-bottom:0;">
                <h2>__CASS_6654_LINK__ Shortfall Funding Instruction (T+0)</h2>
                <table>
                    <thead>
                        <tr>
                            <th>Break ID</th>
                            <th>Instrument</th>
                            <th>Mkt</th>
                            <th class="num">Shortfall</th>
                            <th class="num">T-1 Price</th>
                            <th class="num">Funding (GBP)</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        __SHORTFALL_ROWS_HTML__
                    </tbody>
                </table>
            </div>
        </div>

        <div class="panel" id="breakLogPanel">
            <h2>
                <span>Single Migration Break Log (__CASS_6637_LINK__)</span>
                <span class="muted small" id="breakCountLabel">Showing __EXT_BREAK_COUNT__ of __EXT_BREAK_COUNT__ breaks</span>
            </h2>

            <div class="owner-grid">
                __OWNER_CARDS_HTML__
            </div>

            <div class="filters">
                <select id="ownerFilter" onchange="filterBreakTable()">
                    <option value="ALL">All Owners</option>
                    <option value="Broker">Broker</option>
                    <option value="Operations">Operations</option>
                    <option value="Finance Systems">Finance Systems</option>
                </select>
                <select id="categoryFilter" onchange="filterBreakTable()">
                    <option value="ALL">All Categories</option>
                    <option value="UNEXPLAINED_SHORTFALL">UNEXPLAINED_SHORTFALL</option>
                    <option value="SSI_PSET_ERROR">SSI_PSET_ERROR</option>
                    <option value="CA_ISIN_MISMATCH">CA_ISIN_MISMATCH</option>
                    <option value="FOP_IN_TRANSIT">FOP_IN_TRANSIT</option>
                    <option value="RESIDUAL_INCOME">RESIDUAL_INCOME</option>
                </select>
                <button class="btn-xs" onclick="focusBreakLog('ALL')">Reset Filters</button>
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
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    __BREAK_ROWS_HTML__
                </tbody>
            </table>
        </div>
    </section>

    <!-- TAB 2: ICRC & CLIENT LEDGER -->
    <section id="tab-icrc" class="tab-pane">
        <div class="panel">
            <h2>
                <span>Internal Custody Record Check (__CASS_6611_LINK__ / __CASS_6614_LINK__)</span>
                <span class="muted small">Strictly Client Ledger vs Internal Depot (zero custodian input)</span>
            </h2>
            <div class="filters">
                <input type="text" id="icrcSearch" placeholder="Filter by ISIN, Ticker, or BREAK..." oninput="filterSimpleTable('icrcTable', 'icrcSearch')">
                <button class="btn-xs" onclick="document.getElementById('icrcSearch').value='BREAK'; filterSimpleTable('icrcTable','icrcSearch');">Breaks Only</button>
                <button class="btn-xs" onclick="document.getElementById('icrcSearch').value=''; filterSimpleTable('icrcTable','icrcSearch');">Reset</button>
            </div>
            <table id="icrcTable">
                <thead>
                    <tr>
                        <th>__ISIN_LINK__</th>
                        <th>Ticker</th>
                        <th>Mkt</th>
                        <th class="num">Client Ledger Total</th>
                        <th class="num">Internal Depot</th>
                        <th class="num">Variance (Units)</th>
                        <th>Status</th>
                        <th>Sub-Ledger</th>
                    </tr>
                </thead>
                <tbody>
                    __ICRC_ROWS_HTML__
                </tbody>
            </table>
        </div>

        <div class="panel">
            <h2>
                <span>Underlying Client Sub-Ledger (client_ledger.csv)</span>
                <span class="muted small">Individual client positions backing the __OMNIBUS_LINK__ depot</span>
            </h2>
            <div class="filters">
                <input type="text" id="clientSearch" placeholder="Filter by ISIN, Ticker, or Client ID (e.g. GB0002875804)..." oninput="filterClientTable()">
                <button class="btn-xs" onclick="document.getElementById('clientSearch').value=''; filterClientTable();">Clear Filter</button>
            </div>
            <div class="subtotal-bar">
                <span id="clientCountSummary">Showing __CLIENT_ROW_COUNT__ positions</span>
                <span>Filtered Units Subtotal: <strong class="mono" id="clientUnitsSubtotal">-</strong></span>
            </div>
            <table id="clientTable">
                <thead>
                    <tr>
                        <th>Client ID</th>
                        <th>ISIN</th>
                        <th>Ticker</th>
                        <th>Mkt</th>
                        <th>CCY</th>
                        <th class="num">Units</th>
                        <th>As Of Date</th>
                    </tr>
                </thead>
                <tbody>
                    __CLIENT_ROWS_HTML__
                </tbody>
            </table>
        </div>
    </section>

    <!-- TAB 3: DEPOT VS CUSTODIANS -->
    <section id="tab-dual" class="tab-pane">
        <div class="panel">
            <h2>
                <span>Dual External Custody Reconciliation Source (__CASS_6637_LINK__)</span>
                <span class="muted small" id="dualCountLabel">Internal Depot vs (Legacy __MT535_LINK__ + New __MT535_LINK__)</span>
            </h2>
            <div class="filters">
                <input type="text" id="dualSearch" placeholder="Filter by ISIN, Ticker, or Market (e.g. DGE, ULVR)..." oninput="filterDualTable()">
                <select id="dualStatusFilter" onchange="filterDualTable()">
                    <option value="ALL">All Positions</option>
                    <option value="MIGRATED">Migrated to New Custodian Only (19)</option>
                    <option value="NOT_MIGRATED">Not Yet at New Custodian</option>
                </select>
                <button class="btn-xs" onclick="document.getElementById('dualSearch').value=''; document.getElementById('dualStatusFilter').value='ALL'; filterDualTable();">Reset</button>
            </div>
            <table id="dualTable">
                <thead>
                    <tr>
                        <th>ISIN</th>
                        <th>Ticker</th>
                        <th>Mkt</th>
                        <th class="num">Internal Depot</th>
                        <th class="num">Legacy MT535</th>
                        <th class="num">New MT535</th>
                        <th class="num">Custodian Total</th>
                        <th class="num">Unit Diff</th>
                        <th class="num">T-1 Close</th>
                        <th class="num">GBP Value</th>
                    </tr>
                </thead>
                <tbody>
                    __DUAL_ROWS_HTML__
                </tbody>
            </table>
        </div>

        <div class="panel">
            <h2>
                <span>Legacy Residual Cash / Income Tails (__CASS_7_LINK__ Interface)</span>
                <span class="muted small">Production source: __MT940_LINK__ / __MT566_LINK__ (blocks Legacy account closure)</span>
            </h2>
            <table>
                <thead>
                    <tr>
                        <th>Account ID</th>
                        <th>ISIN</th>
                        <th>Ticker</th>
                        <th>Mkt</th>
                        <th class="num">Cash Amount</th>
                        <th class="num">GBP Equiv</th>
                        <th>First Detected</th>
                        <th>Narrative</th>
                    </tr>
                </thead>
                <tbody>
                    __TAILS_ROWS_HTML__
                </tbody>
            </table>
        </div>
    </section>

    <!-- TAB 4: PENDING INSTRUCTIONS MT537/MT548 -->
    <section id="tab-mt537" class="tab-pane">
        <div class="panel">
            <h2>
                <span>Open Settlement &amp; Migration Instructions (__MT537_LINK__ / __MT548_LINK__)</span>
                <span class="muted small">Includes __FOP_LINK__ PEND, __SSI_LINK__/__PSET_LINK__ REJT, and future-dated __DVP_LINK__ MACH</span>
            </h2>
            <div class="filters">
                <input type="text" id="mt537Search" placeholder="Filter by ISIN, Ticker, Ref, or Status (PEND/REJT/MACH)..." oninput="filterSimpleTable('mt537Table', 'mt537Search')">
                <button class="btn-xs" onclick="document.getElementById('mt537Search').value=''; filterSimpleTable('mt537Table','mt537Search');">Reset</button>
            </div>
            <table id="mt537Table">
                <thead>
                    <tr>
                        <th>Instruction Ref</th>
                        <th>Type</th>
                        <th>ISIN</th>
                        <th>Ticker</th>
                        <th>Mkt</th>
                        <th class="num">Units</th>
                        <th>Instr Date</th>
                        <th>ISD</th>
                        <th>MT548 Status</th>
                        <th>Reason Code</th>
                    </tr>
                </thead>
                <tbody>
                    __MT537_ROWS_HTML__
                </tbody>
            </table>
        </div>
    </section>

    <!-- TAB 5: CORPORATE ACTIONS LIFECYCLE -->
    <section id="tab-ca" class="tab-pane">
        <div class="panel">
            <h2>
                <span>Corporate Actions Migration Calendar (__MT564_LINK__ / __MT566_LINK__)</span>
                <span class="muted small">Lifecycle tracking across __EX_DATE_LINK__, __RECORD_DATE_LINK__, and __PAY_DATE_LINK__</span>
            </h2>
            <div class="filters">
                <input type="text" id="caSearch" placeholder="Filter by Ticker, ISIN, Event Type, or Stage..." oninput="filterSimpleTable('caTable', 'caSearch')">
                <button class="btn-xs" onclick="document.getElementById('caSearch').value=''; filterSimpleTable('caTable','caSearch');">Reset</button>
            </div>
            <table id="caTable">
                <thead>
                    <tr>
                        <th>CA Ref</th>
                        <th>Instrument</th>
                        <th>Mkt</th>
                        <th>Event Type</th>
                        <th>__EX_DATE_LINK__</th>
                        <th>__RECORD_DATE_LINK__</th>
                        <th>__PAY_DATE_LINK__</th>
                        <th>Migration Stage</th>
                        <th>CASS Impact</th>
                        <th>Operational Details</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>
                    __CA_ROWS_HTML__
                </tbody>
            </table>
        </div>
    </section>

    <!-- TAB 6: REFERENCE & GLOSSARY -->
    <section id="tab-glossary" class="tab-pane">
        <div class="panel">
            <h2>
                <span>Quick Reference Search (ISO 15022, ISO 20022, FCA CASS 6 / 7, Corporate Actions)</span>
                <span class="muted small">Click any dotted code across the dashboard to jump directly here</span>
            </h2>
            <div class="filters" style="margin-bottom:0;">
                <input type="text" id="glossarySearch" placeholder="Search code, rule, or CA term (e.g. MT537, semt.018, CASS 6.6.54R, Market Claim)..." oninput="filterGlossary()">
                <button class="btn-xs" onclick="clearGlossaryFilter()">Show All</button>
            </div>
        </div>

        <div class="panel">
            <h2>
                <span>1. SWIFT ISO 15022 (MT) &amp; ISO 20022 Message Mapping</span>
                <span class="muted small">Core custody, settlement, corporate action, and cash messages</span>
            </h2>
            <table>
                <thead>
                    <tr>
                        <th style="width:150px;">ISO 15022 (MT)</th>
                        <th style="width:120px;">ISO 20022</th>
                        <th style="width:240px;">Message Name</th>
                        <th>Role in Custody Migration</th>
                    </tr>
                </thead>
                <tbody>
                    __MT_GLOSSARY_ROWS__
                </tbody>
            </table>
        </div>

        <div class="panel">
            <h2>
                <span>2. Settlement Status &amp; Reason Codes (ISO 15022)</span>
                <span class="muted small">MT548 / sese.024 statuses and rejection qualifiers</span>
            </h2>
            <table>
                <thead>
                    <tr>
                        <th style="width:150px;">Code</th>
                        <th style="width:180px;">Source</th>
                        <th style="width:200px;">Meaning</th>
                        <th>Operational Action</th>
                    </tr>
                </thead>
                <tbody>
                    __ISO_STATUS_ROWS__
                </tbody>
            </table>
        </div>

        <div class="panel">
            <h2>
                <span>3. FCA CASS Rules &amp; Custody Acronyms</span>
                <span class="muted small">UK regulatory framework and omnibus share dealing terminology</span>
            </h2>
            <table>
                <thead>
                    <tr>
                        <th style="width:150px;">Rule / Term</th>
                        <th style="width:180px;">Category</th>
                        <th style="width:240px;">Full Name</th>
                        <th>Practical Meaning &amp; Control Impact</th>
                    </tr>
                </thead>
                <tbody>
                    __CASS_GLOSSARY_ROWS__
                </tbody>
            </table>
        </div>

        <div class="panel">
            <h2>
                <span>4. Corporate Actions Terminology</span>
                <span class="muted small">Key dates, mandatory/voluntary events, and settlement claims</span>
            </h2>
            <table>
                <thead>
                    <tr>
                        <th style="width:150px;">Term</th>
                        <th style="width:180px;">Category</th>
                        <th style="width:240px;">Full Name</th>
                        <th>Impact on Custody Migration &amp; CASS</th>
                    </tr>
                </thead>
                <tbody>
                    __CA_GLOSSARY_ROWS__
                </tbody>
            </table>
        </div>
    </section>

    <footer>
        Synthetic prototype data generated for demonstration purposes only. Not based on live client or firm records.
    </footer>
</div>

<!-- CASS 6 DECISION PLAYBOOK MODAL -->
<div class="modal-overlay" id="playbookModal" onclick="if(event.target === this) closePlaybook()">
    <div class="modal-card">
        <div class="modal-top">
            <h3 id="pbTitle">Playbook</h3>
            <button class="modal-close" onclick="closePlaybook()">ESC / Close</button>
        </div>
        <div class="modal-meta">
            <span class="pill pill-gray clickable-pill" id="pbRule" title="Open rule in Glossary"></span>
            <span class="pill pill-blue" id="pbOwner"></span>
        </div>
        <div class="modal-impact" id="pbImpact"></div>
        <div class="modal-section-title">Situation Summary</div>
        <p id="pbSummary"></p>
        <div class="modal-section-title">Probable Root Causes / Hypotheses</div>
        <ul id="pbHypotheses"></ul>
        <div class="modal-section-title">Required Resolution &amp; Escalation Steps</div>
        <ul id="pbSteps"></ul>
        <div class="modal-section-title">Related Reference Codes (Click to open Glossary)</div>
        <div class="modal-tags" id="pbTags"></div>
    </div>
</div>

<script>
const PLAYBOOK = __PLAYBOOK_JSON__;

// Interactive KPI Card Handlers
function focusBreakLog(category) {
    switchTab("tab-exec");
    document.getElementById("ownerFilter").value = "ALL";
    document.getElementById("categoryFilter").value = category;
    filterBreakTable();
    document.getElementById("breakLogPanel").scrollIntoView({ behavior: "smooth", block: "start" });
}

function openDualView(statusMode) {
    switchTab("tab-dual");
    document.getElementById("dualSearch").value = "";
    document.getElementById("dualStatusFilter").value = statusMode;
    filterDualTable();
}

function openPlaybook(key) {
    const item = PLAYBOOK[key];
    if (!item) return;
    document.getElementById("pbTitle").textContent = item.title;

    const ruleEl = document.getElementById("pbRule");
    ruleEl.textContent = item.rule_label || item.rule;
    ruleEl.onclick = () => jumpToGlossary(item.rule);

    document.getElementById("pbOwner").textContent = "Owner: " + item.owner;
    document.getElementById("pbImpact").textContent = item.impact;
    document.getElementById("pbSummary").textContent = item.summary;

    const hypList = document.getElementById("pbHypotheses");
    hypList.innerHTML = "";
    item.hypotheses.forEach(h => {
        const li = document.createElement("li");
        li.textContent = h;
        hypList.appendChild(li);
    });

    const stepList = document.getElementById("pbSteps");
    stepList.innerHTML = "";
    item.steps.forEach(s => {
        const li = document.createElement("li");
        li.textContent = s;
        stepList.appendChild(li);
    });

    const tagsEl = document.getElementById("pbTags");
    tagsEl.innerHTML = "";
    (item.related_terms || []).forEach(term => {
        const btn = document.createElement("button");
        btn.className = "btn-xs";
        btn.textContent = term + " ->";
        btn.onclick = () => jumpToGlossary(term);
        tagsEl.appendChild(btn);
    });

    document.getElementById("playbookModal").classList.add("open");
}

function closePlaybook() {
    document.getElementById("playbookModal").classList.remove("open");
}

document.addEventListener("keydown", e => {
    if (e.key === "Escape") closePlaybook();
});

function jumpToGlossary(term) {
    closePlaybook();
    switchTab("tab-glossary");
    const input = document.getElementById("glossarySearch");
    input.value = "";
    filterGlossary();

    const rows = document.querySelectorAll(".glossary-row");
    rows.forEach(r => r.classList.remove("glossary-focus"));

    const needle = term.toLowerCase();
    let targetRow = null;
    rows.forEach(r => {
        const t = (r.dataset.term || "").toLowerCase();
        if (t === needle || (!targetRow && t.includes(needle))) {
            targetRow = r;
        }
    });

    if (targetRow) {
        targetRow.classList.add("glossary-focus");
        targetRow.scrollIntoView({ behavior: "smooth", block: "center" });
    } else {
        input.value = term;
        filterGlossary();
    }
}

function filterGlossary() {
    const q = document.getElementById("glossarySearch").value.trim().toLowerCase();
    const rows = document.querySelectorAll(".glossary-row");
    rows.forEach(row => {
        row.classList.remove("glossary-focus");
        const hay = (row.dataset.search || row.textContent).toLowerCase();
        row.style.display = !q || hay.includes(q) ? "" : "none";
    });
}

function clearGlossaryFilter() {
    document.getElementById("glossarySearch").value = "";
    filterGlossary();
}

function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const btn = document.getElementById("themeToggle");
    btn.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
    localStorage.setItem("cass6_dashboard_theme", theme);
}

function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(current === "dark" ? "light" : "dark");
}

(function init() {
    const saved = localStorage.getItem("cass6_dashboard_theme");
    if (saved === "dark" || saved === "light") {
        applyTheme(saved);
    }
    filterClientTable();
})();

function switchTab(tabId) {
    document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.getElementById(tabId).classList.add("active");
    const activeBtn = document.querySelector(`.tab-btn[data-tab="${tabId}"]`);
    if (activeBtn) activeBtn.classList.add("active");
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function drillDown(tabId, query) {
    switchTab(tabId);
    if (tabId === "tab-icrc") {
        document.getElementById("icrcSearch").value = query;
        filterSimpleTable("icrcTable", "icrcSearch");
        document.getElementById("clientSearch").value = query;
        filterClientTable();
    } else if (tabId === "tab-dual") {
        document.getElementById("dualStatusFilter").value = "ALL";
        document.getElementById("dualSearch").value = query;
        filterDualTable();
    } else if (tabId === "tab-mt537") {
        document.getElementById("mt537Search").value = query;
        filterSimpleTable("mt537Table", "mt537Search");
    }
}

function filterClientByIsin(isin) {
    const input = document.getElementById("clientSearch");
    input.value = isin;
    filterClientTable();
    document.getElementById("clientTable").scrollIntoView({ behavior: "smooth", block: "start" });
}

function filterBreakTable() {
    const owner = document.getElementById("ownerFilter").value;
    const category = document.getElementById("categoryFilter").value;
    const rows = document.querySelectorAll("#breakTable tbody tr");
    let visible = 0;
    rows.forEach(row => {
        const matchOwner = owner === "ALL" || row.dataset.owner === owner;
        const matchCat = category === "ALL" || row.dataset.category === category;
        if (matchOwner && matchCat) {
            row.style.display = "";
            visible++;
        } else {
            row.style.display = "none";
        }
    });
    document.getElementById("breakCountLabel").textContent = `Showing ${visible} of ${rows.length} breaks`;
}

function filterDualTable() {
    const q = document.getElementById("dualSearch").value.trim().toLowerCase();
    const statusMode = document.getElementById("dualStatusFilter").value;
    const rows = document.querySelectorAll("#dualTable tbody tr");
    let visible = 0;
    rows.forEach(row => {
        const hay = (row.dataset.search || row.textContent).toLowerCase();
        const isMig = row.dataset.migrated === "yes";
        const matchSearch = !q || hay.includes(q);
        const matchStatus =
            statusMode === "ALL" ||
            (statusMode === "MIGRATED" && isMig) ||
            (statusMode === "NOT_MIGRATED" && !isMig);
        if (matchSearch && matchStatus) {
            row.style.display = "";
            visible++;
        } else {
            row.style.display = "none";
        }
    });
    document.getElementById("dualCountLabel").textContent = `Showing ${visible} of ${rows.length} rows`;
}

function filterSimpleTable(tableId, inputId) {
    const q = document.getElementById(inputId).value.trim().toLowerCase();
    const rows = document.querySelectorAll(`#${tableId} tbody tr`);
    rows.forEach(row => {
        const hay = (row.dataset.search || row.textContent).toLowerCase();
        row.style.display = !q || hay.includes(q) ? "" : "none";
    });
}

function filterClientTable() {
    const q = document.getElementById("clientSearch").value.trim().toLowerCase();
    const rows = document.querySelectorAll("#clientTable tbody tr");
    let visible = 0;
    let unitsSum = 0;
    rows.forEach(row => {
        const hay = `${row.dataset.isin} ${row.dataset.client} ${row.dataset.ticker}`.toLowerCase();
        if (!q || hay.includes(q)) {
            row.style.display = "";
            visible++;
            unitsSum += parseFloat(row.dataset.units || "0");
        } else {
            row.style.display = "none";
        }
    });
    document.getElementById("clientCountSummary").textContent = `Showing ${visible} of ${rows.length} client positions`;
    document.getElementById("clientUnitsSubtotal").textContent = unitsSum.toLocaleString("en-GB") + " units";
}
</script>
</body>
</html>
"""

    replacements = {
        "__AS_OF_DATE__": esc(as_of_date),
        "__READINESS_CLASS__": readiness_class,
        "__READINESS_LABEL__": esc(readiness_label),
        "__TOTAL_ASSETS_GBP__": fmt_gbp(total_assets_gbp),
        "__TOTAL_INSTRUMENTS__": str(total_instruments),
        "__PCT_POS_MIGRATED__": f"{pct_pos_migrated:.1f}",
        "__MIGRATED_INSTRUMENTS__": str(migrated_instruments),
        "__PCT_VAL_MIGRATED__": f"{pct_value_migrated:.1f}",
        "__EXT_BREAK_COUNT__": str(ext_break_count),
        "__ICRC_BREAK_COUNT__": str(icrc_break_count),
        "__TOTAL_SHORTFALL_GBP__": fmt_gbp(total_shortfall_gbp),
        "__SHORTFALL_COUNT__": str(shortfall_count),
        "__CLIENT_ROW_COUNT__": str(len(client_ledger)),
        "__DUAL_ROW_COUNT__": str(len(dual_df)),
        "__MT537_ROW_COUNT__": str(len(pending_mt537)),
        "__CA_ROW_COUNT__": str(len(ca_calendar)),
        "__GLOSSARY_COUNT__": str(total_glossary_terms),
        "__ICRC_BANNER_HTML__": icrc_banner_html,
        "__TREND_SVG__": trend_svg,
        "__HISTORY_ROWS_HTML__": history_rows_html,
        "__GATES_HTML__": gates_html,
        "__SHORTFALL_ROWS_HTML__": shortfall_rows_html,
        "__OWNER_CARDS_HTML__": owner_cards_html,
        "__BREAK_ROWS_HTML__": break_rows_html,
        "__ICRC_ROWS_HTML__": icrc_rows_html,
        "__CLIENT_ROWS_HTML__": client_rows_html,
        "__DUAL_ROWS_HTML__": dual_rows_html,
        "__TAILS_ROWS_HTML__": tails_rows_html,
        "__MT537_ROWS_HTML__": mt537_rows_html,
        "__CA_ROWS_HTML__": ca_rows_html,
        "__MT_GLOSSARY_ROWS__": mt_glossary_rows,
        "__ISO_STATUS_ROWS__": iso_status_rows,
        "__CASS_GLOSSARY_ROWS__": cass_glossary_rows,
        "__CA_GLOSSARY_ROWS__": ca_glossary_rows,
        "__PLAYBOOK_JSON__": playbook_json,
        # Cross-reference links
        "__OMNIBUS_LINK__": ref_link("Omnibus"),
        "__ICRC_LINK__": ref_link("ICRC"),
        "__CASS_6611_LINK__": ref_link("CASS 6.6.11R"),
        "__CASS_6614_LINK__": ref_link("CASS 6.6.14R"),
        "__CASS_6637_LINK__": ref_link("CASS 6.6.37R"),
        "__CASS_6654_LINK__": ref_link("CASS 6.6.54R"),
        "__CASS_7_LINK__": ref_link("CASS 7"),
        "__ISIN_LINK__": ref_link("ISIN"),
        "__MT535_LINK__": ref_link("MT535"),
        "__MT537_LINK__": ref_link("MT537"),
        "__MT548_LINK__": ref_link("MT548"),
        "__MT564_LINK__": ref_link("MT564"),
        "__MT566_LINK__": ref_link("MT566"),
        "__MT940_LINK__": ref_link("MT940 / MT950", "MT940"),
        "__FOP_LINK__": ref_link("FOP"),
        "__DVP_LINK__": ref_link("DvP"),
        "__SSI_LINK__": ref_link("SSI"),
        "__PSET_LINK__": ref_link("PSET"),
        "__EX_DATE_LINK__": ref_link("Ex-Date"),
        "__RECORD_DATE_LINK__": ref_link("Record Date"),
        "__PAY_DATE_LINK__": ref_link("Pay Date"),
    }

    html_doc = html_template
    for key, value in replacements.items():
        html_doc = html_doc.replace(key, value)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DASHBOARD_FILE.write_text(html_doc, encoding="utf-8")
    print(f"Full Dashboard (Trend + CA Lifecycle + Interactive KPIs + Glossary) generated: {DASHBOARD_FILE.resolve()}")


if __name__ == "__main__":
    main()