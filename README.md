# Custody Migration & FCA CASS 6 Reconciliation Pack

A lightweight, deterministic Python prototype demonstrating end-to-end custody migration controls for a UK share dealing broker operating an omnibus custody model under **FCA CASS 6**.

**[Open Live Interactive Dashboard](https://krzyszt0f-ui.github.io/custody-migration-cass6-pack/output/migration_mi_dashboard.html)**

![Custody Migration MI Dashboard](docs/dashboard_screenshot.png)

## Why I Built This

I built this prototype to understand the custody migration and CASS 6 control framework in practice before interviewing for a Finance Operations Change Lead role in custody and client assets. My professional background is fund accounting, investment monitoring, financial control and finance systems change (UBS, Citigroup, BNY Mellon). It is not broker custody operations. This project translates regulatory requirements (CASS 6.6) into a working reconciliation and MI tool, using the same method I applied in finance migrations: mapping, reconciliation, a single break log, root cause analysis, permanent fixes and decommissioning of legacy processes.

## Purpose

Migrating client assets from a Legacy Custodian to a New Custodian introduces high regulatory risk: split positions across two depositories, in-transit FOP transfers, SSI/PSET rejections, corporate action ISIN changes, and residual cash tails blocking account closure.

This repository shows how a Finance Operations Change Lead structures:

* **Strict regulatory segregation of controls:** ICRC isolated from external custodian files per CASS 6.6.14R.
* **Dual reconciliation logic:** Legacy + New Custodian vs Internal Omnibus Depot per CASS 6.6.37R with automated break classification.
* **T+0 shortfall valuation and funding instructions:** CASS 6.6.54R calculation using T-1 closing prices and FX to GBP.
* **Corporate action tracking across the migration:** Ex-Date, Record Date, and Pay Date lifecycle with CASS impact per event.
* **Executive MI and decommission governance:** Hard Go / No-Go gates for Legacy Custodian exit.

## Quick Start (3 Commands)

Requires Python 3.11+ and `pandas`.

```bash
pip install -r requirements.txt
python generate_data.py
python recon_engine.py && python generate_dashboard.py
```

After running, open `output/migration_mi_dashboard.html` in any browser (no local server required).

## Dashboard Overview

The self-contained HTML dashboard supports Light/Dark mode and has six tabs:

| Tab | What it shows |
| :--- | :--- |
| **Executive Overview** | Go / No-Go status, interactive KPIs, ICRC alert, 5-day migration velocity and break trend, decommission gates, T+0 shortfall funding instructions, Single Migration Break Log |
| **ICRC & Client Ledger** | Client ledger vs internal depot only (CASS 6.6.11R / 6.6.14R), with drill-down to the underlying client sub-ledger per ISIN |
| **Depot vs Custodians** | Internal depot vs Legacy and New Custodian MT535 (CASS 6.6.37R), legacy residual cash tails (CASS 7 interface) |
| **Pending MT537 / MT548** | Open FOP and DvP instructions with status (`PEND`, `REJT`, `MACH`) and reason codes (`ICAG`, `PSET`) |
| **Corporate Actions** | Migration calendar of corporate actions across Ex-Date, Record Date, and Pay Date with migration stage and CASS impact |
| **Reference & Glossary** | 33 searchable entries: ISO 15022 / 20022 mapping, MT548 status codes, CASS rules, and corporate action terminology |

KPI cards link directly to the relevant filtered view. Every break has an **Inspect** drill-down and a deterministic **Playbook** modal with situation summary, probable root causes, required resolution, and escalation steps.

## Project Structure

```text
custody-migration-cass6-pack/
├── generate_data.py              # Deterministic synthetic data generator (30 ISINs, 250 client positions, 5d trend, CA calendar)
├── recon_engine.py               # CASS 6.6.11R ICRC, CASS 6.6.37R Dual Recon, CASS 6.6.54R Shortfall engine
├── generate_dashboard.py         # Self-contained HTML MI Dashboard generator
├── requirements.txt              # Python dependencies
├── docs/
│   ├── RACM_and_UAT_pack.md      # Risk & Control Matrix + 8 Negative UAT Test Scenarios
│   └── dashboard_screenshot.png  # Preview screenshot of the MI Dashboard
├── data/                         # Generated CSV inputs (ledger, depot, MT535, MT537, prices, 5d history, CA calendar)
└── output/                       # Generated CSV reports + HTML MI Dashboard
```

## Disclaimer

All datasets, client IDs, positions, prices, and break scenarios in this repository are **100% synthetic** and generated deterministically for demonstration purposes only. They do not represent live or historical client, custodian, or firm records.
