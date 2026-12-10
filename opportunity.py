"""Versioned, automatic discounted-quality signal; analyst approval is separate.

All calculations consume dated input packets. Missing contributions retain
their attainable intervals; no midpoint or neutral category is invented.
"""
import copy
from datetime import date, timedelta, timezone

import assessment
import autoscore
from integrity import finite_number, positive_number


VERSION = 'opportunity-v18.1'
PRICE_METRICS = ('valuation_pe','reported_pe','fcf_yield_pct','market_cap','cover_pct',
                 'earnings_yield_pct','shareholder_yield_pct')
# v18: free-cash-flow yield and reverse-DCF expectations are both functions of
# FCF / price (correlation 0.88 across the 2026-11-04 universe) and together
# explained 62% of the score's variance at 15% + 15%, against 12% for the whole
# quality block. They now share one 15% cash-valuation weight; the freed 15%
# goes to financial quality in its former 40/35/25 proportions. Valuation
# (cash 15% + P/E 10%) and quality then explain 45% and 39% of the variance.
WEIGHTS = dict(p=.18, c=.16, b=.11, fcfy=.075, pe=.10, expectations=.075,
               g=.10, r=.03, d=.02, macro=.15)
QUALITY, VALUATION = ('p', 'c', 'b'), ('fcfy', 'pe', 'expectations')
LABELS = dict(p='Operating profitability', c='Cash generation', b='Balance sheet',
    fcfy='Free cash flow yield', pe='Earnings valuation', expectations='Priced-in growth',
    g='Revenue growth', r='Shareholder returns', d='Dilution', macro='Current regime fit')
REGIMES = ('GOLDILOCKS', 'REFLATION', 'INFLATION', 'STAGFLATION', 'RECESSION')
FINANCIAL_MAX_AGE_DAYS = 550
DEFENSIVE = {'Info Svcs','Animal Health','Healthcare','Health Ins','Pharma','Staples',
             'Consumer Defensive','Utilities','MedTech','Health Data'}
GROWTH = {'Software','Technology','Semis','AI Infra','Platform','Space','Biotech',
          'Ad Tech','AdTech','Health Data'}
CYCLICAL = {'Consumer Cyclical','Industrials','Automotive','Aerospace','Luxury',
            'Apparel','Restaurant','Media','Real Estate','REIT','Banks','Materials','Energy'}


def label(score):
    score = finite_number(score)
    if score is None or not 0 <= score <= 10:
        return None
    for ceiling, name in ((3.5,'Sell'),(5.5,'Hold Negative'),(7.,'Hold Positive'),
                          (8.5,'Buy'),(float('inf'),'Strong Buy')):
        if score < ceiling:
            return name


def curve(value, knots):
    value = finite_number(value)
    if value is None:
        return None
    if value <= knots[0][0]:
        return knots[0][1]
    for (x0,y0),(x1,y1) in zip(knots,knots[1:]):
        if value <= x1:
            return y0 + (y1-y0)*(value-x0)/(x1-x0)
    return knots[-1][1]


def financial_current(period, as_of):
    try:
        age = (as_of.astimezone(timezone.utc).date()-date.fromisoformat(period)).days
        return 0 <= age <= FINANCIAL_MAX_AGE_DAYS
    except (TypeError,ValueError):
        return False


def profile(row, values, metrics):
    sector = row.get('sector')
    tags = []
    if sector in DEFENSIVE:
        tags.append('DEFENSIVE')
    if row.get('midcycle') or sector in ('Energy','Materials'):
        tags += ['CYCLICAL','COMMODITY']
    elif sector in CYCLICAL:
        tags.append('CYCLICAL')
    if sector in GROWTH or ('COMMODITY' not in tags and (finite_number(metrics.get('revenue_growth_pct')) or 0) >= 10):
        tags.append('GROWTH')
    if sector in ('REIT','Utilities','Midstream'):
        tags.append('INCOME')
    if all(values.get(k) is not None and values[k] >= limit
           for k,limit in (('p',7),('c',7),('b',5))):
        tags.append('QUALITY')
    if (finite_number(metrics.get('fcf_yield_pct')) or -1) >= 6:
        tags.append('VALUE')
    return dict(tags=tags or ['UNCLASSIFIED'], basis='SECTOR_AND_REPORTED_METRICS',
                confidence='HEURISTIC', sector=sector)


def fits(row, ranges, cover, spec, *, unknown_cover=False):
    """The frozen regime formula, with bounds replacing missing balance/payout."""
    if (cover is None and not unknown_cover) or row.get('sector') not in set().union(*(
            set(x) for x in spec['affinity'].values())):
        return {}, {}
    durations = ([-spec['clamp'], spec['clamp']] if cover is None else
                 [max(-spec['clamp'], min(spec['clamp'], (cover-.60)*100))])
    exact, bounds = {}, {}
    for regime in REGIMES:
        common = 50 + spec['multiplier']*spec['affinity'][regime].get(row.get('sector'),0)
        duration_parts = [spec['duration'][regime]*duration for duration in durations]
        parts = [spec['balance'][regime]*(x-6) for x in ranges['b']]
        payouts = [spec['payout'][regime]*(x-6) for x in ranges['r']]
        lower = round(max(0.,min(100.,common+min(duration_parts)+min(parts)+min(payouts))),1)
        upper = round(max(0.,min(100.,common+max(duration_parts)+max(parts)+max(payouts))),1)
        bounds[regime] = [lower,upper]
        exact[regime] = lower if lower == upper else None
    return exact, bounds


def regime_mix(regime, weights):
    """Normalized regime weights; without weights the current regime alone.

    Weights below 0.5% are dropped so the record stays readable; the rest are
    renormalized. A macro reading without weights scores one regime, as
    before."""
    if isinstance(weights, dict):
        kept = {r: finite_number(weights.get(r)) for r in REGIMES}
        kept = {r: w for r, w in kept.items() if w is not None and w >= 0.005}
        total = sum(kept.values())
        if total > 0:
            return {r: round(w / total, 4) for r, w in sorted(kept.items(), key=lambda kv: -kv[1])}
    return {regime: 1.0} if regime in REGIMES else {}


def weighted_fit(bounds, mix):
    """Regime-weighted [lower, upper] fit, or None when any weighted regime is unknown.

    Each regime's bounds come from the same unknown inputs, so the weighted sum
    of lower (upper) bounds is a valid lower (upper) bound."""
    if not mix or not bounds or any(r not in bounds for r in mix):
        return None
    total = sum(mix.values())
    return [round(sum(w * bounds[r][i] for r, w in mix.items()) / total, 1) for i in (0, 1)]


def assess(row, *, regime, spec, as_of=None, weights=None):
    as_of = assessment._now(as_of)
    dynamic = row.get('dynamic_analysis') or {}
    metrics = dict(dynamic.get('metrics') or {})
    inputs = dynamic.get('inputs') or {}
    source_values = dynamic.get('components') or {}
    values = {key: finite_number(source_values.get(key)) for key in ('p','c','b','g','r','d')}
    values = {k:v if v is not None and 0 <= v <= 10 else None for k,v in values.items()}
    values['fcfy'] = curve(metrics.get('fcf_yield_pct'),[(0,0),(2,2),(4,5),(6,7.5),(8,9),(10,10)])
    pe = finite_number(metrics.get('valuation_pe'))
    net_income = finite_number(inputs.get('net_income'))
    # The multiple's own earnings: capped at operating income when gains lift
    # net income above it, so a positive net income can still price as <= 0.
    multiple_income = (finite_number(inputs.get('valuation_net_income'))
                       if 'valuation_net_income' in inputs else net_income)
    values['pe'] = (curve(pe,[(8,10),(12,9),(15,8),(20,6.5),(25,5),(35,3),(50,1),(100,0)])
                    if pe is not None and pe > 0 else 0. if multiple_income is not None and multiple_income <= 0
                    and not row.get('midcycle') else None)
    values['expectations'] = curve((dynamic.get('valuation') or {}).get('reverse_dcf_growth_pct'),
                                  [(-5,10),(0,9),(3,8),(6,6.5),(10,5),(15,3),(25,1)])
    conflicts = copy.deepcopy(dynamic.get('valuation_input_conflicts') or [])
    if conflicts:
        # Also guard old/cached calculated packets: a typed monetary input
        # defect cannot be bypassed by their previously calculated multiples.
        for key in ('fcfy', 'pe', 'expectations'):
            values[key] = None
        for key in ('fcf_yield_pct', 'valuation_pe', 'earnings_yield_pct', 'cover_pct'):
            metrics[key] = None
    flags, caps = [], []
    if row.get('midcycle'):
        # Commodity growth uses the cash-cycle years, like the valuation inputs;
        # a one-year revenue change is mostly the commodity price. Unknown when
        # the packet carries no aligned revenue years.
        cycle = finite_number(metrics.get('cycle_revenue_growth_pct'))
        values['g'] = autoscore._band(cycle, autoscore.GROWTH, default=None) if cycle is not None else None
        flags.append('CYCLE_REVENUE_GROWTH' if cycle is not None else 'CYCLE_REVENUE_GROWTH_UNAVAILABLE')
    ranges = {key:[value,value] if value is not None else [0.,10.] for key,value in values.items()}
    debt, cash = finite_number(inputs.get('debt')), finite_number(inputs.get('cash'))
    # Same EBITDA the leverage metric used (never below operating income).
    ebitda = positive_number(inputs['leverage_ebitda'] if 'leverage_ebitda' in inputs else inputs.get('ebitda'))
    balance_supported = values['b'] is not None
    if values['b'] is None and debt is not None and debt >= 0 and cash is None and ebitda:
        minimum = autoscore._band(debt/ebitda,autoscore.BALANCE,default=None)
        ranges['b'] = [minimum,9.5]
        balance_supported = True
        flags.append('BALANCE_LOWER_BOUND')
    liabilities = finite_number(inputs.get('liabilities'))
    if (values['b'] is None and debt is None and liabilities is not None and liabilities >= 0
            and cash is not None and ebitda):
        # No debt row: borrowings cannot exceed total liabilities, so net debt
        # is at most liabilities minus cash. A bound, not an assumed zero.
        minimum = autoscore._band((liabilities-cash)/ebitda,autoscore.BALANCE,default=None)
        ranges['b'] = [minimum,9.5]
        if minimum == 9.5:
            values['b'] = 9.5
        balance_supported = True
        flags.append('BALANCE_LOWER_BOUND')
    if (dynamic.get('valuation') or {}).get('reverse_dcf_bound'):
        flags.append('REQUIRED_GROWTH_' + dynamic['valuation']['reverse_dcf_bound'])
    if row.get('midcycle'):
        flags.append('MIDCYCLE_PROXY')
        if (dynamic.get('parameters') or {}).get('cash_flow_policy') != 'MIDCYCLE_MEAN_PROXY':
            values['fcfy'] = values['expectations'] = None
            ranges['fcfy'] = ranges['expectations'] = [0.,10.]
        if row.get('normalization_status') != 'VERIFIED':
            caps.append(dict(maximum=8.49,reason='Commodity cycle averages still require economic normalization.'))
    business = profile(row,values,metrics)
    qstatus = assessment.quote_status(row,as_of)
    period = dynamic.get('financial_period')
    fetched = assessment.timestamp(dynamic.get('fetched_at'))
    source_current = dynamic.get('schema') == 'dynamic-analysis-v1' and fetched is not None and fetched <= as_of
    source_current = source_current and financial_current(period,as_of)
    if not source_current:
        flags.append('FINANCIAL_PACKET_UNAVAILABLE')
    price_current = qstatus == 'DATED' and source_current
    if not price_current:
        business['tags'] = [x for x in business['tags'] if x != 'VALUE'] or ['UNCLASSIFIED']
        for key in ('fcfy','pe','expectations'):
            values[key],ranges[key] = None,[0.,10.]
    ngv = positive_number((dynamic.get('valuation') or {}).get('ngv_per_share')) if not conflicts else None
    cover = ngv/row['price'] if price_current and ngv else None
    regime_fit, fit_bounds = fits(row,ranges,cover,spec,unknown_cover=bool(conflicts))
    mix = regime_mix(regime, weights)
    current = weighted_fit(fit_bounds, mix)
    values['macro'] = current[0]/10 if current and current[0] == current[1] else None
    ranges['macro'] = [x/10 for x in current] if current else [0.,10.]
    if not current:
        flags.append('CURRENT_REGIME_UNAVAILABLE')
    quality_weight = sum(WEIGHTS[k] for k in QUALITY)
    valuation_weight = sum(WEIGHTS[k] for k in VALUATION)
    quality_bounds = [sum(ranges[k][i]*WEIGHTS[k] for k in QUALITY)/quality_weight for i in (0,1)]
    valuation_bounds = [sum(ranges[k][i]*WEIGHTS[k] for k in VALUATION)/valuation_weight for i in (0,1)]
    quality,valuation = quality_bounds[0],valuation_bounds[0]
    fcf = finite_number(inputs.get('fcf'))
    margin = finite_number(metrics.get('operating_margin_pct'))
    if (fcf is not None and fcf <= 0) or (margin is not None and margin <= 0):
        caps.append(dict(maximum=5.49,reason='Negative cash/operating profit or excessive leverage: value-trap guard.'))
    if net_income is not None and net_income <= 0:
        caps.append(dict(maximum=6.99,reason='Reported earnings are not positive.'))
    maximums = [min([10.] + [item['maximum'] for item in caps])]*2
    for i in (0,1):
        conditional=[]
        if ranges['b'][i] < 3:
            conditional.append(dict(maximum=5.49,reason='Negative cash/operating profit or excessive leverage: value-trap guard.'))
        if quality_bounds[i] < 6 or valuation_bounds[i] < 6 or ranges['b'][i] < 4.5 or not current or current[i] < 35:
            conditional.append(dict(maximum=6.99,reason='Buy requires quality >=6, valuation >=6, balance >=4.5 and current fit >=35.'))
        if quality_bounds[i] < 7 or valuation_bounds[i] < 8 or ranges['b'][i] < 5 or not current or current[i] < 50:
            conditional.append(dict(maximum=8.49,reason='Strong Buy requires quality >=7, valuation >=8, balance >=5 and current fit >=50.'))
        maximums[i]=min([maximums[i]]+[item['maximum'] for item in conditional])
        for item in conditional:
            item['applies_to']='LOWER_BOUND' if i==0 else 'UPPER_BOUND'
        caps.extend(conditional)
    lower = sum(WEIGHTS[k]*ranges[k][0] for k in WEIGHTS)
    upper = sum(WEIGHTS[k]*ranges[k][1] for k in WEIGHTS)
    missing = [k for k in WEIGHTS if values[k] is None]
    core = all(values[k] is not None for k in ('p','c','fcfy','expectations')) and balance_supported
    available = price_current and current is not None and core and not conflicts
    point = lower if not missing and available else None
    result_lower,result_upper = min(maximums[0],lower),min(maximums[1],upper)
    signal = label(result_lower) if available and label(result_lower) == label(result_upper) else None
    fundamentals = [k for k in WEIGHTS if k != 'macro']
    fundamental = (sum(WEIGHTS[k]*values[k] for k in fundamentals)/sum(WEIGHTS[k] for k in fundamentals)
                   if all(values[k] is not None for k in fundamentals) else None)
    deadline = assessment.timestamp(row.get('quote_observed_at'))
    explanation = [dict(key=k,label=LABELS[k],value=values[k],weight=WEIGHTS[k],
        contribution=WEIGHTS[k]*values[k] if values[k] is not None else None,
        lower_contribution=WEIGHTS[k]*ranges[k][0],upper_contribution=WEIGHTS[k]*ranges[k][1]) for k in WEIGHTS]
    result = dict(schema=VERSION,as_of=as_of.isoformat(),price=row.get('price'),
        quote_observed_at=row.get('quote_observed_at'),quote_status=qstatus,
        expires_at=(deadline+timedelta(hours=96)).isoformat() if deadline else None,
        score=min(maximums[0],point) if point is not None else None,label=signal,
        score_lower=result_lower if price_current and not conflicts else None,
        score_upper=result_upper if price_current and not conflicts else None,
        uncapped_score=point,score_cap=maximums[0] if maximums[0]==maximums[1] else None,
        score_cap_bounds=maximums,caps=caps,withdrawn=not price_current,
        status='BLOCKED_INPUTS' if conflicts else 'COMPLETE' if point is not None else 'BOUNDED' if signal else 'PARTIAL',
        signal_basis='AUTOMATIC_MODEL',review_status='REVIEW_REQUIRED',
        fundamental_score=fundamental,
        quality_score=quality if all(values[k] is not None for k in ('p','c','b')) else None,
        quality_bounds=quality_bounds,
        valuation_score=valuation if price_current and all(values[k] is not None for k in ('fcfy','pe','expectations')) else None,
        valuation_bounds=valuation_bounds if price_current else None,
        profile=business,current_regime=regime,regime_weights=mix,
        macro_basis='REGIME_WEIGHTED' if len(mix) > 1 else 'SINGLE_REGIME',
        regime_fit_basis='UNKNOWN_COVER_BOUNDS' if conflicts else 'REPORTED_COVER',
        regime_fit=regime_fit,regime_fit_bounds=fit_bounds,
        current_fit=current[0] if current and current[0] == current[1] else None,
        current_fit_bounds=current,regime_model=spec['version'],
        metrics=metrics if price_current else {k:v for k,v in metrics.items() if k not in PRICE_METRICS},
        financial_period=period,financial_fetched_at=dynamic.get('fetched_at'),
        cash_flow_policy=(dynamic.get('parameters') or {}).get('cash_flow_policy'),
        implied_growth_pct=(dynamic.get('valuation') or {}).get('reverse_dcf_growth_pct') if price_current and not conflicts else None,
        valuation_input_conflicts=conflicts,
        components=explanation,missing_components=missing,flags=flags,
        short_interest=copy.deepcopy((dynamic.get('positioning') or {}).get('short_interest')),
        insider=copy.deepcopy(row.get('insider_activity')))
    offer = row.get('cash_offer')
    if offer:
        price = positive_number(row.get('price')) if result['quote_status'] == 'DATED' else None
        result['cash_offer'] = dict(offer, spread_pct=100*(offer['price']/price-1) if price else None,
            reference_return_pct=100*(offer['reference_close']/price-1) if price else None)
        result.update(status='CASH_OFFER', label=None, score=None, score_lower=None, score_upper=None,
                      uncapped_score=None, withdrawn=True, signal_basis='PENDING_CASH_ACQUISITION')
    return result


def rank_key(result):
    """Conservative ranking value: the capped lower score bound, labelled or not.

    A bounded score without a label (its interval spans a band edge) is still
    known to be at least `score_lower`. Sorting every unlabelled row below the
    labelled ones put Sanofi (6.92-7.29) under Sell-rated Intel (2.89). Rows
    with no price-current interval return None and sort last."""
    return finite_number(result.get('score_lower')) if isinstance(result, dict) else None


def rank_order(result, ticker=''):
    """Sort key: known lower bound descending; at equal bounds labelled rows first.

    Rule G1 (signal_checks.py): a Buy waiting for its trend ranks behind every Buy that is not
    and ahead of the Holds: its sort value is capped just under the Buy floor (score 7)."""
    lower = rank_key(result)
    wait = ((result or {}).get('trend_gate') or {}).get('status') == 'WAIT'
    shown = min(lower, WAIT_RANK_CAP) if wait and lower is not None else lower
    return (lower is None, -(shown or 0.), -(lower or 0.), not (result or {}).get('label'), ticker)


WAIT_RANK_CAP = 7.0 - 1e-9   # just under the Buy floor in label()


PRICE_SCAN = (0.30, 3.0, None)   # price range searched, as fractions of the quote


def _at_price(row, price):
    """Copy of row re-quoted at `price`: only price-dependent metrics move.

    P/E, FCF and earnings yields and market cap scale with price; the required
    growth is recomputed with the same reverse DCF, rate and horizon the dynamic
    analysis used. Returns None when that recomputation is impossible."""
    import live_analysis
    base = positive_number(row.get('price'))
    dynamic = row.get('dynamic_analysis') or {}
    metrics = dynamic.get('metrics') or {}
    params = dynamic.get('parameters') or {}
    inputs = dynamic.get('inputs') or {}
    rate = positive_number(params.get('discount_rate_pct'))
    terminal = finite_number(params.get('terminal_growth_pct'))
    factor = positive_number(params.get('currency_factor')) or 1.
    fcf = positive_number(inputs.get('valuation_fcf'))
    cap = positive_number(metrics.get('market_cap'))
    if None in (base, rate, terminal, fcf, cap):
        return None
    k = base / price
    out = copy.deepcopy(row)
    out['price'] = price
    m = out['dynamic_analysis']['metrics']
    for key in ('fcf_yield_pct', 'earnings_yield_pct'):
        if finite_number(m.get(key)) is not None:
            m[key] = m[key] * k
    for key in ('valuation_pe', 'reported_pe', 'market_cap'):
        if finite_number(m.get(key)) is not None:
            m[key] = m[key] / k
    if finite_number(m.get('cover_pct')) is not None:
        m['cover_pct'] = m['cover_pct'] * k
    shares = cap * factor / base
    growth = live_analysis.reverse_dcf(price / factor, fcf, shares, rate / 100, terminal / 100, 5)
    if growth is None:   # outside the solver's -95%..+100% bracket: pin to the nearer bound
        floor = live_analysis.dcf_value(fcf, shares, rate / 100, -.95, terminal / 100, 5)
        growth = -.95 if floor is not None and price / factor < floor else 1.
    out['dynamic_analysis']['valuation'] = dict(out['dynamic_analysis'].get('valuation') or {},
        reverse_dcf_growth_pct=100 * growth if growth is not None else None)
    return out


def cash_flow_sensitivity(row, **context):
    """Scenario-only change to the midcycle valuation cash flow; operating quality stays fixed."""
    if not row.get('midcycle'):
        return []
    dynamic = row.get('dynamic_analysis') or {}
    inputs = dynamic.get('inputs') or {}
    val = dynamic.get('valuation') or {}
    if not positive_number(inputs.get('valuation_fcf')) or not positive_number(val.get('ngv_per_share')):
        return []
    scenarios = []
    for multiplier in (.8, 1.2):
        shocked = copy.deepcopy(row)
        packet = shocked['dynamic_analysis']
        packet['inputs']['valuation_fcf'] *= multiplier
        packet['valuation']['ngv_per_share'] *= multiplier
        y = finite_number(packet['metrics'].get('fcf_yield_pct'))
        if y is None:
            return []
        packet['metrics']['fcf_yield_pct'] = y * multiplier
        priced = _at_price(shocked, row.get('price'))
        if priced is None:
            return []
        scenario = assess(priced, **context)
        scenarios.append(dict(change=round((multiplier-1)*100), label=scenario['label'], score=scenario['score']))
    return scenarios


def cash_scenario(row, **context):
    """A dated issuer cash scenario shown next to the label, never in it (26 Nov 2026, First Solar's unsold
    Section 45X credits). The row's cash_scenario adds `add` (financial currency, millions) to the valuation cash
    flow of exactly one reporting window; another window is not rolled forward and returns None."""
    spec = row.get('cash_scenario')
    dynamic = row.get('dynamic_analysis') or {}
    if not spec or dynamic.get('financial_period') != spec.get('period') or dynamic.get('basis') != spec.get('basis'):
        return None
    inputs = dynamic.get('inputs') or {}
    old = positive_number(inputs.get('valuation_fcf'))
    add = finite_number(spec.get('add'))
    if old is None or add is None:
        return None
    new = old + add * 1e6
    if new <= 0:
        return None
    k = new / old
    shocked = copy.deepcopy(row)
    shocked.pop('cash_scenario', None)
    packet = shocked['dynamic_analysis']
    packet['inputs']['valuation_fcf'] = new
    for key in ('fcf_yield_pct', 'cover_pct'):
        if finite_number(packet['metrics'].get(key)) is not None:
            packet['metrics'][key] *= k
    if positive_number((packet.get('valuation') or {}).get('ngv_per_share')):
        packet['valuation']['ngv_per_share'] *= k
    priced = _at_price(shocked, row.get('price'))
    if priced is None:
        return None
    result = assess(priced, **context)
    thresholds = price_thresholds(priced, **context)
    return dict(name=spec.get('name'), add=add, period=spec['period'], basis=spec['basis'],
                label=result.get('label'), score=result.get('score'),
                fcf_yield_pct=priced['dynamic_analysis']['metrics'].get('fcf_yield_pct'),
                buy=thresholds.get('buy'), strong_buy=thresholds.get('strong_buy'),
                sources=list(spec.get('sources') or []))


def _blocker(result):
    """Why no price reaches Buy: the non-price condition that fails at 30% of the quote."""
    reasons = []
    quality = (result.get('quality_bounds') or [None])[0]
    if quality is not None and quality < 6:
        reasons.append(f'financial quality {quality:.1f} < 6')
    balance = next((c['value'] for c in result.get('components', []) if c['key'] == 'b'), None)
    if balance is not None and balance < 4.5:
        reasons.append(f'balance sheet {balance:.1f} < 4.5')
    fit = result.get('current_fit')
    if fit is not None and fit < 35:
        reasons.append(f'current regime fit {fit:.0f} < 35')
    elif fit is None and not (result.get('current_fit_bounds') or [None])[0]:
        reasons.append('current regime fit unknown')
    for cap in result.get('caps', []):
        if cap['reason'].startswith(('Negative cash', 'Reported earnings', 'Commodity')) and cap['reason'] not in reasons:
            reasons.append(cap['reason'])
    if not reasons:
        reasons.append('score stays below 7.00 even at 30% of the price')
    return '; '.join(reasons)


def price_thresholds(row, *, regime, spec, as_of=None, weights=None):
    """Highest price at which the automatic label is Buy, and Strong Buy.

    Everything that does not depend on the quote (quality, balance sheet,
    growth, returns, regime affinity) is held at today's values. A threshold is
    None when no price between 30% and 300% of today's reaches it; `blocker`
    then names the non-price cap that stops it."""
    current = assess(row, regime=regime, spec=spec, as_of=as_of, weights=weights)
    base = positive_number(row.get('price'))
    if current.get('valuation_input_conflicts'):
        return dict(buy=None, strong_buy=None, blocker='VALUATION_INPUT_CONFLICT', basis=None)
    if current.get('withdrawn') or base is None:
        return dict(buy=None, strong_buy=None, blocker='PRICE_MODEL_UNAVAILABLE', basis=None)
    fcf = finite_number(((row.get('dynamic_analysis') or {}).get('inputs') or {}).get('valuation_fcf'))
    if fcf is not None and fcf <= 0:
        return dict(buy=None, strong_buy=None, blocker='valuation cash flow is not positive',
                    basis='NO_POSITIVE_CASH_FLOW', price=base)
    if _at_price(row, base) is None:
        return dict(buy=None, strong_buy=None, blocker='PRICE_MODEL_UNAVAILABLE', basis=None)
    low, high, _ = PRICE_SCAN
    rank = {'Strong Buy': 2, 'Buy': 1}
    memo = {}

    def level(f):
        if f not in memo:
            memo[f] = assess(_at_price(row, base * f), regime=regime, spec=spec, as_of=as_of, weights=weights)
        return rank.get(memo[f].get('label'), 0)

    found = {}
    for name, need in (('buy', 1), ('strong_buy', 2)):
        if level(low) < need:
            continue
        if level(high) >= need:
            found[name] = base * high
            continue
        a, b = low, high              # level(a) >= need > level(b)
        for _ in range(24):
            mid = (a + b) / 2
            if level(mid) >= need:
                a = mid
            else:
                b = mid
        found[name] = base * a
    last = memo.get(low)
    blocker = None
    if 'buy' not in found and last is not None:
        blocker = _blocker(last)
    return dict(buy=found.get('buy'), strong_buy=found.get('strong_buy'), blocker=blocker,
                basis='PRICE_ONLY_RESCORE', price=base, scan=[low, high])


def project(stored, *, as_of=None):
    """Withdraw expired frozen signals without recalculating a historical model."""
    if not isinstance(stored,dict) or stored.get('schema') != VERSION:
        return None
    result = copy.deepcopy(stored)
    as_of = assessment._now(as_of)
    captured = assessment.timestamp(result.get('as_of'))
    qstatus = assessment.quote_status(result,as_of)
    if captured is None or captured > as_of or qstatus != 'DATED' or not financial_current(result.get('financial_period'),as_of):
        result.update(score=None,label=None,score_lower=None,score_upper=None,uncapped_score=None,
            fundamental_score=None,valuation_score=None,current_fit=None,current_fit_bounds=None,
            regime_fit={},regime_fit_bounds={},implied_growth_pct=None,quote_status=qstatus,status='PARTIAL',withdrawn=True)
        result['metrics'] = {k:v for k,v in result.get('metrics',{}).items() if k not in PRICE_METRICS}
        result['price_thresholds'] = None
        result['profile']['tags'] = [x for x in result['profile']['tags'] if x != 'VALUE']
        for component in result['components']:
            if component['key'] in ('fcfy','pe','expectations','macro','r'):
                component.update(value=None,contribution=None,lower_contribution=0.,
                                 upper_contribution=10*component['weight'])
    return result
