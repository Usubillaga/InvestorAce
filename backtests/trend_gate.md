# Trend gate for cheap stocks: losses, not averages

1605 US stocks, 59 dates 2012-02-24 to 2026-08-28. Cheap set = top fifth by FCF-after-SBC yield (9272 stock-dates). Crash = worst weekly close in 13 weeks ≥ 20% below entry; 13.6% of all cheap stock-dates.

**NOT CONFIRMED: no gate passes all four checks; the model keeps its rules.**

| Book | CAGR | Max drawdown (13-week steps) | Worst 13 weeks |
|---|---:|---:|---:|
| Ungated cheap set | +12.0% | -23.6% | -13.1% |
| G1 exclude falling trend | +12.6% | -22.5% | -11.7% |
| G2 uptrend only | +11.6% | -22.5% | -11.6% |

| Gate | Excluded share | Crash rate kept | Crash rate excluded | 13-week return kept | excluded | Crash diff per date | t | Halves | Checks a/b/c/d | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| G1 exclude falling trend | 38.6% | 10.4% | 18.7% | +3.3% | +2.9% | +6.1% | 7.1 | +7.9% / +4.6% | ✓/✗/✓/✓ | no |
| G2 uptrend only | 58.1% | 9.2% | 16.8% | +3.1% | +3.1% | +4.6% | 5.1 | +4.4% / +4.7% | ✓/✗/✓/✓ | no |

## By weekly stage (information, no pass rule)

| Stage | Share of cheap stock-dates | Crash rate | 13-week return | Excess vs cheap set | t | Dates |
|---|---:|---:|---:|---:|---:|---:|
| 1 basing | 10.0% | 10.1% | +4.9% | +0.48% | 0.6 | 57 |
| 2 advancing | 41.9% | 9.2% | +3.1% | -0.16% | -0.4 | 59 |
| 3 topping | 9.5% | 16.2% | +2.3% | -0.44% | -0.5 | 59 |
| 4 declining | 38.6% | 18.7% | +2.9% | -0.59% | -1.3 | 59 |

Pass rule (fixed before the run): a crash rate higher among excluded names, t ≥ 2.4, both halves; b book max drawdown ≥ 20% smaller; c CAGR at most 1 point/year lower; d ≥ 12 dates with ≥ 3 names per side.

Research only. Survivorship: today's SEC ticker map; delisted companies are missing.

Coverage: {'sec_calls': 577, 'sec_failures': 0, 'symbols_wanted': 2292, 'priced': 2223}
