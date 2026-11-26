# Custody Migration RACM & Negative UAT Pack (FCA CASS 6)

## 1. Risk and Control Matrix (RACM)

| Risk ID | Risk Description | FCA Rule | Control Activity | Frequency | Control Owner | Evidence / Output |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **R-01** | Client ledger does not match internal omnibus depot (posting error or corrupted feed). | CASS 6.6.11R / 6.6.14R | Run isolated Internal Custody Record Check (ICRC) comparing client sub-ledger to internal depot without using custodian files. | Daily (T+0) | Finance Systems | `icrc_report.csv` |
| **R-02** | Assets lost or misallocated during split-custody migration waves. | CASS 6.6.37R | Execute Dual External Custody Reconciliation: `(Legacy MT535 + New MT535) vs Internal Depot`. | Daily (T+0) | Operations | `single_migration_break_log.csv` |
| **R-03** | Unexplained custody shortfall leaves client assets unprotected. | CASS 6.6.54R | Value all unexplained unit shortfalls at T-1 closing price in GBP and trigger firm cash transfer to Client Money bank account on T+0. | Daily (T+0) | Broker / Treasury | `shortfall_funding_t0.csv` |
| **R-04** | FOP migration transfers rejected due to wrong SSI/PSET, leaving stock stranded at Legacy Custodian. | CASS 6.6.37R | Scan MT537/MT548 for `REJT` status independently of unit balance; log as decommission blocker. | Daily | Broker | `single_migration_break_log.csv` |
| **R-05** | Corporate Action (e.g. reverse split) changes ISIN mid-migration, causing false shortfall or unmapped balance. | CASS 6.6.37R | Pair orphan old ISIN (depot) with orphan new ISIN (custodian) by ticker/market, verify GBP economic equivalence, and log permanent static data fix. | Event-driven / Daily | Finance Systems | `single_migration_break_log.csv` |
| **R-06** | Legacy Custodian account closed prematurely while residual dividend cash tails remain. | CASS 6 / CASS 7 | Track residual cash/income tails on Legacy accounts (MT940/MT566) and enforce hard `NO-GO` gate until swept to Client Money. | Daily until exit | Operations | `migration_mi_dashboard.html` |

---

## 2. Negative UAT Scenarios (Go-Live Readiness)

Before approving production cutover, the migration engine and operational workflow must pass the following 8 negative test cases:

1. **ICRC Contamination Test (CASS 6.6.14R):**
   * *Input:* Introduce a -150 unit variance between `client_ledger.csv` and `internal_depot.csv`, while setting `new_custodian_mt535.csv` equal to `internal_depot.csv`.
   * *Expected Result:* ICRC must flag `BREAK`. External Dual Recon must show zero variance on that ISIN, proving ICRC does not rely on external statements.

2. **Unexplained Shortfall T+0 Trigger (CASS 6.6.54R):**
   * *Input:* Reduce New Custodian holdings by 75 units on a US stock with no matching MT537 FOP instruction and no CA event.
   * *Expected Result:* Classified as `UNEXPLAINED_SHORTFALL`, escalated to `Broker`, and converted to GBP using T-1 price and FX rate in `shortfall_funding_t0.csv`.

3. **MT548 Rejection with Zero Unit Variance:**
   * *Input:* Keep full position at Legacy Custodian (so `Legacy + New == Depot`), but inject an `MT548 REJT` (`ICAG_PSET_MISMATCH`) record in `pending_instructions_mt537.csv`.
   * *Expected Result:* Engine must still raise an `SSI_PSET_ERROR` break with `unit_diff = 0` and keep Legacy Decommission status at `NO-GO`.

4. **Reverse Split ISIN Change Without False Funding Call:**
   * *Input:* Hold 2,300 units of old ISIN in Internal Depot and 230 units of post-split new ISIN (10x price) at New Custodian.
   * *Expected Result:* Engine pairs both records under `CA_ISIN_MISMATCH`, calculates `£0.00` economic exposure, and does **not** trigger a CASS 6.6.54R cash funding instruction.

5. **Partial FOP Settlement Mismatch:**
   * *Input:* Internal Depot exceeds Custodian balance by 500 units, but MT537 `PEND` instruction only covers 300 units.
   * *Expected Result:* Engine must reject the `FOP_IN_TRANSIT` auto-match (since `300 != 500`) and escalate the variance as `UNEXPLAINED_SHORTFALL` for investigation.

6. **Future-Dated DvP Trade Noise Suppression:**
   * *Input:* Include an open, matched (`MACH`) client DvP trade settling on T+1 in `pending_instructions_mt537.csv` where settled positions already reconcile.
   * *Expected Result:* Engine ignores the future-dated DvP instruction and creates zero false breaks.

7. **Residual Cash Tail Blocking Decommission:**
   * *Input:* Migrate 100% of securities to New Custodian with zero unit breaks, but leave £142.80 residual dividend cash on Legacy Custodian.
   * *Expected Result:* `RESIDUAL_INCOME` break logged for Operations; Decommission Gate #4 fails (`NO-GO`).

8. **Missing T-1 Market Price Handling:**
   * *Input:* Remove a US instrument's row from `market_prices_t1.csv` while injecting a shortfall on that ISIN.
   * *Expected Result:* Valuation helper must not crash with `KeyError` or produce `NaN` in HTML output; missing price must be surfaced for Finance Systems intervention before T+0 funding sign-off.