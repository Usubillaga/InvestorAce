# Backtest of the technical rules · 2021-11-30 → 2026-11-30

Technical rules on current members. Historical membership and full label history are unavailable. Survivorship bias may affect strategies differently. Decision on close t, fill at close t+1, 0.10% per fill. Historical technical simulation uses local quote units and excludes FX. Compare variants within this simulation.

## 1 · After a close far above the 36-day average

| Distance to 36-day avg | days | stocks | 21-day mean | 63-day mean | 63-day vs S&P | P(−10% within 21 d) | P(63 d < 0) |
|---|---|---|---|---|---|---|---|
| -100..0% | 85007 | 153 | 1.51% | 5.09% | 1.71% | 27.23% | 46.9% |
| 0..10% | 70166 | 153 | 1.04% | 3.14% | 0.4% | 20.67% | 47.8% |
| 10..20% | 13870 | 151 | 1.97% | 5.92% | 3.23% | 31.51% | 48.44% |
| 20..30% | 3343 | 106 | 4.63% | 10.68% | 7.92% | 42.63% | 49.57% |
| 30..+% | 2695 | 70 | 6.38% | 18.98% | 16.38% | 53.28% | 47.61% |

## 2 · Breakouts above the prior 60-session high (in an uptrend) · failure rate 33.97%

| Case | days | 5-day mean | 21-day mean | 63-day mean | 63-day vs S&P |
|---|---|---|---|---|---|
| all_uptrend_days | 69463 | 0.43% | 1.76% | 5.48% | 2.39% |
| breakout_day | 4318 | 0.43% | 2.07% | 5.13% | 2.11% |
| breakout_failed | 1467 | -4.22% | -4.69% | -1.31% | -3.38% |
| breakout_held | 2851 | 2.83% | 5.55% | 8.45% | 4.94% |
| confirmed_second_close | 3126 | 0.32% | 2.08% | 5.39% | 2.38% |
| just_under_resistance | 19325 | 0.27% | 1.02% | 3.27% | 0.13% |

"breakout_failed" and "breakout_held" use the next 10 sessions to sort the cases, so they are not tradable signals; they show how much a failure costs.

## 3 · Portfolio simulation (10,000, max 8 positions)

| Variant | CAGR | max drawdown | Sharpe | trades | win rate | avg trade | avg days |
|---|---|---|---|---|---|---|---|
| base_v1_6 | 40.36% | -33.01% | 1.28 | 297 | 30.3% | 5.49% | 27.3 |
| base_v1_5 | 43.1% | -33.41% | 1.34 | 278 | 33.09% | 6.79% | 29.3 |
| no_buy_above_30pct_36d | 29.68% | -28.1% | 1.04 | 284 | 29.23% | 4.7% | 28.5 |
| sell_above_30pct_36d | 18.3% | -20.71% | 0.96 | 396 | 37.88% | 2.41% | 20.5 |
| wait_under_resistance | 39.78% | -36.12% | 1.21 | 308 | 31.49% | 6.48% | 26.2 |
| two_closes_above_resistance | 35.55% | -29.06% | 1.28 | 279 | 34.05% | 6.43% | 28.6 |
| sell_failed_breakout | 40.36% | -33.01% | 1.28 | 297 | 30.3% | 5.49% | 27.3 |
| two_closes_and_sell_failed | 36.46% | -27.68% | 1.18 | 309 | 32.69% | 5.06% | 26.2 |
| wait_res_and_sell_failed | 31.76% | -31.95% | 1.03 | 320 | 32.19% | 5.33% | 24.7 |
| kell_crossback_exit | 28.16% | -34.5% | 1.0 | 680 | 36.62% | 2.28% | 11.6 |
| kell_base_n_break_entry | 6.08% | -20.39% | 0.51 | 228 | 24.56% | 1.19% | 34.3 |
| kell_wedge_pop_entry | 9.6% | -19.8% | 0.62 | 222 | 27.03% | 1.79% | 32.3 |
| kell_full | 6.52% | -33.0% | 0.41 | 535 | 33.64% | 0.82% | 13.3 |
| buffer_200d_1pct | 40.36% | -33.01% | 1.28 | 297 | 30.3% | 5.49% | 27.3 |
| buffer_200d_2pct | 40.36% | -33.01% | 1.28 | 297 | 30.3% | 5.49% | 27.3 |
| buffer_200d_3pct | 27.09% | -33.25% | 1.01 | 297 | 30.98% | 5.39% | 27.6 |
| sell_all_in_correction | 44.17% | -24.58% | 1.44 | 375 | 35.73% | 4.58% | 20.3 |
| sell_all_weak_breadth | 16.49% | -28.98% | 0.71 | 679 | 40.94% | 1.03% | 11.0 |
| sell_all_correction_and_weak_breadth | 32.66% | -35.95% | 1.11 | 349 | 33.24% | 4.03% | 22.4 |
| shorts_in_correction | 24.26% | -34.84% | 0.88 | 449 | 33.85% | 2.57% | 20.8 |
| shorts_always | 11.04% | -37.38% | 0.5 | 595 | 32.94% | 1.36% | 22.2 |
| garch_position_size | 19.2% | -16.83% | 1.11 | 293 | 32.42% | 5.2% | 27.6 |
| ewma_position_size | 19.47% | -19.95% | 1.15 | 280 | 33.21% | 5.38% | 28.4 |
| garch_exposure | 26.7% | -28.87% | 1.04 | 292 | 33.22% | 4.86% | 27.5 |
| ewma_exposure | 31.01% | -37.01% | 1.08 | 301 | 30.9% | 5.27% | 27.0 |
| rebound_sleeve | 30.1% | -33.99% | 1.11 | 576 | 41.15% | 2.62% | 17.5 |
| rebound_sleeve_below_200d | 45.83% | -26.25% | 1.46 | 557 | 42.37% | 3.84% | 17.9 |
| rebound_sleeve_no_stop | 25.1% | -36.09% | 0.96 | 565 | 39.29% | 2.62% | 18.2 |

S&P 500 buy and hold: CAGR 9.97%, max drawdown -25.43%.

## 4 · Separate periods (same variants)

Members enter a period once they have 200 days of prices, so early periods hold fewer stocks.

### 2014-01-02 → 2017-12-29 · 113 stocks · S&P CAGR 9.94%, max drawdown -14.16%

Breakout failure rate 22.93% · 63-day mean: uptrend days 4.59%, just under resistance 4.29%, failed breakouts -0.18% · more than 30% above the 36-day average: n=267, 63-day 23.15%, P(−10% in 21 d) 45.32%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 16.09% | -17.85% | 1.0 | 196 |
| base_v1_5 | 15.59% | -21.64% | 0.97 | 183 |
| no_buy_above_30pct_36d | 15.9% | -21.64% | 1.02 | 174 |
| sell_above_30pct_36d | 12.94% | -24.52% | 0.87 | 193 |
| wait_under_resistance | 16.8% | -19.24% | 1.01 | 164 |
| two_closes_above_resistance | 17.95% | -17.49% | 1.11 | 181 |
| sell_failed_breakout | 16.09% | -17.85% | 1.0 | 196 |
| two_closes_and_sell_failed | 18.77% | -15.91% | 1.11 | 186 |
| wait_res_and_sell_failed | 23.72% | -14.78% | 1.36 | 159 |
| kell_crossback_exit | 11.4% | -15.4% | 0.76 | 519 |
| kell_base_n_break_entry | 3.58% | -16.24% | 0.36 | 145 |
| kell_wedge_pop_entry | 5.37% | -18.28% | 0.49 | 184 |
| kell_full | 3.42% | -21.26% | 0.35 | 458 |
| buffer_200d_1pct | 16.09% | -17.85% | 1.0 | 196 |
| buffer_200d_2pct | 16.09% | -17.85% | 1.0 | 196 |
| buffer_200d_3pct | 16.09% | -17.85% | 1.0 | 196 |
| sell_all_in_correction | 15.37% | -21.05% | 1.03 | 232 |
| sell_all_weak_breadth | 19.04% | -17.23% | 1.15 | 183 |
| sell_all_correction_and_weak_breadth | 19.04% | -17.23% | 1.15 | 183 |
| shorts_in_correction | 12.38% | -24.53% | 0.77 | 267 |
| shorts_always | 13.38% | -17.94% | 0.74 | 401 |
| garch_position_size | 14.12% | -14.22% | 0.97 | 188 |
| ewma_position_size | 15.07% | -14.82% | 1.05 | 191 |
| garch_exposure | 17.01% | -15.74% | 1.06 | 172 |
| ewma_exposure | 13.15% | -21.8% | 0.84 | 187 |
| rebound_sleeve | 17.08% | -19.32% | 1.01 | 293 |
| rebound_sleeve_below_200d | 18.98% | -16.5% | 1.1 | 288 |
| rebound_sleeve_no_stop | 19.95% | -16.37% | 1.19 | 281 |

### 2018-01-02 → 2021-12-31 · 136 stocks · S&P CAGR 15.33%, max drawdown -33.92%

Breakout failure rate 31.37% · 63-day mean: uptrend days 4.98%, just under resistance 3.01%, failed breakouts -0.51% · more than 30% above the 36-day average: n=986, 63-day 16.84%, P(−10% in 21 d) 47.87%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 26.55% | -24.93% | 1.07 | 238 |
| base_v1_5 | 36.81% | -18.98% | 1.36 | 224 |
| no_buy_above_30pct_36d | 33.36% | -18.8% | 1.31 | 226 |
| sell_above_30pct_36d | 27.1% | -18.06% | 1.25 | 263 |
| wait_under_resistance | 28.41% | -28.87% | 1.12 | 215 |
| two_closes_above_resistance | 24.16% | -20.53% | 1.0 | 226 |
| sell_failed_breakout | 26.55% | -24.93% | 1.07 | 238 |
| two_closes_and_sell_failed | 29.39% | -18.43% | 1.17 | 245 |
| wait_res_and_sell_failed | 30.47% | -21.91% | 1.18 | 230 |
| kell_crossback_exit | 26.74% | -25.82% | 1.07 | 590 |
| kell_base_n_break_entry | 10.61% | -12.93% | 0.75 | 161 |
| kell_wedge_pop_entry | 16.44% | -17.28% | 0.93 | 187 |
| kell_full | 16.07% | -17.17% | 0.89 | 477 |
| buffer_200d_1pct | 33.83% | -19.47% | 1.29 | 234 |
| buffer_200d_2pct | 33.83% | -19.47% | 1.29 | 234 |
| buffer_200d_3pct | 33.83% | -19.47% | 1.29 | 234 |
| sell_all_in_correction | 26.51% | -20.74% | 1.09 | 320 |
| sell_all_weak_breadth | 27.49% | -22.46% | 1.13 | 242 |
| sell_all_correction_and_weak_breadth | 27.49% | -22.46% | 1.13 | 242 |
| shorts_in_correction | 27.84% | -23.66% | 1.08 | 334 |
| shorts_always | 13.55% | -33.89% | 0.6 | 493 |
| garch_position_size | 20.54% | -15.45% | 1.21 | 193 |
| ewma_position_size | 15.02% | -19.81% | 0.9 | 237 |
| garch_exposure | 30.76% | -15.79% | 1.3 | 220 |
| ewma_exposure | 34.51% | -15.5% | 1.41 | 237 |
| rebound_sleeve | 32.33% | -24.2% | 1.24 | 353 |
| rebound_sleeve_below_200d | 40.88% | -25.55% | 1.42 | 356 |
| rebound_sleeve_no_stop | 32.61% | -22.96% | 1.24 | 330 |

### 2022-01-03 → 2026-11-30 · 153 stocks · S&P CAGR 9.07%, max drawdown -25.43%

Breakout failure rate 34.08% · 63-day mean: uptrend days 5.69%, just under resistance 3.38%, failed breakouts -1.23% · more than 30% above the 36-day average: n=2694, 63-day 18.99%, P(−10% in 21 d) 53.27%

| Variant | CAGR | max drawdown | Sharpe | trades |
|---|---|---|---|---|
| base_v1_6 | 27.86% | -27.17% | 1.05 | 283 |
| base_v1_5 | 33.09% | -34.15% | 1.16 | 282 |
| no_buy_above_30pct_36d | 36.77% | -24.46% | 1.19 | 283 |
| sell_above_30pct_36d | 20.79% | -25.97% | 0.96 | 419 |
| wait_under_resistance | 53.4% | -29.07% | 1.42 | 290 |
| two_closes_above_resistance | 40.46% | -27.04% | 1.27 | 270 |
| sell_failed_breakout | 27.86% | -27.17% | 1.05 | 283 |
| two_closes_and_sell_failed | 32.64% | -27.71% | 1.13 | 288 |
| wait_res_and_sell_failed | 33.86% | -26.42% | 1.11 | 308 |
| kell_crossback_exit | 29.75% | -33.23% | 1.04 | 653 |
| kell_base_n_break_entry | 8.72% | -21.25% | 0.69 | 218 |
| kell_wedge_pop_entry | 7.28% | -22.64% | 0.52 | 207 |
| kell_full | 12.9% | -28.16% | 0.66 | 519 |
| buffer_200d_1pct | 27.86% | -27.17% | 1.05 | 283 |
| buffer_200d_2pct | 23.85% | -29.62% | 0.88 | 299 |
| buffer_200d_3pct | 23.85% | -29.62% | 0.88 | 299 |
| sell_all_in_correction | 40.98% | -30.59% | 1.3 | 363 |
| sell_all_weak_breadth | 17.39% | -35.76% | 0.7 | 686 |
| sell_all_correction_and_weak_breadth | 46.45% | -34.77% | 1.36 | 337 |
| shorts_in_correction | 30.13% | -35.36% | 0.99 | 428 |
| shorts_always | 21.99% | -32.59% | 0.82 | 574 |
| garch_position_size | 20.89% | -17.21% | 1.19 | 283 |
| ewma_position_size | 20.83% | -19.7% | 1.21 | 267 |
| garch_exposure | 40.22% | -23.01% | 1.33 | 276 |
| ewma_exposure | 29.57% | -31.83% | 1.03 | 299 |
| rebound_sleeve | 33.49% | -29.62% | 1.26 | 543 |
| rebound_sleeve_below_200d | 22.2% | -33.28% | 0.9 | 564 |
| rebound_sleeve_no_stop | 30.4% | -30.2% | 1.11 | 553 |

### Robustness: windows in which a variant beat base_v1_6 (the current rules)

| Variant | CAGR | max drawdown (less deep) | Sharpe |
|---|---|---|---|
| no_buy_above_30pct_36d | 2/3 | 2/3 | 3/3 |
| sell_above_30pct_36d | 1/3 | 2/3 | 1/3 |
| wait_under_resistance | 3/3 | 0/3 | 3/3 |
| two_closes_above_resistance | 2/3 | 3/3 | 2/3 |
| sell_failed_breakout | 0/3 | 0/3 | 0/3 |
| two_closes_and_sell_failed | 3/3 | 2/3 | 3/3 |
| wait_res_and_sell_failed | 3/3 | 3/3 | 3/3 |
| kell_crossback_exit | 2/3 | 1/3 | 0/3 |
| kell_base_n_break_entry | 0/3 | 3/3 | 0/3 |
| kell_wedge_pop_entry | 0/3 | 2/3 | 0/3 |
| kell_full | 0/3 | 1/3 | 0/3 |
| buffer_200d_1pct | 1/3 | 1/3 | 1/3 |
| buffer_200d_2pct | 1/3 | 1/3 | 1/3 |
| buffer_200d_3pct | 1/3 | 1/3 | 1/3 |
| sell_all_in_correction | 1/3 | 1/3 | 3/3 |
| sell_all_weak_breadth | 2/3 | 2/3 | 2/3 |
| sell_all_correction_and_weak_breadth | 3/3 | 2/3 | 3/3 |
| shorts_in_correction | 2/3 | 1/3 | 1/3 |
| shorts_always | 0/3 | 0/3 | 0/3 |
| garch_position_size | 0/3 | 3/3 | 2/3 |
| ewma_position_size | 0/3 | 3/3 | 2/3 |
| garch_exposure | 3/3 | 3/3 | 3/3 |
| ewma_exposure | 2/3 | 1/3 | 1/3 |
| rebound_sleeve | 3/3 | 1/3 | 3/3 |
| rebound_sleeve_below_200d | 2/3 | 1/3 | 2/3 |
| rebound_sleeve_no_stop | 3/3 | 2/3 | 3/3 |

Symbols: 153 · generated 2026-12-01T23:55+00:00 · price data c63302ae3b19620a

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

### 2021-11-30 → 2026-11-30

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = False, executed positions identical = False.

### 2014-01-02 → 2017-12-29

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = True, executed positions identical = True.

### 2018-01-02 → 2021-12-31

First differing order plan on 2018-10-12 (side, symbol, shares): v1.6 only [('BUY', 'B', 136)], 1% only [].

Ending equity difference: +6411.44; total-return difference +64.11 percentage points. Differing positions: 230.

Two largest positive contributions: 28.0% of gross positive contributions. This describes concentration within this historical path.

Largest positive lot: BBW entered 2021-05-04, +41.842 total-return pp.
Largest positive lot: AR entered 2021-01-07, +17.454 total-return pp.

First differing fills and subsequent positions (first 10; complete ledger in backtests/latest.json).

| Entry | Symbol | v1.6 shares | 1% shares | Difference in total return (pp) |
|---|---|---:|---:|---:|
| 2018-10-15 | B | 136 | 0 | +0.204 |
| 2018-10-17 | UNH | 0 | 5 | -0.130 |
| 2018-10-19 | ALM | 59 | 76 | -0.168 |
| 2018-11-08 | ABT | 0 | 16 | -0.328 |
| 2018-11-08 | O | 24 | 33 | +0.031 |
| 2018-12-04 | AWR | 20 | 23 | -0.013 |
| 2018-12-04 | PFE | 0 | 29 | -0.397 |
| 2018-12-04 | TTD | 93 | 92 | +0.017 |
| 2019-02-13 | ELE | 88 | 89 | +0.037 |
| 2019-02-13 | PG | 16 | 15 | -0.236 |

buffer_200d_2pct vs 1%: order plans identical = True, executed positions identical = True.
buffer_200d_3pct vs 1%: order plans identical = True, executed positions identical = True.

### 2022-01-03 → 2026-11-30

Order plans identical.

Ending equity difference: +0.00; total-return difference +0.00 percentage points. Differing positions: 0.

buffer_200d_2pct vs 1%: order plans identical = False, executed positions identical = False.
buffer_200d_3pct vs 1%: order plans identical = False, executed positions identical = False.


## Start-date sensitivity (paired with v1.6)

Each row compares a variant with v1.6 started on the same day with the same capital. Wins / ties / losses count ending equity; Δ columns show median [min, max] of the paired differences. The starts overlap, so the counts describe sensitivity to the start date, not a probability of future outperformance.

### 2014-01-02 → 2017-12-29

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 9 / 0 / 11 | -0.49 | -0.31 [-2.04, +4.05] | +0.18 [-6.70, +5.80] | -0.03 [-0.13, +0.23] |
| no_buy_above_30pct_36d | 9 / 0 / 11 | -0.19 | -0.50 [-6.22, +3.51] | +0.08 [-6.70, +5.80] | +0.01 [-0.33, +0.21] |
| sell_above_30pct_36d | 5 / 0 / 15 | -3.15 | -1.97 [-5.35, +4.13] | -0.24 [-8.71, +5.04] | -0.07 [-0.26, +0.25] |
| wait_under_resistance | 15 / 0 / 5 | +0.71 | +1.71 [-6.00, +5.16] | +3.17 [-3.74, +9.13] | +0.10 [-0.27, +0.28] |
| two_closes_above_resistance | 19 / 0 / 1 | +1.86 | +3.30 [-0.65, +7.24] | +0.40 [-2.68, +5.30] | +0.15 [-0.08, +0.35] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 10 / 0 / 10 | +2.68 | +0.03 [-1.77, +5.42] | +0.80 [-3.75, +7.53] | +0.02 [-0.09, +0.28] |
| wait_res_and_sell_failed | 18 / 0 / 2 | +7.63 | +3.46 [-2.19, +9.54] | +3.04 [-3.46, +8.70] | +0.19 [-0.13, +0.50] |
| kell_crossback_exit | 3 / 0 / 17 | -4.69 | -4.53 [-9.76, +1.58] | +1.16 [-2.33, +6.19] | -0.23 [-0.49, +0.14] |
| kell_base_n_break_entry | 0 / 0 / 20 | -12.50 | -12.63 [-18.93, -5.80] | -0.69 [-5.62, +8.84] | -0.61 [-1.05, -0.13] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -10.72 | -10.78 [-15.25, -2.57] | -0.76 [-5.68, +5.35] | -0.46 [-0.76, +0.10] |
| kell_full | 0 / 0 / 20 | -12.67 | -13.06 [-16.64, -8.20] | -5.98 [-9.67, -0.54] | -0.64 [-0.84, -0.33] |
| buffer_200d_1pct | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| buffer_200d_2pct | 1 / 19 / 0 | +0.00 | +0.00 [+0.00, +1.95] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.09] |
| buffer_200d_3pct | 1 / 19 / 0 | +0.00 | +0.00 [+0.00, +1.95] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.09] |
| sell_all_in_correction | 0 / 0 / 20 | -0.71 | -3.09 [-6.15, -0.71] | -1.96 [-5.84, +4.80] | -0.07 [-0.27, +0.07] |
| sell_all_weak_breadth | 14 / 0 / 6 | +2.96 | +0.33 [-4.17, +4.11] | +0.94 [-0.46, +1.33] | +0.01 [-0.21, +0.24] |
| sell_all_correction_and_weak_breadth | 14 / 0 / 6 | +2.96 | +0.33 [-4.17, +4.11] | +0.94 [-0.46, +1.33] | +0.01 [-0.21, +0.24] |
| shorts_in_correction | 3 / 0 / 17 | -3.71 | -2.25 [-7.88, +0.38] | -6.04 [-12.43, -3.06] | -0.14 [-0.43, +0.03] |
| shorts_always | 0 / 0 / 20 | -2.70 | -5.29 [-8.35, -2.70] | -4.20 [-9.72, +1.88] | -0.39 [-0.56, -0.23] |
| garch_position_size | 2 / 0 / 18 | -1.97 | -2.69 [-5.53, +1.17] | +1.04 [-3.75, +6.46] | -0.05 [-0.23, +0.20] |
| ewma_position_size | 1 / 0 / 19 | -1.02 | -4.20 [-8.99, +0.27] | +1.52 [-5.23, +5.71] | -0.11 [-0.39, +0.13] |
| garch_exposure | 9 / 0 / 11 | +0.92 | -0.38 [-4.43, +4.59] | -0.04 [-5.45, +3.17] | +0.01 [-0.23, +0.24] |
| ewma_exposure | 5 / 0 / 15 | -2.94 | -2.31 [-6.29, +1.99] | -1.22 [-6.77, +4.08] | -0.11 [-0.33, +0.12] |
| rebound_sleeve | 14 / 0 / 6 | +1.00 | +1.70 [-3.43, +4.51] | -0.67 [-7.16, +5.36] | +0.08 [-0.18, +0.27] |
| rebound_sleeve_below_200d | 15 / 0 / 5 | +2.90 | +1.44 [-3.86, +5.64] | -1.02 [-8.57, +4.47] | +0.05 [-0.21, +0.26] |
| rebound_sleeve_no_stop | 13 / 0 / 7 | +3.87 | +1.26 [-3.94, +5.79] | -1.01 [-9.42, +5.96] | +0.07 [-0.22, +0.25] |

### 2018-01-02 → 2021-12-31

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 15 / 0 / 5 | +10.26 | +5.65 [-4.78, +15.25] | -0.91 [-5.39, +9.81] | +0.11 [-0.15, +0.39] |
| no_buy_above_30pct_36d | 7 / 0 / 13 | +6.82 | -2.33 [-8.76, +6.82] | +0.14 [-3.60, +7.88] | -0.05 [-0.24, +0.24] |
| sell_above_30pct_36d | 12 / 0 / 8 | +0.55 | +1.16 [-7.69, +14.27] | +1.21 [-2.14, +9.12] | +0.19 [-0.09, +0.59] |
| wait_under_resistance | 12 / 0 / 8 | +1.86 | +1.39 [-6.59, +7.36] | -3.34 [-8.43, +5.71] | +0.01 [-0.21, +0.21] |
| two_closes_above_resistance | 3 / 0 / 17 | -2.39 | -4.90 [-19.56, +9.91] | -0.97 [-6.61, +8.08] | -0.14 [-0.58, +0.26] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 3 / 0 / 17 | +2.84 | -4.68 [-12.54, +2.84] | -0.50 [-7.68, +9.23] | -0.15 [-0.38, +0.10] |
| wait_res_and_sell_failed | 3 / 0 / 17 | +3.92 | -3.67 [-12.06, +4.05] | -2.73 [-11.55, +3.14] | -0.13 [-0.35, +0.12] |
| kell_crossback_exit | 10 / 0 / 10 | +0.19 | -0.01 [-5.49, +10.51] | -3.80 [-10.32, +2.92] | -0.01 [-0.11, +0.27] |
| kell_base_n_break_entry | 0 / 0 / 20 | -15.94 | -20.68 [-31.28, -12.81] | +6.73 [+3.71, +15.13] | -0.43 [-0.84, -0.03] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -10.11 | -10.00 [-17.77, -5.47] | +5.39 [+2.59, +14.40] | +0.02 [-0.25, +0.15] |
| kell_full | 0 / 0 / 20 | -10.48 | -15.48 [-27.42, -10.29] | +1.06 [-4.78, +7.76] | -0.33 [-0.74, -0.15] |
| buffer_200d_1pct | 11 / 0 / 9 | +7.28 | +0.10 [-7.43, +7.28] | -0.37 [-7.50, +5.50] | -0.01 [-0.25, +0.22] |
| buffer_200d_2pct | 12 / 0 / 8 | +7.28 | +0.42 [-7.43, +7.28] | -0.34 [-7.50, +5.50] | -0.00 [-0.25, +0.22] |
| buffer_200d_3pct | 12 / 0 / 8 | +7.28 | +0.42 [-7.43, +7.28] | -0.34 [-7.50, +5.50] | -0.00 [-0.25, +0.22] |
| sell_all_in_correction | 9 / 0 / 11 | -0.04 | -0.77 [-11.22, +4.29] | -1.41 [-6.35, +4.69] | -0.02 [-0.28, +0.12] |
| sell_all_weak_breadth | 13 / 0 / 7 | +0.94 | +2.74 [-5.46, +8.64] | +1.63 [-7.48, +7.43] | +0.08 [-0.15, +0.27] |
| sell_all_correction_and_weak_breadth | 13 / 0 / 7 | +0.94 | +2.74 [-5.46, +8.64] | +1.63 [-7.48, +7.43] | +0.08 [-0.15, +0.27] |
| shorts_in_correction | 10 / 0 / 10 | +1.29 | +0.14 [-11.12, +6.31] | -3.85 [-9.95, +6.32] | -0.04 [-0.35, +0.15] |
| shorts_always | 0 / 0 / 20 | -12.99 | -19.06 [-25.84, -8.56] | -17.57 [-24.35, -8.56] | -0.64 [-0.85, -0.36] |
| garch_position_size | 0 / 0 / 20 | -6.01 | -16.30 [-23.56, -6.01] | +2.53 [+0.53, +12.23] | -0.32 [-0.47, +0.15] |
| ewma_position_size | 0 / 0 / 20 | -11.52 | -16.30 [-24.95, -9.12] | +1.28 [-7.14, +11.35] | -0.34 [-0.56, -0.02] |
| garch_exposure | 14 / 0 / 6 | +4.21 | +0.98 [-4.04, +7.21] | +4.01 [-3.79, +10.73] | +0.14 [-0.02, +0.33] |
| ewma_exposure | 5 / 0 / 15 | +7.97 | -4.45 [-12.42, +7.97] | +2.42 [-5.12, +13.40] | -0.04 [-0.29, +0.34] |
| rebound_sleeve | 14 / 0 / 6 | +5.78 | +3.73 [-12.34, +16.20] | -5.41 [-9.70, +2.65] | +0.06 [-0.36, +0.39] |
| rebound_sleeve_below_200d | 17 / 0 / 3 | +14.34 | +8.02 [-11.71, +16.62] | -6.60 [-19.37, +4.04] | +0.16 [-0.37, +0.36] |
| rebound_sleeve_no_stop | 13 / 0 / 7 | +6.06 | +2.57 [-6.29, +11.45] | -2.69 [-8.33, +2.66] | +0.06 [-0.20, +0.27] |

### 2022-01-03 → 2026-11-30

20 paired starts. Counts use unrounded ending equity.

| Variant | W / T / L | Original start ΔCAGR | ΔCAGR | ΔMax DD | ΔSharpe |
|---|---|---:|---|---|---|
| base_v1_5 | 18 / 0 / 2 | +5.23 | +8.15 [-7.75, +18.34] | +1.33 [-6.98, +5.71] | +0.16 [-0.21, +0.43] |
| no_buy_above_30pct_36d | 14 / 0 / 6 | +8.91 | +0.24 [-16.42, +20.17] | +4.83 [+0.97, +8.66] | +0.04 [-0.31, +0.44] |
| sell_above_30pct_36d | 0 / 0 / 20 | -7.08 | -5.28 [-26.84, -2.47] | +7.36 [+1.20, +12.92] | +0.01 [-0.44, +0.19] |
| wait_under_resistance | 16 / 0 / 4 | +25.54 | +7.26 [-9.14, +25.54] | +1.08 [-2.12, +5.01] | +0.07 [-0.25, +0.41] |
| two_closes_above_resistance | 16 / 0 / 4 | +12.60 | +10.00 [-9.50, +32.51] | +2.80 [-0.25, +8.06] | +0.20 [-0.23, +0.70] |
| sell_failed_breakout | 0 / 20 / 0 | +0.00 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| two_closes_and_sell_failed | 15 / 0 / 5 | +4.77 | +7.78 [-13.19, +11.84] | +5.37 [-1.25, +7.65] | +0.23 [-0.30, +0.32] |
| wait_res_and_sell_failed | 9 / 0 / 11 | +6.00 | -3.55 [-13.76, +17.36] | +2.22 [-2.77, +7.33] | -0.09 [-0.38, +0.35] |
| kell_crossback_exit | 7 / 0 / 13 | +1.89 | -5.36 [-16.83, +10.27] | -2.46 [-6.71, +1.08] | -0.17 [-0.41, +0.22] |
| kell_base_n_break_entry | 0 / 0 / 20 | -19.14 | -31.55 [-44.27, -15.22] | +13.55 [+5.93, +17.52] | -0.77 [-1.14, -0.15] |
| kell_wedge_pop_entry | 0 / 0 / 20 | -20.58 | -28.34 [-38.86, -15.10] | +10.25 [+4.53, +16.37] | -0.65 [-0.89, -0.30] |
| kell_full | 0 / 0 / 20 | -14.97 | -24.52 [-40.48, -11.46] | +0.95 [-3.62, +5.52] | -0.57 [-1.00, -0.26] |
| buffer_200d_1pct | 1 / 19 / 0 | +0.00 | +0.00 [+0.00, +10.16] | +0.00 [+0.00, +4.12] | +0.00 [+0.00, +0.23] |
| buffer_200d_2pct | 1 / 18 / 1 | -4.01 | +0.00 [-4.01, +10.16] | +0.00 [-2.44, +4.12] | +0.00 [-0.17, +0.23] |
| buffer_200d_3pct | 1 / 18 / 1 | -4.01 | +0.00 [-4.01, +10.16] | +0.00 [-2.44, +4.12] | +0.00 [-0.17, +0.23] |
| sell_all_in_correction | 19 / 0 / 1 | +13.12 | +12.79 [-5.69, +25.80] | +2.61 [-3.41, +6.81] | +0.34 [-0.10, +0.62] |
| sell_all_weak_breadth | 1 / 0 / 19 | -10.47 | -15.34 [-24.66, +6.17] | -1.31 [-8.58, +3.43] | -0.36 [-0.51, +0.17] |
| sell_all_correction_and_weak_breadth | 14 / 0 / 6 | +18.59 | +0.27 [-18.47, +18.59] | -3.53 [-7.81, +1.14] | -0.01 [-0.46, +0.33] |
| shorts_in_correction | 12 / 0 / 8 | +2.27 | +1.73 [-21.21, +19.06] | -2.70 [-8.18, +2.53] | -0.04 [-0.49, +0.40] |
| shorts_always | 1 / 0 / 19 | -5.87 | -16.13 [-29.97, +7.34] | -2.56 [-8.10, +6.76] | -0.46 [-0.74, +0.12] |
| garch_position_size | 0 / 0 / 20 | -6.97 | -14.88 [-28.29, -2.03] | +14.96 [+9.97, +18.61] | +0.05 [-0.32, +0.36] |
| ewma_position_size | 0 / 0 / 20 | -7.03 | -15.44 [-27.73, -2.87] | +11.77 [+7.48, +15.02] | +0.06 [-0.27, +0.35] |
| garch_exposure | 8 / 0 / 12 | +12.36 | -3.33 [-20.84, +20.01] | +1.48 [-2.26, +10.17] | +0.01 [-0.42, +0.53] |
| ewma_exposure | 16 / 0 / 4 | +1.71 | +4.34 [-8.82, +17.50] | -0.97 [-5.49, +4.74] | +0.10 [-0.24, +0.36] |
| rebound_sleeve | 11 / 0 / 9 | +5.62 | +2.64 [-20.26, +26.58] | +0.84 [-6.34, +10.84] | +0.11 [-0.41, +0.71] |
| rebound_sleeve_below_200d | 13 / 0 / 7 | -5.66 | +3.52 [-14.32, +24.62] | +2.72 [-6.11, +9.53] | +0.13 [-0.28, +0.55] |
| rebound_sleeve_no_stop | 10 / 0 / 10 | +2.54 | -0.06 [-18.65, +19.26] | +0.93 [-5.92, +10.36] | +0.04 [-0.36, +0.49] |


## Pairs trading (same-sector, Engle-Granger + Ornstein-Uhlenbeck)

Yearly formation on 504 sessions, entry |z|>2, exit |z|<0.5, stop |z|>4, dollar-neutral 5% legs, 0.1% per fill, 2% borrow. Passes only with a positive return and Sharpe ≥ 0.5 in every period.

| Method | Period | Pairs/year | CAGR | Sharpe | Max DD | Trades | Win rate | Corr. S&P |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pairs_static | 2014-01-01 → 2018-01-01 | 8,8,5 | -3.16 | -1.06 | -10.05 | 65 | 33.8 | -0.01 |
| pairs_static | 2018-01-01 → 2022-01-01 | 10,8,8,10 | -1.5 | -0.35 | -8.81 | 142 | 33.1 | 0.15 |
| pairs_static | 2022-01-01 → now | 10,7,10,7,4 | -0.19 | -0.02 | -8.09 | 156 | 39.7 | 0.15 |
| pairs_static | **fails** | | | | | | | |
| pairs_kalman | 2014-01-01 → 2018-01-01 | 8,8,5 | -0.29 | -0.05 | -8.36 | 173 | 46.8 | -0.03 |
| pairs_kalman | 2018-01-01 → 2022-01-01 | 10,8,8,10 | -1.16 | -0.35 | -6.62 | 303 | 45.2 | 0.07 |
| pairs_kalman | 2022-01-01 → now | 10,7,10,7,4 | -2.33 | -0.6 | -13.51 | 265 | 51.7 | -0.0 |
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
| 2022-01-03 → 2026-12-01 | buy_and_hold | — | 9.55% | — | — | — |
| 2022-01-03 → 2026-12-01 | codex_20d_5d_long_short | 0/20 | -9.37% | -21.30 [-26.61, -18.70] | -1.39 | -21.46 |
| 2022-01-03 → 2026-12-01 | codex_20d_5d_long_only | 0/20 | 1.57% | -10.72 [-14.10, -9.07] | -0.52 | +13.57 |
| 2022-01-03 → 2026-12-01 | trend_200d | 0/20 | 8.21% | -3.93 [-6.86, -3.04] | +0.02 | +12.60 |
| 2022-01-03 → 2026-12-01 | codex_intraday_account | 0/20 | -24.49% | -36.76 [-41.06, -33.94] | -5.03 | -50.88 |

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
| 2022-01-03 → 2026-11-30 | all | 818 | 61% | +1.56% | +2.34% | +0.74% | +0.98% | -35.64% | -12.39% | 19% |
| 2022-01-03 → 2026-11-30 | above_sma200 | 71 | 55% | +0.68% | +1.01% | -0.39% | +0.12% | -13.90% | -8.83% | 11% |
| 2022-01-03 → 2026-11-30 | below_sma200 | 743 | 62% | +1.63% | +2.47% | +0.81% | +1.01% | -26.68% | -12.34% | 19% |
| 2022-01-03 → 2026-11-30 | all_no_stop | 774 | 64% | +1.96% | +2.58% | +1.02% | +1.13% | -31.48% | -13.42% | 0% |
| 2022-01-03 → 2026-11-30 | below_sma200_no_stop | 703 | 65% | +2.04% | +2.72% | +1.09% | +1.21% | -29.38% | -13.40% | 0% |
| 2022-01-03 → 2026-11-30 | at_weekly_sma200 | 132 | 61% | +1.35% | +2.09% | +0.65% | +0.87% | -12.47% | -10.68% | 16% |
| 2022-01-03 → 2026-11-30 | at_weekly_sma200_no_stop | 132 | 62% | +1.46% | +2.09% | +0.76% | +0.96% | -21.46% | -10.33% | 0% |

Passes: all yes, above_sma200 no, below_sma200 yes, all_no_stop yes, below_sma200_no_stop yes, at_weekly_sma200 no, at_weekly_sma200_no_stop no

NVDA in November 2026 under this rule (with the 8% stop): signal 2026-11-16 at 156.14 (-3.5 ATR) → stop on 2026-11-20, -19.76%

NVDA's 200-week average on 2026-11-30: 123.87.

## Thermometer "Panic · buy": buy the leader

Signal: the thermometer (market_pulse.py, rebuilt without Fear & Greed) closes under 20; one signal per episode (63 sessions apart). Bought at the next close; 0.1% per side. Leader: highest 21/200-day average ratio in the universe on the signal day; top5: the five highest. Today's universe, so stock baskets are flattered by survivorship.

Rebuilt thermometer on 2026-11-30: 41.5.

### First panic close

| Sessions | Signals | Leader mean / median | Top 5 mean / median | Universe mean | S&P 500 mean / median | Leader beats S&P | Leader worst |
|---:|---:|---|---|---:|---|---:|---:|
| 21 | 6 | +6.9% / +5.8% | +6.3% / +3.4% | +5.6% | +4.2% / +5.0% | 3/6 | -15.1% |
| 63 | 6 | +42.1% / +39.3% | +31.2% / +29.9% | +18.3% | +11.7% / +11.5% | 6/6 | +22.9% |
| 126 | 6 | +69.2% / +74.3% | +66.6% / +38.4% | +27.2% | +13.5% / +15.1% | 5/6 | -7.1% |
| 252 | 6 | +139.3% / +74.9% | +73.9% / +52.4% | +44.9% | +21.7% / +25.4% | 4/6 | -6.4% |

Signals: 2015-08-24 (heat 6.6, leader NFLX: 63 sessions +22.9%, S&P +11.5%); 2016-01-15 (heat 19.0, leader NVDA: 63 sessions +33.1%, S&P +11.4%); 2018-12-19 (heat 19.6, leader TTD: 63 sessions +67.9%, S&P +13.2%); 2020-03-09 (heat 8.0, leader TSLA: 63 sessions +45.5%, S&P +11.1%); 2022-03-07 (heat 14.7, leader DVN: 63 sessions +33.1%, S&P -0.4%); 2025-04-04 (heat 5.2, leader RHM: 63 sessions +50.0%, S&P +23.5%); 2026-11-20 (heat 15.7, leader MRNA: 63 sessions —, S&P —)

### First close back above 20

| Sessions | Signals | Leader mean / median | Top 5 mean / median | Universe mean | S&P 500 mean / median | Leader beats S&P | Leader worst |
|---:|---:|---|---|---:|---|---:|---:|
| 21 | 6 | +21.2% / +13.5% | +13.0% / +12.9% | +7.2% | +4.4% / +3.9% | 4/6 | -15.6% |
| 63 | 6 | +49.4% / +33.6% | +50.7% / +30.8% | +17.3% | +10.3% / +13.3% | 6/6 | +5.3% |
| 126 | 6 | +59.8% / +66.8% | +85.8% / +50.3% | +27.7% | +13.3% / +18.6% | 5/6 | -20.8% |
| 252 | 6 | +122.7% / +77.9% | +98.1% / +64.4% | +46.9% | +22.3% / +26.6% | 3/6 | -17.2% |

Signals: 2015-08-26 (heat 20.4, leader NFLX: 63 sessions +5.3%, S&P +4.9%); 2016-01-22 (heat 25.3, leader NVDA: 63 sessions +28.5%, S&P +11.0%); 2019-01-02 (heat 22.0, leader TTD: 63 sessions +80.4%, S&P +17.4%); 2020-04-14 (heat 26.6, leader MRNA: 63 sessions +114.9%, S&P +15.7%); 2022-03-09 (heat 21.2, leader DVN: 63 sessions +30.4%, S&P -5.9%); 2025-04-09 (heat 20.1, leader RHM: 63 sessions +36.7%, S&P +18.8%); 2026-11-23 (heat 29.5, leader MRNA: 63 sessions —, S&P —)

### S&P 500 leaders, point in time

Members on the signal day from the fja05680/sp500 history (including companies that later left the index); leader = highest 21/200-day average ratio among members with 200 sessions of prices. Members without Yahoo prices (mostly delisted later) are counted and left out, so a little survivorship remains.

#### First panic close

| Sessions | Signals | Leader mean / median | Top 5 mean | Top 10 mean | All members mean | S&P 500 mean | Leader beats S&P | Leader worst |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 21 | 6 | +9.2% / +2.0% | +7.2% | +5.5% | +3.7% | +4.2% | 3/6 | -0.5% |
| 63 | 6 | +35.8% / +33.1% | +21.1% | +16.7% | +12.1% | +11.7% | 5/6 | +3.7% |
| 126 | 6 | +55.9% / +50.4% | +20.8% | +16.1% | +12.8% | +13.5% | 4/6 | -7.1% |
| 252 | 6 | +75.0% / +44.9% | +31.6% | +27.3% | +26.1% | +21.7% | 4/6 | -6.4% |

Signals: 2015-08-24 (368/500 members priced; leader NFLX, 63 sessions +22.9%; top 5 NFLX, AMZN, UAA, EXPE, REGN); 2016-01-15 (373/504 members priced; leader NVDA, 63 sessions +33.1%; top 5 NVDA, HRL, FSLR, AMZN, TSN); 2018-12-19 (417/505 members priced; leader MKC, 63 sessions +3.7%; top 5 MKC, CHD, LLY, AAP, TRIP); 2020-03-09 (435/505 members priced; leader NVDA, 63 sessions +38.4%; top 5 NVDA, AMD, REGN, DVA, LRCX); 2022-03-07 (458/505 members priced; leader DVN, 63 sessions +33.1%; top 5 DVN, APA, OXY, HAL, COP); 2025-04-04 (485/503 members priced; leader PLTR, 63 sessions +83.5%; top 5 PLTR, TPR, GILD, EQT, VRSN); 2026-11-20 (498/503 members priced; leader MRNA, 63 sessions —; top 5 MRNA, CRL, VEEV, RVTY, CRWD)

#### First close back above 20

| Sessions | Signals | Leader mean / median | Top 5 mean | Top 10 mean | All members mean | S&P 500 mean | Leader beats S&P | Leader worst |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 21 | 6 | +7.8% / +7.9% | +5.7% | +5.0% | +4.8% | +4.4% | 3/6 | -15.6% |
| 63 | 6 | +28.1% / +25.9% | +15.3% | +12.7% | +11.6% | +10.3% | 5/6 | +5.3% |
| 126 | 6 | +38.0% / +19.0% | +18.2% | +12.7% | +14.1% | +13.3% | 3/6 | -20.8% |
| 252 | 6 | +52.0% / +3.5% | +27.6% | +17.5% | +28.3% | +22.3% | 2/6 | -17.2% |

Signals: 2015-08-26 (368/500 members priced; leader NFLX, 63 sessions +5.3%; top 5 NFLX, AMZN, UAA, EXPE, MLM); 2016-01-22 (374/505 members priced; leader NVDA, 63 sessions +28.5%; top 5 NVDA, HRL, FSLR, EXR, AMZN); 2019-01-02 (418/505 members priced; leader CHD, 63 sessions +13.2%; top 5 CHD, MKC, AZO, LLY, MRK); 2020-04-14 (437/505 members priced; leader REGN, 63 sessions +23.4%; top 5 REGN, KR, NVDA, NEM, AMD); 2022-03-09 (458/505 members priced; leader DVN, 63 sessions +30.4%; top 5 DVN, OXY, APA, HAL, CF); 2025-04-09 (485/503 members priced; leader PLTR, 63 sessions +68.0%; top 5 PLTR, TPR, GILD, EQT, VRSN); 2026-11-23 (498/503 members priced; leader MRNA, 63 sessions —; top 5 MRNA, CRL, VEEV, RVTY, CRWD)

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
| hold_63 | 6 | 1 | 0 | 63 | +11.7% / +12.9% | +10.2% | 3/6 | -5.7% |
| euphoria | 6 | 1 | 0 | 60 | +11.3% / +12.5% | +9.8% | 3/6 | -11.1% |
| euphoria_after_63 | 6 | 1 | 0 | 66 | +12.4% / +14.1% | +10.8% | 3/6 | -11.1% |
| euphoria_or_252 | 6 | 1 | 0 | 60 | +11.3% / +12.5% | +9.8% | 3/6 | -11.1% |
| euphoria_stop_basket_10 | 6 | 1 | 2 | 50 | +7.4% / +5.1% | +6.3% | 3/6 | -7.7% |
| euphoria_stop_basket_15 | 6 | 1 | 2 | 55 | +5.1% / +5.1% | +3.6% | 3/6 | -15.6% |
| euphoria_stop_spx_10 | 6 | 1 | 2 | 55 | +6.1% / +5.1% | +5.1% | 3/6 | -15.6% |

Per signal (euphoria): 2016-01-15 → 2016-04-04 (52 sessions): +8.9% vs S&P +9.8%; 2018-12-19 → 2019-03-22 (62 sessions): +16.0% vs S&P +13.5%; 2020-03-09 → 2020-07-23 (94 sessions): +23.0% vs S&P +12.3%; 2022-03-07 → 2023-02-03 (229 sessions): -11.1% vs S&P -0.8%; 2025-04-04 → 2025-07-01 (58 sessions): +29.8% vs S&P +22.4%; 2026-11-20 → 2026-11-30 (4 sessions, open): +1.2% vs S&P +1.5%

Per signal (euphoria_stop_basket_15): 2016-01-15 → 2016-04-04 (52 sessions): +8.9% vs S&P +9.8%; 2018-12-19 → 2019-03-22 (62 sessions): +16.0% vs S&P +13.5%; 2020-03-09 → 2020-03-24 (10 sessions, stopped): -9.6% vs S&P -15.1%; 2022-03-07 → 2022-06-14 (68 sessions, stopped): -15.6% vs S&P -10.4%; 2025-04-04 → 2025-07-01 (58 sessions): +29.8% vs S&P +22.4%; 2026-11-20 → 2026-11-30 (4 sessions, open): +1.2% vs S&P +1.5%

Per signal (euphoria_stop_spx_10): 2016-01-15 → 2016-04-04 (52 sessions): +8.9% vs S&P +9.8%; 2018-12-19 → 2019-03-22 (62 sessions): +16.0% vs S&P +13.5%; 2020-03-09 → 2020-03-13 (3 sessions, stopped): -3.6% vs S&P -5.9%; 2022-03-07 → 2022-06-14 (68 sessions, stopped): -15.6% vs S&P -10.4%; 2025-04-04 → 2025-07-01 (58 sessions): +29.8% vs S&P +22.4%; 2026-11-20 → 2026-11-30 (4 sessions, open): +1.2% vs S&P +1.5%

#### Buy only at a later close still in panic (the paper account's rule since 23 Nov 2026)

Same ten largest by weight, bought at the first close after the signal with the thermometer still under 20 (the close value stands in for the intraday check 20 minutes earlier); episodes without such a close within 63 sessions buy nothing. Skipped: 2026-11-20.

| Exit | Signals | Mean / median return | S&P 500 same span | Beats S&P | Worst |
|---|---:|---|---:|---:|---:|
| hold_63 | 5 | +13.7% / +15.5% | +12.0% | 3/5 | -5.7% |
| euphoria_or_252 | 5 | +13.3% / +16.0% | +11.4% | 3/5 | -11.1% |

Per signal (euphoria_or_252): bought 2016-01-15 → 2016-04-04: +8.9% vs S&P +9.8%; bought 2018-12-19 → 2019-03-22: +16.0% vs S&P +13.5%; bought 2020-03-09 → 2020-07-23: +23.0% vs S&P +12.3%; bought 2022-03-07 → 2023-02-03: -11.1% vs S&P -0.8%; bought 2025-04-04 → 2025-07-01: +29.8% vs S&P +22.4%
