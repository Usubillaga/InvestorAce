# Pullback bottoms bought only in a monthly uptrend

Fixed before the run (pullback_uptrend_backtest.py). Research only.

Stocks: 2194. Stock-weeks in a monthly uptrend: +46.6%; of those, higher after 26 weeks +59.4% (all weeks +58.5%), crash within 13 weeks +12.8%.

| Variant | events | vs uptrend 13w | vs uptrend 26w | t (quarters) | vs uptrend 52w | vs all 26w | median 26w | hit 26w | crash 13w |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U: Monthly uptrend + pullback bottom (judged) | 3740 | +0.1% | +0.0% | -0.1 | +1.4% | -0.7% | +4.2% | +56.6% | +13.8% |
| U2: U + double bottom | 2723 | +0.4% | +0.2% | -0.4 | +2.3% | -0.6% | +4.0% | +56.3% | +14.3% |
| U3: U without the climax | 14296 | +0.0% | -0.4% | -1.1 | -0.3% | -1.2% | +3.8% | +57.0% | +13.0% |
| N: Pullback bottom without the uptrend filter | 8631 | -1.0% | -1.3% | -2.1 | -1.2% | -2.3% | +3.6% | +56.9% | +13.3% |

U by half: 2006-2017: 2030 events, vs uptrend 26w +0.9%, hit +58.3% (uptrend base +62.9%); 2018-now: 1710 events, vs uptrend 26w -1.0%, hit +54.5% (uptrend base +55.4%).
Events by year: {'2006': 186, '2007': 270, '2008': 68, '2009': 71, '2010': 233, '2011': 150, '2012': 117, '2013': 206, '2014': 228, '2015': 140, '2016': 145, '2017': 216, '2018': 206, '2019': 212, '2020': 155, '2021': 165, '2022': 128, '2023': 189, '2024': 233, '2025': 253, '2026': 169}.

Latest: TVTX 2026-11-27 (–), HRMY 2026-11-27 (–), UNM 2026-11-27 (–), CSL 2026-11-27 (–), KRYS 2026-11-27 (–), MSA 2026-12-04 (–), HHS 2026-12-04 (–), TISI 2026-12-11 (–), DT 2026-12-18 (–), SUPN 2026-12-18 (–), NMM 2026-12-18 (–), FRD 2026-12-18 (–).

Checks (U): enough ✓, edge ✗, hit ✗ -> **NOT CONFIRMED**

Survivorship: listed stocks only.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2221}
