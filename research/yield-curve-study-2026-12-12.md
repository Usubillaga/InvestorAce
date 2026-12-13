# Yield-curve study: 10y−5y vs 2s5s, 2s10s and 3m10y

Status: **research only, nicht getestet**. `macro.py` keeps its 10y−5y leg; no rule changed.

Large drop = S&P 500 at least 15% below the signal month close within 18 months. Monthly data; overlapping windows, so months are not independent observations.

| Curve | Since | Inverted months | 12m return inverted / normal | Large-drop rate inverted / normal | Latest |
|---|---|---|---|---|---|
| 10y−5y (macro.py today) | 1976-06 | 13% | +8.9% / +10.4% | 27% / 15% (×1.8) | 2026-12: +0.15 pp |
| 2s5s (5y−2y) | 1976-06 | 19% | +9.0% / +10.5% | 20% / 15% (×1.3) | 2026-12: +0.00 pp |
| 2s10s (10y−2y) | 1976-06 | 15% | +9.0% / +10.4% | 22% / 15% (×1.5) | 2026-12: +0.15 pp |
| 3m10y (10y−3m) | 1981-09 | 11% | +11.0% / +11.0% | 17% / 15% (×1.1) | 2026-12: +0.57 pp |

## Inversion episodes

- **10y−5y (macro.py today)**: 1978-08 (12m +6%, max drop -10%), 1979-08 (12m +12%, max drop -7%), 1980-08 (12m +0%, max drop -8%), 1984-09 (12m +10%, max drop -2%), 1989-01 (12m +11%, max drop -3%), 1998-06 (12m +21%, max drop -16%), 2000-01 (12m -2%, max drop -17%), 2006-02 (12m +10%, max drop -1%), 2022-03 (12m -9%, max drop -21%), 2024-02 (12m +17%, max drop -1%)
- **2s5s (5y−2y)**: 1978-07 (12m +3%, max drop -7%), 1980-09 (12m -7%, max drop -11%), 1982-02 (12m +31%, max drop -5%), 1989-01 (12m +11%, max drop -3%), 1998-06 (12m +21%, max drop -16%), 2000-03 (12m -23%, max drop -31%), 2005-12 (12m +14%, max drop +2%), 2006-06 (12m +18%, max drop +1%), 2019-01 (12m +19%, max drop -4%), 2022-07 (12m +11%, max drop -13%)
- **2s10s (10y−2y)**: 1978-08 (12m +6%, max drop -10%), 1980-09 (12m -7%, max drop -11%), 1982-01 (12m +21%, max drop -11%), 1989-01 (12m +11%, max drop -3%), 1998-06 (12m +21%, max drop -16%), 2000-02 (12m -9%, max drop -17%), 2005-12 (12m +14%, max drop +2%), 2006-06 (12m +18%, max drop +1%), 2022-07 (12m +11%, max drop -13%)
- **3m10y (10y−3m)**: 1989-05 (12m +13%, max drop -5%), 2000-07 (12m -15%, max drop -27%), 2006-02 (12m +10%, max drop -1%), 2006-07 (12m +14%, max drop +2%), 2019-05 (12m +11%, max drop -6%), 2020-01 (12m +15%, max drop -20%), 2022-10 (12m +8%, max drop -1%)

## Reading

- Highest large-drop lift: **10y−5y (macro.py today)** (×1.8).
- Inversions are rare events (a handful of episodes since 1976), so every rate above rests on few cycles.
- A curve only earns a place in `macro.py` if a variant passes the repo tests and a point-in-time backtest; until then this file is evidence, not a rule.

Sources: Federal Reserve H.15 (data/h15-monthly.csv), S&P 500 monthly closes (data/spx-monthly.json).
