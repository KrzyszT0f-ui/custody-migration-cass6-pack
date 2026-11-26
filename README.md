# Custody Migration & FCA CASS 6 Reconciliation Pack

A lightweight, deterministic Python prototype demonstrating end-to-end custody migration controls for a UK share dealing broker operating an omnibus custody model under **FCA CASS 6**.

## Purpose

Migrating client assets from a Legacy Custodian to a New Custodian introduces high regulatory risk: split positions across two depositories, in-transit FOP transfers, SSI/PSET rejections, corporate action ISIN changes, and residual cash tails blocking account closure.

This repository shows how a **Finance Operations Change Lead** structures:
1. **Strict regulatory segregation of controls** (ICRC isolated from external custodian files per CASS 6.6.14R).
2. **Dual-reconciliation logic** (Legacy + New Custodian vs Internal Omnibus Depot per CASS 6.6.37R) with automated break classification.
3. **T+0 shortfall valuation and funding instructions** (CASS 6.6.54R) using T-1 closing prices and FX to GBP.
4. **Executive MI and Decommission Governance** (Go / No-Go gates for Legacy Custodian exit).

## Quick Start (3 Commands)

Requires Python 3.11+ and `pandas`.

```bash
pip install -r requirements.txt
python generate_data.py
python recon_engine.py && python generate_dashboard.py
```

After running, open `output/migration_mi_dashboard.html` in any browser (no local server required).

## Project Structure

```text
custody-migration-cass6-pack/
├── generate_data.py              # Deterministic synthetic data generator (30 ISINs, 250 client positions)
├── recon_engine.py               # CASS 6.6.11R ICRC, CASS 6.6.37R Dual Recon, CASS 6.6.54R Shortfall engine
├── generate_dashboard.py         # Self-contained HTML MI Dashboard generator
├── docs/
│   └── RACM_and_UAT_pack.md      # Risk & Control Matrix + 8 Negative UAT Test Scenarios
├── data/                         # Generated CSV inputs (client ledger, depot, MT535, MT537, T-1 prices)
└── output/                       # Generated CSV reports + HTML MI Dashboard
```

## What This Prototype Demonstrates (Change Lead Perspective)

* **CASS 6.6.11R / 6.6.14R Compliance:** The Internal Custody Record Check (`icrc_report.csv`) reconciles the client ledger strictly against the internal omnibus depot without touching external custodian statements.
* **True Migration Break Taxonomy:** Separates operational noise (`FOP_IN_TRANSIT`), decommission blockers (`SSI_PSET_ERROR`, `RESIDUAL_INCOME`), reference data gaps (`CA_ISIN_MISMATCH` after 10:1 reverse splits), and genuine regulatory shortfalls (`UNEXPLAINED_SHORTFALL`).
* **CASS 6 / CASS 7 Boundary Awareness:** Residual dividend cash tails are flagged explicitly as Legacy account closure blockers requiring a CASS 7 Client Money sweep (in production, sourced from MT940/MT566 rather than MT535).
* **Auditability & Ownership:** Every break in `single_migration_break_log.csv` carries an owner (`Broker`, `Operations`, `Finance Systems`), aging in days, and a flag indicating whether a permanent fix is required.

## Disclaimer

All datasets, client IDs, positions, prices, and break scenarios in this repository are **100% synthetic** and generated deterministically for demonstration purposes only. They do not represent live or historical client, custodian, or firm records.