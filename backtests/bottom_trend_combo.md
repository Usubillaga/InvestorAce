# Bottom score v1 + monthly uptrend (largest sample)

Fixed before the run (bottom_trend_combo_backtest.py). Research only.

Stock-weeks (close >= $1, 1995-now): all 4490050, higher after 26 weeks +55.9%, crash 13w +20.6%; in a monthly uptrend 1977097, higher +59.5%, crash +13.6%.

| Variant | events | vs uptrend 13w | vs uptrend 26w | t (quarters) | vs uptrend 52w | vs all 26w | median 26w | hit 26w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C4: Bottom score >= 4 + monthly uptrend (judged) | 28048 | +0.6% | +1.2% | +2.1 | +1.6% | +1.9% | +0.9% | +51.0% | +28.3% |
| C5: Bottom score >= 5 + monthly uptrend | 4207 | +0.0% | -0.3% | +1.5 | -0.6% | +0.4% | -13.2% | +39.5% | +52.0% |
| CB: C4 + close 0-10% above the 10-month average (bot price rule) | 11235 | +0.2% | -0.5% | -0.1 | -1.0% | +0.1% | +2.0% | +53.6% | +21.6% |
| V4: Bottom score >= 4, no trend filter | 96301 | -0.3% | +0.4% | +0.6 | +5.0% | +0.1% | -0.4% | +49.1% | +34.4% |
| TB: Monthly uptrend + close 0-10% above the 10-month average, no bottom score (trend-base bot, judged) | 112481 | -0.2% | -0.7% | -4.1 | -1.4% | +0.3% | +4.2% | +60.8% | +11.2% |

C4 by half: 1995-2009: 8681 events, vs uptrend 26w +3.1%, hit +54.6% (uptrend base +61.9%); 2010-now: 19367 events, vs uptrend 26w +0.3%, hit +49.4% (uptrend base +58.4%).
Events by year: {'1995': 419, '1996': 514, '1997': 482, '1998': 493, '1999': 458, '2000': 770, '2001': 700, '2002': 643, '2003': 572, '2004': 680, '2005': 615, '2006': 784, '2007': 652, '2008': 536, '2009': 363, '2010': 873, '2011': 673, '2012': 682, '2013': 838, '2014': 926, '2015': 721, '2016': 759, '2017': 943, '2018': 900, '2019': 905, '2020': 1664, '2021': 1723, '2022': 842, '2023': 1176, '2024': 1871, '2025': 2122, '2026': 1749}.

Latest: PRM 2026-12-18 (–), VNCE 2026-12-18 (–), ERAS 2026-12-18 (–), PBF 2026-12-18 (–), STK 2026-12-18 (–), ARTW 2026-12-18 (–), MLKN 2026-12-18 (–), IRD 2026-12-18 (–), EVH 2026-12-18 (–), DNTH 2026-12-18 (–), GTN 2026-12-18 (–), KOD 2026-12-18 (–), CCCC 2026-12-18 (–), PNW 2026-12-18 (–), HLT 2026-12-18 (–).

Checks (C4): enough ✓, edge ✓, hit ✗ -> **NOT CONFIRMED**

TB by half: 1995-2009: 32991 events, vs uptrend 26w -1.1%, hit +62.9% (uptrend base +61.9%); 2010-now: 79490 events, vs uptrend 26w -0.5%, hit +59.9% (uptrend base +58.4%).
Events by year: {'1995': 1622, '1996': 2053, '1997': 1937, '1998': 1834, '1999': 1361, '2000': 1395, '2001': 2231, '2002': 2355, '2003': 1895, '2004': 3375, '2005': 3369, '2006': 3663, '2007': 3424, '2008': 1480, '2009': 997, '2010': 4444, '2011': 3599, '2012': 4109, '2013': 4131, '2014': 5376, '2015': 4214, '2016': 3842, '2017': 5551, '2018': 4836, '2019': 4377, '2020': 3033, '2021': 5844, '2022': 3332, '2023': 4518, '2024': 6557, '2025': 5666, '2026': 6061}.

Latest: CP 2026-12-18 (–), CCSI 2026-12-18 (–), IOVA 2026-12-18 (–), VOYA 2026-12-18 (–), FAST 2026-12-18 (–), BMRN 2026-12-18 (–), GILD 2026-12-18 (–), THW 2026-12-18 (–), COLD 2026-12-18 (–), CXT 2026-12-18 (–), APOG 2026-12-18 (–), COLM 2026-12-18 (–), FSTR 2026-12-18 (–), APA 2026-12-18 (–), CALY 2026-12-18 (–).

Checks (TB): enough ✓, edge ✗, hit ✗ -> **NOT CONFIRMED**

Survivorship: listed stocks only. The trend-base bot's Buy label cannot be tested back in time.

Coverage: {'symbols_wanted': 6002, 'priced': 5275, 'stopped_at_symbol': None, 'sec_calls': 1, 'sec_failures': 0}
