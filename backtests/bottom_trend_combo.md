# Bottom score v1 + monthly uptrend (largest sample)

Fixed before the run (bottom_trend_combo_backtest.py). Research only.

Stock-weeks (close >= $1, 1995-now): all 4490050, higher after 26 weeks +55.9%, crash 13w +20.6%; in a monthly uptrend 1977137, higher +59.5%, crash +13.6%.

| Variant | events | vs uptrend 13w | vs uptrend 26w | t (quarters) | vs uptrend 52w | vs all 26w | median 26w | hit 26w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C4: Bottom score >= 4 + monthly uptrend (judged) | 28051 | +0.6% | +1.2% | +2.1 | +1.6% | +1.9% | +0.9% | +51.0% | +28.3% |
| C5: Bottom score >= 5 + monthly uptrend | 4206 | +0.1% | -0.3% | +1.4 | -0.6% | +0.4% | -13.3% | +39.4% | +52.0% |
| CB: C4 + close 0-10% above the 10-month average (bot price rule) | 11234 | +0.2% | -0.5% | -0.1 | -1.0% | +0.1% | +2.0% | +53.6% | +21.6% |
| V4: Bottom score >= 4, no trend filter | 96303 | -0.3% | +0.5% | +0.6 | +5.0% | +0.1% | -0.4% | +49.1% | +34.4% |

C4 by half: 1995-2009: 8682 events, vs uptrend 26w +3.1%, hit +54.6% (uptrend base +61.9%); 2010-now: 19369 events, vs uptrend 26w +0.3%, hit +49.4% (uptrend base +58.4%).
Events by year: {'1995': 419, '1996': 514, '1997': 482, '1998': 493, '1999': 459, '2000': 770, '2001': 700, '2002': 641, '2003': 573, '2004': 681, '2005': 616, '2006': 784, '2007': 652, '2008': 536, '2009': 362, '2010': 873, '2011': 673, '2012': 682, '2013': 837, '2014': 926, '2015': 721, '2016': 760, '2017': 943, '2018': 901, '2019': 906, '2020': 1664, '2021': 1723, '2022': 842, '2023': 1176, '2024': 1871, '2025': 2122, '2026': 1749}.

Latest: PNW 2026-12-18 (–), KOD 2026-12-18 (–), CCCC 2026-12-18 (–), PBF 2026-12-18 (–), GTN 2026-12-18 (–), VNCE 2026-12-18 (–), STK 2026-12-18 (–), ARTW 2026-12-18 (–), MLKN 2026-12-18 (–), HLT 2026-12-18 (–), IRD 2026-12-18 (–), AURA 2026-12-18 (–), EVH 2026-12-18 (–), TLS 2026-12-18 (–), IMMR 2026-12-18 (–).

Checks (C4): enough ✓, edge ✓, hit ✗ -> **NOT CONFIRMED**

Survivorship: listed stocks only. The trend-base bot's Buy label cannot be tested back in time.

Coverage: {'symbols_wanted': 6002, 'priced': 5275, 'stopped_at_symbol': None, 'sec_calls': 1, 'sec_failures': 0}
