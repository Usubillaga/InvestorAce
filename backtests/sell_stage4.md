# Sell rule "stage 4" for cheap stocks bought outside stage 4

1605 US stocks, 59 entry dates 2012-02-24 to 2026-08-28. Entries: top fifth by FCF-after-SBC yield, not in a falling weekly trend (rule G1).

**NOT CONFIRMED: the sell rule passes for no horizon; the model keeps its rules.**

| Horizon | Positions | Sold by the rule | Whipsaws (ended above exit) | Loss ≥ 20%: hold → exit | Mean return: hold → exit | Worst position: hold → exit | Loss diff per date | t | Halves | Return diff per date | Checks a/b/c | Passes |
|---|---:|---:|---:|---|---|---|---:|---:|---|---:|---|---|
| 13 weeks | 5691 | 31.4% | 57.3% | 5.7% → 4.3% | +3.3% → +2.2% | -61% → -73% | +1.3% | 2.3 | +1.7% / +1.0% | -1.11% | ✗/✗/✓ | no |
| 52 weeks | 5239 | 69.1% | 59.3% | 13.9% → 8.3% | +12.8% → +6.7% | -88% → -73% | +4.5% | 2.7 | +6.8% / +2.2% | -7.33% | ✓/✗/✓ | no |

| 13-week book | CAGR | Max drawdown (13-week steps) |
|---|---:|---:|
| hold | +12.6% | -22.5% |
| exit in stage 4 | +7.8% | -31.7% |

Pass rule (fixed before the run): a fewer positions ending ≥ 20% down, t ≥ 2.4, both halves; b mean return at most 0.5 points (13 weeks) / 2 points (52 weeks) lower; c ≥ 12 dates with ≥ 10 positions. Exit at the triggering weekly close, no costs.

Research only. Survivorship: today's SEC ticker map; delisted companies are missing.

Coverage: {'sec_calls': 577, 'sec_failures': 0, 'symbols_wanted': 2292, 'priced': 2223}
