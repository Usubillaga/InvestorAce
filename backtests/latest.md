# Backtest of the technical rules · 2021-12-04 → 2026-12-04

Technical rules on current members. Historical membership and full label history are unavailable. Survivorship bias may affect strategies differently. Decision on close t, fill at close t+1, 0.10% per fill. Historical technical simulation uses local quote units and excludes FX. Compare variants within this simulation.

## 1 · After a close far above the 36-day average

| Distance to 36-day avg | days | stocks | 21-day mean | 63-day mean | 63-day vs S&P | P(−10% within 21 d) | P(63 d < 0) |
|---|---|---|---|---|---|---|---|
| -100..0% | 85461 | 154 | 1.48% | 5.09% | 1.68% | 27.45% | 46.91% |
| 0..10% | 70569 | 154 | 1.02% | 3.13% | 0.39% | 20.88% | 47.82% |
| 10..20% | 14042 | 152 | 1.93% | 5.86% | 3.19% | 31.83% | 48.53% |
| 20..30% | 3384 | 107 | 4.64% | 10.57% | 7.83% | 42.38% | 49.67% |
| 30..+% | 2722 | 71 | 6.36% | 18.86% | 16.28% | 53.16% | 47.65% |

## 2 · Breakouts above the prior 60-session high (in an uptrend) · failure rate 34.26%

| Case | days | 5-day mean | 21-day mean | 63-day mean | 63-day vs S&P |
|---|---|---|---|---|---|
| all_uptrend_days | 69783 | 0.41% | 1.73% | 5.44% | 2.36% |
| breakout_day | 4343 | 0.41% | 2.02% | 5.07% | 2.07% |
| breakout_failed | 1488 | -4.25% | -4.75% | -1.44% | -3.45% |
| breakout_held | 2855 | 2.84% | 5.56% | 8.46% | 4.94% |
| confirmed_second_close | 3142 | 0.3% | 2.03% | 5.33% | 2.34% |
| just_under_resistance | 19401 | 0.25% | 0.98% | 3.23% | 0.1% |

"breakout_failed" and "breakout_held" use the next 10 sessions to sort the cases, so they are not tradable signals; they show how much a failure costs.

## 3 · Portfolio simulation (10,000, max 8 positions)

| Variant | CAGR | max drawdown | Sharpe | trades | win rate | avg trade | avg days |
|---|---|---|---|---|---|---|---|
| base_v1_6 | 38.15% | -32.59% | 1.21 | 304 | 31.58% | 5.8% | 26.3 |
| base_v1_5 | 43.3% | -34.46% | 1.35 | 282 | 31.21% | 6.82% | 28.3 |
| no_buy_above_30pct_36d | 33.88% | -26.02% | 1.17 | 288 | 28.82% | 5.2% | 28.3 |
| sell_above_30pct_36d | 19.62% | -22.12% | 0.97 | 404 | 36.88% | 2.41% | 19.9 |
| wait_under_resistance | 39.75% | -31.38% | 1.21 | 310 | 33.23% | 6.52% | 25.8 |
| two_closes_above_resistance | 43.67% | -27.18% | 1.38 | 282 | 34.04% | 6.3% | 28.8 |
| sell_failed_breakout | 38.15% | -32.59% | 1.21 | 304 | 31.58% | 5.8% | 26.3 |
| two_closes_and_sell_failed | 36.84% | -28.55% | 1.19 | 308 | 30.52% | 5.33% | 26.4 |
| wait_res_and_sell_failed | 29.95% | -24.74% | 1.03 | 320 | 30.31% | 4.53% | 25.4 |
| kell_crossback_exit | 27.03% | -35.26% | 0.95 | 670 | 37.61% | 2.33% | 11.7 |
| kell_base_n_break_entry | 4.7% | -19.95% | 0.4 | 222 | 23.42% | 0.47% | 35.2 |
| kell_wedge_pop_entry | 7.93% | -19.08% | 0.55 | 219 | 28.77% | 1.62% | 32.7 |
| kell_full | 9.8% | -28.75% | 0.56 | 530 | 32.83% | 1.12% | 13.4 |
| buffer_200d_1pct | 38.15% | -32.59% | 1.21 | 304 | 31.58% | 5.8% | 26.3 |
| buffer_200d_2pct | 38.15% | -32.59% | 1.21 | 304 | 31.58% | 5.8% | 26.3 |
| buffer_200d_3pct | 38.15% | -32.59% | 1.21 | 304 | 31.58% | 5.8% | 26.3 |
| trend_exit_two_closes | 26.38% | -23.12% | 0.96 | 314 | 27.71% | 4.2% | 26.1 |
| trend_exit_1pct_below | 32.47% | -35.96% | 1.06 | 298 | 28.19% | 4.59% | 27.0 |
| sell_all_in_correction | 31.65% | -28.43% | 1.09 | 366 | 36.34% | 3.98% | 20.7 |
| sell_all_weak_breadth | 18.93% | -32.19% | 0.77 | 642 | 42.99% | 1.6% | 11.7 |
| sell_all_correction_and_weak_breadth | 34.7% | -25.41% | 1.2 | 336 | 35.71% | 4.53% | 23.2 |
| shorts_in_correction | 32.62% | -34.77% | 1.06 | 434 | 35.25% | 3.17% | 21.3 |
| shorts_always | 15.5% | -30.93% | 0.64 | 595 | 33.95% | 1.86% | 22.1 |
| garch_position_size | 20.52% | -15.68% | 1.17 | 285 | 31.93% | 5.68% | 28.3 |
| ewma_position_size | 18.57% | -19.16% | 1.08 | 287 | 31.01% | 5.61% | 27.5 |
| garch_exposure | 24.85% | -25.53% | 0.99 | 294 | 30.61% | 4.26% | 27.8 |
| ewma_exposure | 27.0% | -35.61% | 0.98 | 308 | 28.9% | 4.74% | 26.4 |
| rebound_sleeve | 32.66% | -27.71% | 1.18 | 566 | 40.28% | 2.48% | 17.4 |
| rebound_sleeve_below_200d | 35.03% | -26.18% | 1.3 | 554 | 43.32% | 3.95% | 17.7 |
| rebound_sleeve_no_stop | 22.37% | -31.29% | 0.93 | 546 | 40.48% | 2.89% | 18.6 |

S&P 500 buy and hold: CAGR 9.72%, max drawdown -25.43%.

## 4 · Separate periods (same variants)

Members enter a period once they have 200 days of prices, so early periods hold fewer stocks.

### 2014-01-02 → 2017-12-29 · 113 stocks · S&P CAGR 9.94%, max drawdown -14.16%

Breakout failure rate 22.93% · 63-day mean: uptrend days 4.59%, just under resistance 4.29%, failed breakouts -0.18% · more than 30% above the 36-day average: n=267, 63-day 23.15%, P(−10% in 21 d) 45.32%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 19.86% | -17.61% | 1.21 | 179 |
| base_v1_5 | 14.81% | -23.57% | 0.93 | 186 |
| no_buy_above_30pct_36d | 10.98% | -23.57% | 0.73 | 184 |
| sell_above_30pct_36d | 12.9% | -24.96% | 0.86 | 193 |
| wait_under_resistance | 19.18% | -19.25% | 1.17 | 151 |
| two_closes_above_resistance | 23.09% | -18.68% | 1.38 | 177 |
| sell_failed_breakout | 19.86% | -17.61% | 1.21 | 179 |
| two_closes_and_sell_failed | 19.57% | -18.68% | 1.2 | 180 |
| wait_res_and_sell_failed | 23.82% | -14.78% | 1.36 | 158 |
| kell_crossback_exit | 14.18% | -15.12% | 0.89 | 518 |
| kell_base_n_break_entry | 3.27% | -16.2% | 0.34 | 149 |
| kell_wedge_pop_entry | 9.5% | -16.02% | 0.78 | 183 |
| kell_full | 2.58% | -23.87% | 0.27 | 464 |
| buffer_200d_1pct | 19.86% | -17.61% | 1.21 | 179 |
| buffer_200d_2pct | 19.86% | -17.61% | 1.21 | 179 |
| buffer_200d_3pct | 19.86% | -17.61% | 1.21 | 179 |
| trend_exit_two_closes | 19.07% | -14.78% | 1.16 | 187 |
| trend_exit_1pct_below | 19.13% | -17.61% | 1.16 | 183 |
| sell_all_in_correction | 17.15% | -15.2% | 1.16 | 224 |
| sell_all_weak_breadth | 14.97% | -16.54% | 0.94 | 183 |
| sell_all_correction_and_weak_breadth | 14.97% | -16.54% | 0.94 | 183 |
| shorts_in_correction | 17.66% | -20.92% | 1.04 | 252 |
| shorts_always | 12.27% | -18.72% | 0.68 | 401 |
| garch_position_size | 14.24% | -14.26% | 0.98 | 188 |
| ewma_position_size | 15.09% | -14.68% | 1.05 | 191 |
| garch_exposure | 18.03% | -15.49% | 1.1 | 175 |
| ewma_exposure | 15.53% | -15.78% | 0.97 | 190 |
| rebound_sleeve | 23.02% | -17.97% | 1.34 | 276 |
| rebound_sleeve_below_200d | 20.65% | -15.96% | 1.18 | 284 |
| rebound_sleeve_no_stop | 18.64% | -16.24% | 1.11 | 287 |

### 2018-01-02 → 2021-12-31 · 136 stocks · S&P CAGR 15.33%, max drawdown -33.92%

Breakout failure rate 31.37% · 63-day mean: uptrend days 4.98%, just under resistance 3.01%, failed breakouts -0.51% · more than 30% above the 36-day average: n=986, 63-day 16.84%, P(−10% in 21 d) 47.87%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 31.31% | -20.27% | 1.21 | 236 |
| base_v1_5 | 34.84% | -20.69% | 1.31 | 222 |
| no_buy_above_30pct_36d | 29.59% | -18.78% | 1.2 | 226 |
| sell_above_30pct_36d | 30.12% | -18.07% | 1.35 | 262 |
| wait_under_resistance | 30.14% | -28.81% | 1.19 | 223 |
| two_closes_above_resistance | 24.59% | -22.59% | 1.01 | 222 |
| sell_failed_breakout | 31.31% | -20.27% | 1.21 | 236 |
| two_closes_and_sell_failed | 30.7% | -19.68% | 1.21 | 238 |
| wait_res_and_sell_failed | 29.89% | -21.73% | 1.17 | 231 |
| kell_crossback_exit | 28.61% | -22.57% | 1.17 | 590 |
| kell_base_n_break_entry | 13.55% | -13.84% | 0.91 | 155 |
| kell_wedge_pop_entry | 15.79% | -17.27% | 0.9 | 186 |
| kell_full | 14.69% | -21.24% | 0.8 | 487 |
| buffer_200d_1pct | 30.64% | -20.2% | 1.18 | 239 |
| buffer_200d_2pct | 30.64% | -20.2% | 1.18 | 239 |
| buffer_200d_3pct | 30.64% | -20.2% | 1.18 | 239 |
| trend_exit_two_closes | 29.77% | -18.82% | 1.19 | 221 |
| trend_exit_1pct_below | 31.31% | -20.27% | 1.21 | 236 |
| sell_all_in_correction | 32.47% | -20.73% | 1.24 | 316 |
| sell_all_weak_breadth | 30.93% | -20.26% | 1.2 | 248 |
| sell_all_correction_and_weak_breadth | 30.93% | -20.26% | 1.2 | 248 |
| shorts_in_correction | 40.59% | -23.67% | 1.39 | 331 |
| shorts_always | 10.07% | -36.09% | 0.49 | 504 |
| garch_position_size | 15.33% | -15.83% | 0.96 | 205 |
| ewma_position_size | 15.0% | -19.81% | 0.89 | 237 |
| garch_exposure | 30.76% | -15.75% | 1.3 | 220 |
| ewma_exposure | 32.16% | -15.49% | 1.34 | 241 |
| rebound_sleeve | 30.62% | -26.95% | 1.18 | 359 |
| rebound_sleeve_below_200d | 37.05% | -30.62% | 1.33 | 367 |
| rebound_sleeve_no_stop | 30.71% | -23.78% | 1.17 | 334 |

### 2022-01-03 → 2026-12-04 · 154 stocks · S&P CAGR 8.91%, max drawdown -25.43%

Breakout failure rate 34.3% · 63-day mean: uptrend days 5.61%, just under resistance 3.33%, failed breakouts -1.36% · more than 30% above the 36-day average: n=2722, 63-day 18.86%, P(−10% in 21 d) 53.16%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 26.32% | -28.74% | 0.95 | 293 |
| base_v1_5 | 42.23% | -33.21% | 1.32 | 277 |
| no_buy_above_30pct_36d | 32.11% | -23.88% | 1.11 | 281 |
| sell_above_30pct_36d | 21.25% | -24.13% | 0.96 | 403 |
| wait_under_resistance | 48.85% | -30.82% | 1.36 | 280 |
| two_closes_above_resistance | 43.6% | -28.12% | 1.37 | 288 |
| sell_failed_breakout | 26.32% | -28.74% | 0.95 | 293 |
| two_closes_and_sell_failed | 38.85% | -31.61% | 1.28 | 290 |
| wait_res_and_sell_failed | 31.64% | -29.57% | 1.06 | 302 |
| kell_crossback_exit | 31.24% | -35.42% | 1.06 | 641 |
| kell_base_n_break_entry | 4.22% | -20.41% | 0.37 | 218 |
| kell_wedge_pop_entry | 7.47% | -22.6% | 0.53 | 207 |
| kell_full | 9.59% | -31.27% | 0.53 | 527 |
| buffer_200d_1pct | 26.32% | -28.74% | 0.95 | 293 |
| buffer_200d_2pct | 26.32% | -28.74% | 0.95 | 293 |
| buffer_200d_3pct | 26.32% | -28.74% | 0.95 | 293 |
| trend_exit_two_closes | 20.18% | -34.84% | 0.81 | 296 |
| trend_exit_1pct_below | 23.56% | -34.82% | 0.89 | 285 |
| sell_all_in_correction | 30.18% | -23.67% | 1.1 | 367 |
| sell_all_weak_breadth | 12.62% | -34.08% | 0.59 | 654 |
| sell_all_correction_and_weak_breadth | 39.8% | -25.7% | 1.37 | 331 |
| shorts_in_correction | 31.93% | -34.43% | 1.04 | 435 |
| shorts_always | 21.96% | -31.58% | 0.82 | 576 |
| garch_position_size | 21.04% | -14.63% | 1.19 | 284 |
| ewma_position_size | 22.01% | -16.48% | 1.24 | 277 |
| garch_exposure | 31.91% | -30.16% | 1.04 | 294 |
| ewma_exposure | 32.15% | -32.11% | 1.07 | 304 |
| rebound_sleeve | 36.76% | -29.35% | 1.32 | 546 |
| rebound_sleeve_below_200d | 33.37% | -26.21% | 1.15 | 558 |
| rebound_sleeve_no_stop | 25.95% | -28.25% | 1.03 | 519 |

### Robustness: windows in which a variant beat base_v1_6 (the current rules)

| Variant | CAGR | max drawdown (less deep) | Sharpe |
|---|---|---|---|
| no_buy_above_30pct_36d | 1/3 | 2/3 | 1/3 |
| sell_above_30pct_36d | 0/3 | 2/3 | 2/3 |
| wait_under_resistance | 1/3 | 0/3 | 1/3 |
| two_closes_above_resistance | 2/3 | 1/3 | 2/3 |
| sell_failed_breakout | 0/3 | 0/3 | 0/3 |
| two_closes_and_sell_failed | 1/3 | 1/3 | 1/3 |
| wait_res_and_sell_failed | 2/3 | 1/3 | 2/3 |
| kell_crossback_exit | 1/3 | 1/3 | 1/3 |
| kell_base_n_break_entry | 0/3 | 3/3 | 0/3 |
| kell_wedge_pop_entry | 0/3 | 3/3 | 0/3 |
| kell_full | 0/3 | 0/3 | 0/3 |
| buffer_200d_1pct | 0/3 | 1/3 | 0/3 |
| buffer_200d_2pct | 0/3 | 1/3 | 0/3 |
| buffer_200d_3pct | 0/3 | 1/3 | 0/3 |
| trend_exit_two_closes | 0/3 | 2/3 | 0/3 |
| trend_exit_1pct_below | 0/3 | 0/3 | 0/3 |
| sell_all_in_correction | 2/3 | 2/3 | 2/3 |
| sell_all_weak_breadth | 0/3 | 2/3 | 0/3 |
| sell_all_correction_and_weak_breadth | 1/3 | 3/3 | 1/3 |
| shorts_in_correction | 2/3 | 0/3 | 2/3 |
| shorts_always | 0/3 | 0/3 | 0/3 |
| garch_position_size | 0/3 | 3/3 | 1/3 |
| ewma_position_size | 0/3 | 3/3 | 1/3 |
| garch_exposure | 1/3 | 2/3 | 2/3 |
| ewma_exposure | 2/3 | 2/3 | 2/3 |
| rebound_sleeve | 2/3 | 0/3 | 2/3 |
| rebound_sleeve_below_200d | 3/3 | 2/3 | 2/3 |
| rebound_sleeve_no_stop | 0/3 | 2/3 | 1/3 |

Symbols: 154 · generated 2026-12-06T11:54+00:00 · price data 70e3ba14c118c040

## Valuation coverage

Positions carry their last observed close on missing dates. No execution at a carried price. Extended gaps and terminal gaps leave delisting proceeds unresolved.

| Variant | Longest gap (sessions) | Missing on final date |
|---|---|---|
| base_v1_6 | 1 | None |
| base_v1_5 | 1 | None |
| no_buy_above_30pct_36d | 1 | None |
| sell_above_30pct_36d | 1 | None |
| wait_under_resistance | 1 | None |
| two_closes_above_resistance | 1 | None |
| sell_failed_breakout | 1 | None |
| two_closes_and_sell_failed | 1 | None |
| wait_res_and_sell_failed | 1 | None |
| kell_crossback_exit | 1 | None |
| kell_base_n_break_entry | 1 | None |
| kell_wedge_pop_entry | 1 | None |
| kell_full | 1 | None |
| buffer_200d_1pct | 1 | None |
| buffer_200d_2pct | 1 | None |
| buffer_200d_3pct | 1 | None |
| trend_exit_two_closes | 1 | None |
| trend_exit_1pct_below | 1 | None |
| sell_all_in_correction | 1 | None |
| sell_all_weak_breadth | 1 | None |
| sell_all_correction_and_weak_breadth | 1 | None |
| shorts_in_correction | 1 | None |
| shorts_always | 1 | None |
| garch_position_size | 1 | None |
| ewma_position_size | 1 | None |
| garch_exposure | 1 | None |
| ewma_exposure | 1 | None |
| rebound_sleeve | 1 | None |
| rebound_sleeve_below_200d | 1 | None |
| rebound_sleeve_no_stop | 1 | None |

## SMA200 buffer divergence: v1.6 versus 1%

Contributions include entry and exit costs, size changes and ending marks on open positions. Subsequent entries describe the portfolio path; an individual replacement is not necessarily causal.

### 2021-12-04 → 2026-12-04

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = True, executed positions identical = True.

### 2014-01-02 → 2017-12-29

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = True, executed positions identical = True.

### 2018-01-02 → 2021-12-31

First differing order plan on 2018-10-12 (side, symbol, shares): v1.6 only [('BUY', 'B', 136)], 1% only [].

Ending equity difference: -606.63; total-return difference -6.07 percentage points. Differing positions: 250.

Two largest positive contributions: 24.8% of gross positive contributions. This describes concentration within this historical path.

Largest positive lot: MRNA entered 2021-06-21, +27.387 total-return pp.
Largest positive lot: AR entered 2021-01-07, +16.988 total-return pp.

First differing fills and subsequent positions (first 10; complete ledger in backtests/latest.json).

| Entry | Symbol | v1.6 shares | 1% shares | Difference in total return (pp) |
|---|---|---:|---:|---:|
| 2018-10-15 | B | 136 | 0 | +0.204 |
| 2018-10-17 | UNH | 0 | 5 | -0.130 |
| 2018-10-19 | ALM | 50 | 68 | -0.177 |
| 2018-11-08 | ABT | 0 | 17 | -0.348 |
| 2018-11-08 | ALM | 95 | 94 | +0.009 |
| 2018-11-08 | O | 25 | 33 | +0.027 |
| 2018-12-04 | AWR | 20 | 23 | -0.013 |
| 2018-12-04 | PFE | 0 | 31 | -0.424 |
| 2018-12-04 | TTD | 93 | 92 | +0.017 |
| 2019-02-13 | AVGO | 57 | 56 | +0.015 |

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = True, executed positions identical = True.

### 2022-01-03 → 2026-12-04

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = True, executed positions identical = True.


## Start-date sensitivity (paired with v1.6)

Each row compares a variant with v1.6 started on the same day with the same capital. Wins / ties / losses count ending equity; Δ columns show median [min, max] of the paired differences. The starts overlap, so the counts describe sensitivity to the start date, not a probability of future outperformance.

### 2014-01-02 → 2017-12-29

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 8 / 0 / 12 | -5.05 | -0.33 [-5.92, +5.56] | +0.50 [-5.97, +3.83] | -0.03 [-0.29, +0.28] |
| no_buy_above_30pct_36d | 6 / 0 / 14 | -8.87 | -1.18 [-8.87, +4.73] | +0.50 [-5.97, +3.83] | -0.02 [-0.47, +0.26] |
| sell_above_30pct_36d | 2 / 0 / 18 | -6.96 | -2.25 [-6.96, +4.11] | -0.23 [-8.70, +5.04] | -0.08 [-0.34, +0.25] |
| wait_under_resistance | 10 / 0 / 10 | -0.68 | +0.55 [-3.18, +5.76] | +2.87 [-3.36, +10.36] | +0.05 [-0.14, +0.31] |
| two_closes_above_resistance | 19 / 0 / 1 | +3.23 | +3.59 [-0.60, +7.92] | +0.29 [-6.06, +6.52] | +0.18 [-0.02, +0.38] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 11 / 0 / 9 | -0.29 | +0.85 [-1.68, +3.50] | +0.79 [-8.11, +7.67] | +0.02 [-0.11, +0.16] |
| wait_res_and_sell_failed | 18 / 0 / 2 | +3.96 | +3.21 [-1.65, +11.63] | +2.67 [-4.14, +8.69] | +0.15 [-0.10, +0.58] |
| kell_crossback_exit | 2 / 0 / 18 | -5.68 | -4.61 [-9.49, +0.68] | +1.04 [-2.05, +7.24] | -0.23 [-0.43, +0.06] |
| kell_base_n_break_entry | 0 / 0 / 20 | -16.58 | -13.29 [-20.19, -4.60] | +0.34 [-8.10, +8.88] | -0.67 [-1.17, -0.07] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -10.36 | -10.47 [-15.99, -3.92] | -0.27 [-5.69, +5.48] | -0.45 [-0.78, +0.08] |
| kell_full | 0 / 0 / 20 | -17.28 | -14.00 [-17.28, -10.14] | -6.28 [-9.14, -0.21] | -0.70 [-0.93, -0.48] |
| buffer_200d_1pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_2pct | 1 / 19 / 0 | +0.00 | +0.00 [+0.00, +0.03] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_3pct | 1 / 19 / 0 | +0.00 | +0.00 [+0.00, +0.03] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| trend_exit_two_closes | 8 / 0 / 12 | -0.79 | -0.49 [-3.63, +2.00] | +0.29 [-3.00, +4.81] | -0.01 [-0.17, +0.10] |
| trend_exit_1pct_below | 7 / 0 / 13 | -0.73 | -0.27 [-4.22, +2.99] | +0.00 [-1.06, +1.01] | -0.01 [-0.21, +0.16] |
| sell_all_in_correction | 2 / 0 / 18 | -2.71 | -3.40 [-6.78, +1.60] | -1.58 [-5.83, +4.94] | -0.08 [-0.30, +0.18] |
| sell_all_weak_breadth | 13 / 0 / 7 | -4.89 | +0.36 [-4.89, +2.71] | +0.99 [-0.47, +1.43] | +0.01 [-0.26, +0.12] |
| sell_all_correction_and_weak_breadth | 13 / 0 / 7 | -4.89 | +0.36 [-4.89, +2.71] | +0.99 [-0.47, +1.43] | +0.01 [-0.26, +0.12] |
| shorts_in_correction | 1 / 0 / 19 | -2.19 | -2.20 [-7.17, +1.69] | -5.98 [-9.69, -3.32] | -0.14 [-0.41, +0.05] |
| shorts_always | 0 / 0 / 20 | -7.59 | -6.69 [-8.68, -2.62] | -2.85 [-9.69, -0.91] | -0.45 [-0.55, -0.24] |
| garch_position_size | 2 / 0 / 18 | -5.62 | -2.87 [-6.25, +2.24] | +1.44 [-2.04, +8.70] | -0.05 [-0.25, +0.21] |
| ewma_position_size | 2 / 0 / 18 | -4.77 | -4.36 [-8.96, +1.48] | +1.55 [-3.65, +6.52] | -0.10 [-0.39, +0.19] |
| garch_exposure | 9 / 0 / 11 | -1.82 | -0.49 [-4.17, +4.59] | +0.29 [-5.08, +8.42] | -0.03 [-0.19, +0.23] |
| ewma_exposure | 2 / 0 / 18 | -4.33 | -2.46 [-5.16, +0.81] | -0.70 [-6.46, +2.72] | -0.15 [-0.28, +0.04] |
| rebound_sleeve | 13 / 0 / 7 | +3.16 | +1.77 [-4.49, +5.24] | -1.90 [-13.09, +6.17] | +0.10 [-0.22, +0.26] |
| rebound_sleeve_below_200d | 16 / 0 / 4 | +0.79 | +1.90 [-2.77, +6.16] | -0.92 [-9.88, +5.78] | +0.07 [-0.17, +0.26] |
| rebound_sleeve_no_stop | 13 / 0 / 7 | -1.22 | +1.32 [-2.77, +5.65] | +0.20 [-6.25, +6.09] | +0.05 [-0.21, +0.29] |

### 2018-01-02 → 2021-12-31

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 18 / 0 / 2 | +3.52 | +6.52 [-2.73, +15.33] | -0.38 [-4.60, +9.30] | +0.15 [-0.07, +0.40] |
| no_buy_above_30pct_36d | 5 / 0 / 15 | -1.72 | -2.29 [-8.38, +9.38] | +1.20 [-5.64, +7.88] | -0.04 [-0.22, +0.31] |
| sell_above_30pct_36d | 18 / 0 / 2 | -1.19 | +3.10 [-4.02, +12.80] | +1.76 [-0.29, +9.09] | +0.24 [+0.01, +0.53] |
| wait_under_resistance | 10 / 0 / 10 | -1.17 | -0.29 [-8.68, +9.93] | -1.79 [-8.54, +1.53] | -0.00 [-0.25, +0.26] |
| two_closes_above_resistance | 5 / 0 / 15 | -6.73 | -5.15 [-12.73, +10.89] | -0.74 [-4.39, +8.15] | -0.14 [-0.37, +0.29] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 2 / 0 / 18 | -0.61 | -3.93 [-11.40, +5.55] | +0.35 [-4.51, +7.24] | -0.12 [-0.33, +0.19] |
| wait_res_and_sell_failed | 4 / 0 / 16 | -1.43 | -4.34 [-10.26, +8.35] | -3.76 [-9.01, +3.10] | -0.12 [-0.30, +0.27] |
| kell_crossback_exit | 12 / 0 / 8 | -2.70 | +0.89 [-6.17, +13.35] | -4.30 [-9.83, +5.25] | +0.02 [-0.17, +0.38] |
| kell_base_n_break_entry | 0 / 0 / 20 | -17.77 | -21.10 [-29.51, -9.86] | +7.26 [+4.55, +15.43] | -0.43 [-0.77, -0.05] |
| kell_wedge_pop_entry | 2 / 0 / 18 | -15.53 | -10.22 [-16.58, +3.50] | +6.02 [+3.00, +15.01] | +0.03 [-0.30, +0.47] |
| kell_full | 0 / 0 / 20 | -16.62 | -16.22 [-26.15, -5.28] | +1.36 [-1.56, +10.86] | -0.35 [-0.70, +0.01] |
| buffer_200d_1pct | 12 / 0 / 8 | -0.68 | +0.46 [-10.72, +12.92] | +0.08 [-6.67, +9.12] | +0.01 [-0.33, +0.41] |
| buffer_200d_2pct | 12 / 0 / 8 | -0.68 | +0.46 [-10.72, +12.92] | +0.08 [-6.67, +9.12] | +0.01 [-0.33, +0.41] |
| buffer_200d_3pct | 12 / 0 / 8 | -0.68 | +0.46 [-10.72, +12.92] | +0.08 [-5.39, +9.12] | +0.01 [-0.33, +0.41] |
| trend_exit_two_closes | 8 / 0 / 12 | -1.54 | -2.07 [-11.21, +7.33] | +0.83 [-6.36, +8.87] | -0.06 [-0.34, +0.25] |
| trend_exit_1pct_below | 1 / 16 / 3 | +0.00 | +0.00 [-10.12, +4.78] | +0.00 [-8.74, +6.01] | +0.00 [-0.29, +0.15] |
| sell_all_in_correction | 9 / 0 / 11 | +1.16 | -0.11 [-12.23, +16.32] | -0.62 [-5.19, +8.13] | -0.00 [-0.34, +0.46] |
| sell_all_weak_breadth | 14 / 0 / 6 | -0.38 | +3.17 [-5.94, +14.41] | -0.16 [-5.89, +10.57] | +0.09 [-0.16, +0.45] |
| sell_all_correction_and_weak_breadth | 14 / 0 / 6 | -0.38 | +3.17 [-5.94, +14.41] | -0.16 [-5.89, +10.57] | +0.09 [-0.16, +0.45] |
| shorts_in_correction | 8 / 0 / 12 | +9.28 | -1.60 [-11.73, +9.44] | -3.26 [-6.95, +5.60] | -0.08 [-0.34, +0.26] |
| shorts_always | 0 / 0 / 20 | -21.24 | -19.97 [-24.39, -0.23] | -16.45 [-25.94, -8.63] | -0.67 [-0.81, -0.10] |
| garch_position_size | 0 / 0 / 20 | -15.98 | -16.62 [-22.46, -7.70] | +3.49 [+0.87, +11.61] | -0.32 [-0.44, -0.04] |
| ewma_position_size | 0 / 0 / 20 | -16.32 | -16.38 [-20.45, -7.52] | +1.01 [-5.29, +11.35] | -0.29 [-0.46, +0.03] |
| garch_exposure | 9 / 0 / 11 | -0.55 | -0.30 [-5.11, +9.45] | +4.14 [-3.46, +11.29] | +0.08 [-0.04, +0.39] |
| ewma_exposure | 3 / 0 / 17 | +0.84 | -3.62 [-12.41, +11.36] | +3.68 [-4.49, +10.82] | -0.01 [-0.28, +0.43] |
| rebound_sleeve | 13 / 0 / 7 | -0.69 | +2.05 [-10.09, +11.77] | -5.40 [-12.65, +1.54] | +0.03 [-0.33, +0.31] |
| rebound_sleeve_below_200d | 18 / 0 / 2 | +5.73 | +5.96 [-9.51, +11.39] | -6.07 [-19.37, -0.81] | +0.13 [-0.30, +0.30] |
| rebound_sleeve_no_stop | 12 / 0 / 8 | -0.61 | +1.83 [-8.20, +12.13] | -3.16 [-6.68, +3.59] | +0.02 [-0.25, +0.38] |

### 2022-01-03 → 2026-12-04

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 17 / 0 / 3 | +15.91 | +6.79 [-10.00, +16.98] | -1.42 [-8.03, +1.71] | +0.16 [-0.13, +0.37] |
| no_buy_above_30pct_36d | 13 / 0 / 7 | +5.79 | +6.19 [-13.30, +15.05] | +6.98 [-0.91, +10.32] | +0.14 [-0.25, +0.34] |
| sell_above_30pct_36d | 0 / 0 / 20 | -5.07 | -11.27 [-21.87, -0.57] | +8.29 [+1.36, +13.17] | -0.11 [-0.29, +0.25] |
| wait_under_resistance | 18 / 0 / 2 | +22.53 | +11.95 [-10.65, +22.53] | +0.13 [-10.42, +5.57] | +0.18 [-0.25, +0.41] |
| two_closes_above_resistance | 15 / 0 / 5 | +17.28 | +13.45 [-6.38, +20.25] | +4.56 [+0.62, +7.85] | +0.28 [-0.09, +0.42] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 17 / 0 / 3 | +12.53 | +6.74 [-14.01, +12.77] | +3.96 [-9.47, +9.18] | +0.23 [-0.23, +0.33] |
| wait_res_and_sell_failed | 8 / 0 / 12 | +5.33 | -3.78 [-12.30, +14.30] | +3.61 [-7.54, +8.80] | -0.16 [-0.27, +0.24] |
| kell_crossback_exit | 13 / 0 / 7 | +4.93 | +3.35 [-18.16, +7.08] | -0.69 [-11.39, +2.92] | +0.05 [-0.43, +0.15] |
| kell_base_n_break_entry | 0 / 0 / 20 | -22.10 | -30.41 [-45.10, -17.30] | +11.87 [+6.59, +14.91] | -0.80 [-1.15, -0.20] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -18.84 | -24.25 [-40.70, -17.44] | +12.87 [+6.14, +19.30] | -0.49 [-0.79, -0.33] |
| kell_full | 0 / 0 / 20 | -16.73 | -21.64 [-41.93, -16.73] | +2.30 [-4.49, +6.61] | -0.50 [-0.95, -0.42] |
| buffer_200d_1pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_2pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_3pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| trend_exit_two_closes | 5 / 0 / 15 | -6.14 | -2.09 [-11.94, +15.02] | +0.04 [-6.10, +7.98] | -0.02 [-0.26, +0.35] |
| trend_exit_1pct_below | 5 / 0 / 15 | -2.76 | -3.53 [-11.58, +7.55] | -0.05 [-6.38, +6.50] | -0.07 [-0.27, +0.20] |
| sell_all_in_correction | 16 / 0 / 4 | +3.86 | +16.23 [-10.70, +21.44] | +6.36 [-0.00, +9.73] | +0.39 [-0.11, +0.54] |
| sell_all_weak_breadth | 0 / 0 / 20 | -13.70 | -19.22 [-24.06, -9.11] | +0.27 [-6.54, +4.41] | -0.42 [-0.69, -0.22] |
| sell_all_correction_and_weak_breadth | 8 / 0 / 12 | +13.48 | -4.76 [-19.86, +15.21] | +0.54 [-7.59, +4.41] | -0.14 [-0.52, +0.42] |
| shorts_in_correction | 9 / 0 / 11 | +5.62 | -1.12 [-24.02, +7.50] | -2.50 [-8.52, +2.59] | -0.05 [-0.63, +0.12] |
| shorts_always | 1 / 0 / 19 | -4.36 | -10.77 [-30.52, +4.95] | +1.18 [-6.61, +8.76] | -0.28 [-0.80, +0.04] |
| garch_position_size | 0 / 0 / 20 | -5.27 | -12.36 [-28.97, -5.27] | +17.04 [+9.77, +20.86] | +0.11 [-0.25, +0.24] |
| ewma_position_size | 0 / 0 / 20 | -4.31 | -11.77 [-28.08, -4.31] | +14.27 [+7.97, +19.23] | +0.15 [-0.27, +0.29] |
| garch_exposure | 8 / 0 / 12 | +5.60 | -4.68 [-27.21, +11.64] | +4.24 [-3.89, +6.11] | -0.13 [-0.56, +0.14] |
| ewma_exposure | 14 / 0 / 6 | +5.84 | +8.72 [-16.70, +10.63] | -0.43 [-8.14, +6.32] | +0.21 [-0.33, +0.26] |
| rebound_sleeve | 13 / 0 / 7 | +10.44 | +4.92 [-13.29, +21.87] | +0.93 [-3.27, +9.21] | +0.16 [-0.16, +0.38] |
| rebound_sleeve_below_200d | 15 / 0 / 5 | +7.05 | +6.49 [-13.86, +22.95] | +3.92 [-7.30, +9.56] | +0.21 [-0.21, +0.62] |
| rebound_sleeve_no_stop | 6 / 0 / 14 | -0.37 | -2.32 [-18.82, +11.28] | +1.17 [-7.03, +7.66] | +0.00 [-0.33, +0.35] |


## Pairs trading (same-sector, Engle-Granger + Ornstein-Uhlenbeck)

Yearly formation on 504 sessions, entry |z|>2, exit |z|<0.5, stop |z|>4, dollar-neutral 5% legs, 0.1% per fill, 2% borrow. Passes only with a positive return and Sharpe ≥ 0.5 in every period.

| Method | Period | Pairs/year | CAGR | Sharpe | Max DD | Trades | Win rate | Corr. S&P |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pairs_static | 2014-01-01 → 2018-01-01 | 8,8,5 | -3.16 | -1.06 | -10.05 | 65 | 33.8 | -0.01 |
| pairs_static | 2018-01-01 → 2022-01-01 | 10,8,8,10 | -1.5 | -0.35 | -8.81 | 142 | 33.1 | 0.15 |
| pairs_static | 2022-01-01 → now | 10,7,10,7,4 | -0.27 | -0.03 | -8.09 | 156 | 39.7 | 0.15 |
| pairs_static | **fails** | | | | | | | |
| pairs_kalman | 2014-01-01 → 2018-01-01 | 8,8,5 | -0.29 | -0.05 | -8.36 | 173 | 46.8 | -0.03 |
| pairs_kalman | 2018-01-01 → 2022-01-01 | 10,8,8,10 | -1.16 | -0.35 | -6.62 | 303 | 45.2 | 0.07 |
| pairs_kalman | 2022-01-01 → now | 10,7,10,7,4 | -2.37 | -0.61 | -13.51 | 265 | 51.3 | -0.0 |
| pairs_kalman | **fails** | | | | | | | |

## Index ETF timing (SPY, QQQ, DAX, DIA, IWM; equal weight)

Rules against buy and hold from 20 paired starts per period. Costs 0.1% per position change, 2% a year borrow on shorts, cash earns nothing, no stops. Passes only with a positive median ΔCAGR and ΔSharpe in every period.

| Period | Rule | Beats buy & hold | Median CAGR | ΔCAGR median [min, max] | ΔSharpe median | ΔMax DD median |
|---|---|---|---:|---|---:|---:|
| 2014-01-02 → 2017-12-29 | buy_and_hold | — | 12.02% | — | — | — |
| 2014-01-02 → 2017-12-29 | codex_20d_5d_long_short | 0/20 | -16.50% | -29.29 [-30.42, -28.40] | -2.79 | -33.90 |
| 2014-01-02 → 2017-12-29 | codex_20d_5d_long_only | 0/20 | -4.48% | -17.25 [-18.19, -16.72] | -1.68 | -4.88 |
| 2014-01-02 → 2017-12-29 | trend_200d | 0/20 | 8.56% | -4.21 [-4.43, -4.02] | -0.09 | +3.46 |
| 2014-01-02 → 2017-12-29 | codex_intraday_account | 0/20 | -27.92% | -40.87 [-41.82, -39.96] | -7.28 | -54.33 |
| 2018-01-02 → 2021-12-31 | buy_and_hold | — | 14.54% | — | — | — |
| 2018-01-02 → 2021-12-31 | codex_20d_5d_long_short | 0/20 | -8.30% | -23.38 [-25.33, -21.24] | -1.15 | -4.97 |
| 2018-01-02 → 2021-12-31 | codex_20d_5d_long_only | 0/20 | 2.17% | -12.94 [-13.91, -11.46] | -0.48 | +24.82 |
| 2018-01-02 → 2021-12-31 | trend_200d | 0/20 | 7.85% | -6.99 [-7.12, -6.79] | -0.08 | +18.78 |
| 2018-01-02 → 2021-12-31 | codex_intraday_account | 0/20 | -25.59% | -40.58 [-42.15, -38.68] | -5.30 | -32.76 |
| 2022-01-03 → 2026-12-04 | buy_and_hold | — | 9.39% | — | — | — |
| 2022-01-03 → 2026-12-04 | codex_20d_5d_long_short | 0/20 | -9.54% | -21.29 [-26.58, -18.70] | -1.40 | -21.46 |
| 2022-01-03 → 2026-12-04 | codex_20d_5d_long_only | 0/20 | 1.35% | -10.75 [-14.12, -9.11] | -0.54 | +13.57 |
| 2022-01-03 → 2026-12-04 | trend_200d | 0/20 | 8.11% | -3.85 [-6.76, -2.95] | +0.02 | +12.48 |
| 2022-01-03 → 2026-12-04 | codex_intraday_account | 0/20 | -24.48% | -36.57 [-40.84, -33.76] | -5.01 | -50.88 |

Passes: codex_20d_5d_long_short no, codex_20d_5d_long_only no, trend_200d no, codex_intraday_account no


## Buy the oversold dip, sell the rebound

Signal: three red closes and at least 3 ATR under the 21-day EMA. Entry at the signal close, exit at the first close above the 10-day EMA or after 10 sessions; stop 8% (close) unless "no_stop"; 0.1% cost per side. Passes only with at least 30 trades and a positive mean and median excess over the S&P 500 in every period.

| Period | Variant | Trades | Win rate | Mean | Median | Mean vs S&P | Median vs S&P | Worst | 5th pct | Stops |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2014-01-02 → 2017-12-29 | all | 347 | 65% | +1.31% | +2.24% | +0.52% | +0.56% | -24.82% | -10.46% | 14% |
| 2014-01-02 → 2017-12-29 | above_sma200 | 56 | 73% | +1.77% | +2.41% | +0.87% | +1.42% | -9.22% | -8.57% | 7% |
| 2014-01-02 → 2017-12-29 | below_sma200 | 293 | 64% | +1.21% | +2.03% | +0.44% | +0.52% | -24.82% | -10.79% | 14% |
| 2014-01-02 → 2017-12-29 | all_no_stop | 330 | 66% | +1.21% | +2.17% | +0.37% | +0.63% | -33.26% | -11.39% | 0% |
| 2014-01-02 → 2017-12-29 | below_sma200_no_stop | 277 | 65% | +1.04% | +2.04% | +0.23% | +0.55% | -33.26% | -11.64% | 0% |
| 2014-01-02 → 2017-12-29 | at_weekly_sma200 | 8 | 62% | +1.10% | +0.71% | -0.15% | +0.59% | -3.95% | -3.95% | 0% |
| 2014-01-02 → 2017-12-29 | at_weekly_sma200_no_stop | 8 | 62% | +1.10% | +0.71% | -0.15% | +0.59% | -3.95% | -3.95% | 0% |
| 2018-01-02 → 2021-12-31 | all | 489 | 57% | +0.83% | +1.61% | +1.01% | +0.73% | -52.11% | -15.33% | 24% |
| 2018-01-02 → 2021-12-31 | above_sma200 | 80 | 69% | +1.94% | +3.16% | +1.38% | +1.67% | -19.00% | -13.37% | 15% |
| 2018-01-02 → 2021-12-31 | below_sma200 | 416 | 55% | +0.62% | +1.33% | +0.92% | +0.63% | -52.11% | -15.74% | 25% |
| 2018-01-02 → 2021-12-31 | all_no_stop | 451 | 60% | +0.37% | +2.18% | +0.96% | +1.04% | -59.26% | -23.28% | 0% |
| 2018-01-02 → 2021-12-31 | below_sma200_no_stop | 381 | 57% | -0.04% | +1.63% | +0.78% | +0.92% | -59.26% | -23.41% | 0% |
| 2018-01-02 → 2021-12-31 | at_weekly_sma200 | 62 | 60% | -0.82% | +1.43% | +0.20% | +0.29% | -21.38% | -16.16% | 23% |
| 2018-01-02 → 2021-12-31 | at_weekly_sma200_no_stop | 62 | 60% | -1.55% | +1.43% | +0.37% | +0.02% | -36.69% | -19.44% | 0% |
| 2022-01-03 → 2026-12-04 | all | 827 | 61% | +1.61% | +2.35% | +0.77% | +0.98% | -35.64% | -12.39% | 19% |
| 2022-01-03 → 2026-12-04 | above_sma200 | 71 | 55% | +0.68% | +1.01% | -0.39% | +0.12% | -13.90% | -8.83% | 11% |
| 2022-01-03 → 2026-12-04 | below_sma200 | 751 | 62% | +1.71% | +2.50% | +0.86% | +1.01% | -26.68% | -12.34% | 18% |
| 2022-01-03 → 2026-12-04 | all_no_stop | 785 | 64% | +2.03% | +2.59% | +1.06% | +1.13% | -31.48% | -13.40% | 0% |
| 2022-01-03 → 2026-12-04 | below_sma200_no_stop | 713 | 65% | +2.10% | +2.72% | +1.12% | +1.21% | -29.38% | -13.40% | 0% |
| 2022-01-03 → 2026-12-04 | at_weekly_sma200 | 132 | 61% | +1.35% | +2.09% | +0.65% | +0.87% | -12.47% | -10.68% | 16% |
| 2022-01-03 → 2026-12-04 | at_weekly_sma200_no_stop | 132 | 62% | +1.46% | +2.09% | +0.76% | +0.96% | -21.46% | -10.33% | 0% |

Passes: all yes, above_sma200 no, below_sma200 yes, all_no_stop yes, below_sma200_no_stop yes, at_weekly_sma200 no, at_weekly_sma200_no_stop no

NVDA in November 2026 under this rule (with the 8% stop): signal 2026-11-16 at 155.89 (-3.5 ATR) → stop on 2026-11-20, -19.76%

NVDA's 200-week average on 2026-12-04: 124.32.

## Thermometer "Panic · buy": buy the leader

Signal: the thermometer (market_pulse.py, rebuilt without Fear & Greed) closes under 20; one signal per episode (63 sessions apart). Bought at the next close; 0.1% per side. Leader: highest 21/200-day average ratio in the universe on the signal day; top5: the five highest. Today's universe, so stock baskets are flattered by survivorship.

Rebuilt thermometer on 2026-12-04: 39.7.

### First panic close

| Sessions | Signals | Leader mean / median | Top 5 mean / median | Universe mean | S&P 500 mean / median | Leader beats S&P | Leader worst |
|---:|---:|---|---|---:|---|---:|---:|
| 21 | 6 | +6.9% / +5.9% | +6.3% / +3.4% | +5.6% | +4.2% / +5.0% | 3/6 | -15.1% |
| 63 | 6 | +42.1% / +39.3% | +31.2% / +29.9% | +18.3% | +11.7% / +11.5% | 6/6 | +22.9% |
| 126 | 6 | +69.2% / +74.3% | +66.6% / +38.4% | +27.2% | +13.5% / +15.1% | 5/6 | -7.1% |
| 252 | 6 | +139.3% / +74.9% | +73.9% / +52.4% | +44.8% | +21.7% / +25.4% | 4/6 | -6.4% |

Signals: 2015-08-24 (heat 6.6, leader NFLX: 63 sessions +22.9%, S&P +11.5%); 2016-01-15 (heat 19.0, leader NVDA: 63 sessions +33.1%, S&P +11.4%); 2018-12-19 (heat 19.6, leader TTD: 63 sessions +67.9%, S&P +13.2%); 2020-03-09 (heat 8.0, leader TSLA: 63 sessions +45.5%, S&P +11.1%); 2022-03-07 (heat 14.7, leader DVN: 63 sessions +33.1%, S&P -0.4%); 2025-04-04 (heat 5.2, leader RHM: 63 sessions +50.0%, S&P +23.5%); 2026-11-20 (heat 15.8, leader MRNA: 63 sessions —, S&P —)

### First close back above 20

| Sessions | Signals | Leader mean / median | Top 5 mean / median | Universe mean | S&P 500 mean / median | Leader beats S&P | Leader worst |
|---:|---:|---|---|---:|---|---:|---:|
| 21 | 6 | +21.2% / +13.5% | +13.0% / +12.9% | +7.2% | +4.4% / +3.9% | 4/6 | -15.6% |
| 63 | 6 | +49.4% / +33.6% | +50.7% / +30.8% | +17.3% | +10.3% / +13.3% | 6/6 | +5.3% |
| 126 | 6 | +59.8% / +66.8% | +85.8% / +50.3% | +27.7% | +13.3% / +18.6% | 5/6 | -20.8% |
| 252 | 6 | +122.7% / +77.9% | +98.1% / +64.4% | +46.8% | +22.3% / +26.6% | 3/6 | -17.2% |

Signals: 2015-08-26 (heat 20.4, leader NFLX: 63 sessions +5.3%, S&P +4.9%); 2016-01-22 (heat 25.3, leader NVDA: 63 sessions +28.5%, S&P +11.0%); 2019-01-02 (heat 22.0, leader TTD: 63 sessions +80.4%, S&P +17.4%); 2020-04-14 (heat 26.6, leader MRNA: 63 sessions +114.9%, S&P +15.7%); 2022-03-09 (heat 21.2, leader DVN: 63 sessions +30.4%, S&P -5.9%); 2025-04-09 (heat 20.0, leader RHM: 63 sessions +36.7%, S&P +18.8%); 2026-11-23 (heat 29.7, leader MRNA: 63 sessions —, S&P —)

### S&P 500 leaders, point in time

Members on the signal day from the fja05680/sp500 history (including companies that later left the index); leader = highest 21/200-day average ratio among members with 200 sessions of prices. Members without Yahoo prices (mostly delisted later) are counted and left out, so a little survivorship remains.

#### First panic close

| Sessions | Signals | Leader mean / median | Top 5 mean | Top 10 mean | All members mean | S&P 500 mean | Leader beats S&P | Leader worst |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 21 | 6 | +9.2% / +2.0% | +7.2% | +5.5% | +3.7% | +4.2% | 3/6 | -0.5% |
| 63 | 6 | +35.8% / +33.1% | +21.1% | +16.7% | +12.1% | +11.7% | 5/6 | +3.7% |
| 126 | 6 | +55.9% / +50.4% | +20.8% | +16.1% | +12.8% | +13.5% | 4/6 | -7.1% |
| 252 | 6 | +75.0% / +44.9% | +31.6% | +27.3% | +26.0% | +21.7% | 4/6 | -6.4% |

Signals: 2015-08-24 (367/500 members priced; leader NFLX, 63 sessions +22.9%; top 5 NFLX, AMZN, UAA, EXPE, REGN); 2016-01-15 (372/504 members priced; leader NVDA, 63 sessions +33.1%; top 5 NVDA, HRL, FSLR, AMZN, TSN); 2018-12-19 (416/505 members priced; leader MKC, 63 sessions +3.7%; top 5 MKC, CHD, LLY, AAP, TRIP); 2020-03-09 (434/505 members priced; leader NVDA, 63 sessions +38.4%; top 5 NVDA, AMD, REGN, DVA, LRCX); 2022-03-07 (456/505 members priced; leader DVN, 63 sessions +33.1%; top 5 DVN, APA, OXY, HAL, COP); 2025-04-04 (483/503 members priced; leader PLTR, 63 sessions +83.5%; top 5 PLTR, TPR, GILD, EQT, VRSN); 2026-11-20 (496/503 members priced; leader MRNA, 63 sessions —; top 5 MRNA, CRL, VEEV, RVTY, CRWD)

#### First close back above 20

| Sessions | Signals | Leader mean / median | Top 5 mean | Top 10 mean | All members mean | S&P 500 mean | Leader beats S&P | Leader worst |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 21 | 6 | +7.8% / +7.9% | +5.7% | +5.0% | +4.8% | +4.4% | 3/6 | -15.6% |
| 63 | 6 | +28.1% / +25.9% | +15.3% | +12.7% | +11.6% | +10.3% | 5/6 | +5.3% |
| 126 | 6 | +38.0% / +19.0% | +18.2% | +12.7% | +14.1% | +13.3% | 3/6 | -20.8% |
| 252 | 6 | +52.0% / +3.5% | +27.6% | +17.5% | +28.3% | +22.3% | 2/6 | -17.2% |

Signals: 2015-08-26 (367/500 members priced; leader NFLX, 63 sessions +5.3%; top 5 NFLX, AMZN, UAA, EXPE, MLM); 2016-01-22 (373/505 members priced; leader NVDA, 63 sessions +28.5%; top 5 NVDA, HRL, FSLR, EXR, AMZN); 2019-01-02 (417/505 members priced; leader CHD, 63 sessions +13.2%; top 5 CHD, MKC, AZO, LLY, MRK); 2020-04-14 (436/505 members priced; leader REGN, 63 sessions +23.4%; top 5 REGN, KR, NVDA, NEM, AMD); 2022-03-09 (456/505 members priced; leader DVN, 63 sessions +30.4%; top 5 DVN, OXY, APA, HAL, CF); 2025-04-09 (483/503 members priced; leader PLTR, 63 sessions +68.0%; top 5 PLTR, TPR, GILD, EQT, VRSN); 2026-11-23 (496/503 members priced; leader MRNA, 63 sessions —; top 5 MRNA, CRL, VEEV, RVTY, CRWD)

#### Ten largest S&P 500 members by market cap, cap-weighted (first panic close)

Market cap = close x Yahoo shares outstanding on the day; looked up for the 40 most traded members. This is the rule of the index-leaders paper account (index_leaders.py).

| Sessions | Signals | Top 10 by weight mean / median | S&P 500 mean / median | Beats S&P | Worst |
|---:|---:|---|---|---:|---:|
| 21 | 5 | +5.4% / +4.9% | +4.4% / +6.7% | 3/5 | -1.9% |
| 63 | 5 | +13.7% / +15.5% | +11.7% / +11.4% | 3/5 | -5.7% |
| 126 | 5 | +22.2% / +20.7% | +15.4% / +15.4% | 3/5 | -7.2% |
| 252 | 5 | +30.3% / +39.2% | +22.8% / +30.3% | 4/5 | -15.9% |

Signals: 2016-01-15 (AAPL 15%, GOOGL 14%, GOOG 13%, MSFT 11%, XOM 9%…; 63 sessions +10.4% vs S&P +11.4%; no shares for BKNG); 2018-12-19 (MSFT 15%, AAPL 14%, AMZN 13%, GOOGL 13%, GOOG 13%…; 63 sessions +15.5% vs S&P +13.2%); 2020-03-09 (AAPL 17%, MSFT 17%, AMZN 13%, GOOGL 12%, GOOG 12%…; 63 sessions +16.1% vs S&P +11.1%); 2022-03-07 (AAPL 21%, MSFT 17%, GOOG 13%, GOOGL 13%, AMZN 11%…; 63 sessions -5.7% vs S&P -0.4%); 2025-04-04 (AAPL 17%, MSFT 16%, NVDA 14%, AMZN 11%, GOOG 11%…; 63 sessions +32.5% vs S&P +23.5%); 2026-11-20 (AAPL 19%, MSFT 14%, GOOGL 12%, GOOG 12%, NVDA 12%…; 63 sessions — vs S&P —)

#### Exit rules for the same buy (ten largest by weight)

hold_63 sells after 63 sessions; euphoria at the close after the first thermometer close at or above 80 (however long); euphoria_after_63 likewise, after at least 63 sessions; euphoria_or_252 the euphoria exit within at most 252 sessions (the paper account's rule). Open = no euphoria yet, marked at the last close.

euphoria_stop_basket_10/15 and euphoria_stop_spx_10 add a stop to euphoria_or_252: sold at the close after the basket (or the S&P 500) closes 10%/15% under its value at the buy.

| Exit | Signals | Still open | Stopped | Median sessions held | Mean / median return | S&P 500 same span | Beats S&P | Worst |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| hold_63 | 6 | 1 | 0 | 63 | +11.0% / +12.9% | +10.1% | 3/6 | -5.7% |
| euphoria | 6 | 1 | 0 | 60 | +10.7% / +12.5% | +9.7% | 3/6 | -11.1% |
| euphoria_after_63 | 6 | 1 | 0 | 66 | +11.8% / +14.1% | +10.7% | 3/6 | -11.1% |
| euphoria_or_252 | 6 | 1 | 0 | 60 | +10.7% / +12.5% | +9.7% | 3/6 | -11.1% |
| euphoria_stop_basket_10 | 6 | 1 | 2 | 50 | +6.8% / +3.3% | +6.2% | 3/6 | -7.7% |
| euphoria_stop_basket_15 | 6 | 1 | 2 | 55 | +4.5% / +3.3% | +3.5% | 3/6 | -15.6% |
| euphoria_stop_spx_10 | 6 | 1 | 2 | 55 | +5.5% / +3.3% | +5.0% | 3/6 | -15.6% |

Per signal (euphoria): 2016-01-15 → 2016-04-04 (52 sessions): +8.9% vs S&P +9.8%; 2018-12-19 → 2019-03-22 (62 sessions): +16.0% vs S&P +13.5%; 2020-03-09 → 2020-07-23 (94 sessions): +23.0% vs S&P +12.3%; 2022-03-07 → 2023-02-03 (229 sessions): -11.1% vs S&P -0.8%; 2025-04-04 → 2025-07-01 (58 sessions): +29.8% vs S&P +22.4%; 2026-11-20 → 2026-12-04 (8 sessions, open): -2.4% vs S&P +0.8%

Per signal (euphoria_stop_basket_15): 2016-01-15 → 2016-04-04 (52 sessions): +8.9% vs S&P +9.8%; 2018-12-19 → 2019-03-22 (62 sessions): +16.0% vs S&P +13.5%; 2020-03-09 → 2020-03-24 (10 sessions, stopped): -9.6% vs S&P -15.1%; 2022-03-07 → 2022-06-14 (68 sessions, stopped): -15.6% vs S&P -10.4%; 2025-04-04 → 2025-07-01 (58 sessions): +29.8% vs S&P +22.4%; 2026-11-20 → 2026-12-04 (8 sessions, open): -2.4% vs S&P +0.8%

Per signal (euphoria_stop_spx_10): 2016-01-15 → 2016-04-04 (52 sessions): +8.9% vs S&P +9.8%; 2018-12-19 → 2019-03-22 (62 sessions): +16.0% vs S&P +13.5%; 2020-03-09 → 2020-03-13 (3 sessions, stopped): -3.6% vs S&P -5.9%; 2022-03-07 → 2022-06-14 (68 sessions, stopped): -15.6% vs S&P -10.4%; 2025-04-04 → 2025-07-01 (58 sessions): +29.8% vs S&P +22.4%; 2026-11-20 → 2026-12-04 (8 sessions, open): -2.4% vs S&P +0.8%

#### Buy only at a later close still in panic (the paper account's rule since 23 Nov 2026)

Same ten largest by weight, bought at the first close after the signal with the thermometer still under 20 (the close value stands in for the intraday check 20 minutes earlier); episodes without such a close within 63 sessions buy nothing. Skipped: 2026-11-20.

| Exit | Signals | Mean / median return | S&P 500 same span | Beats S&P | Worst |
|---|---:|---|---:|---:|---:|
| hold_63 | 5 | +13.7% / +15.5% | +12.0% | 3/5 | -5.7% |
| euphoria_or_252 | 5 | +13.3% / +16.0% | +11.4% | 3/5 | -11.1% |

Per signal (euphoria_or_252): bought 2016-01-15 → 2016-04-04: +8.9% vs S&P +9.8%; bought 2018-12-19 → 2019-03-22: +16.0% vs S&P +13.5%; bought 2020-03-09 → 2020-07-23: +23.0% vs S&P +12.3%; bought 2022-03-07 → 2023-02-03: -11.1% vs S&P -0.8%; bought 2025-04-04 → 2025-07-01: +29.8% vs S&P +22.4%
