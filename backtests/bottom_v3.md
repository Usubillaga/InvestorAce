# Bottom v3: the owner's bottom definition as an event

Fixed before the run (bottom_v3_backtest.py). Entry = close above a 6-month base. Research only.

Stocks: 2115. All stock-weeks: higher after 26 weeks +58.9%, crash within 13 weeks +17.0%.

| Variant | events | excess 13w | excess 26w | t (quarters) | excess 52w | median 26w | hit 26w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A: Owner rule: depth 70% + climax + 6-month base + double bottom + breakout | 2 | -0.4% | -0.6% | – | +15.3% | +5.4% | +50.0% | +0.0% |
| B: A without the double bottom | 3 | -2.2% | -11.5% | -0.6 | +15.3% | -20.5% | +33.3% | +0.0% |
| C: A without the selling climax | 12 | +5.1% | +1.8% | +0.5 | +5.9% | +3.8% | +58.3% | +0.0% |
| D: A with depth 50% | 24 | -5.0% | -8.8% | -1.9 | -11.7% | -4.1% | +45.8% | +4.2% |
| E: Depth 70% + base + breakout only | 15 | +8.8% | +4.4% | +1.0 | +10.7% | +4.1% | +60.0% | +0.0% |
| L: A with a looser base: 13 or 26 weeks within 50% | 193 | +59.6% | +59.0% | +0.9 | +47.5% | -0.4% | +49.5% | +37.5% |
| M: L without climax and double bottom | 1317 | +9.9% | +12.3% | +1.5 | +13.3% | +4.2% | +53.9% | +29.8% |

Variant A by half: 2006-2017: 2 events, excess 26w -0.6%, hit +50.0% (base +62.1%); 2018-now: 0 events, excess 26w –, hit – (base +55.4%).
Events by year: {'2009': 1, '2010': 1}.

Latest events: STRT 2009-12-04 (+31.4%), C 2010-12-10 (-20.5%).

Checks (A): enough ✗, edge ✗, hit ✗ -> **NOT CONFIRMED**

Variant L by half: 2006-2017: 69 events, excess 26w +171.8%, hit +59.4% (base +62.1%); 2018-now: 124 events, excess 26w -8.7%, hit +43.5% (base +55.4%).
Events by year: {'2009': 14, '2010': 13, '2011': 4, '2012': 8, '2013': 3, '2014': 7, '2015': 4, '2016': 9, '2017': 7, '2018': 7, '2019': 6, '2020': 9, '2021': 5, '2022': 4, '2023': 16, '2024': 35, '2025': 23, '2026': 19}.

Latest events: GPRE 2026-02-06 (+5.8%), BGS 2026-02-13 (-26.4%), SDA 2026-02-20 (-67.3%), VIR 2026-02-27 (+19.1%), FMC 2026-04-03 (-51.7%), OXM 2026-04-10 (-38.7%), RHI 2026-07-03 (–), CLAR 2026-07-10 (–), EFOR 2026-07-31 (–), CXM 2026-07-31 (–), CMCO 2026-07-31 (–), PRGO 2026-08-07 (–), REAX 2026-08-14 (–), AMPH 2026-09-04 (–), HUBS 2026-10-23 (–).

Checks (L): enough ✓, edge ✗, hit ✗ -> **NOT CONFIRMED**

Survivorship: stocks that fell 70%+ and were then delisted are missing, which flatters every variant.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2220}
