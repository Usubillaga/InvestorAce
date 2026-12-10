"""Compact, reusable rendering for the versioned opportunity signal."""
from decimal import Decimal, ROUND_FLOOR
from html import escape

import stock_files

CSS = """
.opportunity-compare{margin:10px 0;padding:10px 12px;border:1px solid #3a4560;border-radius:8px;font-size:12.5px}.opportunity-compare table{margin-top:6px}.opportunity-compare td.l{text-align:left}
.opportunity-downloads{margin:8px 0;font-size:12px}.opportunity-downloads ul{margin:4px 0 0;padding-left:18px}.opportunity-downloads li{margin:2px 0}.opportunity-downloads a{margin:0 2px}
.opportunity-label{display:inline-block;border:1px solid currentColor;border-radius:5px;padding:4px 7px;font-size:11px;white-space:nowrap}
.opportunity-label.p-buy,.opportunity-label.p-sbuy{color:#66e39c}.opportunity-label.p-hpos{color:#63c6f0}.opportunity-label.p-hneg{color:#e5b45c}.opportunity-label.p-sell{color:#f06a6a}
.opportunity-tags{display:flex;flex-wrap:wrap;gap:4px;margin-top:7px;max-width:210px}
.opportunity-tag{border:1px solid #304457;border-radius:4px;padding:2px 5px;color:#b7cee2;font-size:10px}
.opportunity-metrics,.opportunity-legacy{display:block;font-size:11px;color:var(--mu);font-weight:400;line-height:1.65}
.opportunity-legacy{max-width:230px;margin-top:5px}.opportunity-legacy summary{font-size:10px}
.opportunity-score{font-size:20px;font-variant-numeric:tabular-nums;font-weight:700}
.opportunity-guide{border-left:3px solid var(--cyan);padding:10px 14px;margin:12px 0;font-size:12px;line-height:1.65;background:#101e29}
.opportunity-stock{border-top:1px solid var(--line);padding:12px 0}.opportunity-stock summary{font-size:14px}
.opportunity-stock .tw{margin:12px 0;max-width:100%;overflow:auto}.opportunity-stock table{min-width:600px}
.opportunity-fit-now{background:#172f38}.opportunity-caps{color:var(--amber);font-size:12px}
"""


def number(value, digits=2):
    return format(value,f'.{digits}f') if isinstance(value,(int,float)) else '—'


def interval(value, lower, upper, digits=2):
    if value is not None:
        return number(value,digits)
    return number(lower,digits)+'–'+number(upper,digits) if lower is not None and upper is not None else '—'


def tags(item):
    return '<div class="opportunity-tags">'+''.join(
        '<span class="opportunity-tag">'+escape(tag.title())+'</span>'
        for tag in item['profile']['tags'])+'</div>'


def score(item):
    return '<span class="opportunity-score" data-opportunity-field="score">'+interval(
        item['score'],item['score_lower'],item['score_upper'])+'</span>'


def signal(item):
    if item.get('cash_offer'):
        return '<span class="pill empty">Takeover watch</span><small>Standalone fundamentals</small>'
    css = {'Strong Buy':'p-sbuy','Buy':'p-buy','Hold Positive':'p-hpos',
           'Hold Negative':'p-hneg','Sell':'p-sell'}.get(item['label'],'empty')
    return ('<span data-opportunity-field="label" class="pill opportunity-label '+css+'">'
            +escape(item['label'] or ('Valuation blocked' if item.get('valuation_input_conflicts') else 'Data incomplete'))+'</span>'
            +('<span class="pill trend-wait" data-opportunity-field="trend-gate">Wait for trend</span>'
              if ((item.get('trend_gate') or {}).get('status') == 'WAIT') else '')
            +'<small class="opportunity-metrics">Automatic model signal</small>')


def metrics(item):
    values = item['metrics']
    return ('<span class="opportunity-metrics" data-opportunity-field="metrics">P/E '
            +number(values.get('valuation_pe'),1)+' · FCF '+number(values.get('fcf_yield_pct'),1)
            +'%<br>Operating margin '+number(values.get('operating_margin_pct'),1)+'%</span><br>'+entry(item)
            +'<br>'+short(item)+'<br>'+insiders(item))


def entry(item):
    """Price at which the automatic label becomes Buy / Strong Buy, vs today's quote."""
    t = item.get('price_thresholds') or {}
    price = t.get('price')
    def level(name, value):
        if value is None or not price:
            return ''
        limit = (t.get('scan') or [None, None])[1]
        edge = ', scan limit' if limit and value >= price*limit*(1-1e-9) else ''
        shown = Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_FLOOR)
        return name+' ≤ '+format(shown, '.2f')+' ('+('%+.0f' % (100*(float(shown)/price-1)))+'% vs price'+edge+')'
    if not t or t.get('basis') is None:
        return '<span class="opportunity-metrics" data-opportunity-field="entry">Buy price unavailable</span>'
    parts = [x for x in (level('Model threshold: Buy', t.get('buy')), level('Model threshold: Strong Buy', t.get('strong_buy'))) if x]
    if not parts:
        return ('<span class="opportunity-metrics" data-opportunity-field="entry">No price reaches Buy: '
                +escape(t.get('blocker') or '')+'</span>')
    return '<span class="opportunity-metrics" data-opportunity-field="entry">'+escape(' · '.join(parts))+'</span>'


def short(item):
    """Short interest is positioning information; it never enters the score."""
    s = item.get('short_interest') or {}
    if not s:
        return '<span class="opportunity-metrics" data-opportunity-field="short">Short interest not reported</span>'
    if implausible_short(s):
        return ('<span class="opportunity-metrics" data-opportunity-field="short">Short interest not shown: '
                'provider value fell more than 95% in one month</span>')
    parts = []
    if s.get('pct_float') is not None:
        parts.append(number(s['pct_float'],1)+'% of float')
    if s.get('days_to_cover') is not None:
        parts.append(number(s['days_to_cover'],1)+' days to cover')
    if s.get('change_pct') is not None:
        parts.append(('%+.0f' % s['change_pct'])+'% vs prior month')
    return ('<span class="opportunity-metrics" data-opportunity-field="short">Short: '+escape(' · '.join(parts))
            +(' ('+escape(s['settlement_date'])+')' if s.get('settlement_date') else '')+'</span>')


def conflicts(ticker, item):
    """Input conflicts: analyst-recorded ones as original-language review text.

    Recorded reasons come from source_reviews.json, not from the UI catalog; an
    id starting with 'review-' makes the localizer show them as source text
    with its original-language notice. Conflicts the calculator detects itself
    (origin ENGINE) are first-party UI text and use the catalog."""
    found = item.get('valuation_input_conflicts') or []
    recorded = [c for c in found if c.get('origin') != 'ENGINE']
    detected = [c for c in found if c.get('origin') == 'ENGINE']
    html = ''.join('<p class="opportunity-caps">'+escape(c['reason'])+'</p>' for c in detected)
    if recorded:
        html = ('<div id="review-input-conflicts-'+escape(ticker,quote=True)+'">'
                +''.join('<p class="opportunity-caps">'+escape(c['reason'])+'</p>' for c in recorded)+'</div>'+html)
    return html


def implausible_short(s):
    """Provider glitch guard: OXY and BA read 0.02% of float on 15 Oct 2026,
    132k and 166k shares against 21.6m and 14.2m a month earlier."""
    shares, prior = s.get('shares'), s.get('prior_month_shares')
    return (isinstance(shares, (int, float)) and isinstance(prior, (int, float))
            and prior >= 1e6 and shares < 0.05 * prior)


def insiders(item):
    """Open-market Form 4 purchases (code P) in the last 180 days; never scored."""
    s = item.get('insider')
    if not s:
        return '<span class="opportunity-metrics" data-opportunity-field="insider">Insider data not available</span>'
    if not s.get('purchases'):
        text = 'No open-market insider buys in the last 180 days'
    else:
        text = ('Insider buys (last 180 days): '+str(s['buyers'])+' insider buyers · '
                +format(s['shares_bought'],',.0f')+' shares bought'
                +(' · $'+format(s['value_bought'],',.0f') if s.get('value_bought') else '')
                +(' · paid '+number(s['min_price'])+'–'+number(s['max_price']) if s.get('min_price') else '')
                +(' · latest buy '+s['last_purchase'] if s.get('last_purchase') else '')
                +(' ('+', '.join(s['buyer_roles'])+')' if s.get('buyer_roles') else ''))
    if s.get('sales'):
        text += ' · '+str(s['sales'])+' insider sales'
    return '<span class="opportunity-metrics" data-opportunity-field="insider">'+escape(text)+'</span>'


def weights_text(item):
    """'INFLATION 60% · REFLATION 35%': regimes carrying at least 5% of the macro fit."""
    mix = item.get('regime_weights') or {}
    shown = [(r, w) for r, w in sorted(mix.items(), key=lambda kv: -kv[1]) if w >= 0.05]
    if len(mix) <= 1 or not shown:
        return escape(item.get('current_regime') or 'Unavailable')
    return escape(' · '.join(f'{r} {100 * w:.0f}%' for r, w in shown))


def fit(item):
    bounds = item.get('current_fit_bounds') or [None,None]
    return ('<b data-opportunity-field="fit">'+interval(item.get('current_fit'),*bounds,1)
            +'</b><small class="opportunity-metrics">/100 · '
            +weights_text(item)+'</small>')


def guide(regime):
    return ('<div class="opportunity-guide"><b>Discounted quality · Current regime: '
            +escape(regime or 'Unavailable')+'</b><br>Financial quality 45% · Valuation & expectations 25% (cash flow 15%, P/E 10%) '
            '· Current regime 15% · Growth 10% · Shareholder returns & dilution 5%. '
            'Strong Buy ≥8.50 · Buy ≥7.00 · Hold Positive ≥5.50 · Hold Negative ≥3.50 · Sell &lt;3.50. '
            'A range is missing-data uncertainty, not a point estimate. Labels use unrounded scores '
            'and value-trap caps. Automatic signals and analyst review are separate. '
            'Macro fit is a heuristic, not a forecast probability. The current fit is weighted over the '
            'regimes the macro reading could be in; the weights reflect one month of observed score '
            'volatility, not a forecast.</div>')


def decision_context(item):
    value = item.get('score')
    if value is None or not item.get('label'):
        return ''
    edge = min((3.5, 5.5, 7., 8.5), key=lambda n: abs(n-value))
    text = f'Unrounded comparison: score {value:.4f}, {abs(value-edge):.4f} points '
    text += ('below' if value < edge else 'above' if value > edge else 'at') + f' the {edge:g} threshold.'
    parts = [p for p in item.get('components', []) if p.get('contribution') is not None]
    if parts:
        drag = max(parts, key=lambda p: p['weight']*10 - p['contribution'])
        text += ' Largest weighted shortfall from 10: ' + drag['label'] + '.'
    if item.get('uncapped_score') is not None and item['uncapped_score'] > value:
        text += ' A model cap limits the label.'
    for scenario in item.get('cash_flow_sensitivity', []):
        text += f" Midcycle cash flow {scenario['change']:+d}%: {scenario['label'] or 'Incomplete'}."
    cs = item.get('cash_scenario')
    if cs:
        text += (f" Scenario, not the label: {cs['name']} ({cs['basis']} to {cs['period']}): "
                 f"{cs['label'] or 'Incomplete'}"
                 + (f", score {cs['score']:.2f}" if cs.get('score') is not None else '')
                 + (f", FCF yield {cs['fcf_yield_pct']:.1f}%" if cs.get('fcf_yield_pct') is not None else '')
                 + (f", Buy up to {cs['buy']:.2f}" if cs.get('buy') else ', no Buy price') + '.')
    return '<p data-opportunity-field="decision-context">'+escape(text)+'</p>'


def current_shadow(item, ticker=''):
    """Official label and the issuer-checked current window side by side (research only)."""
    s = item.get('current_shadow')
    if not s or item.get('withdrawn'):
        return ''
    if s.get('status') != 'COMPARED':
        return ('<p class="opportunity-metrics" data-opportunity-field="current-shadow"><b>Current-window check</b> · '
                '<span>Not shown: the issuer check covers an older financial period than the model now reads.</span> '
                '<small>' + escape(str(s.get('period'))) + '</small></p>')
    official_buy = (item.get('price_thresholds') or {}).get('buy')
    def cell(label, score, buy):
        css = {'Strong Buy':'p-sbuy','Buy':'p-buy','Hold Positive':'p-hpos',
               'Hold Negative':'p-hneg','Sell':'p-sell'}.get(label,'empty')
        return ('<td><span class="pill opportunity-label '+css+'">'+escape(label or 'Incomplete')+'</span></td>'
                '<td>'+number(score,3)+'</td><td>'+(number(buy) if buy else '—')+'</td>')
    def why(c):
        # Register wording is a source record: kept verbatim in every language edition.
        anchor = (' id="review-current-'+escape(ticker+'-'+c['key'],quote=True)+'"') if c.get('sourced') else ''
        return '<td class="l"'+anchor+'>'+escape(c['reason'])+'</td>'
    rows = ''.join('<tr><td>'+escape(c['label'])+'</td><td>'+number(c['official'])+'</td><td>'
                   +number(c['shadow'])+'</td>'+why(c)+'</tr>' for c in s.get('changes', []))
    links = ''.join(' · <a href="'+escape(url,quote=True)+'" rel="noopener noreferrer">Source '+str(i)+'</a>'
                    for i,url in enumerate(s.get('sources', []),1) if url.startswith('https://'))
    return ('<div class="opportunity-compare" data-opportunity-field="current-shadow">'
            '<b>Official model vs. issuer-checked current window</b> <span>(research only; ranking and label stay official)</span>'
            + (' · <strong>Labels differ</strong>' if s.get('differs') else '')
            + '<div class="tw"><table><thead><tr><th></th><th>Label</th><th>Score</th><th>Buy up to</th></tr></thead><tbody>'
            '<tr><td>Official (last fiscal year, reported trailing figures)</td>' + cell(item.get('label'), item.get('score'), official_buy) + '</tr>'
            '<tr><td>Current window <small>' + escape(str(s.get('checked_at'))) + '</small></td>'
            + cell(s.get('label'), s.get('score'), s.get('buy')) + '</tr></tbody></table></div>'
            '<div class="tw"><table><thead><tr><th>Input</th><th>Official</th><th>Current window</th><th>Why</th></tr></thead>'
            '<tbody>' + rows + '</tbody></table></div>'
            '<p class="opportunity-metrics">Financial period: ' + escape(str(s.get('period'))) + links + '</p></div>')


def cycle_shadow(item):
    shadow=item.get('cycle_shadow')
    if not shadow:
        return ''
    kind=dict(SECULAR='Secular',CYCLICAL='Cyclical',COMMODITY='Existing commodity model',
              REVIEW='Needs review',UNKNOWN='Insufficient comparable history')[shadow['kind']]
    bits=['<p class="opportunity-metrics"><b>Cycle comparison (research only)</b> · <span>'+kind+'</span>']
    if shadow.get('period'):
        for name,value,unit in (
                ('Annual operating margin',shadow.get('margin'),'%'),
                ('Margin standard deviation',shadow.get('dispersion_pp'),' pp'),
                ('Worst operating profit decline',shadow.get('drawdown_pct'),'%'),
                ('Normalized operating margin',shadow.get('normal_margin'),'%'),
                ('Cycle position vs prior decade',shadow.get('position_pp'),' pp')):
            if value is not None:
                bits.append(' · <span>'+name+'</span> '+number(value,1)+unit)
        bits.append(' · '+escape(shadow['window_start'])+' → '+escape(shadow['period']))
    if shadow['status']=='UNCHANGED':
        bits.append(' · <span>Official valuation retained</span>')
    if shadow.get('normalized_pe') is not None and not item.get('withdrawn'):
        bits.append(' <span data-opportunity-field="cycle-valuation">· <span>Annual P/E / normalized P/E</span> '
                    +number(shadow['original_pe'],1)+'× / '+number(shadow['normalized_pe'],1)+'×')
        if shadow['status']=='SENSITIVITY':
            label=shadow.get('comparison_label')
            bits.extend([' · <span>Shadow score</span> '+interval(shadow['score'],*shadow['bounds'])])
            if label:
                bits.append(' ('+escape(label)+')')
            if shadow.get('differs'):
                bits.append(' · <strong>Differs from official label</strong>')
        else:
            bits.append(' · <span>No shadow score: unmatched valuation inputs</span>')
        bits.append('</span>')
    for i,url in enumerate(shadow.get('sources',[]),1):
        if url.startswith('https://'):
            bits.append(' · <a href="'+escape(url,quote=True)+'" rel="noopener noreferrer">Source '+str(i)+'</a>')
    return ''.join(bits)+'</p>'


def detail(ticker,item):
    rows = []
    mix = item.get('regime_weights') or {}
    for regime,bounds in item['regime_fit_bounds'].items():
        rows.append(('<tr class="opportunity-fit-now">' if regime == item['current_regime'] else '<tr>')
            +'<td>'+escape(regime)+'</td><td>'+interval(item['regime_fit'].get(regime),*bounds,1)+'/100</td>'
            +'<td>'+(number(100*mix[regime],0)+'%' if regime in mix else '—')+'</td></tr>')
    components = ''.join('<tr><td>'+escape(c['label'])+'</td><td>'+number(c['value'])
        +'</td><td>'+number(c['weight']*100,1)+'%</td><td>'+interval(c['contribution'],
            c['lower_contribution'],c['upper_contribution'],3)+'</td></tr>' for c in item['components'])
    return ('<details class="opportunity-stock decision-stock" id="opportunity-'+escape(ticker,quote=True)
        +'" data-opportunity="'+escape(ticker,quote=True)+'"><summary><b class="tk">'+escape(ticker)+'</b> '
        +signal(item)+' · '+score(item)+'</summary>'+tags(item)+metrics(item)
        +conflicts(ticker, item)+decision_context(item)+current_shadow(item,ticker)+cycle_shadow(item)
        +stock_files.panel(ticker)
        +'<p class="opportunity-metrics">P/E proxy = market capitalization / corresponding net income, '
        'capped at operating income when non-operating gains lift net income above it. '
        'Commodity valuation and growth use cycle averages where available. Financial period: '
        +escape(item.get('financial_period') or 'Unavailable')+' · '+escape(item.get('cash_flow_policy') or '')
        +'. Required growth (reverse DCF): <span data-opportunity-field="growth">'
        +number(item.get('implied_growth_pct'))+'%</span>.</p>'
        +'<p>'+entry(item)+' <small class="opportunity-metrics">Model band boundary, not a fair value or approved entry. Price inputs and cover-based regime fit are recalculated.</small></p>'
        +'<div class="tw"><table><thead><tr><th>Regime</th><th>Fit /100</th><th>Weight</th></tr></thead><tbody data-opportunity-field="regimes">'
        +''.join(rows)+'</tbody></table></div>'
        +'<div class="tw"><table><thead><tr><th>Component</th><th>Value /10</th><th>Weight</th><th>Contribution</th></tr></thead>'
        +'<tbody data-opportunity-field="components">'+components+'</tbody></table></div>'
        +'<p class="opportunity-caps">'+escape(' '.join(c['reason'] for c in item['caps']))+'</p>'
        +'<p class="opportunity-metrics">'+escape(', '.join(item['flags']))
        +'. Historical scores and unresolved analyst objections remain in the research below.</p></details>')


def panel(items):
    return '<div class="box" id="opportunity-analysis"><h2>Opportunity score & regime matrix</h2>'+''.join(
        detail(ticker,item) for ticker,item in items.items())+'</div>'
