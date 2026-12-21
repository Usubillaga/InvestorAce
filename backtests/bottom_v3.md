# Bottom v3: the owner's bottom definition as an event

Fixed before the run (bottom_v3_backtest.py). Entry = close above a 6-month base. Research only.

Stocks: 2116. All stock-weeks: higher after 26 weeks +58.9%, crash within 13 weeks +17.0%.

| Variant | events | excess 13w | excess 26w | t (quarters) | excess 52w | median 26w | hit 26w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A: Owner rule: depth 70% + climax + 6-month base + double bottom + breakout | 2 | -0.4% | -0.6% | – | +15.3% | +5.4% | +50.0% | +0.0% |
| B: A without the double bottom | 3 | -2.2% | -11.5% | -0.6 | +15.3% | -20.5% | +33.3% | +0.0% |
| C: A without the selling climax | 12 | +5.1% | +1.8% | +0.5 | +5.9% | +3.8% | +58.3% | +0.0% |
| D: A with depth 50% | 23 | -5.7% | -8.5% | -1.8 | -11.6% | -4.0% | +47.8% | +4.3% |
| E: Depth 70% + base + breakout only | 15 | +8.8% | +4.4% | +1.0 | +10.7% | +4.1% | +60.0% | +0.0% |

Variant A by half: 2006-2017: 2 events, excess 26w -0.6%, hit +50.0% (base +62.1%); 2018-now: 0 events, excess 26w –, hit – (base +55.4%).
Events by year: {'2009': 1, '2010': 1}.

Latest events: STRT 2009-12-04 (+31.4%), C 2010-12-10 (-20.5%).

Checks (A): enough ✗, edge ✗, hit ✗ -> **NOT CONFIRMED**

Survivorship: stocks that fell 70%+ and were then delisted are missing, which flatters every variant.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2221}
