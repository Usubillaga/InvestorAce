"""InvestorAce™ study: floor_combo_study.py with an 18-month SMA instead of 36 (owner, 27 Dec 2026: "Mide también con
la SMA 18").

Everything else is identical: the same signs, groups, baselines and pass rules, with the monthly trend read from the
18-month SMA (higher than 3 months earlier = up; close below it = down). Written before the 36-month result was known.
It is a second attempt at the same question, so its bar is t >= 2.75 instead of 2.5 (the 2.5 bar's one-sided chance
split over two tries). Research only: no rule in InvestorAce reads this.
"""
import floor_combo_study as fc

SMA_M, T_DECIDE = 18, 2.75


def configure():
    """Point floor_combo_study at the 18-month SMA, the stricter bar and its own result files."""
    base_report = fc.report
    fc.SMA_M, fc.T_DECIDE = SMA_M, T_DECIDE
    fc.OUT_JSON = fc.ROOT / 'backtests' / 'floor_combo_18.json'
    fc.OUT_MD = fc.ROOT / 'backtests' / 'floor_combo_18.md'
    fc.report = lambda r, meta: base_report(r, meta).replace('36-month', '18-month')


if __name__ == '__main__':
    configure()
    fc.main()
