# Stage-2 filter on the Nasdaq-100 leaders (out of sample, point-in-time weights)

Period 2004-10-01 to 2026-12-24. Universe: QQQ's top 20 each 30 Sep 2004-2018 (annual reports) and each quarter end since (N-PORT), SEC.

| Variant | Growth of 1 (compounded) | CAGR | Max drawdown | CAGR / maxDD | Avg invested | Turnover / yr |
|---|---|---|---|---|---|---|
| A QQQ buy and hold | x22.4 | 15.02% | -53.4% | 0.28 | 100% | 0.0x |
| B Top 20 by index weight | x38.7 | 17.88% | -51.0% | 0.35 | 100% | 0.3x |
| C Top 20, stage 2 only (rest cash) | x11.6 | 11.68% | -33.3% | 0.35 | 68% | 2.0x |
| D Top 20, stage 2 only, renormalised | x27.7 | 16.11% | -55.4% | 0.29 | 99% | 5.2x |
| E D with newcomers at double weight | x26.9 | 15.96% | -57.0% | 0.28 | 99% | 5.3x |
| F 5 strongest of the 20 in stage 2 | x46.2 | 18.82% | -46.0% | 0.41 | 95% | 7.4x |

Calendar years:

| Year | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| 2004 | +11.5% | +11.6% | +6.6% | +13.0% | +13.0% | +17.6% |
| 2005 | +1.6% | +2.9% | -6.3% | +3.0% | +3.8% | +5.5% |
| 2006 | +7.1% | +9.4% | +2.4% | +2.0% | +2.8% | +8.6% |
| 2007 | +19.0% | +30.7% | +29.6% | +37.6% | +38.2% | +34.8% |
| 2008 | -41.7% | -40.9% | -28.1% | -43.1% | -45.2% | -38.2% |
| 2009 | +54.7% | +61.8% | +12.9% | +5.8% | +5.9% | +7.0% |
| 2010 | +20.1% | +17.8% | +9.1% | +19.4% | +19.0% | +1.9% |
| 2011 | +3.5% | +9.5% | +7.0% | +11.9% | +10.9% | +11.6% |
| 2012 | +18.1% | +21.6% | +16.8% | +24.6% | +23.7% | +20.6% |
| 2013 | +36.6% | +31.9% | +23.9% | +36.5% | +37.6% | +40.9% |
| 2014 | +19.2% | +19.0% | +17.2% | +21.1% | +21.6% | +18.4% |
| 2015 | +9.4% | +15.4% | +3.6% | +16.1% | +15.3% | +21.1% |
| 2016 | +7.1% | +8.1% | +1.9% | +5.5% | +6.1% | +14.4% |
| 2017 | +32.7% | +35.0% | +30.8% | +34.5% | +34.5% | +22.5% |
| 2018 | -0.1% | +2.8% | +6.4% | +1.7% | +3.9% | +10.6% |
| 2019 | +39.0% | +44.1% | +14.6% | +36.0% | +36.3% | +35.4% |
| 2020 | +48.4% | +56.2% | +39.5% | +57.3% | +59.3% | +108.1% |
| 2021 | +27.4% | +32.6% | +30.9% | +34.7% | +34.2% | +20.5% |
| 2022 | -32.6% | -37.6% | -15.1% | -25.3% | -26.4% | -28.5% |
| 2023 | +54.9% | +69.7% | +30.6% | +45.0% | +42.6% | +48.3% |
| 2024 | +25.6% | +40.2% | +36.5% | +43.8% | +41.8% | +37.9% |
| 2025 | +20.8% | +22.4% | +13.6% | +22.2% | +24.5% | +30.5% |
| 2026 | +11.4% | +6.6% | +3.3% | +11.2% | +10.3% | +38.5% |

New 2004 2019 (2004-10-01 to 2019-09-30): A x5.91, 12.6% / -53%; B x8.41, 15.3% / -51%; C x3.19, 8.1% / -33%; D x5.29, 11.8% / -55%; E x5.29, 11.8% / -57%; F x6.36, 13.1% / -46%

Seen 2019 2026 (2019-10-01 to end (the first run)): A x3.79, 20.2% / -35%; B x4.60, 23.5% / -41%; C x3.64, 19.6% / -24%; D x5.23, 25.7% / -35%; E x5.08, 25.2% / -36%; F x7.26, 31.6% / -43%

## The 5 strongest in stage 2 (F) and its sensitivity

| Variant | Whole period | 2004-2019 | 2019-2026 | Max drawdown (whole) | Turnover / yr |
|---|---|---|---|---|---|
| B Top 20 by index weight | x38.7, 17.9% | x8.41, 15.3% | x4.60, 23.5% | -51% | 0.3x |
| F 5 strongest of the 20 in stage 2 | x46.2, 18.8% | x6.36, 13.1% | x7.26, 31.6% | -46% | 7.4x |
| F3/6 3 strongest, 6-month return, stage 2 only | x74.8, 21.4% | x5.52, 12.1% | x13.55, 43.4% | -56% | 9.5x |
| F10/6 10 strongest, 6-month return, stage 2 only | x20.4, 14.5% | x4.26, 10.2% | x4.79, 24.2% | -39% | 5.2x |
| F5/3 5 strongest, 3-month return, stage 2 only | x32.2, 16.9% | x5.97, 12.7% | x5.40, 26.3% | -39% | 10.6x |
| F5/12 5 strongest, 12-month return, stage 2 only | x62.3, 20.4% | x7.21, 14.1% | x8.63, 34.7% | -49% | 6.0x |
| F5/6nf 5 strongest, 6-month return, no stage filter | x63.3, 20.5% | x7.07, 13.9% | x8.95, 35.4% | -56% | 7.9x |
| F10/12 10 strongest, 12-month return, stage 2 only | x18.5, 14.0% | x4.59, 10.7% | x4.03, 21.3% | -37% | 4.8x |
| G 5 strongest in stage 2 and above the 200-day average, monthly | x46.4, 18.8% | x6.38, 13.2% | x7.26, 31.6% | -46% | 7.4x |
| H G, held 6 months (rebalanced January and July) | x14.2, 12.7% | x5.69, 12.3% | x2.38, 12.7% | -52% | 2.8x |

F beat B in 13 of 23 calendar years: 2004, 2005, 2007, 2008, 2011, 2013, 2015, 2016, 2018, 2020, 2022, 2025, 2026.
F without its best year: 2020 (+108%) left out, the other years compound to 15.1% a year

Verdict on the whole period (rule fixed before the first run): FAILS
Verdict on 2004-2019 only (data the rule had not seen): FAILS

Weight share of the top 20 replaced by QQQ (no Yahoo history): 2004-09-30 24%, 2005-09-30 18%, 2006-09-30 9%, 2007-09-30 5%, 2008-09-30 11%, 2009-09-30 11%, 2010-09-30 9%, 2011-09-30 7%, 2012-09-30 7%, 2013-09-30 7%, 2014-09-30 3%, 2015-09-30 6%, 2016-09-30 5%, 2017-09-30 4%

F today: AAPL, COST, MSFT, PANW, PLTR. G/H today: AAPL, COST, MSFT, PANW, PLTR.

G and H by calendar year (B for reference): 2004 +18/+24/+12; 2005 +5/+4/+3; 2006 +9/-6/+9; 2007 +35/+61/+31; 2008 -38/-39/-41; 2009 +7/+16/+62; 2010 +2/+8/+18; 2011 +12/+19/+10; 2012 +21/+30/+22; 2013 +41/+43/+32; 2014 +18/+22/+19; 2015 +21/+0/+15; 2016 +14/+6/+8; 2017 +23/+21/+35; 2018 +11/+3/+3; 2019 +36/+20/+44; 2020 +108/+95/+56; 2021 +21/+34/+33; 2022 -29/-33/-38; 2023 +48/+20/+70; 2024 +38/+5/+40; 2025 +30/+6/+22; 2026 +38/-4/+7

Today (2026-12-24, list of 2026-09-30): stage 2 = AAPL, AMD, AMZN, AVGO, COST, CSCO, META, MSFT, PANW, PLTR, SPCX, WMT; not stage 2 = AMAT, GOOG, GOOGL, INTC, LRCX, MU, NVDA, TSLA.

Coverage: {'wanted': 70, 'priced': 54, 'replaced_by_qqq': ['X:ATVI', 'X:BBBY', 'X:BMET', 'X:CELG', 'X:DELL-old', 'X:DTV', 'X:ESRX', 'X:FOXA-old', 'X:GENZ', 'X:IACI-old', 'X:MXIM', 'X:NWSA-old', 'X:NXTL', 'X:SHLD', 'X:WBA', 'X:YHOO']}

Paper research only; no InvestorAce rule reads this.
