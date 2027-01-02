# InvestorAce decision behavior

The user requested the v17 opportunity methodology and, on 2026-11-04, its
review; v18 keeps its structure and changes the weights below.

- The main ranking and automatic five-label signal use `opportunity.py`:
  financial quality 45%, valuation/expectations 25% (FCF yield and reverse-DCF
  expectations 7.5% each, P/E 10%), current macro 15%, growth 10%, shareholder
  returns/dilution 5%. FCF yield and reverse DCF are both FCF / price; do not
  give them separate full weights again without new evidence.
- Show Strong Buy, Buy, Hold Positive, Hold Negative and Sell when supported
  by the calculation. A pending analyst review must not hide the automatic
  model label; show review status separately. Do not describe an automatic
  label as an independently approved purchase recommendation.
- Preserve defensive/cyclical/growth/income profiles and all five regime
  fits. Highlight the actual current regime from the dated macro snapshot.
  The macro component scores the fit weighted over the regimes the reading
  could be in (`macro.regime_weights`, calibrated one-month score spread);
  the regime itself is read from 21-session mean market impulses.
  A build downloads the market series once, first. If Yahoo refuses them, stored closes at most 5 calendar days old
  are used and dated on the page (`macro.carry_series`); VIX is never carried.
  Companies without a stored financial packet are requested next, before the universe is priced (`engine.first_financials`).
  If Yahoo has no exchange rate, the Federal Reserve's H.10 rate at most 14 days old is used (`engine.fed_fx`); if it
  refuses statements, a newer quarter still comes from the SEC.
  Alpaca is the last price source for US stocks (`engine.last_resort_price`): only after Yahoo and every stored quote
  failed, only with the owner's two secrets. Its terms forbid redistribution; the owner answers for that (30 Dec 2026).
  The chart scan (`chart-scan.html`, 1 Jan 2027) shows two years of daily candles: Yahoo, then the copy online up to 10
  days old, then Alpaca under the same owner decision; never TradingView. It is display only, shows losing signals too,
  and keeps the comparison with random entries beside them. Its forecast (2 Jan 2027) shows measured shares and ranges of
  all stocks beside the rate without indicators, never a single target. Premarket and after-hours prices
  (`extended_hours.py`, branch `live-prices`, written only by extended-hours.yml; Yahoo, then Alpaca)
  are display only as well.
- Missing inputs remain unknown. A robust label can span a bounded partial
  score, but no midpoint score or neutral input is fabricated. Stale quotes
  withdraw price-dependent labels, including in an already-open browser.
- Keep legacy score APIs, frozen history, primary research, sources, alerts
  and open objections. Reconfiguration never resolves an old objection by
  assertion and never deletes Zoetis or other universe members.
- Common-equity inputs (`equity_basis.py`): cash after paid preferred
  dividends, or the same-window declared dividend while the preferred balance
  moves less than 5%; continuing operations when a material disposal (above 5%)
  is separated in the provider rows, otherwise the window stays blocked.
  Issuer bridges in `source_reviews.json` are dated per reporting window and
  never roll forward; the build's input-gap list names the windows that need
  a new issuer check.
- The valuation cash flow (FCF yield, reverse DCF, no-growth value, Buy-up-to)
  deducts same-window stock-based compensation, which operating cash flow adds
  back. An unreported amount is not estimated: nothing is deducted and the
  output says so. Reported cash ratios (FCF margin, cash conversion) and the
  component weights are unchanged.
- Antero Resources, Zoetis and WKL are calibration cases for behavior, not
  hardcoded recommendations. Commodity peak multiples do not substitute for
  multi-year valuation inputs. A low P/E alone is insufficient.

Implementation rationale and validation cases are in
`docs/superpowers/specs/2026-10-28-opportunity-score-design.md`.
- Acceptance bar for studies (owner's decision, 28 Dec 2026, not tested in
  advance and taken after the results of `investor_buys_study.py` were known):
  new studies may pass, and a passing result may change a model rule, from
  Newey-West t >= 1.5 (2.0-2.75 before). Mean excess above zero, both halves
  positive and an edge over comparable stocks stay required. With t >= 1.5 a
  signal without any edge passes one such test in about 16 (one in about 160
  with 2.5), so a report names its bar, and results judged after the change
  say so. Finished reports and running paper watches keep the bar they were
  started with. The bar alone changes no weight or label of the model.
- Followed investors (owner's decision, 28 Dec 2026, not tested in advance and
  taken after the results of `investor_each_study.py` were known): purchases by
  Druckenmiller, Tepper and Hohn, and no other famous investor, are a signal.
  They mark stocks in `investor-paper/` and the weekly digest and change no
  score, label or weight. 3 of 21 investors passed at t >= 1.5; luck alone gives
  1.0 on average and up to 4 in 95% of draws.
