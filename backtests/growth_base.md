# Growth + base screener: back test

1855 US stocks (SEC filers with a quarter of revenue >= $100M, today's ticker map), weekly bars. Edge = mean return after a signal week minus the mean after any liquid week of the same stock, averaged over stocks. Judged on 2012-now. Survivorship flatters raw returns more than the edge.

## Original screen (1 quarter, price >= 90% of 30-week SMA) (decides)

| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |
|---|---:|---:|---:|---:|---:|---:|
| 4 w | 1154 | 49519 | -0.58% | -1.45% | 36% | -9.7 |
| 13 w | 1143 | 48248 | -0.75% | -3.63% | 33% | -11.4 |
| 26 w | 1106 | 46804 | +0.93% | -5.61% | 33% | -9.7 |

Passes: **no**

## Strict (2 quarters, prior EPS >= $0.05, price >= 95% of rising 30-week SMA) (decides)

| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |
|---|---:|---:|---:|---:|---:|---:|
| 4 w | 873 | 25384 | -1.15% | -2.20% | 34% | -10.7 |
| 13 w | 864 | 24748 | -2.01% | -5.51% | 31% | -13.1 |
| 26 w | 829 | 24003 | -0.79% | -8.43% | 30% | -11.6 |

Passes: **no**

## Strict growth only (reference)

| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |
|---|---:|---:|---:|---:|---:|---:|
| 4 w | 990 | 49687 | -0.06% | -0.92% | 40% | -6.7 |
| 13 w | 990 | 48331 | -0.53% | -3.45% | 36% | -9.8 |
| 26 w | 961 | 46522 | +0.95% | -5.73% | 34% | -9.2 |

Passes: **no**

## Strict price and base only (reference)

| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |
|---|---:|---:|---:|---:|---:|---:|
| 4 w | 1789 | 367059 | -0.17% | -0.55% | 33% | -5.4 |
| 13 w | 1777 | 361350 | +0.27% | -1.13% | 33% | -7.1 |
| 26 w | 1748 | 352384 | +2.10% | -1.80% | 35% | -7.1 |

Passes: **no**

## Post-hoc check: excess over all liquid stocks in the same week (decides nothing)

Added after the first run, because every variant showed a large negative edge. The edge above compares a stock only with its own other weeks, so signals that crowd into one year (for example 2021, when year-over-year growth was measured against the 2020 lockdown quarters) mix market timing into the result. Here each signal week is compared with the mean of all liquid stocks that week.

| Variant | 4 w excess | t | 13 w excess | t | 26 w excess | t |
|---|---:|---:|---:|---:|---:|---:|
| Original screen (1 quarter, price >= 90% of 30-week SMA) | -1.04% | -6.8 | -2.02% | -6.4 | -2.38% | -4.4 |
| Strict (2 quarters, prior EPS >= $0.05, price >= 95% of rising 30-week SMA) | -1.32% | -6.6 | -2.81% | -7.1 | -3.45% | -5.4 |
| Strict growth only (reference) | -0.65% | -4.6 | -2.05% | -5.6 | -2.56% | -4.1 |
| Strict price and base only (reference) | -0.93% | -7.8 | -2.16% | -8.9 | -3.92% | -9.7 |

### 13-week excess by year of the signal

| Year | Original signals | Share | Original excess | Strict signals | Share | Strict excess |
|---|---:|---:|---:|---:|---:|---:|
| 2012 | 2144 | 4% | -2.81% | 1204 | 5% | -2.18% |
| 2013 | 1822 | 4% | -0.15% | 1057 | 4% | +0.15% |
| 2014 | 1933 | 4% | -0.35% | 951 | 4% | -1.01% |
| 2015 | 1626 | 3% | +0.66% | 985 | 4% | +1.65% |
| 2016 | 1397 | 3% | -1.68% | 761 | 3% | -2.03% |
| 2017 | 2860 | 6% | +2.25% | 1803 | 7% | +2.92% |
| 2018 | 3750 | 8% | -0.67% | 2081 | 8% | -0.45% |
| 2019 | 2614 | 5% | +0.05% | 1176 | 5% | +0.77% |
| 2020 | 2082 | 4% | -4.46% | 940 | 4% | -2.17% |
| 2021 | 8539 | 18% | +1.59% | 4226 | 17% | +1.10% |
| 2022 | 5210 | 11% | +0.74% | 2240 | 9% | -0.00% |
| 2023 | 4124 | 9% | +0.53% | 2250 | 9% | +1.54% |
| 2024 | 3186 | 7% | +2.24% | 1818 | 7% | +0.93% |
| 2025 | 3658 | 8% | +0.52% | 1663 | 7% | +2.08% |
| 2026 | 3303 | 7% | -0.55% | 1593 | 6% | -0.04% |

**Verdict:** original screen does not pass; strict version does not pass.

## Stocks passing in the week ending 2026-12-04

- Original: AAMI, AAPL, AIG, AJG, ALSN, ANIP, APPF, APPN, AR, ARCB, ATI, AVPT, BJ, BLK, BOOT, BTSG, CASY, CHRW, CMC, CPAY, CPT, CSCO, CSW, CTRI, CVX, CXW, DLR, ELF, EOG, EXLS, EXPD, FAST, FIGS, FIVE, FOXA, GATX, HCC, HEI, HNI, HWM, IDA, IMAX, INGM, KAI, KDP, KMX, KN, KNSA, KNTK, LNC, LUV, LYV, MET, MIR, MOG-A, MRP, MSFT, MUSA, NDAQ, NUE, NXPI, OKE, OMC, ONC, PAY, PCAR, PFG, PLMR, RAL, RBA, RBC, REGN, RGA, RGLD, RS, SBRA, SCHW, SHAK, SLDE, SNPS, STLD, TKO, TOST, TRGP, UI, URI, VEEV, VIRT, WDFC, WELL, WKC, WTS, WWD, ZBRA
- Strict: AAMI, AAPL, AJG, APPF, APPN, ARCB, AVPT, BJ, BLK, BTSG, CPAY, CSW, CVX, CXW, ELF, EOG, EXLS, EXPD, FIGS, HEI, HNI, KDP, KNSA, LUV, NDAQ, NUE, OKE, OMC, ONC, PAY, PLMR, REGN, RGA, RGLD, RS, SBRA, SLDE, STLD, TKO, TOST, VEEV, VIRT, WELL, WKC, WTS, ZBRA
