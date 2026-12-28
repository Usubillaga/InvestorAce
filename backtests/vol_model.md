# Volatility models for the crash-risk alert

Same sub-stages, terciles and crash definition as backtests/substage.md; only the volatility estimate changes. Parameters from weeks before 2010; judged on 2010-now.

Assets: 177. GARCH alpha 0.080, beta 0.900, gamma 0.000; GJR alpha 0.060, beta 0.900, gamma 0.040; HAR w1 0.064, w4 0.219, w26 0.577.

| Estimate | High − low crash spread | Gain vs 26-week (t) | 2010-17 | 2018-now | Brier 2018-now | Terciles changed | Passes |
|---|---:|---:|---:|---:|---:|---:|---|
| 26-week SD (today) | +21.0 pp | – | – | – | 0.1351 | – | (today) |
| EWMA (lambda 0.94) | +21.1 pp | +0.09 pp (0.0) | +0.17 pp | +0.02 pp | 0.1351 | 11% | no |
| GARCH(1,1) | +20.8 pp | -0.20 pp (-0.8) | +0.01 pp | -0.38 pp | 0.1351 | 21% | no |
| GJR-GARCH(1,1) | +20.9 pp | -0.07 pp (-0.6) | +0.09 pp | -0.21 pp | 0.1351 | 21% | no |
| HAR-RV (daily bars) | +20.7 pp | -0.25 pp (-1.6) | -0.57 pp | +0.04 pp | 0.1357 | 21% | no |

**NO CANDIDATE PASSES**: the alert keeps the 26-week standard deviation.

Pass: gain in the per-week high-minus-low crash spread > 0 with t ≥ 2 (one week in 13) and > 0 in both halves. Brier and changed terciles are information only.

Research only: no trading rule in InvestorAce reads this.
