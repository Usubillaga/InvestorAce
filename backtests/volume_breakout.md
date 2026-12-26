# Volume and Weinstein breakouts

Fixed before the run (volume_breakout_backtest.py). Research only.

Stocks: 2192.

| Variant | events | excess 13w | excess 26w | t (quarters) | excess 52w | median 26w | hit 26w | fail 8w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V2: Breakout, volume >= 2x (judged) | 5547 | -0.2% | -0.4% | -1.7 | -0.4% | +3.4% | +57.1% | +45.1% | +10.8% |
| LOW: Breakout, volume < 1.2x | 18083 | -1.0% | -1.9% | -2.9 | -3.8% | +4.1% | +60.5% | +67.1% | +8.0% |
| ALL: Every breakout | 22824 | -0.8% | -1.7% | -2.7 | -3.2% | +4.2% | +59.5% | +62.0% | +9.2% |
| SPIKE: Volume >= 3x up week, rising 30w avg | 5462 | +1.2% | +2.5% | +2.2 | +2.6% | +3.4% | +56.0% | +61.6% | +19.1% |

V2 by half: 2006-2017: 3356 events, excess 26w +0.3%, fail +42.8%; 2018-now: 2191 events, excess 26w -1.6%, fail +48.5%.
LOW by half: 2006-2017: 10101 events, excess 26w -1.6%, fail +65.4%; 2018-now: 7982 events, excess 26w -2.3%, fail +69.2%.
SPIKE by half: 2006-2017: 2861 events, excess 26w +2.8%, fail +59.1%; 2018-now: 2601 events, excess 26w +2.0%, fail +64.4%.

V2 latest: CARS 2026-11-06 (–), FLYW 2026-11-06 (–), TREX 2026-11-06 (–), MGRC 2026-11-06 (–), HELE 2026-11-06 (–), PANL 2026-11-13 (–), COLD 2026-11-13 (–), TGLS 2026-11-27 (–), GRDN 2026-12-04 (–), BNED 2026-12-11 (–), CSCO 2026-12-18 (–), ALKS 2026-12-18 (–).

Checks (V2): enough ✓, edge ✗, beats_low ✓, fewer_failures ✓ -> **NOT CONFIRMED**

Survivorship: listed stocks only.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2278, 'priced': 2219}
