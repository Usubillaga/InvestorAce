"""Issuer-checked current-window comparison next to the official label (research only).

The official v18.1 label reads revenue growth and share change from the last two fiscal years and takes
trailing cash flow and the provider share count as reported. When an issuer check in source_reviews.json
documents for the same financial period (a) the latest quarter's revenue growth, (b) the year-on-year change
in economic shares, (c) one-off items inside the trailing figures or (d) a share class the provider omits,
this module recomputes the same model with those inputs and returns the result beside the official one.
It never changes the official score, label, ranking or price thresholds.

A comparison applies only to the financial period it was checked for, like the common-equity bridges:
a newer packet hides it until the issuer check is renewed.
"""
import copy

import autoscore
from integrity import finite_number, positive_number

VERSION = 'current-shadow-v1'
FCF_KEYS = ('fcf', 'common_fcf', 'fcf_before_stock_compensation', 'valuation_fcf')
INCOME_KEYS = ('net_income', 'common_net_income', 'valuation_net_income')


def section(entry):
    """The register's comparison inputs for one issuer, or None."""
    shadow = ((entry or {}).get('valuation') or {}).get('current_shadow')
    return shadow if isinstance(shadow, dict) else None


def validate(shadow, *, entry_asof):
    """Raise ValueError for an unusable section (called by source_review.load)."""
    from source_review import _date, _url
    if _date(shadow['period_end']) > entry_asof or _date(shadow['checked_at']) > entry_asof:
        raise ValueError('Current-window comparison postdates its issuer cutoff')
    for key in ('quarter_revenue_growth_pct', 'share_change_pct'):
        if key in shadow and finite_number(shadow[key]) is None:
            raise ValueError(f'Current-window comparison {key} must be a finite number')
    if 'economic_shares' in shadow and positive_number(shadow['economic_shares']) is None:
        raise ValueError('Economic shares must be positive')
    codes = set()
    for item in shadow.get('one_off', []):
        if (not isinstance(item.get('code'), str) or not item['code'] or item['code'] in codes
                or not isinstance(item.get('reason'), str) or not item['reason'].strip()):
            raise ValueError('One-off items need a unique code and a reason')
        codes.add(item['code'])
        for key in ('fcf', 'net_income', 'operating_income'):
            if finite_number(item.get(key)) is None:
                raise ValueError('One-off amounts must be finite numbers in the statement currency')
    if not shadow.get('sources'):
        raise ValueError('Current-window comparison requires sources')
    for source in shadow['sources']:
        _url(source['url'])
        if not source['title']:
            raise ValueError('Current-window comparison sources require titles')


def adjusted_row(row, shadow):
    """Copy of the model row with the issuer-checked inputs; (row, changes) or (None, reason)."""
    dynamic = (row or {}).get('dynamic_analysis') or {}
    if shadow.get('period_end') != dynamic.get('financial_period'):
        return None, 'issuer check is for another financial period'
    out = copy.deepcopy(row)
    dynamic = out['dynamic_analysis']
    inputs, metrics = dynamic.setdefault('inputs', {}), dynamic.setdefault('metrics', {})
    components = dynamic.setdefault('components', {})
    changes = []

    def note(key, label, before, after, reason, sourced=False):
        # sourced: the reason quotes the issuer register (left untranslated, like other source records)
        changes.append(dict(key=key, label=label, official=before, shadow=after, reason=reason, sourced=sourced))

    shares, economic = positive_number(inputs.get('shares')), positive_number(shares_value(shadow))
    if shares and economic and abs(economic / shares - 1) > 1e-9:
        f = economic / shares
        for key in ('market_cap', 'valuation_pe', 'reported_pe'):
            if finite_number(metrics.get(key)) is not None:
                metrics[key] *= f
        for key in ('fcf_yield_pct', 'earnings_yield_pct', 'cover_pct'):
            if finite_number(metrics.get(key)) is not None:
                metrics[key] /= f
        valuation = dynamic.setdefault('valuation', {})
        for key in ('ngv_per_share', 'dcf_per_share'):
            if finite_number(valuation.get(key)) is not None:
                valuation[key] /= f
        for scenario in valuation.get('scenarios') or []:
            if finite_number(scenario.get('value_per_share')) is not None:
                scenario['value_per_share'] /= f
        inputs['shares'] = economic
        note('shares', 'Shares (m)', shares / 1e6 if shares > 1e4 else shares,
             economic / 1e6 if economic > 1e4 else economic, shadow.get('shares_basis') or 'issuer share count',
             bool(shadow.get('shares_basis')))

    one_off = shadow.get('one_off') or []
    if one_off:
        cash = sum(finite_number(i['fcf']) for i in one_off)
        income = sum(finite_number(i['net_income']) for i in one_off)
        operating = sum(finite_number(i['operating_income']) for i in one_off)
        for key in FCF_KEYS:
            if finite_number(inputs.get(key)) is not None:
                inputs[key] -= cash
        for key in INCOME_KEYS:
            if finite_number(inputs.get(key)) is not None:
                inputs[key] -= income
        if finite_number(inputs.get('operating_income')) is not None:
            inputs['operating_income'] -= operating
        revenue = positive_number(inputs.get('revenue'))
        cap = positive_number(metrics.get('market_cap'))
        reason = '; '.join(i['reason'] for i in one_off)
        if revenue and finite_number(inputs.get('fcf')) is not None:
            before = metrics.get('fcf_margin_pct')
            metrics['fcf_margin_pct'] = 100 * inputs['fcf'] / revenue
            components['c'] = autoscore._band(metrics['fcf_margin_pct'], autoscore.CASHGEN, default=None)
            note('c', 'FCF margin %', before, metrics['fcf_margin_pct'], reason, True)
        if revenue and finite_number(inputs.get('operating_income')) is not None:
            before = metrics.get('operating_margin_pct')
            metrics['operating_margin_pct'] = 100 * inputs['operating_income'] / revenue
            components['p'] = autoscore._band(metrics['operating_margin_pct'], autoscore.PROFIT, default=None)
            note('p', 'Operating margin %', before, metrics['operating_margin_pct'], reason, True)
        if cap and finite_number(inputs.get('valuation_fcf')) is not None:
            before = metrics.get('fcf_yield_pct')
            metrics['fcf_yield_pct'] = 100 * inputs['valuation_fcf'] / cap
            note('fcfy', 'FCF yield %', before, metrics['fcf_yield_pct'], reason, True)
        earnings = finite_number(inputs.get('valuation_net_income'))
        if cap and earnings is not None:
            before = metrics.get('valuation_pe')
            metrics['valuation_pe'] = cap / earnings if earnings > 0 else None
            metrics['earnings_yield_pct'] = 100 * earnings / cap
            note('pe', 'P/E', before, metrics['valuation_pe'], reason, True)
        common = finite_number(inputs.get('common_net_income'))
        if common and common > 0 and finite_number(inputs.get('fcf')) is not None:
            metrics['cash_conversion_pct'] = 100 * inputs['fcf'] / common

    growth = finite_number(shadow.get('quarter_revenue_growth_pct'))
    if growth is not None:
        note('g', 'Revenue growth %', metrics.get('revenue_growth_pct'), growth,
             'latest quarter vs. the same quarter a year earlier, instead of the last fiscal year')
        metrics['revenue_growth_pct'] = growth
        components['g'] = autoscore._band(growth, autoscore.GROWTH, default=None)

    change = finite_number(shadow.get('share_change_pct'))
    if change is not None:
        old_change = finite_number(metrics.get('share_change_pct'))
        old_yield = finite_number(metrics.get('shareholder_yield_pct'))
        dividends = (old_yield - max(0., -old_change)) if old_yield is not None and old_change is not None else None
        note('d', 'Share change %', old_change, change, shadow.get('share_change_basis') or 'issuer share count',
             bool(shadow.get('share_change_basis')))
        metrics['share_change_pct'] = change
        components['d'] = autoscore._band(change, autoscore.DILUTION, default=None)
        if dividends is not None:
            returns = max(0., dividends) + max(0., -change)
            note('r', 'Shareholder yield %', old_yield, returns, 'dividends plus net buybacks over the same window')
            metrics['shareholder_yield_pct'] = returns
            components['r'] = autoscore._band(returns, autoscore.RETURNS, default=None)
    return out, changes


def shares_value(shadow):
    return shadow.get('economic_shares')


def compare(official, row, entry, *, assess, thresholds):
    """`official` plus `current_shadow`; `assess(row)` and `thresholds(row)` run the official model."""
    shadow = section(entry)
    if not shadow or not official or official.get('withdrawn'):
        return official
    adjusted, changes = adjusted_row(row, shadow)
    base = dict(version=VERSION, period=shadow.get('period_end'), checked_at=shadow.get('checked_at'),
                sources=[s['url'] for s in shadow.get('sources', [])])
    if adjusted is None:
        return dict(official, current_shadow=dict(base, status='STALE', reason=changes))
    import opportunity
    requoted = opportunity._at_price(adjusted, adjusted.get('price')) or adjusted   # reverse DCF on new cash and shares
    result = assess(requoted)
    levels = thresholds(requoted) or {}
    return dict(official, current_shadow=dict(
        base, status='COMPARED', score=result.get('score'), label=result.get('label'),
        bounds=[result.get('score_lower'), result.get('score_upper')], buy=levels.get('buy'),
        changes=changes, differs=result.get('label') != official.get('label'),
        components={c['key']: c['value'] for c in result.get('components', [])}))
