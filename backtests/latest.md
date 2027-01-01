# Backtest of the technical rules · 2021-12-31 → 2026-12-31

Technical rules on current members. Historical membership and full label history are unavailable. Survivorship bias may affect strategies differently. Decision on close t, fill at close t+1, 0.10% per fill. Historical technical simulation uses local quote units and excludes FX. Compare variants within this simulation.

## 1 · After a close far above the 36-day average

| Distance to 36-day avg | days | stocks | 21-day mean | 63-day mean | 63-day vs S&P | P(−10% within 21 d) | P(63 d < 0) |
|---|---|---|---|---|---|---|---|
| -100..0% | 168532 | 304 | 1.47% | 4.76% | 1.4% | 27.16% | 45.75% |
| 0..10% | 138191 | 304 | 0.76% | 2.4% | -0.31% | 22.21% | 48.34% |
| 10..20% | 27962 | 301 | 1.17% | 4.51% | 1.87% | 31.25% | 49.42% |
| 20..30% | 6291 | 221 | 3.99% | 9.85% | 6.96% | 38.9% | 50.04% |
| 30..+% | 4129 | 140 | 7.46% | 20.62% | 18.05% | 51.05% | 47.98% |

## 2 · Breakouts above the prior 60-session high (in an uptrend) · failure rate 35.49%

| Case | days | 5-day mean | 21-day mean | 63-day mean | 63-day vs S&P |
|---|---|---|---|---|---|
| all_uptrend_days | 133264 | 0.28% | 1.21% | 4.03% | 1.12% |
| breakout_day | 8230 | 0.17% | 1.19% | 3.71% | 0.83% |
| breakout_failed | 2921 | -4.28% | -5.17% | -2.3% | -4.23% |
| breakout_held | 5309 | 2.62% | 4.7% | 7.02% | 3.61% |
| confirmed_second_close | 5932 | 0.09% | 1.19% | 3.96% | 1.03% |
| just_under_resistance | 36072 | 0.14% | 0.54% | 2.28% | -0.67% |

"breakout_failed" and "breakout_held" use the next 10 sessions to sort the cases, so they are not tradable signals; they show how much a failure costs.

## 3 · Portfolio simulation (10,000, max 8 positions)

| Variant | CAGR | max drawdown | Sharpe | trades | win rate | avg trade | avg days |
|---|---|---|---|---|---|---|---|
| base_v1_6 | 35.06% | -35.06% | 1.1 | 366 | 28.96% | 5.51% | 21.8 |
| base_v1_5 | 35.13% | -31.51% | 1.09 | 331 | 28.1% | 6.98% | 24.3 |
| no_buy_above_30pct_36d | 30.69% | -27.46% | 1.04 | 327 | 27.22% | 5.14% | 24.5 |
| sell_above_30pct_36d | 17.74% | -22.91% | 0.84 | 475 | 36.84% | 2.01% | 16.8 |
| wait_under_resistance | 27.61% | -34.29% | 0.92 | 342 | 28.07% | 4.27% | 23.7 |
| two_closes_above_resistance | 38.16% | -33.46% | 1.12 | 337 | 28.19% | 5.67% | 23.8 |
| sell_failed_breakout | 35.06% | -35.06% | 1.1 | 366 | 28.96% | 5.51% | 21.8 |
| two_closes_and_sell_failed | 50.01% | -29.59% | 1.36 | 353 | 28.33% | 6.52% | 22.7 |
| wait_res_and_sell_failed | 42.31% | -29.1% | 1.29 | 359 | 28.13% | 5.74% | 22.2 |
| kell_crossback_exit | 38.46% | -35.39% | 1.14 | 669 | 33.63% | 2.72% | 11.7 |
| kell_base_n_break_entry | 2.26% | -21.64% | 0.23 | 253 | 27.67% | 0.06% | 31.4 |
| kell_wedge_pop_entry | 12.32% | -23.07% | 0.7 | 272 | 26.47% | 2.3% | 26.5 |
| kell_full | 9.93% | -24.75% | 0.57 | 603 | 33.17% | 0.91% | 12.6 |
| buffer_200d_1pct | 35.06% | -35.06% | 1.1 | 366 | 28.96% | 5.51% | 21.8 |
| buffer_200d_2pct | 35.06% | -35.06% | 1.1 | 366 | 28.96% | 5.51% | 21.8 |
| buffer_200d_3pct | 35.06% | -35.06% | 1.1 | 366 | 28.96% | 5.51% | 21.8 |
| trend_exit_two_closes | 30.97% | -31.24% | 0.98 | 358 | 27.93% | 4.9% | 22.4 |
| trend_exit_1pct_below | 30.97% | -31.24% | 0.98 | 358 | 27.93% | 4.9% | 22.4 |
| sell_all_in_correction | 28.06% | -32.45% | 0.95 | 417 | 34.05% | 4.0% | 17.9 |
| sell_all_weak_breadth | 32.5% | -32.18% | 1.05 | 474 | 35.23% | 4.06% | 15.9 |
| sell_all_correction_and_weak_breadth | 27.08% | -32.69% | 0.91 | 401 | 29.93% | 3.78% | 18.9 |
| shorts_in_correction | 41.53% | -33.98% | 1.15 | 517 | 30.95% | 3.56% | 17.8 |
| shorts_always | 25.08% | -41.22% | 0.8 | 698 | 30.23% | 1.9% | 18.6 |
| garch_position_size | 13.38% | -19.29% | 0.81 | 367 | 28.07% | 4.34% | 21.8 |
| ewma_position_size | 11.89% | -18.7% | 0.76 | 357 | 28.29% | 4.27% | 22.4 |
| garch_exposure | 36.11% | -30.21% | 1.12 | 349 | 28.37% | 5.7% | 22.9 |
| ewma_exposure | 29.57% | -33.42% | 0.95 | 373 | 25.47% | 4.31% | 21.4 |
| rebound_sleeve | 30.3% | -37.3% | 1.02 | 667 | 40.48% | 2.9% | 15.0 |
| rebound_sleeve_below_200d | 31.2% | -35.19% | 1.03 | 677 | 42.69% | 2.78% | 15.0 |
| rebound_sleeve_no_stop | 21.28% | -32.44% | 0.79 | 636 | 40.09% | 1.74% | 16.0 |

S&P 500 buy and hold: CAGR 8.8%, max drawdown -25.43%.

## 4 · Separate periods (same variants)

Members enter a period once they have 200 days of prices, so early periods hold fewer stocks.

### 2014-01-02 → 2017-12-29 · 235 stocks · S&P CAGR 9.94%, max drawdown -14.16%

Breakout failure rate 24.0% · 63-day mean: uptrend days 4.05%, just under resistance 3.89%, failed breakouts -0.84% · more than 30% above the 36-day average: n=505, 63-day 12.02%, P(−10% in 21 d) 43.76%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 22.79% | -19.13% | 1.29 | 194 |
| base_v1_5 | 13.19% | -16.21% | 0.78 | 214 |
| no_buy_above_30pct_36d | 14.3% | -17.37% | 0.86 | 205 |
| sell_above_30pct_36d | 18.46% | -16.3% | 1.11 | 215 |
| wait_under_resistance | 21.11% | -12.63% | 1.15 | 187 |
| two_closes_above_resistance | 15.86% | -16.34% | 0.91 | 207 |
| sell_failed_breakout | 22.79% | -19.13% | 1.29 | 194 |
| two_closes_and_sell_failed | 15.64% | -17.03% | 0.9 | 211 |
| wait_res_and_sell_failed | 20.09% | -11.97% | 1.13 | 187 |
| kell_crossback_exit | 7.05% | -21.24% | 0.47 | 572 |
| kell_base_n_break_entry | 4.28% | -13.03% | 0.4 | 147 |
| kell_wedge_pop_entry | 7.16% | -20.54% | 0.64 | 170 |
| kell_full | 4.62% | -14.78% | 0.4 | 471 |
| buffer_200d_1pct | 22.79% | -19.13% | 1.29 | 194 |
| buffer_200d_2pct | 22.79% | -19.13% | 1.29 | 194 |
| buffer_200d_3pct | 22.79% | -19.13% | 1.29 | 194 |
| trend_exit_two_closes | 16.45% | -16.46% | 0.94 | 212 |
| trend_exit_1pct_below | 19.23% | -19.13% | 1.09 | 198 |
| sell_all_in_correction | 21.99% | -14.28% | 1.21 | 263 |
| sell_all_weak_breadth | 27.06% | -15.51% | 1.47 | 196 |
| sell_all_correction_and_weak_breadth | 27.06% | -15.51% | 1.47 | 196 |
| shorts_in_correction | 14.76% | -18.36% | 0.84 | 285 |
| shorts_always | 5.75% | -23.19% | 0.37 | 427 |
| garch_position_size | 20.84% | -13.1% | 1.3 | 193 |
| ewma_position_size | 14.86% | -12.23% | 1.03 | 198 |
| garch_exposure | 15.67% | -15.33% | 0.89 | 215 |
| ewma_exposure | 23.99% | -15.41% | 1.33 | 198 |
| rebound_sleeve | 19.45% | -21.24% | 1.09 | 378 |
| rebound_sleeve_below_200d | 17.34% | -21.74% | 0.97 | 355 |
| rebound_sleeve_no_stop | 18.01% | -23.53% | 1.0 | 356 |

### 2018-01-02 → 2021-12-31 · 272 stocks · S&P CAGR 15.33%, max drawdown -33.92%

Breakout failure rate 31.78% · 63-day mean: uptrend days 4.5%, just under resistance 2.54%, failed breakouts -0.69% · more than 30% above the 36-day average: n=2024, 63-day 16.25%, P(−10% in 21 d) 48.81%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 19.79% | -29.94% | 0.81 | 272 |
| base_v1_5 | 25.26% | -26.34% | 0.96 | 261 |
| no_buy_above_30pct_36d | 26.27% | -26.04% | 1.0 | 256 |
| sell_above_30pct_36d | 25.13% | -29.87% | 1.05 | 296 |
| wait_under_resistance | 22.48% | -22.54% | 0.92 | 259 |
| two_closes_above_resistance | 23.78% | -23.36% | 0.93 | 265 |
| sell_failed_breakout | 19.79% | -29.94% | 0.81 | 272 |
| two_closes_and_sell_failed | 19.9% | -25.62% | 0.82 | 259 |
| wait_res_and_sell_failed | 14.11% | -27.02% | 0.66 | 291 |
| kell_crossback_exit | 20.66% | -30.87% | 0.87 | 592 |
| kell_base_n_break_entry | 7.3% | -18.19% | 0.52 | 194 |
| kell_wedge_pop_entry | 15.62% | -24.21% | 0.9 | 207 |
| kell_full | 7.09% | -34.31% | 0.45 | 516 |
| buffer_200d_1pct | 19.79% | -29.94% | 0.81 | 272 |
| buffer_200d_2pct | 19.16% | -31.91% | 0.8 | 282 |
| buffer_200d_3pct | 19.16% | -31.91% | 0.8 | 282 |
| trend_exit_two_closes | 25.61% | -28.4% | 0.95 | 273 |
| trend_exit_1pct_below | 19.79% | -29.94% | 0.81 | 272 |
| sell_all_in_correction | 30.3% | -21.12% | 1.14 | 325 |
| sell_all_weak_breadth | 22.09% | -32.6% | 0.89 | 277 |
| sell_all_correction_and_weak_breadth | 22.09% | -32.6% | 0.89 | 277 |
| shorts_in_correction | 22.0% | -40.89% | 0.82 | 357 |
| shorts_always | -0.96% | -52.28% | 0.12 | 518 |
| garch_position_size | 10.97% | -21.73% | 0.69 | 260 |
| ewma_position_size | 11.2% | -19.15% | 0.7 | 273 |
| garch_exposure | 29.98% | -21.57% | 1.22 | 260 |
| ewma_exposure | 17.56% | -24.01% | 0.8 | 263 |
| rebound_sleeve | 27.08% | -35.73% | 1.0 | 456 |
| rebound_sleeve_below_200d | 27.04% | -38.99% | 0.99 | 461 |
| rebound_sleeve_no_stop | 24.07% | -39.73% | 0.9 | 430 |

### 2022-01-03 → 2026-12-31 · 304 stocks · S&P CAGR 8.68%, max drawdown -25.43%

Breakout failure rate 35.47% · 63-day mean: uptrend days 4.03%, just under resistance 2.29%, failed breakouts -2.31% · more than 30% above the 36-day average: n=4129, 63-day 20.62%, P(−10% in 21 d) 51.05%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 33.43% | -28.24% | 1.07 | 363 |
| base_v1_5 | 35.91% | -33.09% | 1.1 | 341 |
| no_buy_above_30pct_36d | 37.59% | -29.31% | 1.19 | 340 |
| sell_above_30pct_36d | 17.2% | -26.07% | 0.82 | 474 |
| wait_under_resistance | 32.63% | -30.88% | 1.06 | 345 |
| two_closes_above_resistance | 44.38% | -31.72% | 1.26 | 343 |
| sell_failed_breakout | 33.43% | -28.24% | 1.07 | 363 |
| two_closes_and_sell_failed | 36.73% | -33.13% | 1.1 | 354 |
| wait_res_and_sell_failed | 34.63% | -34.94% | 1.1 | 369 |
| kell_crossback_exit | 26.11% | -30.57% | 0.86 | 669 |
| kell_base_n_break_entry | 2.27% | -21.64% | 0.23 | 253 |
| kell_wedge_pop_entry | 12.34% | -23.07% | 0.7 | 272 |
| kell_full | 9.95% | -24.75% | 0.57 | 603 |
| buffer_200d_1pct | 33.43% | -28.24% | 1.07 | 363 |
| buffer_200d_2pct | 33.43% | -28.24% | 1.07 | 363 |
| buffer_200d_3pct | 33.43% | -28.24% | 1.07 | 363 |
| trend_exit_two_closes | 36.66% | -33.47% | 1.11 | 348 |
| trend_exit_1pct_below | 36.66% | -33.47% | 1.11 | 348 |
| sell_all_in_correction | 30.2% | -29.68% | 1.01 | 417 |
| sell_all_weak_breadth | 25.76% | -31.77% | 0.91 | 473 |
| sell_all_correction_and_weak_breadth | 33.5% | -27.48% | 1.03 | 401 |
| shorts_in_correction | 10.56% | -44.38% | 0.47 | 536 |
| shorts_always | 36.45% | -40.36% | 1.03 | 676 |
| garch_position_size | 13.66% | -19.0% | 0.82 | 364 |
| ewma_position_size | 13.21% | -19.91% | 0.81 | 354 |
| garch_exposure | 24.26% | -39.27% | 0.85 | 354 |
| ewma_exposure | 38.58% | -30.4% | 1.17 | 353 |
| rebound_sleeve | 23.75% | -31.67% | 0.86 | 649 |
| rebound_sleeve_below_200d | 49.83% | -26.55% | 1.45 | 661 |
| rebound_sleeve_no_stop | 32.22% | -28.49% | 1.07 | 617 |

### Robustness: windows in which a variant beat base_v1_6 (the current rules)

| Variant | CAGR | max drawdown (less deep) | Sharpe |
|---|---|---|---|
| no_buy_above_30pct_36d | 2/3 | 2/3 | 2/3 |
| sell_above_30pct_36d | 1/3 | 3/3 | 1/3 |
| wait_under_resistance | 1/3 | 2/3 | 1/3 |
| two_closes_above_resistance | 2/3 | 2/3 | 2/3 |
| sell_failed_breakout | 0/3 | 0/3 | 0/3 |
| two_closes_and_sell_failed | 2/3 | 2/3 | 2/3 |
| wait_res_and_sell_failed | 1/3 | 2/3 | 1/3 |
| kell_crossback_exit | 1/3 | 0/3 | 1/3 |
| kell_base_n_break_entry | 0/3 | 3/3 | 0/3 |
| kell_wedge_pop_entry | 0/3 | 2/3 | 1/3 |
| kell_full | 0/3 | 2/3 | 0/3 |
| buffer_200d_1pct | 0/3 | 0/3 | 0/3 |
| buffer_200d_2pct | 0/3 | 0/3 | 0/3 |
| buffer_200d_3pct | 0/3 | 0/3 | 0/3 |
| trend_exit_two_closes | 2/3 | 2/3 | 2/3 |
| trend_exit_1pct_below | 1/3 | 0/3 | 1/3 |
| sell_all_in_correction | 1/3 | 2/3 | 1/3 |
| sell_all_weak_breadth | 2/3 | 1/3 | 2/3 |
| sell_all_correction_and_weak_breadth | 3/3 | 2/3 | 2/3 |
| shorts_in_correction | 1/3 | 1/3 | 1/3 |
| shorts_always | 1/3 | 0/3 | 0/3 |
| garch_position_size | 0/3 | 3/3 | 1/3 |
| ewma_position_size | 0/3 | 3/3 | 0/3 |
| garch_exposure | 1/3 | 2/3 | 1/3 |
| ewma_exposure | 2/3 | 2/3 | 2/3 |
| rebound_sleeve | 1/3 | 0/3 | 1/3 |
| rebound_sleeve_below_200d | 2/3 | 1/3 | 2/3 |
| rebound_sleeve_no_stop | 1/3 | 0/3 | 1/3 |

Symbols: 304 · generated 2027-01-01T13:42+00:00 · price data 49ad159fe3dc266b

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

### 2021-12-31 → 2026-12-31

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

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = False, executed positions identical = False.
buffer_200d_3pct vs 1%: order plans identical = False, executed positions identical = False.

### 2022-01-03 → 2026-12-31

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
| base_v1_5 | 12 / 0 / 8 | -9.60 | +0.44 [-9.60, +7.66] | +0.00 [-3.02, +3.64] | +0.01 [-0.50, +0.37] |
| no_buy_above_30pct_36d | 9 / 0 / 11 | -8.49 | -1.02 [-9.91, +4.83] | +0.04 [-2.64, +3.67] | -0.04 [-0.48, +0.21] |
| sell_above_30pct_36d | 7 / 0 / 13 | -4.33 | -2.31 [-13.36, +5.82] | -1.85 [-9.15, +2.82] | -0.11 [-0.61, +0.33] |
| wait_under_resistance | 14 / 0 / 6 | -1.68 | +3.69 [-3.30, +9.54] | +2.09 [-2.50, +6.50] | +0.17 [-0.15, +0.48] |
| two_closes_above_resistance | 14 / 0 / 6 | -6.93 | +2.43 [-12.35, +9.70] | -0.57 [-3.39, +2.79] | +0.12 [-0.62, +0.50] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 12 / 0 / 8 | -7.15 | +0.58 [-7.15, +7.61] | -0.13 [-2.36, +2.43] | +0.01 [-0.39, +0.38] |
| wait_res_and_sell_failed | 14 / 0 / 6 | -2.70 | +3.73 [-7.40, +11.87] | +1.27 [-3.67, +7.16] | +0.17 [-0.32, +0.55] |
| kell_crossback_exit | 1 / 0 / 19 | -15.74 | -6.97 [-19.53, +0.22] | -4.79 [-10.08, +0.95] | -0.35 [-0.95, +0.01] |
| kell_base_n_break_entry | 0 / 0 / 20 | -18.50 | -7.05 [-19.12, -1.02] | +2.10 [-2.21, +6.10] | -0.23 [-0.89, +0.20] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -15.62 | -8.41 [-20.04, -1.75] | -4.01 [-5.83, -0.24] | -0.29 [-0.83, +0.13] |
| kell_full | 1 / 0 / 19 | -18.16 | -10.56 [-23.57, +0.67] | +1.15 [-1.69, +4.35] | -0.47 [-1.10, +0.19] |
| buffer_200d_1pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_2pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_3pct | 1 / 19 / 0 | +0.00 | +0.00 [+0.00, +0.33] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.02] |
| trend_exit_two_closes | 10 / 0 / 10 | -6.34 | +0.10 [-6.34, +9.59] | +0.01 [-1.09, +3.87] | -0.00 [-0.35, +0.52] |
| trend_exit_1pct_below | 9 / 0 / 11 | -3.55 | -0.09 [-4.43, +3.46] | +0.00 [+0.00, +0.00] | -0.01 [-0.23, +0.17] |
| sell_all_in_correction | 14 / 0 / 6 | -0.79 | +2.94 [-11.16, +6.13] | +1.07 [-0.70, +4.85] | +0.16 [-0.50, +0.37] |
| sell_all_weak_breadth | 17 / 0 / 3 | +4.27 | +3.22 [-9.87, +11.64] | +0.93 [-1.26, +3.71] | +0.17 [-0.49, +0.60] |
| sell_all_correction_and_weak_breadth | 17 / 0 / 3 | +4.27 | +3.22 [-9.87, +11.64] | +0.93 [-1.26, +3.71] | +0.17 [-0.49, +0.60] |
| shorts_in_correction | 11 / 0 / 9 | -8.03 | +0.27 [-8.90, +6.37] | -1.69 [-3.32, +0.77] | -0.02 [-0.47, +0.28] |
| shorts_always | 0 / 0 / 20 | -17.04 | -11.58 [-25.17, -4.94] | -7.43 [-11.70, -3.72] | -0.62 [-1.26, -0.34] |
| garch_position_size | 13 / 0 / 7 | -1.95 | +3.67 [-4.89, +7.67] | +3.47 [-0.65, +7.92] | +0.34 [-0.05, +0.54] |
| ewma_position_size | 9 / 0 / 11 | -7.93 | -1.01 [-12.78, +6.13] | +2.92 [-3.04, +7.10] | +0.13 [-0.46, +0.52] |
| garch_exposure | 12 / 0 / 8 | -7.12 | +0.45 [-12.12, +5.25] | +0.21 [-2.00, +3.80] | +0.01 [-0.58, +0.27] |
| ewma_exposure | 16 / 0 / 4 | +1.20 | +3.96 [-5.19, +8.17] | +0.35 [-3.99, +3.72] | +0.21 [-0.22, +0.44] |
| rebound_sleeve | 7 / 0 / 13 | -3.33 | -1.04 [-12.06, +4.57] | -6.03 [-13.66, -0.55] | -0.05 [-0.55, +0.22] |
| rebound_sleeve_below_200d | 8 / 0 / 12 | -5.45 | -0.63 [-13.33, +6.45] | -5.16 [-15.15, -1.76] | -0.06 [-0.67, +0.32] |
| rebound_sleeve_no_stop | 5 / 0 / 15 | -4.78 | -3.21 [-14.03, +10.31] | -8.50 [-17.84, -3.28] | -0.18 [-0.71, +0.45] |

### 2018-01-02 → 2021-12-31

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 8 / 0 / 12 | +5.47 | -1.12 [-10.81, +9.58] | -5.00 [-6.61, +3.78] | -0.03 [-0.27, +0.28] |
| no_buy_above_30pct_36d | 15 / 0 / 5 | +6.48 | +2.77 [-15.24, +11.18] | -0.15 [-2.85, +7.40] | +0.06 [-0.39, +0.31] |
| sell_above_30pct_36d | 12 / 0 / 8 | +5.34 | +1.58 [-4.99, +14.72] | -4.19 [-9.29, +6.87] | +0.13 [-0.10, +0.51] |
| wait_under_resistance | 7 / 0 / 13 | +2.69 | -0.97 [-16.65, +9.76] | +0.71 [-8.21, +10.31] | -0.01 [-0.43, +0.31] |
| two_closes_above_resistance | 9 / 0 / 11 | +3.98 | -1.77 [-13.10, +11.07] | -3.09 [-5.35, +6.58] | -0.07 [-0.34, +0.28] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 13 / 0 / 7 | +0.10 | +2.60 [-8.97, +8.23] | +1.28 [-2.05, +10.43] | +0.04 [-0.23, +0.22] |
| wait_res_and_sell_failed | 6 / 0 / 14 | -5.68 | -5.43 [-20.00, +5.65] | -0.53 [-8.25, +12.88] | -0.13 [-0.52, +0.19] |
| kell_crossback_exit | 8 / 0 / 12 | +0.87 | -2.48 [-17.55, +10.41] | -5.69 [-12.11, +4.24] | -0.06 [-0.52, +0.32] |
| kell_base_n_break_entry | 0 / 0 / 20 | -12.49 | -18.30 [-27.69, -8.78] | +7.40 [+3.51, +15.15] | -0.47 [-0.75, -0.19] |
| kell_wedge_pop_entry | 3 / 0 / 17 | -4.18 | -7.63 [-19.21, +0.70] | +3.50 [-2.04, +12.41] | +0.01 [-0.35, +0.32] |
| kell_full | 0 / 0 / 20 | -12.70 | -19.78 [-27.24, -1.22] | -6.60 [-11.83, +4.10] | -0.57 [-0.85, +0.09] |
| buffer_200d_1pct | 2 / 14 / 4 | +0.00 | +0.00 [-7.08, +10.83] | +0.00 [-10.60, +9.27] | +0.00 [-0.21, +0.27] |
| buffer_200d_2pct | 4 / 6 / 10 | -0.63 | -0.04 [-12.03, +6.19] | -0.12 [-7.08, +3.57] | -0.00 [-0.31, +0.13] |
| buffer_200d_3pct | 7 / 1 / 12 | -0.63 | -0.80 [-12.03, +6.25] | -0.56 [-7.08, +6.77] | -0.01 [-0.31, +0.19] |
| trend_exit_two_closes | 5 / 1 / 14 | +5.81 | -3.92 [-9.44, +6.90] | -3.36 [-7.02, +2.73] | -0.11 [-0.28, +0.20] |
| trend_exit_1pct_below | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| sell_all_in_correction | 19 / 0 / 1 | +10.50 | +11.16 [-1.31, +22.81] | +5.71 [+2.18, +13.53] | +0.34 [-0.02, +0.63] |
| sell_all_weak_breadth | 13 / 0 / 7 | +2.30 | +1.49 [-6.32, +13.46] | -0.08 [-8.61, +3.89] | +0.02 [-0.13, +0.39] |
| sell_all_correction_and_weak_breadth | 13 / 0 / 7 | +2.30 | +1.49 [-6.32, +13.46] | -0.08 [-8.61, +3.89] | +0.02 [-0.13, +0.39] |
| shorts_in_correction | 2 / 0 / 18 | +2.20 | -10.25 [-21.43, +2.20] | -16.17 [-23.33, -9.29] | -0.35 [-0.69, +0.01] |
| shorts_always | 0 / 0 / 20 | -20.76 | -20.10 [-30.03, -10.67] | -23.45 [-28.98, -15.27] | -0.66 [-0.96, -0.38] |
| garch_position_size | 0 / 0 / 20 | -8.82 | -14.47 [-22.86, -7.79] | +3.67 [+0.10, +11.33] | -0.31 [-0.48, -0.02] |
| ewma_position_size | 0 / 0 / 20 | -8.60 | -14.23 [-20.65, -6.23] | +4.49 [-0.94, +11.88] | -0.28 [-0.47, -0.08] |
| garch_exposure | 6 / 0 / 14 | +10.19 | -3.47 [-8.12, +10.19] | +3.61 [+1.86, +14.03] | -0.05 [-0.18, +0.42] |
| ewma_exposure | 1 / 0 / 19 | -2.24 | -8.81 [-20.05, +3.39] | +4.67 [-0.62, +13.20] | -0.19 [-0.55, +0.18] |
| rebound_sleeve | 12 / 0 / 8 | +7.29 | +1.48 [-8.15, +10.52] | -9.86 [-16.25, -1.34] | +0.03 [-0.26, +0.29] |
| rebound_sleeve_below_200d | 12 / 0 / 8 | +7.25 | +3.53 [-6.75, +15.47] | -11.49 [-20.97, -0.50] | +0.04 [-0.23, +0.39] |
| rebound_sleeve_no_stop | 11 / 0 / 9 | +4.28 | +1.23 [-6.52, +10.77] | -8.16 [-14.02, +5.20] | +0.03 [-0.20, +0.30] |

### 2022-01-03 → 2026-12-31

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 11 / 0 / 9 | +2.48 | +0.90 [-13.58, +17.07] | -2.25 [-6.30, +6.70] | +0.01 [-0.31, +0.35] |
| no_buy_above_30pct_36d | 5 / 0 / 15 | +4.16 | -1.66 [-8.45, +12.39] | +1.78 [-1.07, +8.44] | -0.02 [-0.14, +0.30] |
| sell_above_30pct_36d | 0 / 0 / 20 | -16.23 | -15.43 [-21.25, -6.26] | +6.36 [+2.17, +13.84] | -0.24 [-0.39, -0.03] |
| wait_under_resistance | 17 / 0 / 3 | -0.80 | +10.46 [-3.84, +29.67] | -1.98 [-4.49, +11.76] | +0.19 [-0.10, +0.60] |
| two_closes_above_resistance | 14 / 0 / 6 | +10.95 | +12.01 [-10.50, +17.06] | +0.03 [-3.48, +7.47] | +0.22 [-0.21, +0.37] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 10 / 0 / 10 | +3.30 | +0.76 [-4.01, +26.41] | -3.70 [-6.86, +7.27] | +0.00 [-0.13, +0.53] |
| wait_res_and_sell_failed | 16 / 0 / 4 | +1.20 | +2.48 [-0.57, +20.97] | +0.50 [-6.70, +11.79] | +0.05 [-0.00, +0.51] |
| kell_crossback_exit | 12 / 0 / 8 | -7.32 | +7.49 [-13.08, +25.13] | -0.71 [-8.65, +7.42] | +0.16 [-0.33, +0.49] |
| kell_base_n_break_entry | 0 / 0 / 20 | -31.16 | -29.98 [-34.89, -16.69] | +13.75 [+6.60, +17.08] | -0.83 [-0.96, -0.16] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -21.09 | -22.01 [-28.68, -14.84] | +8.83 [+5.17, +14.63] | -0.47 [-0.61, -0.34] |
| kell_full | 0 / 0 / 20 | -23.48 | -22.81 [-28.23, -6.53] | +10.92 [+3.49, +14.66] | -0.50 [-0.62, +0.00] |
| buffer_200d_1pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_2pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_3pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| trend_exit_two_closes | 14 / 0 / 6 | +3.23 | +3.92 [-4.05, +18.86] | -0.03 [-5.23, +6.56] | +0.04 [-0.16, +0.36] |
| trend_exit_1pct_below | 14 / 0 / 6 | +3.23 | +3.92 [-4.05, +18.86] | -0.03 [-5.23, +6.56] | +0.04 [-0.16, +0.36] |
| sell_all_in_correction | 4 / 0 / 16 | -3.24 | -2.20 [-7.00, +8.61] | -2.48 [-4.07, +10.13] | -0.06 [-0.16, +0.20] |
| sell_all_weak_breadth | 8 / 0 / 12 | -7.67 | -1.22 [-7.68, +7.16] | -0.99 [-5.04, +6.27] | -0.05 [-0.16, +0.16] |
| sell_all_correction_and_weak_breadth | 16 / 0 / 4 | +0.07 | +0.06 [-7.36, +10.46] | +1.18 [-4.46, +6.83] | -0.04 [-0.19, +0.22] |
| shorts_in_correction | 6 / 0 / 14 | -22.87 | -4.92 [-22.87, +6.11] | -6.05 [-16.14, -1.85] | -0.16 [-0.60, +0.06] |
| shorts_always | 6 / 0 / 14 | +3.02 | -5.99 [-13.79, +16.19] | -7.05 [-12.82, +0.05] | -0.21 [-0.37, +0.27] |
| garch_position_size | 0 / 0 / 20 | -19.77 | -14.04 [-20.68, -3.97] | +15.06 [+9.25, +21.49] | -0.02 [-0.24, +0.21] |
| ewma_position_size | 0 / 0 / 20 | -20.22 | -15.88 [-21.98, -5.46] | +12.99 [+8.33, +19.52] | -0.09 [-0.27, +0.17] |
| garch_exposure | 14 / 0 / 6 | -9.17 | +6.65 [-9.17, +21.35] | +4.13 [-11.03, +11.31] | +0.15 [-0.21, +0.44] |
| ewma_exposure | 15 / 0 / 5 | +5.15 | +1.28 [-5.66, +22.23] | +4.24 [-6.48, +10.95] | +0.03 [-0.14, +0.47] |
| rebound_sleeve | 11 / 0 / 9 | -9.68 | +3.18 [-12.01, +24.78] | +2.67 [-5.87, +10.08] | +0.12 [-0.27, +0.61] |
| rebound_sleeve_below_200d | 18 / 0 / 2 | +16.40 | +7.26 [-6.48, +24.20] | +1.43 [-7.12, +11.19] | +0.21 [-0.05, +0.57] |
| rebound_sleeve_no_stop | 9 / 0 / 11 | -1.21 | -1.00 [-12.84, +20.56] | +1.89 [-9.37, +7.85] | +0.01 [-0.28, +0.45] |


## Pairs trading (same-sector, Engle-Granger + Ornstein-Uhlenbeck)

Yearly formation on 504 sessions, entry |z|>2, exit |z|<0.5, stop |z|>4, dollar-neutral 5% legs, 0.1% per fill, 2% borrow. Passes only with a positive return and Sharpe ≥ 0.5 in every period.

| Method | Period | Pairs/year | CAGR | Sharpe | Max DD | Trades | Win rate | Corr. S&P |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pairs_static | 2014-01-01 → 2018-01-01 | 10,10,10 | 2.61 | 0.36 | -8.64 | 104 | 39.4 | -0.02 |
| pairs_static | 2018-01-01 → 2022-01-01 | 10,10,10,10 | -4.1 | -0.56 | -17.23 | 201 | 34.8 | 0.01 |
| pairs_static | 2022-01-01 → now | 10,10,10,10,10 | -6.2 | -1.07 | -27.52 | 271 | 33.2 | 0.1 |
| pairs_static | **fails** | | | | | | | |
| pairs_kalman | 2014-01-01 → 2018-01-01 | 10,10,10 | -0.3 | 0.02 | -13.24 | 238 | 44.1 | 0.01 |
| pairs_kalman | 2018-01-01 → 2022-01-01 | 10,10,10,10 | 1.47 | 0.24 | -8.54 | 355 | 51.3 | 0.06 |
| pairs_kalman | 2022-01-01 → now | 10,10,10,10,10 | 2.15 | 0.55 | -4.29 | 367 | 56.1 | 0.04 |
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
| 2022-01-03 → 2026-12-31 | buy_and_hold | — | 8.93% | — | — | — |
| 2022-01-03 → 2026-12-31 | codex_20d_5d_long_short | 0/20 | -9.82% | -21.05 [-26.23, -18.52] | -1.39 | -22.63 |
| 2022-01-03 → 2026-12-31 | codex_20d_5d_long_only | 0/20 | 1.08% | -10.49 [-13.78, -8.89] | -0.54 | +13.57 |
| 2022-01-03 → 2026-12-31 | trend_200d | 0/20 | 7.76% | -3.68 [-6.52, -2.80] | +0.02 | +11.59 |
| 2022-01-03 → 2026-12-31 | codex_intraday_account | 0/20 | -24.37% | -35.92 [-40.09, -33.19] | -4.96 | -50.91 |

Passes: codex_20d_5d_long_short no, codex_20d_5d_long_only no, trend_200d no, codex_intraday_account no


## Buy the oversold dip, sell the rebound

Signal: three red closes and at least 3 ATR under the 21-day EMA. Entry at the signal close, exit at the first close above the 10-day EMA or after 10 sessions; stop 8% (close) unless "no_stop"; 0.1% cost per side. Passes only with at least 30 trades and a positive mean and median excess over the S&P 500 in every period.

| Period | Variant | Trades | Win rate | Mean | Median | Mean vs S&P | Median vs S&P | Worst | 5th pct | Stops |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2014-01-02 → 2017-12-29 | all | 794 | 62% | +1.10% | +1.93% | +0.42% | +0.49% | -59.89% | -10.03% | 12% |
| 2014-01-02 → 2017-12-29 | above_sma200 | 109 | 66% | +1.10% | +1.64% | +0.35% | +1.03% | -16.73% | -8.92% | 8% |
| 2014-01-02 → 2017-12-29 | below_sma200 | 690 | 62% | +1.12% | +2.00% | +0.46% | +0.48% | -59.89% | -10.25% | 13% |
| 2014-01-02 → 2017-12-29 | all_no_stop | 762 | 64% | +1.11% | +1.99% | +0.39% | +0.56% | -48.09% | -10.59% | 0% |
| 2014-01-02 → 2017-12-29 | below_sma200_no_stop | 660 | 63% | +1.14% | +2.08% | +0.45% | +0.55% | -48.09% | -10.88% | 0% |
| 2014-01-02 → 2017-12-29 | at_weekly_sma200 | 19 | 58% | +0.41% | +1.20% | +0.02% | +0.45% | -3.95% | -3.95% | 0% |
| 2014-01-02 → 2017-12-29 | at_weekly_sma200_no_stop | 19 | 58% | +0.41% | +1.20% | +0.02% | +0.45% | -3.95% | -3.95% | 0% |
| 2018-01-02 → 2021-12-31 | all | 1097 | 53% | +0.33% | +0.75% | +0.71% | +0.03% | -52.11% | -16.10% | 31% |
| 2018-01-02 → 2021-12-31 | above_sma200 | 147 | 62% | +0.80% | +2.54% | +0.70% | +1.02% | -21.34% | -13.37% | 18% |
| 2018-01-02 → 2021-12-31 | below_sma200 | 967 | 51% | +0.21% | +0.34% | +0.67% | -0.09% | -52.11% | -16.32% | 32% |
| 2018-01-02 → 2021-12-31 | all_no_stop | 982 | 57% | -0.42% | +1.63% | +0.42% | +0.68% | -60.24% | -27.24% | 0% |
| 2018-01-02 → 2021-12-31 | below_sma200_no_stop | 857 | 56% | -0.98% | +1.33% | +0.06% | +0.41% | -82.77% | -29.06% | 0% |
| 2018-01-02 → 2021-12-31 | at_weekly_sma200 | 132 | 54% | -1.76% | +0.46% | -0.73% | -0.49% | -24.08% | -18.94% | 30% |
| 2018-01-02 → 2021-12-31 | at_weekly_sma200_no_stop | 132 | 54% | -3.52% | +0.46% | -1.41% | -0.49% | -77.68% | -27.98% | 0% |
| 2022-01-03 → 2026-12-31 | all | 1599 | 62% | +1.65% | +2.37% | +0.66% | +0.79% | -35.64% | -11.90% | 18% |
| 2022-01-03 → 2026-12-31 | above_sma200 | 132 | 56% | +0.37% | +0.98% | -0.54% | -0.18% | -15.28% | -10.60% | 12% |
| 2022-01-03 → 2026-12-31 | below_sma200 | 1466 | 62% | +1.75% | +2.54% | +0.73% | +0.85% | -26.68% | -11.82% | 18% |
| 2022-01-03 → 2026-12-31 | all_no_stop | 1514 | 63% | +1.92% | +2.52% | +0.81% | +0.98% | -39.87% | -12.45% | 0% |
| 2022-01-03 → 2026-12-31 | below_sma200_no_stop | 1389 | 64% | +2.02% | +2.62% | +0.87% | +1.01% | -39.87% | -12.21% | 0% |
| 2022-01-03 → 2026-12-31 | at_weekly_sma200 | 218 | 61% | +0.99% | +2.19% | -0.08% | +0.28% | -18.24% | -10.68% | 15% |
| 2022-01-03 → 2026-12-31 | at_weekly_sma200_no_stop | 218 | 62% | +1.01% | +2.19% | -0.09% | +0.32% | -24.15% | -11.31% | 0% |

Passes: all yes, above_sma200 no, below_sma200 no, all_no_stop yes, below_sma200_no_stop yes, at_weekly_sma200 no, at_weekly_sma200_no_stop no

NVDA in November 2026 under this rule (with the 8% stop): signal 2026-11-16 at 155.89 (-3.5 ATR) → stop on 2026-11-20, -19.76%

NVDA's 200-week average on 2026-12-31: 126.04.

## Thermometer "Panic · buy": buy the leader

Signal: the thermometer (market_pulse.py, rebuilt without Fear & Greed) closes under 20; one signal per episode (63 sessions apart). Bought at the next close; 0.1% per side. Leader: highest 21/200-day average ratio in the universe on the signal day; top5: the five highest. Today's universe, so stock baskets are flattered by survivorship.

Rebuilt thermometer on 2026-12-31: 51.8.

### First panic close

| Sessions | Signals | Leader mean / median | Top 5 mean / median | Universe mean | S&P 500 mean / median | Leader beats S&P | Leader worst |
|---:|---:|---|---|---:|---|---:|---:|
| 21 | 6 | +3.9% / +0.8% | +0.5% / +5.4% | +1.0% | +1.7% / +5.0% | 2/6 | -29.7% |
| 63 | 6 | +42.8% / +31.4% | +22.9% / +16.1% | +12.0% | +9.1% / +9.8% | 6/6 | +20.5% |
| 126 | 6 | +74.0% / +68.3% | +37.2% / +33.6% | +18.8% | +12.8% / +12.8% | 5/6 | -7.1% |
| 252 | 6 | +132.4% / +90.2% | +57.8% / +42.4% | +37.4% | +19.7% / +21.6% | 4/6 | -6.4% |

Signals: 2015-08-24 (heat 7.6, leader NFLX: 63 sessions +22.9%, S&P +11.5%); 2016-01-13 (heat 20.0, leader NVDA: 63 sessions +29.7%, S&P +8.1%); 2018-12-19 (heat 18.7, leader MGNI: 63 sessions +100.2%, S&P +13.2%); 2020-02-28 (heat 18.6, leader TSLA: 63 sessions +20.5%, S&P -1.3%); 2022-03-07 (heat 14.5, leader DVN: 63 sessions +33.1%, S&P -0.4%); 2025-04-04 (heat 4.0, leader RHM: 63 sessions +50.0%, S&P +23.5%)

### First close back above 20

| Sessions | Signals | Leader mean / median | Top 5 mean / median | Universe mean | S&P 500 mean / median | Leader beats S&P | Leader worst |
|---:|---:|---|---|---:|---|---:|---:|
| 21 | 6 | -2.3% / +1.8% | -1.6% / -2.4% | -0.4% | +0.1% / +3.7% | 1/6 | -35.5% |
| 63 | 6 | +19.0% / +21.9% | +22.3% / +20.0% | +10.9% | +7.7% / +8.0% | 5/6 | -2.2% |
| 126 | 6 | +55.2% / +23.7% | +33.9% / +27.5% | +17.5% | +11.4% / +15.7% | 4/6 | -25.0% |
| 252 | 6 | +106.3% / +26.4% | +57.6% / +48.0% | +36.3% | +18.2% / +23.6% | 3/6 | -17.2% |

Signals: 2015-08-26 (heat 20.5, leader NFLX: 63 sessions +5.3%, S&P +4.9%); 2016-01-14 (heat 23.3, leader NVDA: 63 sessions +36.6%, S&P +11.2%); 2019-01-02 (heat 21.2, leader CROX: 63 sessions -2.2%, S&P +17.4%); 2020-03-02 (heat 32.3, leader TSLA: 63 sessions +18.0%, S&P +2.4%); 2022-03-09 (heat 21.1, leader DVN: 63 sessions +30.4%, S&P -5.9%); 2025-04-23 (heat 20.4, leader RHM: 63 sessions +25.8%, S&P +16.2%)

### S&P 500 leaders, point in time

Members on the signal day from the fja05680/sp500 history (including companies that later left the index); leader = highest 21/200-day average ratio among members with 200 sessions of prices. Members without Yahoo prices (mostly delisted later) are counted and left out, so a little survivorship remains.

#### First panic close

| Sessions | Signals | Leader mean / median | Top 5 mean | Top 10 mean | All members mean | S&P 500 mean | Leader beats S&P | Leader worst |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 21 | 6 | +5.5% / -0.1% | +3.8% | +2.7% | +0.7% | +1.7% | 2/6 | -6.0% |
| 63 | 6 | +31.0% / +26.3% | +18.1% | +15.2% | +8.7% | +9.1% | 5/6 | +3.7% |
| 126 | 6 | +53.5% / +49.2% | +22.5% | +16.4% | +11.3% | +12.8% | 4/6 | -7.1% |
| 252 | 6 | +70.0% / +44.9% | +33.8% | +27.7% | +22.8% | +19.7% | 4/6 | -6.4% |

Signals: 2015-08-24 (358/502 members priced; leader NFLX, 63 sessions +22.9%; top 5 NFLX, AMZN, EXPE, REGN, HAS); 2016-01-13 (362/504 members priced; leader NVDA, 63 sessions +29.7%; top 5 NVDA, HRL, AMZN, FSLR, TSN); 2018-12-19 (415/505 members priced; leader MKC, 63 sessions +3.7%; top 5 MKC, CHD, LLY, AAP, TRIP); 2020-02-28 (432/505 members priced; leader AMD, 63 sessions +12.8%; top 5 AMD, NVDA, LRCX, DVA, AAPL); 2022-03-07 (454/505 members priced; leader DVN, 63 sessions +33.1%; top 5 DVN, APA, OXY, HAL, COP); 2025-04-04 (482/503 members priced; leader PLTR, 63 sessions +83.5%; top 5 PLTR, TPR, GILD, EQT, VRSN)

#### First close back above 20

| Sessions | Signals | Leader mean / median | Top 5 mean | Top 10 mean | All members mean | S&P 500 mean | Leader beats S&P | Leader worst |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 21 | 6 | -0.1% / +1.6% | +0.4% | -0.0% | -0.8% | +0.1% | 2/6 | -15.6% |
| 63 | 6 | +24.5% / +22.4% | +13.0% | +12.1% | +7.5% | +7.7% | 5/6 | +5.3% |
| 126 | 6 | +45.3% / +43.2% | +17.8% | +13.8% | +10.1% | +11.4% | 4/6 | -20.8% |
| 252 | 6 | +60.5% / +21.5% | +26.5% | +21.5% | +20.5% | +18.2% | 3/6 | -17.2% |

Signals: 2015-08-26 (358/502 members priced; leader NFLX, 63 sessions +5.3%; top 5 NFLX, AMZN, EXPE, MLM, REGN); 2016-01-14 (362/504 members priced; leader NVDA, 63 sessions +36.6%; top 5 NVDA, HRL, AMZN, FSLR, TSN); 2019-01-02 (417/505 members priced; leader CHD, 63 sessions +13.2%; top 5 CHD, MKC, AZO, LLY, MRK); 2020-03-02 (432/505 members priced; leader AMD, 63 sessions +14.3%; top 5 AMD, NVDA, LRCX, DVA, AAPL); 2022-03-09 (454/505 members priced; leader DVN, 63 sessions +30.4%; top 5 DVN, OXY, APA, HAL, CF); 2025-04-23 (482/503 members priced; leader PLTR, 63 sessions +47.0%; top 5 PLTR, VRSN, PM, T, EQT)

#### Ten largest S&P 500 members by market cap, cap-weighted (first panic close)

Market cap = close x Yahoo shares outstanding on the day; looked up for the 40 most traded members. This is the rule of the index-leaders paper account (index_leaders.py).

| Sessions | Signals | Top 10 by weight mean / median | S&P 500 mean / median | Beats S&P | Worst |
|---:|---:|---|---|---:|---:|
| 21 | 5 | +2.7% / +4.9% | +1.4% / +6.7% | 3/5 | -12.1% |
| 63 | 5 | +10.9% / +7.2% | +8.6% / +8.1% | 3/5 | -5.7% |
| 126 | 5 | +21.8% / +20.7% | +14.5% / +13.3% | 3/5 | -7.2% |
| 252 | 5 | +28.2% / +39.2% | +20.3% / +25.0% | 4/5 | -15.9% |

Signals: 2016-01-13 (AAPL 15%, GOOGL 14%, GOOG 13%, MSFT 11%, XOM 9%…; 63 sessions +7.2% vs S&P +8.1%); 2018-12-19 (MSFT 15%, AAPL 14%, AMZN 13%, GOOGL 13%, GOOG 13%…; 63 sessions +15.5% vs S&P +13.2%); 2020-02-28 (MSFT 17%, AAPL 17%, AMZN 13%, GOOGL 13%, GOOG 13%…; 63 sessions +5.2% vs S&P -1.3%); 2022-03-07 (AAPL 21%, MSFT 17%, GOOG 13%, GOOGL 13%, AMZN 11%…; 63 sessions -5.7% vs S&P -0.4%); 2025-04-04 (AAPL 17%, MSFT 16%, NVDA 14%, AMZN 11%, GOOG 11%…; 63 sessions +32.5% vs S&P +23.5%)

#### Exit rules for the same buy (ten largest by weight)

hold_63 sells after 63 sessions; euphoria at the close after the first thermometer close at or above 80 (however long); euphoria_after_63 likewise, after at least 63 sessions; euphoria_or_252 the euphoria exit within at most 252 sessions (the paper account's rule). Open = no euphoria yet, marked at the last close.

euphoria_stop_basket_10/15 and euphoria_stop_spx_10 add a stop to euphoria_or_252: sold at the close after the basket (or the S&P 500) closes 10%/15% under its value at the buy.

| Exit | Signals | Still open | Stopped | Median sessions held | Mean / median return | S&P 500 same span | Beats S&P | Worst |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| hold_63 | 5 | 0 | 0 | 63 | +10.9% / +7.2% | +8.8% | 3/5 | -5.7% |
| euphoria | 5 | 0 | 0 | 73 | +14.0% / +18.9% | +11.3% | 3/5 | -11.1% |
| euphoria_after_63 | 5 | 0 | 0 | 73 | +14.3% / +18.9% | +11.7% | 3/5 | -11.1% |
| euphoria_or_252 | 5 | 0 | 0 | 73 | +14.0% / +18.9% | +11.3% | 3/5 | -11.1% |
| euphoria_stop_basket_10 | 5 | 0 | 2 | 61 | +8.7% / +7.3% | +7.7% | 3/5 | -7.7% |
| euphoria_stop_basket_15 | 5 | 0 | 2 | 62 | +6.5% / +7.3% | +5.2% | 3/5 | -15.6% |
| euphoria_stop_spx_10 | 5 | 0 | 2 | 62 | +7.2% / +7.3% | +6.3% | 3/5 | -15.6% |

Per signal (euphoria): 2016-01-13 → 2016-04-14 (62 sessions): +7.3% vs S&P +8.4%; 2018-12-19 → 2019-04-08 (73 sessions): +18.9% vs S&P +17.4%; 2020-02-28 → 2020-08-06 (110 sessions): +23.4% vs S&P +8.4%; 2022-03-07 → 2023-02-03 (229 sessions): -11.1% vs S&P -0.8%; 2025-04-04 → 2025-07-07 (61 sessions): +31.2% vs S&P +23.1%

Per signal (euphoria_stop_basket_15): 2016-01-13 → 2016-04-14 (62 sessions): +7.3% vs S&P +8.4%; 2018-12-19 → 2019-04-08 (73 sessions): +18.9% vs S&P +17.4%; 2020-02-28 → 2020-03-13 (9 sessions, stopped): -9.2% vs S&P -12.3%; 2022-03-07 → 2022-06-14 (68 sessions, stopped): -15.6% vs S&P -10.4%; 2025-04-04 → 2025-07-07 (61 sessions): +31.2% vs S&P +23.1%

Per signal (euphoria_stop_spx_10): 2016-01-13 → 2016-04-14 (62 sessions): +7.3% vs S&P +8.4%; 2018-12-19 → 2019-04-08 (73 sessions): +18.9% vs S&P +17.4%; 2020-02-28 → 2020-03-10 (6 sessions, stopped): -6.0% vs S&P -6.7%; 2022-03-07 → 2022-06-14 (68 sessions, stopped): -15.6% vs S&P -10.4%; 2025-04-04 → 2025-07-07 (61 sessions): +31.2% vs S&P +23.1%

#### Buy only at a later close still in panic (the paper account's rule since 23 Nov 2026)

Same ten largest by weight, bought at the first close after the signal with the thermometer still under 20 (the close value stands in for the intraday check 20 minutes earlier); episodes without such a close within 63 sessions buy nothing. Skipped: none.

| Exit | Signals | Mean / median return | S&P 500 same span | Beats S&P | Worst |
|---|---:|---|---:|---:|---:|
| hold_63 | 5 | +14.9% / +15.5% | +13.2% | 3/5 | -5.7% |
| euphoria_or_252 | 5 | +17.6% / +18.9% | +14.5% | 3/5 | -11.1% |

Per signal (euphoria_or_252): bought 2016-01-14 → 2016-04-14: +10.3% vs S&P +10.8%; bought 2018-12-19 → 2019-04-08: +18.9% vs S&P +17.4%; bought 2020-03-06 → 2020-08-06: +38.9% vs S&P +21.9%; bought 2022-03-07 → 2023-02-03: -11.1% vs S&P -0.8%; bought 2025-04-04 → 2025-07-07: +31.2% vs S&P +23.1%
