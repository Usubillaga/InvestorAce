'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const script = fs.readFileSync('credit-regime-panel.js','utf8');
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.events={};}
  append(...x){this.children.push(...x);}
  prepend(...x){this.children.unshift(...x);}
  get lastChild(){return this.children.at(-1);}
  setAttribute(){}
  replaceChildren(...x){this.children=x;}
  addEventListener(event,func){this.events[event]=func;}
}
async function fixture(payload) {
  const box=new Element('section');
  const calls=[];
  const now=Date.parse('2026-12-16T03:23Z');
  class MockDate extends Date {static now(){return now;}}
  const doc={readyState:'complete',documentElement:{lang:'en'},querySelectorAll:()=>[box],createElement:tag=>new Element(tag)};
  const ctx={document:doc,window:{},fetch:async (url, opts)=>{calls.push(url);assert.equal(opts.credentials,'same-origin'); if(!payload)throw Error('offline');return {ok:true,json:async()=>payload};},Date:MockDate,Intl,setTimeout(){}};
  vm.runInNewContext(script,ctx);
  await new Promise(resolve=>setImmediate(resolve));
  return {box,calls,ctx};
}
(async()=>{
  const base={schema:'credit-regime-v1',state:'neutral',caution:true,observation:'2026-12-11',expires_at:'2026-12-17T05:00Z',level:-.736,delta20:.188};
  for(const payload of [null,{...base,expires_at:'2026-12-16T03:22Z'},{...base,observation:'2026-12-17'},{...base,expires_at:'2027-01-01'},{...base,observation:'2026-02-31'}]){
    const {box}=await fixture(payload);
    assert.equal(box.children[1].textContent,'Data unavailable or out of date');
    assert.equal(box.dataset.creditState,undefined);
  }
  const {box,calls,ctx}=await fixture(base);
  assert.match(box.children[1].textContent,/Neutral.*Caution/);
  const fold=box.children.find(el=>el.tag==='details');
  const ip=fold.children.filter(el=>el.tag==='label').map(el=>el.children[0]);
  ip[0].valueAsNumber=3.85;ip[1].valueAsNumber=3.60;ip[2].value='2026-12-14';ip[3].value='2026-12-08';
  ip[3].events.input();
  assert.match(fold.children.find(el=>el.tag==='output').textContent,/\+25/);
  ctx.window.InvestorAceCreditRegime.mount();
  assert.deepEqual(calls,['/InvestorAce/credit-regime/latest.json']);
})().catch(err=>{console.error(err);process.exitCode=1;});
