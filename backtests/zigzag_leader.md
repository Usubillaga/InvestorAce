# Zig-zag consolidation + leading sector + leading stock: back test

2221 US stocks (SEC filers with a quarter of revenue >= $100M, today's ticker map and SIC sector), weekly bars, signals 2011-now. Edge = return after the signal minus the mean after any stage-2 week of the same stock, averaged per stock; t across stocks. Crash = a close 20% below the signal close within 13 weeks. Rules are in the script header and were fixed before the run.

| Variant | Signals | Stocks | 13 w edge | t | 26 w edge | t | 26 w 2011-17 | 26 w 2018-now | 26 w raw | Crash rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A · zig-zag breakout + leading sector + leading stock | 138 | 128 | +0.53% | +0.2 | -4.31% | -1.0 | -2.74% | -5.11% | +5.45% | 19.5% |
| B · zig-zag breakout only | 9900 | 1876 | -0.83% | -2.6 | -1.50% | -3.3 | +0.26% | -2.78% | +5.59% | 10.5% |
| C · 20-week breakout + leading sector + leading stock | 2209 | 1058 | +2.05% | +1.3 | +3.01% | +1.1 | -0.93% | +3.83% | +12.81% | 24.5% |

Crash rate of any stage-2 week (baseline): 19.0%

## Pass checks for A

- 26 w edge > 0 with t >= 2 and 13 w edge > 0: no
- positive in both halves: no
- crash rate at most 2 points above baseline: yes
- beats leadership alone (C): no

**Verdict:** NOT CONFIRMED: the combination does not pass; nothing in InvestorAce changes.

## Latest A signals

| Date | Stock | 13 w | 26 w | Crash |
|---|---|---:|---:|---|
| 2025-02-07 | SSYS | -9.76% | -9.27% | yes |
| 2025-03-07 | ATRO | +36.77% | +58.20% | no |
| 2025-04-25 | PM | -4.76% | -5.84% | no |
| 2025-04-25 | SNEX | +7.89% | +14.13% | no |
| 2025-05-16 | MNST | +2.83% | +13.44% | no |
| 2025-10-24 | VICR | +69.49% | +202.44% | no |
| 2026-01-09 | GMED | -4.29% | -17.32% | no |
| 2026-04-24 | NGL | +7.98% | +7.84% | no |
| 2026-05-01 | AROC | -7.80% | -17.73% | no |
| 2026-08-07 | NET | -10.50% | — | no |
| 2026-10-30 | GDYN | — | — | — |
| 2026-11-06 | LFST | — | — | — |
| 2026-11-06 | PCOR | — | — | — |
| 2026-11-06 | TYL | — | — | — |
| 2026-12-04 | S | — | — | — |

Research only: no trading rule in InvestorAce reads this.
