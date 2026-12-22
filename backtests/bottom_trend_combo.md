# Bottom score v1 + monthly uptrend (largest sample)

Fixed before the run (bottom_trend_combo_backtest.py). Research only.

Stock-weeks (close >= $1, 1995-now): all 4491895, higher after 26 weeks +55.8%, crash 13w +20.6%; in a monthly uptrend 1976751, higher +59.5%, crash +13.6%.

| Variant | events | vs uptrend 13w | vs uptrend 26w | t (quarters) | vs uptrend 52w | vs all 26w | median 26w | hit 26w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C4: Bottom score >= 4 + monthly uptrend (judged) | 28072 | +0.6% | +1.1% | +2.1 | +1.6% | +1.9% | +0.8% | +51.0% | +28.3% |
| C5: Bottom score >= 5 + monthly uptrend | 4220 | +0.0% | -0.4% | +1.5 | -0.9% | +0.4% | -13.4% | +39.4% | +52.1% |
| CB: C4 + close 0-10% above the 10-month average (bot price rule) | 11244 | +0.2% | -0.5% | -0.1 | -1.1% | +0.2% | +2.0% | +53.5% | +21.7% |
| V4: Bottom score >= 4, no trend filter | 96476 | -0.3% | +0.4% | +0.6 | +4.9% | +0.1% | -0.5% | +49.1% | +34.5% |
| TB: Monthly uptrend + close 0-10% above the 10-month average, no bottom score (trend-base bot, judged) | 112459 | -0.2% | -0.7% | -4.1 | -1.4% | +0.4% | +4.2% | +60.8% | +11.2% |

C4 by half: 1995-2009: 8680 events, vs uptrend 26w +3.1%, hit +54.6% (uptrend base +61.9%); 2010-now: 19392 events, vs uptrend 26w +0.2%, hit +49.4% (uptrend base +58.4%).
Events by year: {'1995': 419, '1996': 515, '1997': 481, '1998': 493, '1999': 458, '2000': 769, '2001': 699, '2002': 643, '2003': 573, '2004': 681, '2005': 615, '2006': 783, '2007': 653, '2008': 536, '2009': 362, '2010': 875, '2011': 672, '2012': 680, '2013': 836, '2014': 926, '2015': 721, '2016': 760, '2017': 943, '2018': 901, '2019': 906, '2020': 1669, '2021': 1733, '2022': 846, '2023': 1176, '2024': 1872, '2025': 2127, '2026': 1749}.

Latest: HLT 2026-12-18 (–), VNCE 2026-12-18 (–), PRM 2026-12-18 (–), ERAS 2026-12-18 (–), EVH 2026-12-18 (–), MLKN 2026-12-18 (–), UTL 2026-12-18 (–), KOD 2026-12-18 (–), AURA 2026-12-18 (–), DNTH 2026-12-18 (–), PBF 2026-12-18 (–), STK 2026-12-18 (–), CCCC 2026-12-18 (–), ARTW 2026-12-18 (–), IMMR 2026-12-18 (–).

Checks (C4): enough ✓, edge ✓, hit ✗ -> **NOT CONFIRMED**

TB by half: 1995-2009: 32989 events, vs uptrend 26w -1.1%, hit +62.9% (uptrend base +61.9%); 2010-now: 79470 events, vs uptrend 26w -0.5%, hit +59.9% (uptrend base +58.4%).
Events by year: {'1995': 1622, '1996': 2054, '1997': 1936, '1998': 1834, '1999': 1361, '2000': 1395, '2001': 2230, '2002': 2355, '2003': 1896, '2004': 3375, '2005': 3368, '2006': 3662, '2007': 3423, '2008': 1480, '2009': 998, '2010': 4442, '2011': 3598, '2012': 4107, '2013': 4131, '2014': 5375, '2015': 4213, '2016': 3839, '2017': 5546, '2018': 4830, '2019': 4376, '2020': 3032, '2021': 5845, '2022': 3332, '2023': 4518, '2024': 6557, '2025': 5670, '2026': 6059}.

Latest: CCSI 2026-12-18 (–), CSX 2026-12-18 (–), THW 2026-12-18 (–), ALSN 2026-12-18 (–), HLT 2026-12-18 (–), CB 2026-12-18 (–), ALX 2026-12-18 (–), CUBE 2026-12-18 (–), PDM 2026-12-18 (–), FAST 2026-12-18 (–), ZCSH 2026-12-18 (–), CALY 2026-12-18 (–), HSIC 2026-12-18 (–), GILD 2026-12-18 (–), CXT 2026-12-18 (–).

Checks (TB): enough ✓, edge ✗, hit ✗ -> **NOT CONFIRMED**

Survivorship: listed stocks only. The trend-base bot's Buy label cannot be tested back in time.

Coverage: {'symbols_wanted': 5997, 'priced': 5285, 'stopped_at_symbol': None, 'sec_calls': 1, 'sec_failures': 0}
