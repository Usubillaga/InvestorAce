(() => {
  'use strict';
  const base='/InvestorAce/credit-regime/latest.json';
  const labels={
    en:['Credit regime','Data unavailable or out of date','Risk on','Neutral','Risk off','Caution: credit stress is rising','Observation','20-observation change','OFR global credit contribution (index points; two-business-day publication lag). Provisional; not backtested and not a trading signal.','Financing exposure: strong cash generation and liquidity can cushion stress; weak cash flow and near-term refinancing make it worse.','Private ICE BofA spread comparison','Current US high-yield OAS (%)','Earlier OAS (%)','Difference (bp)','Nothing is uploaded or saved. Compare consistent dates from the same series.'],
    de:['Kreditregime','Daten fehlen oder sind veraltet','Risk-on','Neutral','Risk-off','Vorsicht: steigender Kreditstress','Beobachtung','Änderung über 20 Beobachtungen','Globaler OFR-Kreditbeitrag (Indexpunkte; Veröffentlichung mit zwei Geschäftstagen Verzögerung). Vorläufig, nicht im Backtest validiert und kein Handelssignal.','Finanzierung: Starker Cashflow und Liquidität können Stress abfedern; schwacher Cashflow und kurzfristige Refinanzierung erhöhen das Risiko.','Privater ICE-BofA-Spreadvergleich','Aktueller US-High-Yield-OAS (%)','Früherer OAS (%)','Differenz (Bp)','Keine Übertragung oder Speicherung. Nur konsistente Daten derselben Serie vergleichen.'],
    es:['Régimen de crédito','Datos no disponibles o desactualizados','Risk on','Neutral','Risk off','Cautela: aumenta el estrés crediticio','Observación','Cambio en 20 observaciones','Contribución global de crédito del OFR (puntos de índice; publicación con dos días hábiles de retraso). Indicador provisional, sin backtest ni señal de trading.','Exposición: la liquidez y la generación de caja pueden amortiguar el estrés; la poca caja y la refinanciación próxima lo agravan.','Contraste privado ICE BofA','OAS high yield EE. UU. actual (%)','OAS anterior (%)','Diferencia (pb)','No se envía ni guarda nada. Compara fechas coherentes de la misma serie.']
  };
  const make=(tag,txt)=>{const e=document.createElement(tag); if(txt!==undefined)e.textContent=txt; return e;};
  const link=(text,url)=>{const a=make('a',text);a.href=url;return a;};
  const num=(locale,n,precision=3)=>new Intl.NumberFormat(locale,{maximumFractionDigits:precision,signDisplay:'exceptZero'}).format(n);
  const started=new WeakSet();
  const read=()=>fetch(base,{cache:'no-store',credentials:'same-origin'}).then(response=>{if(!response.ok)throw Error('OFR');return response.json();});
  function panel(box) {
    started.add(box);
    const lang=box.dataset.lang||document.documentElement.lang;
    const t=labels[lang]||labels.en;
    const title=make('h2',t[0]), result=make('p',t[1]), method=make('p',t[8]), examples=make('p',t[9]);
    result.setAttribute('role','status');
    const exampleLabels=lang==='es'?['GOOGL: más liquidez, no inmune','ORCL: más sensible por inversión y financiación']:lang==='de'?['GOOGL: mehr Liquidität, nicht immun','ORCL: sensibler durch Investitions- und Finanzierungsbedarf']:['GOOGL: more liquid, not immune','ORCL: more sensitive to capex and financing needs'];
    examples.append(' ',link(exampleLabels[0],'https://abc.xyz/investor/events/event-details/2026/2026-Q3-Earnings-Call-2026-Ujou16CTw9/'),' · ',link(exampleLabels[1],'https://www.sec.gov/Archives/edgar/data/1341439/000119312526495937/orcl-ex99_1.htm'));
    const fold=make('details'), summary=make('summary',t[10]), out=make('output');
    const inputs=[11,12].map(i=>{const label=make('label',t[i]+' '), ip=make('input');ip.type='number';ip.step='any';ip.autocomplete='off';label.append(ip);fold.append(label,' ');return ip;});
    const dates=(lang==='es'?['Fecha actual','Fecha anterior']:lang==='de'?['Aktuelles Datum','Früheres Datum']:['Current date','Earlier date']).map(c=>{const label=make('label',c+' '), ip=make('input');ip.type='date';ip.autocomplete='off';label.append(ip);fold.append(label,' ');return ip;}); 
    fold.prepend(summary);fold.append(make('p',t[14]),out,make('p'));
    fold.lastChild.append(link('ICE/FRED','https://fred.stlouisfed.org/series/BAMLH0A0HYM2'));
    const compare=()=>{const [now,prior]=inputs.map(i=>i.valueAsNumber);out.textContent=Number.isFinite(now)&&Number.isFinite(prior)&&dates.every(d=>d.value)&&dates[0].value>dates[1].value?t[13]+': '+num(lang,(now-prior)*100,1):'';};
    [...inputs,...dates].forEach(i=>i.addEventListener('input',compare));
    box.replaceChildren(title,result,method,examples,fold);
    method.append(' ',link('OFR','https://www.financialresearch.gov/financial-stress-index/'));
    let data;
    function show(){
      const expiry=Date.parse(data?.expires_at);
      const obs=Date.parse(data?.observation+'T00:00:00Z');
      const now=Date.now();
      const iso=(Number.isFinite(obs)?new Date(obs).toISOString().slice(0,10):'');
      const idx={on:2,neutral:3,off:4}[data?.state];
      if(data?.schema!=='credit-regime-v1' || !Number.isInteger(idx) || !(expiry>now && expiry>obs && expiry-obs<=7*86400000) || obs>now || iso!==data.observation ||
          !/^\d{4}-\d{2}-\d{2}$/.test(data.observation) || !Number.isFinite(data.level) || !Number.isFinite(data.delta20)){
        result.textContent=t[1];delete box.dataset.creditState;return;
      }
      box.dataset.creditState=data.state;
      result.textContent=t[idx]+(data.caution?' · '+t[5]:'')+' · '+t[6]+': '+data.observation+' ('+num(lang,data.level)+') · '+t[7]+': '+num(lang,data.delta20);
      setTimeout(show, Math.min(2147483647, Math.max(1000, expiry-Date.now()+100)));
    }
    read().then(payload=>{data=payload;show();}).catch(()=>{});
  }
  function mount(root=document){
    const boxes=[...(root.matches?.('[data-credit-regime]')?[root]:[]),...root.querySelectorAll('[data-credit-regime]')];
    boxes.forEach(box=>{if(!started.has(box))panel(box);});
  }
  window.InvestorAceCreditRegime={mount};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>mount(),{once:true});
  else mount();
})();
