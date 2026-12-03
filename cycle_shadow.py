"""Non-production margin-cycle diagnostics. Amounts in millions."""
from datetime import date
import json
from pathlib import Path
from statistics import mean, pstdev
from math import isclose

from integrity import finite_number, positive_number

VERSION = 'cycle-shadow-v1'
PACKET = Path(__file__).with_name('cycle_shadow_inputs.json')


def load(raw=None):
    try:
        data=json.loads(PACKET.read_text(encoding='utf-8') if raw is None else raw)
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}


def profile(entry, cutoff, *, commodity=False):
    if commodity:
        return {'kind': 'COMMODITY'}
    keep = []
    for row in (entry or {}).get('years', []):
        try:
            end, filed = date.fromisoformat(row['end']), date.fromisoformat(row['filed'])
            sales, ebit = positive_number(row.get('sales')), finite_number(row.get('ebit'))
        except (KeyError,TypeError,ValueError):
            return {'kind':'UNKNOWN'}
        if end < filed <= cutoff and sales is not None and ebit is not None:
            keep.append((end, row, 100*ebit/sales))
    keep.sort(key=lambda x:x[0])
    years = keep[-10:]
    if (len(years)!=10 or any(not 350 <= (b[0]-a[0]).days <= 380 for a,b in zip(years,years[1:]))
            or (cutoff-years[-1][0]).days > 550):
        return {'kind':'UNKNOWN'}
    peak, collapse = 0, 0
    for _, row, _ in years:
        ebit = finite_number(row['ebit'])
        if peak>0:
            collapse=max(collapse,100*(peak-ebit)/peak)
        peak=max(peak,ebit)
    sigma=pstdev(x[2] for x in years)
    low=min(x[2] for x in years)
    cyclic=(sigma>=7 and collapse>=50)
    kind=('CYCLICAL' if entry.get('cycle_evidence') else 'REVIEW') if cyclic else (
          'SECULAR' if sigma<=4 and collapse<=30 and low>0 else 'REVIEW')
    end, current, margin=years[-1]
    result=dict(kind=kind,dispersion_pp=sigma,drawdown_pct=collapse,
                margin=margin,period=end.isoformat(),window_start=years[0][0].isoformat())
    baseline=keep[-11:-1]
    if kind=='CYCLICAL' and len(baseline)==10 and 350 <= (baseline[1][0]-baseline[0][0]).days <= 380:
        avg=mean(x[2] for x in baseline)
        result.update(normal_margin=avg,position_pp=margin-avg,normalized_ebit=positive_number(current['sales'])*avg/100,
                      baseline_start=baseline[0][0].isoformat())
    return result


def pe_bridge(cap, ebit, pretax, net, tax, normalized):
    cap, pretax = positive_number(cap), positive_number(pretax)
    ebit, net, tax, normalized = map(finite_number,(ebit,net,tax,normalized))
    if (cap is None or pretax is None or ebit is None or net is None or net<=0 or tax is None
            or not 0<=tax/pretax<.5 or normalized is None):
        return None
    # Hold the expense burden and effective tax ratio fixed, but never project
    # non-operating gains into normalized earnings.
    equity=(normalized-max(0,ebit-pretax))*(1-tax/pretax)
    return cap/min(net,ebit) if ebit>0 else None, cap/equity if equity>0 else None


def compare(entry, official, row, *, cutoff, recalculate):
    result=profile(entry,cutoff,commodity=bool(row.get('midcycle')))
    result['schema']=VERSION
    result['sources']=(entry or {}).get('sources',[])
    result['status']='DIAGNOSTIC'
    if result['kind']=='SECULAR':
        result['status']='UNCHANGED'
        return result
    if result['kind']!='CYCLICAL' or 'normalized_ebit' not in result:
        return result
    # Only replace one price component when the exact annual financial period,
    # currency and raw denominator are consistent with the production packet.
    if (official.get('withdrawn') or official.get('quote_status')!='DATED'
            or official.get('valuation_input_conflicts') or official.get('cash_offer')):
        return result
    if row.get('cur')!=entry.get('currency'):
        result['status']='PERIOD_MISMATCH'
        return result
    source=next(x for x in entry['years'] if x['end']==result['period'])
    metrics=official.get('metrics') or {}
    cap=positive_number(metrics.get('market_cap'))
    bridge=pe_bridge(cap/1_000_000 if cap else None,source['ebit'],source.get('pretax'),source.get('net'),
                     source.get('tax'),result['normalized_ebit'])
    spot_pe=positive_number(metrics.get('valuation_pe'))
    if bridge and bridge[0] is not None and bridge[1] is not None:
        result.update(original_pe=bridge[0],normalized_pe=bridge[1])
    period=official.get('financial_period')
    if period!=result['period']:
        # A known month-end alias is acceptable only if all three underlying
        # statements exactly reconcile to the annual issuer figures at source precision.
        inputs=(row.get('dynamic_analysis') or {}).get('inputs') or {}
        fields={'revenue':'sales','operating_income':'ebit','net_income':'net'}
        ties=all((actual:=finite_number(inputs.get(field))) is not None
                 and finite_number(source.get(key)) is not None
                 and isclose(actual/1_000_000,source[key],rel_tol=0,abs_tol=.5)
                 for field,key in fields.items())
        if period!=source.get('provider_period_alias') or not ties:
            result['status']='PERIOD_MISMATCH'
            return result
        result['provider_period_alias']=period
    if bridge is None or bridge[0] is None or bridge[1] is None or spot_pe is None or abs(bridge[0]/spot_pe-1)>.02:
        result['status']='EARNINGS_BASIS_MISMATCH'
        return result
    changed=recalculate(bridge[1])
    points=[changed.get(k) for k in ('score_lower','score_upper')]
    result.update(status='SENSITIVITY',score=changed.get('score'),bounds=points,
                  differs=(official.get('label')!=changed.get('label')
                           if official.get('label') and changed.get('label') else None),
                  comparison_label=changed.get('label'))
    return result
