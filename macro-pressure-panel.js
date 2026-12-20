'use strict';

(() => {
  const url = 'https://raw.githubusercontent.com/Usubillaga/InvestorAce/macro-pressure-data/latest.json';
  const labels = {
    en: ['No confirmed reading available.', 'No change confirmed', 'Pressure confirmed', 'Relief confirmed', 'Common observation', 'Last transition', 'Monitoring rule, not a trading signal.'],
    es: ['Sin lectura confirmada disponible.', 'Sin cambio confirmado', 'Presión confirmada', 'Alivio confirmado', 'Fecha común', 'Último cambio', 'Regla de vigilancia, no es una señal de trading.'],
    de: ['Keine bestätigte Messung verfügbar.', 'Kein Wechsel bestätigt', 'Druck bestätigt', 'Entspannung bestätigt', 'Gemeinsamer Datenstand', 'Letzter Wechsel', 'Beobachtungsregel, kein Handelssignal.']
  };
  const names = {monitoring: 1, pressure: 2, relief: 3};
  const day = value => {
    if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const time = Date.parse(value);
    return Number.isFinite(time) && new Date(time).toISOString().slice(0, 10) === value;
  };

  function describe(payload, lang, now = Date.now()) {
    const t = labels[lang] || labels.en;
    const unknown = t[0] + ' ' + t[6];
    const expiry = Date.parse(payload?.valid_until);
    if (payload?.schema !== 'macro-pressure-v1' || payload.status !== 'ok' ||
        !day(payload.as_of) || !Object.hasOwn(names,payload.state) ||
        !Number.isFinite(expiry) || expiry <= now || Date.parse(payload.as_of) > now ||
        expiry <= Date.parse(payload.as_of) || expiry - Date.parse(payload.as_of) > 10 * 86400000) return unknown;
    const event = payload.last_event;
    if (payload.state === 'monitoring' ? event !== null :
        (!day(event?.date) || event.kind !== payload.state || event.date > payload.as_of)) return unknown;
    const reading = t[names[payload.state]] + ' · ' + t[4] + ': ' + payload.as_of;
    return reading + (event ? ' · ' + t[5] + ': ' + event.date : '') + '. ' + t[6];
  }

  if (typeof module !== 'undefined') module.exports = {describe};
  if (typeof document === 'undefined') return;
  const boxes = [...document.querySelectorAll('[data-macro-pressure]')];
  if (!boxes.length) return;
  let latest = null;
  const render = () => {
    for (const box of boxes) {
      const reading = box.querySelector('[data-macro-reading]');
      const next = describe(latest, box.dataset.macroPressure);
      if (reading && reading.textContent !== next) reading.textContent = next;
    }
  };
  const refresh = async () => {
    try {
      const response = await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(10000)});
      latest = response.ok ? await response.json() : null;
    } catch { latest = null; }
    render();
  };
  refresh();
  setInterval(render,60000);
  setInterval(refresh,300000);
})();
