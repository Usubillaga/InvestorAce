# Growth + base screener: back test

1855 US stocks (SEC filers with a quarter of revenue >= $100M, today's ticker map), weekly bars. Edge = mean return after a signal week minus the mean after any liquid week of the same stock, averaged over stocks. Judged on 2012-now. Survivorship flatters raw returns more than the edge.

## Original screen (1 quarter, price >= 90% of 30-week SMA) (decides)

| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |
|---|---:|---:|---:|---:|---:|---:|
| 4 w | 1154 | 49518 | -0.58% | -1.45% | 36% | -9.7 |
| 13 w | 1143 | 48247 | -0.75% | -3.63% | 33% | -11.4 |
| 26 w | 1106 | 46803 | +0.93% | -5.61% | 33% | -9.7 |

Passes: **no**

## Strict (2 quarters, prior EPS >= $0.05, price >= 95% of rising 30-week SMA) (decides)

| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |
|---|---:|---:|---:|---:|---:|---:|
| 4 w | 873 | 25383 | -1.15% | -2.20% | 34% | -10.7 |
| 13 w | 864 | 24747 | -2.01% | -5.51% | 31% | -13.1 |
| 26 w | 829 | 24002 | -0.79% | -8.43% | 30% | -11.6 |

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
| 26 w | 1748 | 352384 | +2.09% | -1.80% | 35% | -7.1 |

Passes: **no**

**Verdict:** original screen does not pass; strict version does not pass.

## Stocks passing in the week ending 2026-12-04

- Original: AAMI, AAPL, AIG, AJG, ALSN, ANIP, APPF, APPN, AR, ARCB, ATI, AVPT, BJ, BLK, BOOT, BTSG, CASY, CHRW, CMC, CPAY, CPT, CSCO, CSW, CTRI, CVX, CXW, DLR, ELF, EOG, EXLS, EXPD, FAST, FIGS, FIVE, FOXA, GATX, HCC, HEI, HNI, HWM, IDA, IMAX, INGM, KAI, KDP, KMX, KN, KNSA, KNTK, LNC, LUV, LYV, MET, MIR, MOG-A, MRP, MSFT, MUSA, NDAQ, NUE, NXPI, OKE, OMC, ONC, PAY, PCAR, PFG, PLMR, RAL, RBA, RBC, REGN, RGA, RGLD, RS, SBRA, SCHW, SHAK, SLDE, SNPS, STLD, TKO, TOST, TRGP, UI, URI, VEEV, VIRT, WDFC, WELL, WKC, WTS, WWD, ZBRA
- Strict: AAMI, AAPL, AJG, APPF, APPN, ARCB, AVPT, BJ, BLK, BTSG, CPAY, CSW, CVX, CXW, ELF, EOG, EXLS, EXPD, FIGS, HEI, HNI, KDP, KNSA, LUV, NDAQ, NUE, OKE, OMC, ONC, PAY, PLMR, REGN, RGA, RGLD, RS, SBRA, SLDE, STLD, TKO, TOST, VEEV, VIRT, WELL, WKC, WTS, ZBRA
