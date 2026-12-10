# Current window vs. last fiscal year: label sensitivity

Build: `20261209T231304923312-b15ffb190a1649ab9a7f4468867eb6b8.json` · stocks in build: 173 · recomputed: 152 (of which 107 have a complete official label) · skipped: 21. The study reproduces the build label in 152 of 152 cases.

Research only. G = latest-quarter revenue growth, D = share change over the same year (buybacks into shareholder yield), G+D = both. One-offs and share classes are not adjusted (issuer checks only). Inputs from SEC filings where the build is newer than Yahoo: 16 stocks, marked (SEC).

| Variant | Compared | Label changes | Worse | Better | Median score Δ | Mean abs score Δ | Median buy-up-to Δ |
|---|---|---|---|---|---|---|---|
| G | 106 | 6 | 3 | 3 | +0.000 | +0.140 | +0.0% |
| D | 105 | 2 | 1 | 1 | +0.000 | +0.071 | +0.0% |
| G+D | 104 | 6 | 3 | 3 | +0.000 | +0.167 | +0.0% |

## Stocks whose label changes in any variant

| Ticker | Official | G | D | G+D | Score official → G+D | Buy up to official → G+D | Revenue growth FY → Q | Share change FY → YoY |
|---|---|---|---|---|---|---|---|---|
| BSX | Hold Negative | Hold Negative | Hold Positive | Hold Negative | 5.290 → 5.299 | — → — | 19.9 → 1.4 | 0.6 → -2.2 |
| CAT | Hold Negative | Hold Positive | Hold Negative | Hold Positive | 5.349 → 5.649 | 210.06 → 246.30 | 4.3 → 17.3 | -2.6 → -2.2 |
| FSLR | Hold Positive | Hold Negative | Hold Positive | Hold Negative | 5.723 → 5.073 | — → — | 24.1 → -22.8 | 0.2 → 0.2 |
| INTC | Sell | Hold Negative | Sell | Hold Negative | 3.333 → 3.983 | — → — | -0.5 → 20.9 | 15.3 → 11.4 |
| LULU (SEC) | Buy | Hold Positive | Buy | Buy | 7.066 → 7.315 | 124.23 → 150.30 | 4.9 → -8.7 | 0.3 → -7.8 |
| MKC | Hold Positive | Buy | Hold Positive | Buy | 6.958 → 7.258 | 46.88 → 56.81 | 1.7 → 17.4 | 0.1 → 0.3 |
| MOH | Hold Negative | Hold Negative | Hold Negative | Sell | 4.360 → 3.381 | — → — | 11.5 → -3.5 | -8.2 → 2.0 |
| TTD | Buy | Hold Positive | Hold Positive | Hold Positive | 7.109 → 6.441 | 16.36 → 11.85 | 18.5 → -0.5 | -4.1 → -2.4 |

## Skipped

- SEC: no 10-Q/10-K XBRL for the build period yet (build read the press release): 1 (AMAT)
- Yahoo quarter: 2 (ANT, VIS)
- comparison not possible (period mismatch in the model row): 1 (ADT)
- missing or nonpositive value: 2 (REP, VOW3)
- no official assessment or symbol in the build: 10 (BIDU, CTVA, ENB, ENG, FPS, JD, JEQE, PDD, UPST, VICI)
- no quarter a year earlier: 2 (3750, SZU)
- no quarterly data: 3 (IBST, LVMH, WKL)
- official label incomplete (no comparison): 45 (AAOI, APLD, ASTS, AWK, BABA, BNTX, BYRN, CBRS, CDE, COHR, CRWV, DLO, FISV, GOOGL, GRAB, GTLB, HIMS, IREN, LUNR, LYB, MP, MRNA, NBIS, NKE, OKLO, OPEN, ORCL, PL, RCAT, RHM, RIVN, RKLB, ROAD, SAN, SMCI, SNAP, SNDK, SPCX, TEM, TPR, TSLA, TTMI, TTWO, VG, WIX)
