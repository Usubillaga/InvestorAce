# From stage 4 to the bottom, the stage 1 base and stage 2

Descriptive study (stage4_bottom_study.py). No trading rule reads it.

Cycles: 16260 in 2176 stocks; reached stage 2: 15182; still open: 1078.

## Duration (weeks, completed cycles)

| Phase | n | 25% | median | 75% |
|---|---:|---:|---:|---:|
| Stage 4 until the first stage 1 | 15182 | 5 | 12 | 39 |
| Stage 4 start to the low | 15182 | 1 | 8 | 28 |
| Low to stage 2 | 15182 | 9 | 18 | 29 |
| Last stage 1 base | 11661 | 2 | 5 | 11 |
| Stage 4 start to stage 2 | 15182 | 15 | 36 | 53 |

Relapses (stage 1 back into 4): +35% of completed cycles.

## Depth

| Measure | n | 25% | median | 75% |
|---|---:|---:|---:|---:|
| Low vs 52-week high | 16260 | -63% | -46% | -34% |
| Already down at the stage-4 start | 16260 | -39% | -31% | -23% |
| Close vs 40-week SMA at the low | 16260 | -33% | -21% | -12% |
| Width of the last base | 11661 | +11% | +17% | +29% |

## Bottom structure (completed cycles)

| Structure | n | share | median weeks to stage 2 | median depth | 26w after stage 2 (median) | 52w (median) | back in stage 4 within 52w |
|---|---:|---:|---:|---:|---:|---:|---:|
| Double bottom (retest holds) | 3133 | +21% | 40 | -41% | +3% | +5% | +55% |
| Double bottom (second low undercuts) | 1718 | +11% | 41 | -45% | +1% | +4% | +58% |
| Higher lows (no retest) | 8840 | +58% | 32 | -47% | +6% | +9% | +53% |
| V bottom | 934 | +6% | 42 | -75% | +13% | +15% | +52% |
| Rounded / drift | 557 | +4% | 7 | -20% | +2% | +6% | +48% |

Open cycles by structure so far: {'retest': 134, 'undercut': 137, 'higher': 366, 'v': 48, 'rounded': 393}.

## Volume

Selling climax (volume >= 2x the 52-week median within 2 weeks of the low): +44%; median ratio 1.87.
Up/down volume at the stage-2 week: A +68%, N +21%, D +12%.

## P/E (trailing GAAP diluted EPS, price traded then)

| Point | with EPS | loss-making | n P/E | 25% | median | 75% |
|---|---:|---:|---:|---:|---:|---:|
| Stage 4 start | 9685 | +22% | 7574 | 11.5 | 17.8 | 28.4 |
| Low | 9816 | +26% | 7293 | 10.1 | 15.9 | 25.4 |
| Last base start | 7505 | +22% | 5872 | 13.3 | 19.7 | 31.3 |
| Stage 2 start | 9141 | +27% | 6639 | 14.2 | 21.1 | 34.7 |

TTM EPS from the stage-4 start to the low (positive start): median +0% (n 7471).

## After stage 2

26 weeks: median +4%; 52 weeks: median +8%; back in stage 4 within 52 weeks: +54%.

## From week 8 of stage 4 (the Kioxia question)

| Group | n | low already in | another 20%+ down | further decline (median) | weeks to the low (median) |
|---|---:|---:|---:|---:|---:|
| All cycles | 14513 | +42% | +39% | -11% | 3 |
| Already 50%+ below the 52-week high at week 8 | 1868 | +28% | +57% | -27% | 11 |

Cycle starts by year: {'2005': 6, '2006': 408, '2007': 618, '2008': 1027, '2009': 226, '2010': 508, '2011': 906, '2012': 448, '2013': 213, '2014': 632, '2015': 696, '2016': 562, '2017': 562, '2018': 1132, '2019': 516, '2020': 1230, '2021': 780, '2022': 1285, '2023': 1141, '2024': 808, '2025': 1259, '2026': 1297}.

Survivorship: only stocks listed today; bankruptcies and delistings are missing, so real bottoms were deeper and fewer cycles reached stage 2. Durations cover completed cycles only.

Coverage: {'sec_calls': 451, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2221}
