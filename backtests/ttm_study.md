# Current window vs. last fiscal year: label sensitivity

Build: `20261208T232931640407-6c1c4185a1a944e185e9eb5cc49a3518.json` · stocks in build: 171 · recomputed: 150 (of which 106 have a complete official label) · skipped: 21. The study reproduces the build label in 150 of 150 cases.

Research only. G = latest-quarter revenue growth, D = share change over the same year (buybacks into shareholder yield), G+D = both. One-offs and share classes are not adjusted (issuer checks only). Inputs from SEC filings where the build is newer than Yahoo: 14 stocks, marked (SEC).

| Variant | Compared | Label changes | Worse | Better | Median score Δ | Mean abs score Δ | Median buy-up-to Δ |
|---|---|---|---|---|---|---|---|
| G | 106 | 6 | 3 | 3 | +0.000 | +0.142 | +0.0% |
| D | 104 | 2 | 1 | 1 | +0.000 | +0.072 | +0.0% |
| G+D | 104 | 6 | 3 | 3 | +0.000 | +0.169 | +0.0% |

## Stocks whose label changes in any variant

| Ticker | Official | G | D | G+D | Score official → G+D | Buy up to official → G+D | Revenue growth FY → Q | Share change FY → YoY |
|---|---|---|---|---|---|---|---|---|
| BSX | Hold Negative | Hold Negative | Hold Positive | Hold Negative | 5.286 → 5.295 | — → — | 19.9 → 1.4 | 0.6 → -2.2 |
| CAT | Hold Negative | Hold Positive | Hold Negative | Hold Positive | 5.381 → 5.681 | 209.54 → 246.05 | 4.3 → 17.3 | -2.6 → -2.2 |
| FSLR | Hold Positive | Hold Negative | Hold Positive | Hold Negative | 5.730 → 5.080 | — → — | 24.1 → -22.8 | 0.2 → 0.2 |
| INTC | Sell | Hold Negative | Sell | Hold Negative | 3.339 → 3.989 | — → — | -0.5 → 20.9 | 15.3 → 11.4 |
| LULU (SEC) | Buy | Hold Positive | Buy | Buy | 7.064 → 7.313 | 123.92 → 149.56 | 4.9 → -8.7 | 0.3 → -7.8 |
| MKC | Hold Positive | Buy | Hold Positive | Buy | 6.930 → 7.230 | 46.52 → 56.45 | 1.7 → 17.4 | 0.1 → 0.3 |
| MOH | Hold Negative | Hold Negative | Hold Negative | Sell | 4.365 → 3.386 | — → — | 11.5 → -3.5 | -8.2 → 2.0 |
| TTD | Buy | Hold Positive | Hold Positive | Hold Positive | 7.128 → 6.460 | 16.30 → 11.80 | 18.5 → -0.5 | -4.1 → -2.4 |

## Skipped

- SEC: no 10-Q/10-K XBRL for the build period yet (build read the press release): 2 (AMAT, NVDA)
- Yahoo quarter: 2 (ANT, VIS)
- comparison not possible (period mismatch in the model row): 1 (ADT)
- missing or nonpositive value: 2 (REP, VOW3)
- no official assessment or symbol in the build: 10 (BIDU, CTVA, ENB, ENG, FPS, JD, JEQE, PDD, UPST, VICI)
- no quarter a year earlier: 1 (SZU)
- no quarterly data: 3 (IBST, LVMH, WKL)
- official label incomplete (no comparison): 44 (AAOI, APLD, ASTS, AWK, BABA, BNTX, BYRN, CBRS, CDE, COHR, CRWV, DLO, FISV, GOOGL, GRAB, GTLB, HIMS, IREN, LUNR, LYB, MP, MRNA, NBIS, OKLO, OPEN, ORCL, PL, RCAT, RHM, RIVN, RKLB, ROAD, SAN, SMCI, SNAP, SNDK, SPCX, TEM, TPR, TSLA, TTMI, TTWO, VG, WIX)
