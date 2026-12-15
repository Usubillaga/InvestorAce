/* InvestorAce Market Monitor: observational data only. */
(function () {
  'use strict';
  const FEED = 'https://usubillaga.github.io/InvestorAce-Tradingdesk/dist/quotes.json';
  const WINDOWS = [1, 20, 63];
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const validDate = s => typeof s === 'string' && ISO.test(s) && Number.isFinite(Date.parse(s+'T00:00:00Z'));
  function verify(p) {
    return p?.schema === 'rsp-spy-breadth-v1' && ['ok','stale'].includes(p.status)
      && validDate(p.as_of) && WINDOWS.every(w => Number.isFinite(p.ratio?.[w]))
      && [p.rsp20,p.spy20].every(Number.isFinite)
      && Array.isArray(p.chart) && p.chart.length === 64
      && p.chart.every((row,i) => Array.isArray(row) && validDate(row[0])
        && Number.isFinite(row[1]) && row[1] > 0 && (!i || row[0] > p.chart[i-1][0]))
      && p.chart.at(-1)[0] === p.as_of;
  }
  function isFresh(p, now) {
    return verify(p) && p.status === 'ok' && p.as_of === p.expected_as_of
      && Number.isFinite(p.fresh_until) && now < p.fresh_until * 1000;
  }
  function plot(values) {
    const y = values.map(x => x[1]), lo = Math.min(100, ...y), hi = Math.max(100, ...y), span = hi-lo;
    const pos = n => (span ? 101 - 88*(n-lo)/span : 57).toFixed(2);
    const line = y.map((n,i) => (10 + 580*i/(y.length-1)).toFixed(2)+','+pos(n)).join(' ');
    return {points:line, base:pos(100)};
  }
  const dict = {
    de:['Letzter abgeschlossener US-Handelstag','Veraltet · letzter verifizierter Stand','Keine verifizierten paarweisen Schlusskurse verfügbar.','Handelstag','Handelstage','Schlussstand','20 Handelstage einzeln','Verhältnis auf 100 normiert','Verlauf RSP/SPY'],
    en:['Last completed US session','Stale · last verified close','No verified paired closing prices available.','session','sessions','Close as of','20 sessions, individually','Ratio rebased to 100','RSP/SPY ratio chart'],
    es:['Última sesión bursátil de EE. UU. cerrada','Desactualizado · último cierre verificado','No hay cierres sincronizados y verificados.','sesión','sesiones','Cierre del','20 sesiones, por separado','Ratio normalizado a 100','Gráfico del ratio RSP/SPY']
  };
  function render(p, lang, now) {
    const a = dict[lang] || dict.en;
    if (!verify(p)) return '<p class="ia-rsp-meta">' + a[2] + '</p>';
    const frac = new Intl.NumberFormat(lang,{style:'percent',minimumFractionDigits:2,maximumFractionDigits:2,signDisplay:'exceptZero'});
    const day = new Intl.DateTimeFormat(lang,{dateStyle:'medium',timeZone:'UTC'});
    const show = v => frac.format(v/100);
    const status = isFresh(p,now) ? a[0] : a[1];
    const g = plot(p.chart);
    return '<p class="ia-rsp-meta">' + status + ' · ' + a[5] + ' ' + day.format(Date.parse(p.as_of)) + '</p>'
      + '<div class="ia-rsp-terms">' + WINDOWS.map(w => '<div><small>'+w+' '+(w===1?a[3]:a[4])+'</small><strong>'+show(p.ratio[w])+'</strong></div>').join('') + '</div>'
      + '<p class="ia-rsp-meta">'+a[6]+': RSP '+show(p.rsp20)+' · SPY '+show(p.spy20)+'</p>'
      + '<figure><svg viewBox="0 0 600 112" preserveAspectRatio="none" role="img" aria-label="'+a[8]+'">'
      + '<path d="M10 '+g.base+'H590" stroke="currentColor" opacity=".35" stroke-dasharray="4 4"/>'
      + '<polyline points="'+g.points+'" fill="none" stroke="#61ddbb" stroke-width="2.25" vector-effect="non-scaling-stroke"/></svg>'
      + '<figcaption>'+day.format(Date.parse(p.chart[0][0]))+' → '+day.format(Date.parse(p.as_of))+' · '+a[7]+'</figcaption></figure>';
  }
  if (typeof module !== 'undefined') module.exports = {verify, isFresh, plot, render};
  if (typeof document === 'undefined') return;
  const panels = [...document.querySelectorAll('[data-ia-rsp]')];
  if (!panels.length) return;
  let last = null;
  async function update() {
    try {
      const response = await fetch(FEED,{cache:'no-store',signal:AbortSignal.timeout(7000)});
      if (!response.ok) throw new Error('market data unavailable');
      const p = (await response.json()).breadth;
      if (!verify(p) || (last && last.as_of > p.as_of)) throw new Error('incomplete market data');
      last = p;
    } catch {
      if (last) last = {...last,status:'stale'};
    }
    for (const root of panels) root.querySelector('[data-ia-rsp-reading]').innerHTML = render(last,root.dataset.iaRsp,Date.now());
  }
  update();
  setInterval(update,300000);
})();