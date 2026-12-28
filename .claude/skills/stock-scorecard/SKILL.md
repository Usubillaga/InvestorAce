---
name: stock-scorecard
description: InvestorAce "stock scorecard" (landscape PNG + PDF, English) after a company reports — independent score with its label bar, Q3-style results table, cycle-normalized cash valuation with Bear/Base/Bull, Buy/Strong Buy zones and the FCF the price implies, a cash-flow chart, guidance/watch lines and the InvestorAce model line. Use it when the user asks for a scorecard, sends a scorecard image (LULU, LYB) and asks for another ticker, or wants the post-earnings verdict as an image. For the model-signal-vs-DCF card use stock-snapshot; for the long earnings infographic use the earnings-infographic skill.
---

# Stock scorecard

`stock_scorecard.py` renders `scorecards/<TICKER>.json` (shape: `scorecards/LYB.json`, `scorecards/LULU.json`).
You write the facts; the script computes everything that is arithmetic.

## Computed, never typed

- Scenario values: `FCF / rate / economic shares`, no growth.
- Buy = 20% and Strong Buy = 30% below Base, **rounded down** to cents.
- "Price implies $X annual FCF" = price × shares × Base rate.
- The label next to the independent score comes from the score scale (≥8.5 Strong Buy, ≥7 Buy,
  ≥5.5 Hold Positive, ≥3.5 Hold Negative, else Sell). A score that would round across a boundary
  is shown with two decimals.
- The euro line (non-EUR listings): Base, Buy, Strong Buy and price divided by `fx_eur.per_eur`
  (units of the listing currency per euro, with its `asof` date); zones rounded down after conversion.
- The InvestorAce line ("Dec 8 build: Buy 7.06; review required" or "not listed; no official score")
  comes from the latest build in `history/runs/`.

## Facts you supply (primary sources only)

- `results.rows`: 5–7 rows with YoY change and tone (pos/neg). Derived figures say so.
- `valuation.scenarios`: Bear/Base/Bull annual equity FCF after stock pay and a rate; `shares_m`
  economic shares. Cyclicals: normalize over the cycle, not a TTM with working-capital releases.
- `chart`: `columns` for an FCF history, `bars` for a cash-flow-quality bridge.
- `watch.lines`, `footnote`, `sources`, and `notes` for anything taken from a user image and not
  re-verified.
- `fx_eur`: `{"per_eur": 1.08926, "asof": "Dec 9"}` for every non-EUR listing, from a dated FX quote.
- `score`: your independent 0–10 score. Say in the reply how you set it.
- `stage`: **always** (user's rule, 12 Dec 2026), e.g. `{"value": 4, "asof": "Dec 11"}` — Weinstein stage
  (1 above a falling 40W SMA, 2 above a rising, 3 below a rising, 4 below a falling) from the latest buy-zone map or
  completed weekly closes. If it cannot be determined, leave it out: the card then shows "STAGE — not recorded".

## MarketScreener: manual cross-check only

User's decision (10 Dec 2026): MarketScreener may be used to **check one figure by hand** (consensus, share count, report date) when the primary source is unclear. It is never the source of a card figure, never cited in `sources` as the origin of a number, and never read automatically (no API; its terms do not allow scraping). If it disagrees with the filing, the filing wins; note the difference in `notes`.

## Run

`python stock_scorecard.py TICKER` → `earnings/<ticker>-scorecard-<date>.html/.png/.pdf`.

Spanish card: write `scorecards/<TICKER>.es.json` with `"lang": "es"`, the same numbers as the English file and Spanish text (decimal comma, "US$ 3.380M"), then `python stock_scorecard.py TICKER --lang es` → `earnings/<ticker>-scorecard-es-<date>.*`. Labels, column heads, scenario names, euro line and model line are translated by the script.
Look at the PNG before sending it. InvestorAce branding only.

## Growth the price implies (owner decision, 26 Dec 2026, not tested in advance)

Optional `valuation.expectations` replaces the no-growth Buy / Strong Buy zones on the card with a reverse DCF:
the yearly FCF growth for 10 years (then 2.5%) from Base FCF at the Base rate that the price needs, next to the
company's own trend rows (`"trend": true`, from 10-K series, e.g. 3-year-average FCF and 5-year sales CAGR).
The verdict is computed: below / within / above the trend range (±2 points). Rows take `label`, `growth`,
optional `fcf_bn` and `terminal` (0 for a pure no-growth row). Cyclicals: use flat cycle rows (10-year average,
mid-cycle, peak) and a `header`; no growth trend. Display only; the model signal is unchanged.
Shape: `scorecards/MSFT.json`, `scorecards/ETN.json`, `scorecards/CVX.json`.
