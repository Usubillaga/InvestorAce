"""InvestorAce™ study: which way does the price leave a heavy-volume day (owner, 28 Dec 2026: "the question is where the
price goes afterwards, it has to take a direction").

volume_day_study.py measures the average after the day. This one waits for the market to choose: the first close above
the heavy day's high (up) or below its low (down) within 10 sessions, and then asks whether that direction goes on.
Universe, liquidity, volume bands, comparison stocks and t are those of volume_day_study.py.

Fixed before the results of either study were known:
  part 1     how often the first break is up, down or missing, against every liquid day of the same stocks
  part 2     entry at the open after the break, return to the close 10 sessions after the break; edge = minus the
             mean of all liquid stocks after the break day
  judged     four cells (down or up day x break up or down), volume 2x to 3x, all stocks
  passes     the edge has the sign of the break in 2000-2012 and 2013-now, and |t| >= 1.5 (Newey-West, 10 lags)
