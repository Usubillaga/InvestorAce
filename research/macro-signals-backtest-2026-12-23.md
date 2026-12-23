# Macro signals backtest — 23 Dec 2026

Asked 23 Dec 2026 ("Welche Backtests kannst du heute noch machen?" → "Alle"). Research only: nothing here changes a
trading rule, the macro lights or a score. Script: `macro_signals_backtest.py`; data: `data/` (see the script docstring).

**Result: none of the eight variants passes.** The rule set before running was: in both 1976–2000 and 2001–2026,
the 6-month S&P 500 return while the signal is on differs from the return while it is off in the same direction by
at least 2 pp, with at least 5 separate episodes in each period.

- **CPI ≥ 3% and 10y ≥ 5%** comes closest. Next-6-month returns were lower in both periods (+4.7% vs +8.1%;
  −0.9% vs +4.3%), but there are only 3 episodes since 2001. On month-end data it is off now: the 10y was 4.93% at
  the end of November. On 23 Dec the daily 10y was 5.03%.
- **Stage 3 on a 10-month average** (an approximation of the 40-week method) was *not* a warning. Returns over the
  next 6 months were higher than in other months in both periods. After 3 months, 61% of stage-3 months were back in
  stage 2 and 29% were in stage 4. The S&P 500 is in stage 3 on this measure since November 2026.
- **Stage 4** (below a falling average) was weak only after 2001 (−0.2% vs +5.4%, 48% of 6-month periods negative).
- **Sahm-type rule, Michigan sentiment drop, durable goods orders, copper/oil**: no effect in one period, or the
  opposite sign in the other.
- **Michigan sentiment below 60** (now 51.5): one episode before 2001. Since 2001 it was followed by slightly
  *higher* returns, so it behaved more like a contrarian sign.

Caveats:
- These are price returns without dividends.
- Macro series are revised values, not first prints.
- Monthly signals overlap, so the number of independent cases is the episode count, not the month count.
- Testing eight variants on one sample makes a chance pass likely; none passed anyway.

## Tables

| Signal | now | period | months on | episodes | 3m on / off | 6m on / off | 12m on / off | 6m losses on / off | passes |
|---|---|---|---|---|---|---|---|---|---|
| 1 Stage 3 (below a rising 10-month average) | on (2026-11) | 1976-2000 | 24 | 16 | +6.4% / +2.6% | +7.2% / +5.7% | +12.0% / +11.9% | +37.5% / +27.1% | no |
| 1 Stage 3 (below a rising 10-month average) | on (2026-11) | 2001-2026 | 17 | 13 | +4.7% / +1.9% | +10.6% / +3.8% | +10.7% / +8.8% | +17.6% / +28.1% | no |
| 1b Stage 4 (below a falling 10-month average) | off (2026-11) | 1976-2000 | 54 | 11 | +1.9% / +3.1% | +5.3% / +6.0% | +13.8% / +11.4% | +35.2% / +26.3% | no |
| 1b Stage 4 (below a falling 10-month average) | off (2026-11) | 2001-2026 | 64 | 10 | -0.1% / +2.6% | -0.2% / +5.4% | +4.0% / +10.2% | +48.4% / +22.0% | no |
| 2 CPI >= 3% and 10y >= 5% | off (2026-11) | 1976-2000 | 206 | 11 | +2.3% / +4.0% | +4.7% / +8.1% | +9.9% / +15.5% | +33.5% / +18.0% | no |
| 2 CPI >= 3% and 10y >= 5% | off (2026-11) | 2001-2026 | 7 | 3 | -5.8% / +2.2% | -0.9% / +4.3% | -3.5% / +9.2% | +57.1% / +26.8% | no |
| 3 Sahm-type rule | off (2026-11) | 1976-2000 | 60 | 3 | +4.3% / +2.5% | +7.6% / +5.2% | +11.4% / +11.5% | +20.0% / +30.8% | no |
| 3 Sahm-type rule | off (2026-11) | 2001-2026 | 62 | 5 | +0.4% / +2.5% | +1.6% / +4.9% | +8.3% / +9.0% | +41.9% / +23.9% | no |
| 4a Michigan sentiment -5 pts in a month | off (2026-11) | 1976-2000 | 16 | 16 | +4.1% / +3.1% | +8.6% / +6.2% | +12.9% / +12.6% | +18.8% / +25.9% | no |
| 4a Michigan sentiment -5 pts in a month | off (2026-11) | 2001-2026 | 31 | 26 | +2.7% / +2.0% | +4.0% / +4.2% | +8.6% / +8.9% | +32.3% / +27.0% | no |
| 4b Michigan sentiment below 60 | on (2026-11) | 1976-2000 | 4 | 1 | +11.6% / +2.9% | +22.0% / +5.9% | +23.1% / +12.0% | +0.0% / +26.8% | no |
| 4b Michigan sentiment below 60 | on (2026-11) | 2001-2026 | 31 | 9 | +2.1% / +2.0% | +6.1% / +4.0% | +14.3% / +8.4% | +25.8% / +27.7% | no |
| 5 Durable goods orders 3m below a year earlier | off (2026-11) | 1976-2000 | 4 | 2 | +11.6% / +3.3% | +15.9% / +6.8% | +19.7% / +14.2% | +0.0% / +23.9% | no |
| 5 Durable goods orders 3m below a year earlier | off (2026-11) | 2001-2026 | 98 | 10 | +0.7% / +2.7% | +2.3% / +5.1% | +9.0% / +8.8% | +39.8% / +21.7% | no |
| 6 Copper/oil ratio below 6 months earlier | on (2026-11) | 1976-2000 | 85 | 13 | +4.1% / +2.1% | +6.6% / +6.2% | +10.9% / +14.4% | +21.2% / +25.4% | no |
| 6 Copper/oil ratio below 6 months earlier | on (2026-11) | 2001-2026 | 145 | 36 | +0.6% / +3.4% | +2.0% / +6.2% | +5.1% / +12.2% | +34.5% / +21.2% | no |

Stage 3 -> stage 3 months later:
  1976-2000: 24 months, stage 2 58%, stage 3 8%, stage 4 33%
  2001-2026: 17 months, stage 2 65%, stage 3 12%, stage 4 24%
  1976-2026: 41 months, stage 2 61%, stage 3 10%, stage 4 29%
Stage, last 6 months: 2026-06 2, 2026-07 2, 2026-08 2, 2026-09 2, 2026-10 2, 2026-11 3

## Bollinger squeeze on US indices

Asked 23 Dec 2026, after a sponsored post said SNDK "could be gearing up for a big move" because its Bollinger Bands
were the tightest since April. Script: `bollinger_squeeze_backtest.py`. Data: `data/fred-index-daily.csv`, daily
FRED closes. FRED serves the S&P 500 and the Dow Jones only for the last 10 years, so the long tests are the Nasdaq
Composite (from 1971) and the Nasdaq-100 (from 1986). The rules were fixed before the run and are in the script
docstring: a squeeze is the 20-day bandwidth below its minimum of the prior 120 days, and the outcome is measured
over the next 50 trading days.

**Result: on indices, a squeeze did not come before a bigger move. It came before a smaller one.**

- Mean absolute moves after a squeeze were 0.78–0.92x the other days on both Nasdaq series.
- No volatility test passes: the rule needs at least 1.25x in both halves.
- Direction: on the two long series, rises after a squeeze were 2–5 pp *less* frequent than on other days, well
  short of the 10 pp rule.
- The S&P 500 passes the direction rule formally (−19 / −16 pp), but on 7 events per half over 10 years. The
  Nasdaq, with 111 events, does not show it, so it is read as chance.
- In stage 4 (below a falling 200-day average) the outcomes were the widest (Nasdaq-100: mean −2.3%, 44% rises,
  range −19% to +28%), but on 9–13 events.
- Single stocks are more volatile than indices. The SNDK and index-leader run on TradingView data is still
  pending.

| Index | data | events | half | after squeeze: mean / abs move / rises | other days: mean / abs move / rises | abs move ratio | rises diff |
|---|---|---|---|---|---|---|---|
| Nasdaq Composite | 1971 to 2026 | 52 | before 1998-12-21 | +1.6% / 6.5% / 58% | +2.7% / 7.7% / 63% | x0.84 | -5 pp |
| Nasdaq Composite | 1971 to 2026 | 59 | from 1998-12-21 | +1.4% / 6.2% / 63% | +2.2% / 7.8% / 66% | x0.80 | -3 pp |
| Nasdaq-100 | 1986 to 2026 | 44 | before 2006-06-16 | +2.9% / 7.6% / 61% | +3.2% / 9.8% / 64% | x0.78 | -2 pp |
| Nasdaq-100 | 1986 to 2026 | 41 | from 2006-06-16 | +2.3% / 6.6% / 68% | +3.3% / 7.1% / 71% | x0.92 | -3 pp |
| S&P 500 | 2016 to 2026 | 7 | before 2021-12-21 | +0.7% / 4.5% / 57% | +3.0% / 6.1% / 76% | x0.73 | -19 pp |
| S&P 500 | 2016 to 2026 | 7 | from 2021-12-21 | +1.1% / 5.8% / 57% | +2.3% / 5.4% / 73% | x1.08 | -16 pp |
| Dow Jones | 2016 to 2026 | 8 | before 2021-12-21 | +0.9% / 3.1% / 75% | +2.4% / 5.7% / 74% | x0.55 | +1 pp |
| Dow Jones | 2016 to 2026 | 8 | from 2021-12-21 | -2.5% / 3.7% / 25% | +1.7% / 4.5% / 64% | x0.82 | -39 pp |

- Nasdaq Composite: volatility passes: no; direction passes: no; by stage: stage 1 n=10 mean +3.7% rises 60%, stage 2 n=85 mean +1.4% rises 62%, stage 3 n=2 mean +7.3% rises 100%, stage 4 n=13 mean +0.0% rises 46%
- Nasdaq-100: volatility passes: no; direction passes: no; by stage: stage 1 n=7 mean +6.1% rises 71%, stage 2 n=67 mean +2.9% rises 67%, stage 3 n=2 mean +1.3% rises 50%, stage 4 n=9 mean -2.3% rises 44%
- S&P 500: volatility passes: no; direction passes: yes; by stage: stage 2 n=12 mean +1.5% rises 58%, stage 4 n=2 mean -2.4% rises 50%
- Dow Jones: volatility passes: no; direction passes: no; by stage: stage 1 n=2 mean -1.0% rises 50%, stage 2 n=14 mean -0.8% rises 50%
