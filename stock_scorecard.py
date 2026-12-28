"""InvestorAce™ stock scorecard: independent score, cycle-normalized cash valuation and the model line.

A landscape card (1728 px wide) for one stock after its latest report. The independent score is an input,
but its label is always derived from the score scale, so a card can never show 5.5 as Hold Negative.
Scenario values, Buy / Strong Buy zones and the FCF the price implies are computed here:

    value per share = normalized annual equity FCF / equity discount rate / economic shares   (no growth)
    Buy = 20% below base, Strong Buy = 30% below base, rounded down to cents
    implied FCF = price x economic shares x base rate

Optional "expectations" block (owner decision 26 Dec 2026, not tested in advance): instead of the no-growth
Buy / Strong Buy zones the card shows the FCF growth the price implies (10 years of growth from Base FCF at the
Base rate, then 2.5% for ever) next to the company's own trend, and the gap between them. Display only; the
InvestorAce model signal does not use it.

The InvestorAce model line comes from the latest nightly build (stock_snapshot.signal), never by hand.

Usage:
    python stock_scorecard.py LYB [--out earnings] [--no-render]
reads scorecards/<TICKER>.json and writes <out>/<ticker>-scorecard-<date>.html/.png/.pdf.
"""
import argparse
import json
import math
import subprocess
from datetime import datetime, timezone
from html import escape as e
from pathlib import Path

from stock_snapshot import RENDER, ROOT, SYMBOL, _band, latest_build, signal

FACTS = ROOT / 'scorecards'
INDEX_EVENTS = ROOT / 'index-events'
LABELS = ['Strong Buy', 'Buy', 'Hold Positive', 'Hold Negative', 'Sell']
BUY_DISCOUNT, STRONG_DISCOUNT = 0.20, 0.30


def floor_cents(value):
    return math.floor(value * 100 + 1e-9) / 100


def per_share(fcf_bn, rate, shares_m):
    """No-growth equity value per share from annual FCF in billions and shares in millions."""
    if rate <= 0 or shares_m <= 0:
        raise ValueError('rate and shares must be positive')
    return fcf_bn * 1e9 / rate / (shares_m * 1e6)


def valuation(v, price):
    rows = [dict(s, value=per_share(s['fcf_bn'], s['rate'], v['shares_m'])) for s in v['scenarios']]
    base = next(r for r in rows if r['name'] == 'Base')
    return dict(rows=rows, base=base['value'], buy=floor_cents(base['value'] * (1 - BUY_DISCOUNT)),
                strong_buy=floor_cents(base['value'] * (1 - STRONG_DISCOUNT)),
                implied_fcf_bn=price * v['shares_m'] * 1e6 * base['rate'] / 1e9, rate=base['rate'])


EXP_YEARS, EXP_TERMINAL, EXP_BAND = 10, 0.025, 0.02


def grown_value(fcf_bn, growth, rate, shares_m, years=EXP_YEARS, terminal=EXP_TERMINAL):
    """Per-share value: FCF grows at `growth` for `years`, then at `terminal` for ever, discounted at `rate`."""
    if rate <= terminal:
        raise ValueError('rate must exceed the terminal growth')
    f, total = fcf_bn, 0.0
    for t in range(1, years + 1):
        f *= 1 + growth
        total += f / (1 + rate) ** t
    total += f * (1 + terminal) / (rate - terminal) / (1 + rate) ** years
    return total * 1e9 / (shares_m * 1e6)


def implied_growth(price, fcf_bn, rate, shares_m, years=EXP_YEARS, terminal=EXP_TERMINAL):
    """The yearly growth over `years` at which grown_value equals the price (bisection, -50% to +100%)."""
    lo, hi = -0.5, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if grown_value(fcf_bn, mid, rate, shares_m, years, terminal) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def expectations(f):
    """Rows with values, the implied growth and the verdict against the trend rows (band +-2 points)."""
    v, x = f['valuation'], f['valuation']['expectations']
    base = next(s for s in v['scenarios'] if s['name'] == 'Base')
    rate, shares = base['rate'], v['shares_m']
    rows = [dict(r, fcf_bn=r.get('fcf_bn', base['fcf_bn']),
                 value=grown_value(r.get('fcf_bn', base['fcf_bn']), r['growth'], rate, shares,
                                  terminal=r.get('terminal', EXP_TERMINAL))) for r in x['rows']]
    g = implied_growth(f['price'], base['fcf_bn'], rate, shares)
    trends = [r['growth'] for r in rows if r.get('trend')]
    verdict = None
    if trends:
        lo, hi = min(trends), max(trends)
        verdict = 'low' if g < lo - EXP_BAND else 'high' if g > hi + EXP_BAND else 'within'
    return dict(rows=rows, implied=g, rate=rate, base_fcf=base['fcf_bn'], verdict=verdict,
                trend_lo=min(trends) if trends else None, trend_hi=max(trends) if trends else None)


VERDICT = {'low': ('EXPECTATIONS BELOW TREND', 'green'), 'within': ('EXPECTATIONS WITHIN TREND', 'amber'),
           'high': ('EXPECTATIONS ABOVE TREND', 'red')}
VERDICT_ES = {'low': 'EL PRECIO PIDE MENOS QUE LA TENDENCIA', 'within': 'EL PRECIO PIDE LO QUE MARCA LA TENDENCIA',
              'high': 'EL PRECIO PIDE MÁS QUE LA TENDENCIA'}


def _gp(g, lang='en'):
    t = f'{g * 100:+.1f}%'.replace('+0.0%', '0.0%')
    return t.replace('.', ',').replace('-', '\u2212') if lang == 'es' else t


def expectations_html(f, cur, lang='en'):
    x, es = expectations(f), lang == 'es'
    money = lambda v: f'{cur}{num(v, 2, lang)} mil M' if es else f'{cur}{_bn(v)}B'
    gp = lambda g: _gp(g, lang)
    nw = ' style="white-space:nowrap"' if es else ''       # Spanish amounts are longer; never split them
    body = ''.join(f'<tr class="{"base" if r.get("trend") else ""}"><td>{e(r["label"])}</td><td{nw}>{money(r["fcf_bn"])}</td>'
                   f'<td>{gp(r["growth"])}</td><td class="v"{nw}>{cur}{num(r["value"], 2, lang)}</td></tr>' for r in x['rows']
                   if not r.get('hide'))
    head = '<tr><th>' + e(f['valuation']['expectations'].get('header', 'Caso: 10 años, luego 2,5%' if es else 'Case: 10 years, then 2.5%')) \
        + ('</th><th>FCF inicial</th><th>Crece al año</th><th>' if es else '</th><th>FCF start</th><th>Growth/yr</th><th>') \
        + e(f['currency']) + ('/acción</th></tr>' if es else '/share</th></tr>')
    if es:
        implied = (f'El precio de {cur}{num(f["price"], 2, lang)} pide que el FCF crezca un {gp(x["implied"])} al año durante 10 años '
                   f'desde {money(x["base_fcf"])}, a una tasa del {pct(x["rate"], lang)}.')
    else:
        implied = (f'Price {cur}{f["price"]:,.2f} implies {_gp(x["implied"])} FCF growth a year for 10 years '
                   f'from {cur}{_bn(x["base_fcf"])}B at {pct(x["rate"])}.')
    line = ''
    if x['verdict']:
        text, tone = VERDICT[x['verdict']]
        lo, hi = gp(x['trend_lo']), gp(x['trend_hi'])
        rng = lo if lo == hi else f'{lo} a {hi}' if es else f'{lo} to {hi}'
        line = f'<div class="exp {tone}">{text}: implied {gp(x["implied"])} vs trend {rng}</div>' if not es else \
            f'<div class="exp {tone}">{VERDICT_ES[x["verdict"]]}: {gp(x["implied"])} frente a {rng}</div>'
    fx = f.get('fx_eur')
    eur = ''
    if fx and f['currency'] != 'EUR':
        r = fx['per_eur']
        txt = f'En euros (1 € = {num(r, 4, lang)} {f["currency"]}, {fx["asof"]}): precio {num(f["price"] / r, 2, lang)} €' if es else \
            'In euros (1 € = {:.4f} {}, {}): price €{:,.2f}'.format(r, f['currency'], fx['asof'], f['price'] / r)
        eur = f'<div class="eur">{e(txt)}</div>'
    note = f['valuation']['expectations'].get('note', '')
    return (f'<table class="val">{head}{body}</table>{line}<div class="plain">{e(implied)}</div>{eur}'
            f'<div class="small" style="margin-top:6px">{e(note)}</div>')


def _bn(x):
    """Billions with two decimals, or three when the input has a third (1.325 stays 1.325, never 1.32)."""
    t = f'{x:.3f}'
    return t[:-1] if t.endswith('0') else t


def euro_line(fx, v, price, currency):
    """Base, Buy, Strong Buy and price in euros from a dated quote (units of the listing currency per euro).
    Zones are converted first and then rounded down, so the euro Buy is never above the listing-currency Buy."""
    if currency == 'EUR' or not fx:
        return ''
    r = fx['per_eur']
    if r <= 0:
        raise ValueError('per_eur must be positive')
    return (f'In euros (1 € = {r:.4f} {currency}, {fx["asof"]}): Base €{v["base"] / r:,.2f}  •  '
            f'Buy ≤ €{floor_cents(v["buy"] / r):,.2f}  •  Strong Buy ≤ €{floor_cents(v["strong_buy"] / r):,.2f}  •  '
            f'Price €{price / r:,.2f}')


TEXT = {
    'en': dict(labels={}, crumb='STOCK SCORECARD', indep='INDEPENDENT SCORE', yoy='YEAR OVER YEAR', scenario='Scenario',
               fcf='Annual equity FCF', rate='Rate', per_share='{cur}/share', buy='Buy', strong='Strong Buy',
               zones_note='20% / 30% below base, rounded down to cents.',
               implies='Price implies {fcf} annual FCF at {rate}, no growth.', sources='Sources', bn='B',
               scen_names={}, title='scorecard'),
    'es': dict(labels={'Strong Buy': 'Compra fuerte', 'Buy': 'Compra', 'Hold Positive': 'Mantener positivo',
                       'Hold Negative': 'Mantener negativo', 'Sell': 'Venta'},
               crumb='FICHA DE LA ACCIÓN', indep='NOTA INDEPENDIENTE', yoy='INTERANUAL', scenario='Escenario',
               fcf='FCF anual del accionista', rate='Tasa', per_share='{cur}/acción', buy='Compra', strong='Compra fuerte',
               zones_note='20% / 30% por debajo del base, redondeado a la baja.',
               implies='El precio implica {fcf} de FCF anual al {rate}, sin crecimiento.', sources='Fuentes', bn=' mil M',
               scen_names={'Bear': 'Bajista', 'Base': 'Base', 'Bull': 'Alcista'}, title='ficha'),
}


def num(x, nd=2, lang='en'):
    """Thousands and decimals in the card's language: 1,234.56 in English, 1.234,56 in Spanish."""
    t = f'{x:,.{nd}f}'
    return t.translate(str.maketrans(',.', '.,')) if lang == 'es' else t


def pct(rate, lang='en'):
    t = f'{rate * 100:g}%'
    return t.replace('.', ',') if lang == 'es' else t


def score_text(score):
    """One decimal, or two when rounding would move the score into another label band (5.47 is not 5.5)."""
    return f'{score:.1f}' if _band(round(score, 1)) == _band(score) else f'{score:.2f}'


MONTHS_ES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']


def model_line(sig, built, lang='en', blocker=None):
    if lang == 'es':
        day = f'{int(built[8:10])} {MONTHS_ES[int(built[5:7]) - 1]}' if built else 'último'
        if not sig and blocker:
            return f'Build InvestorAce™ del {day}: incluida sin etiqueta ({blocker}).'
        if not sig:
            return f'Build InvestorAce™ del {day}: no incluida; sin nota oficial.'
        review = '; revisión pendiente' if sig.get('review') == 'REVIEW_REQUIRED' else ''
        label = TEXT['es']['labels'].get(sig['label'], sig['label'])
        return f'Build InvestorAce™ del {day}: {label} {num(sig["score"], 2, "es")}{review}.'
    day = f'{datetime.fromisoformat(built.replace("Z", "+00:00")):%b} {int(built[8:10])}' if built else 'latest'
    if not sig and blocker:
        return f'InvestorAce™ {day} build: scored, no label ({blocker}).'
    if not sig:
        return f'InvestorAce™ {day} build: not listed; no official score.'
    review = '; review required' if sig.get('review') == 'REVIEW_REQUIRED' else ''
    return f'InvestorAce™ {day} build: {sig["label"]} {sig["score"]:.2f}{review}.'


def _txt(item):
    return item['text'] if 'text' in item else f'{item["value"]:.2f}'


def _bars(chart):
    items = chart['items']
    top = max(abs(i['value']) for i in items) or 1
    if chart.get('kind', 'columns') == 'columns':
        cols = ''.join(
            f'<div class="col"><b>{e(_txt(i))}</b>'
            f'<div class="bar{" hi" if i.get("highlight") else ""}{" ng" if i["value"] < 0 else ""}" style="height:{max(4, 80 * abs(i["value"]) / top):.0f}px"></div>'
            f'<span>{e(i["label"])}</span></div>' for i in items)
        return f'<div class="cols">{cols}</div>'
    rows = ''.join(
        f'<div class="hrow"><span>{e(i["label"])}</span><div class="track"><div class="hbar{" hi" if i.get("highlight") else ""}{" ng" if i["value"] < 0 else ""}" '
        f'style="width:{100 * abs(i["value"]) / top:.0f}%"></div></div><b>{e(_txt(i))}</b></div>'
        for i in items)
    return f'<div class="hbars">{rows}</div>'


CSS = '''
:root{--navy:#13263d;--bg:#edf2f6;--ink:#13263d;--teal:#3fb9a0;--green:#0f7a5c;--red:#a3253a;--amber:#8a4a12;--muted:#4f5d6e;--line:#c9d4e0;--pale:#e8f0fa}
*{box-sizing:border-box}body{margin:0;width:1728px;background:var(--bg);color:var(--ink);font-family:'DejaVu Sans','Liberation Sans',sans-serif}
header{background:var(--navy);color:#fff;padding:16px 44px 24px 46px;border-left:14px solid var(--teal);display:flex;justify-content:space-between;gap:30px}
.crumb{color:#8fd0e8;font-weight:700;font-size:21px;letter-spacing:.03em}h1{font-size:62px;margin:4px 0 8px;line-height:1.05}
.head{font-size:29px;color:#e6edf5}.px{font-size:22px;color:#cbd6e2;margin-top:18px}
.score{background:#233b57;border-radius:16px;padding:14px 24px;min-width:445px;align-self:center}.score .k{color:#b8cee6;font-weight:700;font-size:20px;letter-spacing:.04em}
.score .n{font-size:50px;font-weight:700;margin:6px 0 2px}.score .l{color:#ffd28a;font-weight:700;font-size:25px;letter-spacing:.03em}
.pills{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;padding:16px 42px 0}.pill{border:2px solid var(--line);border-radius:10px;background:#f6f9fc;text-align:center;padding:6px;font-weight:700;font-size:22px;color:#4a5e76}
.pill.on{background:#fff0d6;border-color:#e2a24a;color:var(--amber)}.pill.on::before{content:'\\25CF  ';}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;padding:20px 42px 0}.box{background:#fff;border:2px solid #d5dfea;border-radius:16px;padding:16px 24px;min-height:424px}
.box.low{min-height:250px}.box h3{margin:0 0 6px;font-size:29px;letter-spacing:.02em}.sub{color:var(--muted);font-size:19px;margin-bottom:8px}
.res{width:100%;border-collapse:collapse;font-size:22px}.res th{color:#4a6a8a;font-size:19px;text-align:left;padding:2px 0 6px}.res td{padding:8px 0;border-bottom:2px solid #dbe3ec}
.res td.v{font-weight:700;width:150px}.res td.c{font-weight:700;width:210px}.pos{color:var(--green)}.neg{color:var(--red)}.note{color:var(--muted);font-size:19px;margin-top:12px}
.val{width:100%;border-collapse:collapse;font-size:22px}.val th{color:#4a6a8a;font-size:19px;text-align:left;padding:4px 8px}.val td{padding:9px 8px}.val td:first-child{font-weight:700;font-size:23px}
.val td.v{font-weight:700;font-size:24px}.val tr.base td{background:var(--pale)}.val tr.base td:first-child{border-radius:8px 0 0 8px}.val tr.base td:last-child{border-radius:0 8px 8px 0}
.zones{display:flex;gap:80px;white-space:nowrap;color:var(--green);font-weight:700;font-size:30px;margin:14px 0 4px}.small{color:var(--muted);font-size:19px}.plain{font-size:20px;margin-top:10px}.eur{font-size:19px;font-weight:700;color:#2d4a66;margin-top:6px}.exp{font-weight:700;font-size:25px;margin:14px 0 2px}.exp.green{color:var(--green)}.exp.amber{color:var(--amber)}.exp.red{color:#b3261e}.warn{color:var(--amber);font-weight:700;font-size:20px;margin-top:12px}
.cols{display:flex;align-items:flex-end;justify-content:space-around;height:138px;border-bottom:2px solid var(--line);margin:4px 22px 0}
.col{display:flex;flex-direction:column;align-items:center;width:110px}.col b{font-size:20px;margin-bottom:6px}.col span{position:relative;top:34px;height:0;color:#4a6a8a;font-weight:700;font-size:18px;white-space:nowrap}
.bar{width:110px;background:#91b5cf;border-radius:4px 4px 0 0}.bar.hi,.hbar.hi{background:#2a7099}.bar.ng,.hbar.ng{background:#e3a3ad}.bar.ng.hi,.hbar.ng.hi{background:#a3253a}
.hbars{margin-top:8px}.hrow{display:grid;grid-template-columns:335px 1fr 150px;align-items:center;gap:14px;margin:10px 0;font-size:20px}.hrow b{font-size:20px}
.track{height:24px}.hbar{height:24px;background:#91b5cf;border-radius:4px}.hbar.hi{background:#258a7c}
.lines div{font-size:21px;margin:8px 0}.lines .model{color:var(--amber);font-weight:700;font-size:22px;margin-top:12px}
.idx{margin-top:6px;font-size:16px;font-weight:700;letter-spacing:.03em;color:#f2c46b}
.stg{margin-top:12px;font-size:19px;font-weight:700;letter-spacing:.03em;color:#cfd8e3}.stg.s1{color:#8fb4ea}.stg.s2{color:#7fe0b4}.stg.s3{color:#f2c46b}.stg.s4{color:#f39aa8}
footer{padding:12px 44px 14px;color:var(--muted);font-size:17px;line-height:1.6}
'''

STAGES = {
    'en': {1: 'above a falling 40-week average', 2: 'above a rising 40-week average',
           3: 'below a rising 40-week average', 4: 'below a falling 40-week average'},
    'es': {1: 'sobre una media de 40 semanas bajista', 2: 'sobre una media de 40 semanas alcista',
           3: 'bajo una media de 40 semanas alcista', 4: 'bajo una media de 40 semanas bajista'},
}


def stage_text(stage, lang='en'):
    """Weinstein stage line on every card (user's rule, Dec 12). A missing stage stays unknown, never guessed."""
    word = 'FASE' if lang == 'es' else 'STAGE'
    if not stage or stage.get('value') not in (1, 2, 3, 4):
        return word + (' — sin dato' if lang == 'es' else ' — not recorded')
    asof = f' ({stage["asof"]})' if stage.get('asof') else ''
    return f'{word} {stage["value"]}  •  {STAGES[lang][stage["value"]]}{asof}'


def index_events(ticker, folder=INDEX_EVENTS):
    """Dated index adds/removes for one ticker from index-events/*.json (newest effective date first)."""
    found = []
    for path in sorted(Path(folder).glob('*.json')) if Path(folder).is_dir() else []:
        data = json.loads(path.read_text(encoding='utf-8'))
        for ev in data.get('events', []):
            if ev.get('ticker', '').upper() == ticker.upper():
                found.append(dict(ev, index=data.get('index', path.stem)))
    return sorted(found, key=lambda ev: ev.get('effective') or ev.get('announced') or '', reverse=True)


def index_text(events, lang='en'):
    """One line per card: the latest index event, or '' when the ticker has none."""
    if not events:
        return ''
    ev = events[0]
    fmt = lambda d: datetime.strptime(d, '%Y-%m-%d').strftime('%b %-d, %Y') if d else '?'
    if lang == 'es':
        verb = 'entra' if ev['action'] == 'add' else 'sale'
        if not ev.get('effective'):
            return f'{ev["index"]}: {verb} (anunciado {ev.get("announced") or "?"}; sin fecha efectiva)'
        return f'{ev["index"]}: {verb} el {ev.get("effective", "?")} (anunciado {ev.get("announced", "?")})'
    verb = 'joins' if ev['action'] == 'add' else 'leaves'
    if not ev.get('effective'):
        return f'{ev["index"].upper()}: {verb} (announced {fmt(ev.get("announced"))}; effective date not stated)'
    return f'{ev["index"].upper()}: {verb} {fmt(ev.get("effective"))} (announced {fmt(ev.get("announced"))})'


def page(f, sig, *, built=None, blocker=None, index=None):
    lang = f.get('lang', 'en')
    t = TEXT[lang]
    cur = SYMBOL.get(f['currency'], f['currency'] + ' ')
    if lang == 'es' and f['currency'] == 'USD':
        cur = 'US$ '
    label = _band(f['score'])
    name = lambda x: t['labels'].get(x, x)
    v = valuation(f['valuation'], f['price'])
    zstyle = ' style="gap:36px;font-size:26px"' if len(cur.strip()) > 1 else ''
    pills = ''.join(f'<div class="pill{" on" if lab == label else ""}">{e(name(lab))}</div>' for lab in LABELS)
    rows = ''.join(f'<tr><td>{e(r["metric"])}</td><td class="v">{e(r["value"])}</td>'
                   f'<td class="c {e(r.get("tone", ""))}">{e(r["change"])}</td></tr>' for r in f['results']['rows'])
    scen = ''.join(f'<tr class="{"base" if s["name"] == "Base" else ""}"><td>{e(t["scen_names"].get(s["name"], s["name"]))}</td>'
                   f'<td>{cur}{_bn(s["fcf_bn"]) if lang == "en" else num(s["fcf_bn"], 2, lang)}{t["bn"]}</td>'
                   f'<td>{pct(s["rate"], lang)}</td><td class="v">{cur}{num(s["value"], 2, lang)}</td></tr>' for s in v['rows'])
    chart = f['chart']
    lines = ''.join(f'<div>{e(line)}</div>' for line in f['watch']['lines'])
    score = score_text(f["score"]).replace('.', ',') if lang == 'es' else score_text(f["score"])
    implied = t['implies'].format(fcf=f'{cur}{num(v["implied_fcf_bn"], 2, lang)}{t["bn"]}', rate=pct(v['rate'], lang))
    eur = f.get('eur_line') if lang == 'es' else euro_line(f.get("fx_eur"), v, f["price"], f["currency"])
    if lang == 'es' and f.get('fx_eur') and f['currency'] != 'EUR':
        r = f['fx_eur']['per_eur']
        eur = (f'En euros (1 € = {num(r, 4, lang)} {f["currency"]}, {f["fx_eur"]["asof"]}): Base {num(v["base"] / r, 2, lang)} €  •  '
               f'Compra ≤ {num(floor_cents(v["buy"] / r), 2, lang)} €  •  Compra fuerte ≤ {num(floor_cents(v["strong_buy"] / r), 2, lang)} €  •  '
               f'Precio {num(f["price"] / r, 2, lang)} €')
    if f['valuation'].get('expectations'):
        valbox = expectations_html(f, cur, lang)
    else:
        valbox = (f'<table class="val"><tr><th>{t["scenario"]}</th><th>{t["fcf"]}</th><th>{t["rate"]}</th>'
                  f'<th>{e(t["per_share"].format(cur=f["currency"]))}</th></tr>{scen}</table>'
                  f'<div class="zones"{zstyle}><span>{t["buy"]} ≤ {cur}{num(v["buy"], 2, lang)}</span>'
                  f'<span>{t["strong"]} ≤ {cur}{num(v["strong_buy"], 2, lang)}</span></div>'
                  f'<div class="small">{t["zones_note"]}</div><div class="eur">{e(eur or "")}</div>'
                  f'<div class="plain">{e(implied)}</div>')
    return f'''<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{e(f["name"])} {t["title"]}</title><style>{CSS}</style></head><body>
<header><div><div class="crumb">{t["crumb"]} &nbsp;/&nbsp; {e(f["exchange"])}: {e(f["ticker"])} &nbsp;/&nbsp; {e(f["tag"])}</div>
<h1>{e(f["name"])}</h1><div class="head">{e(f["headline"])}</div><div class="px">{e(f["price_line"])}</div></div>
<div class="score"><div class="k">{t["indep"]}</div><div class="n">{score} / 10</div><div class="l">{e(name(label).upper())}</div>
<div class="stg s{(f.get("stage") or {}).get("value", 0)}">{e(stage_text(f.get("stage"), lang))}</div>{f'<div class="idx">{e(index)}</div>' if index else ''}</div></header>
<div class="pills">{pills}</div>
<div class="grid">
<div class="box"><table class="res"><tr><th style="font-size:29px;color:var(--ink)">{e(f["results"]["title"])}</th><th></th><th>{t["yoy"]}</th></tr>{rows}</table>
<div class="note">{e(f["results"].get("note", ""))}</div></div>
<div class="box"><h3>{e(f["valuation"]["title"])}</h3>{valbox}
<div class="warn">{e(f["valuation"]["condition"])}</div></div>
<div class="box low"><h3>{e(chart["title"])}</h3><div class="sub">{e(chart["subtitle"])}</div>{_bars(chart)}
<div class="small" style="margin-top:{40 if chart.get("kind", "columns") == "columns" else 8}px;font-size:16px">{e(chart.get("note", ""))}</div></div>
<div class="box low"><h3>{e(f["watch"]["title"])}</h3><div class="lines">{lines}<div class="model">{e(model_line(sig, built, lang, blocker))}</div></div></div>
</div>
<footer>{e(f["footnote"])}<br>{t["sources"]}: {e(f["sources"])}</footer></body></html>'''


def load(ticker, folder=FACTS, lang='en'):
    path = Path(folder) / f'{ticker.upper()}{"" if lang == "en" else "." + lang}.json'
    if not path.exists():
        raise SystemExit(f'No facts file {path}: write it from the primary sources first (see the stock-scorecard skill).')
    return json.loads(path.read_text(encoding='utf-8'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('ticker')
    parser.add_argument('--out', default=str(ROOT / 'earnings'))
    parser.add_argument('--no-render', action='store_true')
    parser.add_argument('--lang', default='en', choices=sorted(TEXT))
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    build = latest_build()
    facts = load(args.ticker, lang=args.lang)
    facts.setdefault('lang', args.lang)
    built = (build.get('_evidence') or {}).get('captured_at')
    out = Path(args.out) / f'{args.ticker.lower()}-scorecard{"" if args.lang == "en" else "-" + args.lang}-{now:%Y-%m-%d}'
    out.parent.mkdir(parents=True, exist_ok=True)
    row = build.get(args.ticker.upper())
    blocker = (((row or {}).get('opportunity') or {}).get('price_thresholds') or {}).get('blocker') \
        if isinstance(row, dict) else None
    html_path = out.with_name(out.name + '.html')      # with_suffix would cut "tpw.ax-scorecard-..." at the dot
    html_path.write_text(page(facts, signal(build, args.ticker.upper()), built=built, blocker=blocker,
                                                    index=index_text(index_events(args.ticker), args.lang)),
                                        encoding='utf-8')
    print(html_path)
    if not args.no_render:
        subprocess.run(['node', str(RENDER), str(html_path), str(out)], check=True)


if __name__ == '__main__':
    main()
