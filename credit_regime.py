"""Read-only, provisional credit context for the public investing dashboards."""
import csv
from datetime import date, datetime, time, timedelta, timezone
import io
import json
import math
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

SOURCE = "https://www.financialresearch.gov/financial-stress-index/data/fsi.csv"
NY = ZoneInfo("America/New_York")

def classify(level, delta, level_pct, delta_pct):
    if level > 0 and level_pct >= 75 and delta >= 0:
        return 'off', False
    if level < 0 and level_pct < 40 and delta <= 0:
        return 'on', False
    return 'neutral', level_pct >= 75 and delta_pct >= 75 and delta > 0

def snapshot(csv_text, now):
    result = dict(schema='credit-regime-v1', state='unknown', caution=False, retrieved_at=now.isoformat())
    try:
        by_date = {}
        for row in csv.DictReader(io.StringIO(csv_text.lstrip('\ufeff'))):
            d = date.fromisoformat(row['Date'])
            value = float(row['Credit'])
            if not math.isfinite(value) or d in by_date:
                return result
            by_date[d] = value
        rows = sorted(by_date.items())
        if len(rows) < 273:
            return result
        observed, level = rows[-1]
        local_today = now.astimezone(NY).date()
        if observed > local_today or observed.weekday() > 4:
            return result
        # The source publishes two US business days late. Allow one further
        # weekday (e.g. a holiday); never present older data as current.
        lag = sum((observed + timedelta(days=n)).weekday() < 5
                  for n in range(1, (local_today-observed).days+1))
        if lag > 3 or (observed - rows[-21][0]).days > 36 or (observed - rows[-253][0]).days > 380:
            return result
        deadline = observed
        for _ in range(4):
            deadline += timedelta(days=1)
            while deadline.weekday() > 4:
                deadline += timedelta(days=1)
        delta = level - rows[-21][1]
        rank = lambda xs, x: 100 * sum(v <= x for v in xs) / 252
        level_pct = rank((v for _, v in rows[-253:-1]), level)
        delta_pct = rank((rows[i][1] - rows[i-20][1] for i in range(len(rows)-253, len(rows)-1)), delta)
        state, caution = classify(level, delta, level_pct, delta_pct)
        return dict(result, state=state, caution=caution, observation=observed.isoformat(),
                    expires_at=datetime.combine(deadline,time(),NY).isoformat(),
                    level=round(level,3), delta20=round(delta,3),
                    level_pct=round(level_pct,1), delta_pct=round(delta_pct,1))
    except (ValueError, KeyError, TypeError, csv.Error, OverflowError):
        return result

def panel(language):
    return (f'<section class="credit-panel" data-credit-regime data-lang="{language}">'
            '<a href="https://www.financialresearch.gov/financial-stress-index/">OFR Financial Stress Index</a>'
            '</section><script defer src="/InvestorAce/credit-regime/panel.js"></script>')

def pages(*, refresh=False):
    now = datetime.now(timezone.utc)
    raw = ''
    if refresh:
        try:
            with urlopen(SOURCE, timeout=12) as response:
                raw = response.read(2_000_001).decode('utf-8-sig')
            if len(raw) > 2_000_000:
                raw = ''
        except (OSError, UnicodeError):
            pass
    return [(Path('credit-regime/panel.js'), Path(__file__).with_name('credit-regime-panel.js').read_text(encoding='utf-8')),
            (Path('credit-regime/latest.json'), json.dumps(snapshot(raw, now), allow_nan=False) + '\n')]
