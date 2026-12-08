# Sector dispersion on TradingView: daily and 4-hour bars (8 Dec 2026)

Same definition and hypotheses as `sector_dispersion_study.py`, computed server-side by the Pine indicator in
`sector_dispersion_tv.pine` on AMEX:SPY with the nine sector SPDRs (prices split-adjusted only, no dividends).
Window 21 bars, z against 1260 bars, signal = first z ≥ 2 after 21 bars below, horizons 5/21/63 **bars**
(on 4h bars: about 2.5, 10 and 32 sessions). t = (mean after signals − mean of all bars) / (sd of all bars / √n);
"holds" needs |t| ≥ 2 and the same sign in both halves (before / from 2013).

| Bars | First z | Signals | z now |
|---|---|---:|---:|
| 1D | 2004-01-28 | 11 | 1.76 |
| 4h | 2002-07-30 | 34 | 2.41 |

| Bars | Horizon | H1 SPY | H2 EW − SPY | H3 worst − best | H4 SPY volatility |
|---|---:|---|---|---|---|
| 1D | 5 | −0.45% (t −0.6) | −0.07% (t −0.4) | +0.24% (t 0.2, signs differ) | **+ (t 3.9), holds** |
| 1D | 21 | +0.78% (t 0.6) | +0.14% (t 0.4) | −2.66% (t −1.3) | **+ (t 2.6), holds** |
| 1D | 63 | +4.16% (t 1.8, signs differ) | +0.05% (t 0.1) | +0.08% (t 0.0) | + (t 0.9) |
| 4h | 5 | +0.11% (t 0.4) | +0.02% (t 0.3) | +0.60% (t 1.4, signs differ) | **+ (t 3.4), holds** |
| 4h | 21 | +0.15% (t 0.3, signs differ) | −0.09% (t −0.6) | −0.57% (t −0.7, signs differ) | **+ (t 4.8), holds** |
| 4h | 63 | −0.69% (t −0.7) | +0.11% (t 0.5) | −0.28% (t −0.2) | **+ (t 4.1), holds** |

The daily Pine run finds the same 11 episodes as the Python study. On both bar sizes only H4 holds: a +2σ
dispersion reading is followed by higher S&P 500 volatility, not by a predictable direction, a predictable
equal-weight vs cap-weight move, or a sector reversal.
