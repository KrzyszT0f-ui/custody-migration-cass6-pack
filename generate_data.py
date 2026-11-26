"""
Deterministic synthetic data generator for FCA CASS 6 Custody Migration prototype.
Generates 8 CSV files in ./data/:
- 6 core T0 reconciliation files (client ledger, depot, Legacy/New MT535, MT537, T-1 prices)
- 1 5-day migration trend file (migration_history_5d.csv)
- 1 corporate actions lifecycle calendar (corporate_actions_calendar.csv)
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

# Configuration
SEED = 42
AS_OF_DATE = date(2026, 11, 26)
T_MINUS_1 = AS_OF_DATE - timedelta(days=1)
DATA_DIR = Path("data")

FX_TO_GBP = {
    "GBP": 1.0000,
    "USD": 0.7850,
    "EUR": 0.8550,
}

# 30 realistic instruments across UK, US, and EU markets
# Format: (isin, ticker, name, market, currency, close_price_t1)
INSTRUMENTS = [
    # UK Market (10)
    ("GB0002875804", "BATS", "British American Tobacco", "UK", "GBP", 28.40),
    ("GB00B03MLX29", "SHEL", "Shell plc", "UK", "GBP", 26.15),
    ("GB0009895292", "AZN", "AstraZeneca plc", "UK", "GBP", 112.50),
    ("GB0005405286", "HSBA", "HSBC Holdings plc", "UK", "GBP", 7.10),
    ("GB00B10RZP78", "ULVR", "Unilever plc", "UK", "GBP", 45.80),
    ("GB0007980591", "BP", "BP plc", "UK", "GBP", 4.15),
    ("GB0002374006", "DGE", "Diageo plc", "UK", "GBP", 24.90),
    ("GB0007188757", "RIO", "Rio Tinto plc", "UK", "GBP", 49.20),
    ("GB00BN7SWP63", "GSK", "GSK plc", "UK", "GBP", 14.35),
    ("GB0031348658", "BARC", "Barclays plc", "UK", "GBP", 2.65),
    # US Market (10)
    ("US0378331005", "AAPL", "Apple Inc", "US", "USD", 228.50),
    ("US5949181045", "MSFT", "Microsoft Corp", "US", "USD", 418.20),
    ("US67066G1040", "NVDA", "NVIDIA Corp", "US", "USD", 136.40),
    ("US0231351067", "AMZN", "Amazon.com Inc", "US", "USD", 204.80),
    ("US02079K3059", "GOOGL", "Alphabet Inc", "US", "USD", 174.10),
    ("US30303M1027", "META", "Meta Platforms Inc", "US", "USD", 582.00),
    ("US88160R1014", "TSLA", "Tesla Inc", "US", "USD", 338.90),
    ("US46625H1005", "JPM", "JPMorgan Chase", "US", "USD", 242.60),
    ("US92826C8394", "V", "Visa Inc", "US", "USD", 310.25),
    ("US4781601046", "JNJ", "Johnson & Johnson", "US", "USD", 154.70),
    # EU Market (10)
    ("DE0007164600", "SAP", "SAP SE", "EU", "EUR", 224.30),
    ("NL0010273215", "ASML", "ASML Holding NV", "EU", "EUR", 652.00),
    ("FR0000121014", "MC", "LVMH Moet Hennessy", "EU", "EUR", 612.40),
    ("DE0007236101", "SIE", "Siemens AG", "EU", "EUR", 186.50),
    ("FR0000120271", "TTE", "TotalEnergies SE", "EU", "EUR", 56.80),
    ("DE0008404005", "ALV", "Allianz SE", "EU", "EUR", 294.10),
    ("FR0000120578", "SAN", "Sanofi SA", "EU", "EUR", 93.40),
    ("NL0000235190", "AIR", "Airbus SE", "EU", "EUR", 144.20),
    ("DE0005557508", "DTE", "Deutsche Telekom AG", "EU", "EUR", 29.15),
    ("FR0000120073", "AI", "Air Liquide SA", "EU", "EUR", 162.80),
]

# Post-split new ISINs for Scenario 4 (CA mapping gap: 10-for-1 reverse split)
CA_SPLIT_MAP = {
    "GB0002374006": ("GB00BN99RS01", 10),  # DGE 10:1 reverse split
    "US88160R1014": ("US88160R9999", 10),  # TSLA 10:1 reverse split
}


def generate_client_ledger(rng: random.Random) -> pd.DataFrame:
    """Generate ~250 client positions across 45 clients and 30 instruments."""
    clients = [f"CL{i:04d}" for i in range(1, 46)]
    rows = []

    for isin, ticker, _, market, currency, _ in INSTRUMENTS:
        chosen_clients = rng.sample(clients, 4)
        for cid in chosen_clients:
            units = rng.randint(5, 40) * 10
            rows.append({
                "client_id": cid,
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": currency,
                "units": float(units),
                "as_of_date": AS_OF_DATE.isoformat(),
            })

    existing_pairs = {(r["client_id"], r["isin"]) for r in rows}
    while len(rows) < 250:
        cid = rng.choice(clients)
        isin, ticker, _, market, currency, _ = rng.choice(INSTRUMENTS)
        if (cid, isin) in existing_pairs:
            continue
        existing_pairs.add((cid, isin))
        units = rng.randint(2, 35) * 10
        rows.append({
            "client_id": cid,
            "isin": isin,
            "ticker": ticker,
            "market": market,
            "currency": currency,
            "units": float(units),
            "as_of_date": AS_OF_DATE.isoformat(),
        })

    return pd.DataFrame(rows).sort_values(["isin", "client_id"]).reset_index(drop=True)


def build_internal_depot(client_ledger: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Aggregate client ledger to internal omnibus depot level and inject 1 ICRC break."""
    depot = (
        client_ledger.groupby(["isin", "ticker", "market", "currency"], as_index=False)["units"]
        .sum()
        .rename(columns={"units": "depot_units"})
    )
    depot["as_of_date"] = AS_OF_DATE.isoformat()

    icrc_isin = "GB0002875804"
    icrc_diff = -150.0
    depot.loc[depot["isin"] == icrc_isin, "depot_units"] += icrc_diff

    icrc_meta = {"isin": icrc_isin, "ticker": "BATS", "depot_minus_client": icrc_diff}
    return depot, icrc_meta


def build_custodian_and_pending_files(
    internal_depot: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    """Distribute internal_depot positions across Legacy, New, and Pending MT537."""
    fop_in_transit_isins = {"GB00B03MLX29", "US0378331005", "DE0007164600"}  # SHEL, AAPL, SAP (3)
    ssi_pset_error_isins = {"GB0009895292", "US5949181045"}                  # AZN, MSFT (2)
    ca_mismatch_isins = set(CA_SPLIT_MAP.keys())                             # DGE, TSLA (2)
    residual_income_isins = {"GB0005405286", "NL0010273215"}                 # HSBA, ASML (2)
    shortfall_specs = {
        "GB00B10RZP78": 200.0,   # ULVR
        "US67066G1040": 75.0,    # NVDA
    }
    clean_legacy_isins = {
        "GB0007980591",  # BP
        "GB0007188757",  # RIO
        "US0231351067",  # AMZN
        "FR0000121014",  # MC
        "DE0007236101",  # SIE
        "FR0000120271",  # TTE
    }

    legacy_rows, new_rows, pending_rows, audit_log = [], [], [], []
    instr_seq = 1001

    for _, row in internal_depot.iterrows():
        isin = row["isin"]
        ticker = row["ticker"]
        market = row["market"]
        ccy = row["currency"]
        units = float(row["depot_units"])

        if isin in fop_in_transit_isins:
            age = 2 if market == "UK" else 3
            instr_date = (AS_OF_DATE - timedelta(days=age)).isoformat()
            pending_rows.append({
                "instruction_ref": f"FOP-{instr_seq}",
                "instruction_type": "FOP_MIGRATION",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "units": units,
                "instruction_date": instr_date,
                "intended_settlement_date": AS_OF_DATE.isoformat(),
                "mt548_status": "PEND",
                "mt548_reason": "IN_TRANSIT_CSD",
                "counterparty_bic": "NEWCUSTGB2L",
            })
            audit_log.append(f"FOP_IN_TRANSIT: {ticker} ({isin}) | {units:.0f} units | age {age}d")
            instr_seq += 1

        elif isin in ssi_pset_error_isins:
            age = 4 if market == "UK" else 5
            instr_date = (AS_OF_DATE - timedelta(days=age)).isoformat()
            legacy_rows.append({
                "custodian": "LEGACY_CUSTODIAN",
                "account_id": f"LEG-OMN-{market}",
                "record_type": "SECURITY",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": units,
                "cash_amount": 0.0,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": instr_date,
                "narrative": "Held at legacy pending SSI fix",
            })
            pending_rows.append({
                "instruction_ref": f"FOP-{instr_seq}",
                "instruction_type": "FOP_MIGRATION",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "units": units,
                "instruction_date": instr_date,
                "intended_settlement_date": (AS_OF_DATE - timedelta(days=age - 1)).isoformat(),
                "mt548_status": "REJT",
                "mt548_reason": "ICAG_PSET_MISMATCH",
                "counterparty_bic": "NEWCUSTGB2L",
            })
            audit_log.append(f"SSI_PSET_ERROR: {ticker} ({isin}) | {units:.0f} units at Legacy | REJT age {age}d")
            instr_seq += 1

        elif isin in ca_mismatch_isins:
            new_isin, ratio = CA_SPLIT_MAP[isin]
            post_split_units = units / ratio
            ca_date = (AS_OF_DATE - timedelta(days=3)).isoformat()
            new_rows.append({
                "custodian": "NEW_CUSTODIAN",
                "account_id": f"NEW-OMN-{market}",
                "record_type": "SECURITY",
                "isin": new_isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": post_split_units,
                "cash_amount": 0.0,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": ca_date,
                "narrative": f"Post {ratio}:1 reverse split from {isin}",
            })
            audit_log.append(
                f"CA_ISIN_MISMATCH: {ticker} | Old {isin} ({units:.0f}) vs New {new_isin} ({post_split_units:.0f})"
            )

        elif isin in residual_income_isins:
            new_rows.append({
                "custodian": "NEW_CUSTODIAN",
                "account_id": f"NEW-OMN-{market}",
                "record_type": "SECURITY",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": units,
                "cash_amount": 0.0,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": AS_OF_DATE.isoformat(),
                "narrative": "Migrated clean",
            })
            tail_amt = 142.80 if ccy == "GBP" else 96.50
            tail_date = (AS_OF_DATE - timedelta(days=3)).isoformat()  # 2026-11-23 (Pay Date)
            legacy_rows.append({
                "custodian": "LEGACY_CUSTODIAN",
                "account_id": f"LEG-OMN-{market}",
                "record_type": "RESIDUAL_CASH_TAIL",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": 0.0,
                "cash_amount": tail_amt,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": tail_date,
                "narrative": "Residual dividend tail blocking account closure (CASS 7 interface)",
            })
            audit_log.append(
                f"RESIDUAL_INCOME: {ticker} ({isin}) | Stock migrated, {tail_amt:.2f} {ccy} tail at Legacy (3d)"
            )

        elif isin in shortfall_specs:
            missing_units = shortfall_specs[isin]
            held_units = units - missing_units
            detect_date = (AS_OF_DATE - timedelta(days=1)).isoformat()
            new_rows.append({
                "custodian": "NEW_CUSTODIAN",
                "account_id": f"NEW-OMN-{market}",
                "record_type": "SECURITY",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": held_units,
                "cash_amount": 0.0,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": detect_date,
                "narrative": "Migrated balance",
            })
            audit_log.append(
                f"UNEXPLAINED_SHORTFALL: {ticker} ({isin}) | Depot {units:.0f} vs New {held_units:.0f} "
                f"(Shortfall: -{missing_units:.0f})"
            )

        elif isin in clean_legacy_isins:
            legacy_rows.append({
                "custodian": "LEGACY_CUSTODIAN",
                "account_id": f"LEG-OMN-{market}",
                "record_type": "SECURITY",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": units,
                "cash_amount": 0.0,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": AS_OF_DATE.isoformat(),
                "narrative": "Scheduled Wave 2 migration",
            })

        else:
            new_rows.append({
                "custodian": "NEW_CUSTODIAN",
                "account_id": f"NEW-OMN-{market}",
                "record_type": "SECURITY",
                "isin": isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "units": units,
                "cash_amount": 0.0,
                "statement_date": AS_OF_DATE.isoformat(),
                "first_detected_date": AS_OF_DATE.isoformat(),
                "narrative": "Migrated clean",
            })

    pending_rows.append({
        "instruction_ref": f"DVP-{instr_seq}",
        "instruction_type": "DVP_CLIENT_TRADE",
        "isin": "US02079K3059",
        "ticker": "GOOGL",
        "market": "US",
        "units": 50.0,
        "instruction_date": AS_OF_DATE.isoformat(),
        "intended_settlement_date": (AS_OF_DATE + timedelta(days=1)).isoformat(),
        "mt548_status": "MACH",
        "mt548_reason": "SETTLEMENT_FUTURE_DATED",
        "counterparty_bic": "NEWCUSTGB2L",
    })

    return (
        pd.DataFrame(legacy_rows),
        pd.DataFrame(new_rows),
        pd.DataFrame(pending_rows),
        audit_log,
    )


def build_market_prices() -> pd.DataFrame:
    """Generate T-1 closing prices and FX to GBP for all 30 base ISINs + 2 post-split ISINs."""
    rows = []
    for isin, ticker, _, market, ccy, price in INSTRUMENTS:
        rows.append({
            "isin": isin,
            "ticker": ticker,
            "market": market,
            "currency": ccy,
            "close_price_t1": price,
            "fx_to_gbp": FX_TO_GBP[ccy],
            "price_date": T_MINUS_1.isoformat(),
        })
        if isin in CA_SPLIT_MAP:
            new_isin, ratio = CA_SPLIT_MAP[isin]
            rows.append({
                "isin": new_isin,
                "ticker": ticker,
                "market": market,
                "currency": ccy,
                "close_price_t1": round(price * ratio, 4),
                "fx_to_gbp": FX_TO_GBP[ccy],
                "price_date": T_MINUS_1.isoformat(),
            })

    return pd.DataFrame(rows)


def build_migration_history_5d() -> pd.DataFrame:
    """Generate a 5-business-day migration time series leading up to T0 (2026-11-26)."""
    history = [
        {
            "as_of_date": "2026-11-20",
            "wave": "Wave 1A (UK Core)",
            "migrated_instruments": 6,
            "total_instruments": 30,
            "pct_migrated": 20.0,
            "open_breaks": 2,
            "fop_in_transit": 2,
            "shortfall_gbp": 0.00,
            "icrc_breaks": 0,
            "key_event": "Wave 1A FOP initiated; HSBA & ASML migrated post-Record Date",
        },
        {
            "as_of_date": "2026-11-23",
            "wave": "Wave 1B (US Tech)",
            "migrated_instruments": 12,
            "total_instruments": 30,
            "pct_migrated": 40.0,
            "open_breaks": 8,
            "fop_in_transit": 4,
            "shortfall_gbp": 0.00,
            "icrc_breaks": 0,
            "key_event": "HSBA & ASML dividend tails paid at Legacy; DGE/TSLA split Ex-Date; AZN/MSFT REJT",
        },
        {
            "as_of_date": "2026-11-24",
            "wave": "Wave 1C (EU Core)",
            "migrated_instruments": 15,
            "total_instruments": 30,
            "pct_migrated": 50.0,
            "open_breaks": 9,
            "fop_in_transit": 5,
            "shortfall_gbp": 0.00,
            "icrc_breaks": 0,
            "key_event": "AAPL FOP crosses dividend Ex-Date (Market Claim triggered)",
        },
        {
            "as_of_date": "2026-11-25",
            "wave": "Wave 1C Settlement",
            "migrated_instruments": 17,
            "total_instruments": 30,
            "pct_migrated": 56.7,
            "open_breaks": 11,
            "fop_in_transit": 4,
            "shortfall_gbp": 17190.55,
            "icrc_breaks": 0,
            "key_event": "ULVR & NVDA settled short at New Custodian (CASS 6.6.54R T+0 triggered)",
        },
        {
            "as_of_date": AS_OF_DATE.isoformat(),
            "wave": "Pre-Wave 2 Gate",
            "migrated_instruments": 19,
            "total_instruments": 30,
            "pct_migrated": 63.3,
            "open_breaks": 11,
            "fop_in_transit": 3,
            "shortfall_gbp": 17190.55,
            "icrc_breaks": 1,
            "key_event": "BATS ICRC break (-150u); BP frozen at Legacy for Scrip Dividend",
        },
    ]
    return pd.DataFrame(history)


def build_corporate_actions_calendar() -> pd.DataFrame:
    """Generate multi-stage Corporate Action scenarios (Ex-Date -> Record Date -> Pay Date)."""
    events = [
        {
            "ca_ref": "CA-2026-01",
            "isin": "GB0002374006",
            "ticker": "DGE",
            "market": "UK",
            "event_type": "REVERSE_SPLIT_10_1",
            "ex_date": "2026-11-23",
            "record_date": "2026-11-24",
            "pay_date": "2026-11-26",
            "stage": "POST_PAY_MAPPING_GAP",
            "cass_impact": "CASS 6.6.37R (ISIN Mismatch)",
            "details": "New Custodian booked GB00BN99RS01 (230u); internal depot still holds old ISIN (2,300u).",
        },
        {
            "ca_ref": "CA-2026-02",
            "isin": "US88160R1014",
            "ticker": "TSLA",
            "market": "US",
            "event_type": "REVERSE_SPLIT_10_1",
            "ex_date": "2026-11-23",
            "record_date": "2026-11-24",
            "pay_date": "2026-11-26",
            "stage": "POST_PAY_MAPPING_GAP",
            "cass_impact": "CASS 6.6.37R / CASS 7 (Fractions)",
            "details": "New Custodian booked US88160R9999 (120u); verify fractional cash-in-lieu on MT566.",
        },
        {
            "ca_ref": "CA-2026-03",
            "isin": "GB0005405286",
            "ticker": "HSBA",
            "market": "UK",
            "event_type": "CASH_DIVIDEND",
            "ex_date": "2026-11-12",
            "record_date": "2026-11-13",
            "pay_date": "2026-11-23",
            "stage": "RESIDUAL_TAIL_AT_LEGACY",
            "cass_impact": "CASS 7 Sweep Required",
            "details": "£142.80 dividend paid onto Legacy cash account post-FOP migration; blocks exit.",
        },
        {
            "ca_ref": "CA-2026-04",
            "isin": "NL0010273215",
            "ticker": "ASML",
            "market": "EU",
            "event_type": "CASH_DIVIDEND",
            "ex_date": "2026-11-12",
            "record_date": "2026-11-13",
            "pay_date": "2026-11-23",
            "stage": "RESIDUAL_TAIL_AT_LEGACY",
            "cass_impact": "CASS 7 Sweep Required",
            "details": "€96.50 dividend paid onto Legacy cash account post-FOP migration; blocks exit.",
        },
        {
            "ca_ref": "CA-2026-05",
            "isin": "US0378331005",
            "ticker": "AAPL",
            "market": "US",
            "event_type": "CASH_DIVIDEND_MARKET_CLAIM",
            "ex_date": "2026-11-24",
            "record_date": "2026-11-25",
            "pay_date": "2026-12-02",
            "stage": "IN_FLIGHT_MARKET_CLAIM",
            "cass_impact": "Pending Settlement Claim (DTC)",
            "details": "FOP-1004 in-transit across Record Date; DTC auto-claim tracks entitlement to New Custodian.",
        },
        {
            "ca_ref": "CA-2026-06",
            "isin": "GB0007980591",
            "ticker": "BP",
            "market": "UK",
            "event_type": "SCRIP_DIVIDEND_OPTIONAL",
            "ex_date": "2026-11-25",
            "record_date": "2026-11-26",
            "pay_date": "2026-12-04",
            "stage": "MIGRATION_FROZEN_AT_LEGACY",
            "cass_impact": "Controlled Wave 2 Hold",
            "details": "Client election window open; FOP intentionally held at Legacy until post-Pay Date.",
        },
    ]
    return pd.DataFrame(events)


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    client_ledger = generate_client_ledger(rng)
    internal_depot, icrc_meta = build_internal_depot(client_ledger)
    legacy_mt535, new_mt535, pending_mt537, audit_log = build_custodian_and_pending_files(internal_depot)
    market_prices = build_market_prices()
    history_5d = build_migration_history_5d()
    ca_calendar = build_corporate_actions_calendar()

    # Save CSVs
    client_ledger.to_csv(DATA_DIR / "client_ledger.csv", index=False)
    internal_depot.to_csv(DATA_DIR / "internal_depot.csv", index=False)
    legacy_mt535.to_csv(DATA_DIR / "legacy_custodian_mt535.csv", index=False)
    new_mt535.to_csv(DATA_DIR / "new_custodian_mt535.csv", index=False)
    pending_mt537.to_csv(DATA_DIR / "pending_instructions_mt537.csv", index=False)
    market_prices.to_csv(DATA_DIR / "market_prices_t1.csv", index=False)
    history_5d.to_csv(DATA_DIR / "migration_history_5d.csv", index=False)
    ca_calendar.to_csv(DATA_DIR / "corporate_actions_calendar.csv", index=False)

    print(f"Generated synthetic CASS 6 dataset in '{DATA_DIR}/' (as of {AS_OF_DATE}):")
    print(f"  client_ledger.csv               : {len(client_ledger)} rows ({client_ledger['client_id'].nunique()} clients)")
    print(f"  internal_depot.csv              : {len(internal_depot)} instruments")
    print(f"  legacy_custodian_mt535.csv      : {len(legacy_mt535)} rows")
    print(f"  new_custodian_mt535.csv         : {len(new_mt535)} rows")
    print(f"  pending_instructions_mt537.csv  : {len(pending_mt537)} instructions")
    print(f"  market_prices_t1.csv            : {len(market_prices)} prices")
    print(f"  migration_history_5d.csv        : {len(history_5d)} business days (T-4 to T0)")
    print(f"  corporate_actions_calendar.csv  : {len(ca_calendar)} CA lifecycle events")


if __name__ == "__main__":
    main()