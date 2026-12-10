# Falling-knife filters for cheap stocks

1615 US stocks, 59 sample dates 2012-02-24 to 2026-08-28. Cheap set = top fifth by FCF-after-SBC yield (9367 stock-dates, mean 13-week excess +0.11%).

**NOT CONFIRMED: no flag passes; the model keeps its current rules.**

| Flag | Share of cheap names flagged | Flagged excess | Unflagged excess | Spread (unflagged − flagged) | t | Halves | Years positive | 52-week spread | Dates | Passes |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| A1 revenue growth slowed >= 5 pts | 41% | +0.20% | +0.21% | +0.19% | 0.3 | +0.68% / -0.26% (split 2019-01-01) | 60% | -1.52% | 59 | no |
| A2 RPO growth >= 5 pts below revenue growth | 37% | +1.27% | +1.51% | +0.54% | 0.5 | -1.32% / +1.96% (split 2022-07-01) | 75% | -1.27% | 30 | no |
| B falling trend (below falling 40-week average) | 39% | -0.26% | +0.35% | +0.62% | 1.0 | +1.08% / +0.21% (split 2019-01-01) | 73% | +1.82% | 59 | no |
| A1 and B | 19% | -0.35% | +0.33% | +1.67% | 2.2 | +2.48% / +0.91% (split 2019-01-01) | 60% | +2.05% | 56 | info |
| A2 and B | 14% | +1.34% | +1.43% | +0.39% | 0.3 | -0.30% / +0.74% (split 2022-07-01) | 62% | +1.85% | 21 | info |

Pass rule (fixed before the run): spread > 0 with t ≥ 2, positive in both halves, ≥ 12 dates with ≥ 3 names on each side. A2 uses RPO, disclosed broadly only since 2018.

Research only. Survivorship: today's SEC ticker map; delisted companies are missing for every flag.

Coverage: {'sec_calls': 617, 'sec_failures': 0, 'symbols_wanted': 2292, 'priced': 2223}
