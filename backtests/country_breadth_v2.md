# Global breadth signal, measured better (v2)

Fixed before the run (country_breadth_v2.py). Research only.

Latest 2026-12-22: net breadth +nan% on 0 USD funds, -3.3% on 30 local indices.

Outcome: GLOBAL return over 63 sessions (three months). D10 = days with GLOBAL 10%+ below its 252-session high and no signal.

| Breadth | signals | mean | all days | D10 days | p vs all days | p vs D10 | up | D10 up | worst in 3 m | D10 worst | fell 10%+ | D10 fell 10%+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| USD funds (judged) | 19 | +8.5% | +2.5% | +3.6% | 0.000 | 0.000 | 79% | 65% | -5.6% | -6.8% | 26% | 27% |
| Local indices | 21 | +5.3% | +2.5% | +3.0% | 0.037 | 0.058 | 81% | 64% | -7.7% | -7.4% | 33% | 28% |

USD funds by half: 2001-2012: 11 signals, +8.5% vs D10 +2.8%; 2013-now: 8 signals, +8.4% vs D10 +6.1%.
D10 days: 1097. Signal dates (USD): 2001-03-16, 2001-09-17, 2002-08-01, 2002-10-16, 2003-03-12, 2008-06-20, 2009-01-20, 2010-05-20, 2011-08-08, 2011-11-21, 2012-06-01, 2015-08-21, 2016-01-07, 2018-10-11, 2020-02-27, 2022-05-12, 2022-09-26, 2023-10-25, 2025-04-08.
Signal dates (local): 2001-03-14, 2001-09-17, 2002-07-24, 2002-10-16, 2003-03-11, 2008-01-22, 2008-06-24, 2008-09-05, 2009-01-23, 2010-05-25, 2011-08-04, 2011-11-23, 2015-08-24, 2016-01-11, 2018-10-23, 2019-01-03, 2020-02-28, 2022-05-09, 2022-07-12, 2022-09-27, 2025-04-07.

## Threshold chosen in one half, scored in the other

- fit 2001-2012: best 88% (11 signals, +6.5% over all days); in 2013-now: 8 signals, +5.5%
- fit 2013-now: best 88% (8 signals, +5.5% over all days); in 2001-2012: 11 signals, +6.4%

Checks: halves ✓, permutation ✓, local ✓ -> **PASSES**

Local indices counted by year (max): {'1998': 26, '1999': 26, '2000': 26, '2001': 26, '2002': 26, '2003': 26, '2004': 27, '2005': 27, '2006': 27, '2007': 27, '2008': 27, '2009': 27, '2010': 28, '2011': 28, '2012': 28, '2013': 29, '2014': 29, '2015': 29, '2016': 29, '2017': 29, '2018': 29, '2019': 29, '2020': 29, '2021': 30, '2022': 30, '2023': 29, '2024': 29, '2025': 29, '2026': 30}.
Limits: country funds and Yahoo price indices, not MSCI; GLOBAL is a 60/40 stand-in for MSCI ACWI.
