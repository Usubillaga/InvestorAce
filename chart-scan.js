// Chart scan (owner, 1 Jan 2027): chart patterns with their losers, for chart-scan.html and, under node, for chart_scan_data.py.
// Every rule reads candles up to its signal only. Display only: no label, score or trading rule of the model reads it.
// 1 R = distance from the entry (close of the signal candle) to the stop. Exit: stop, or after 2 R the first close beyond
// the EMA 9; intraday trades also end at the last candle of the day.
const Scan=(()=>{
const ema=(a,n)=>{const k=2/(n+1),r=[];let e=a[0];for(let i=0;i<a.length;i++){e=i?a[i]*k+e*(1-k):a[0];r.push(e)}return r};
const roll=(a,n,f)=>a.map((_,i)=>i<n-1?null:f(a.slice(i-n+1,i+1)));
const mean=x=>x.reduce((a,b)=>a+b,0)/x.length, sd=x=>{const m=mean(x);return Math.sqrt(mean(x.map(v=>(v-m)**2)))};
const wild=(a,n)=>{const r=[];let e=null;for(let i=0;i<a.length;i++){if(i<n)r.push(i==n-1?(e=mean(a.slice(0,n))):null);else r.push(e=(e*(n-1)+a[i])/n)}return r};
const quant=(a,q)=>{if(!a.length)return null;const s=[...a].sort((x,y)=>x-y);return s[Math.min(s.length-1,Math.floor(q*s.length))]};
function ind(d){const {o,h,l,c,v,day,intra}=d,n=c.length,I={};
 I.e9=ema(c,9);I.e20=ema(c,20);I.e21=ema(c,21);I.e50=ema(c,50);
 const tr=c.map((x,i)=>i?Math.max(h[i]-l[i],Math.abs(h[i]-c[i-1]),Math.abs(l[i]-c[i-1])):h[i]-l[i]);I.atr=wild(tr,14);
 const up=c.map((x,i)=>i?Math.max(x-c[i-1],0):0),dn=c.map((x,i)=>i?Math.max(c[i-1]-x,0):0),U=wild(up,14),D=wild(dn,14);
 I.rsi=c.map((_,i)=>U[i]==null?null:U[i]+D[i]==0?50:100*U[i]/(U[i]+D[i]));
 const m12=ema(c,12),m26=ema(c,26),m=c.map((_,i)=>m12[i]-m26[i]),sg=ema(m,9);I.hist=m.map((x,i)=>x-sg[i]);
 const hh=roll(h,14,x=>Math.max(...x)),ll=roll(l,14,x=>Math.min(...x));
 I.k=c.map((x,i)=>hh[i]==null?null:hh[i]==ll[i]?50:100*(x-ll[i])/(hh[i]-ll[i]));
 I.d=c.map((_,i)=>i<15?null:(I.k[i]+I.k[i-1]+I.k[i-2])/3);
 const pd=c.map((_,i)=>{if(!i)return 0;const a=h[i]-h[i-1],b=l[i-1]-l[i];return a>b&&a>0?a:0}),md=c.map((_,i)=>{if(!i)return 0;const a=h[i]-h[i-1],b=l[i-1]-l[i];return b>a&&b>0?b:0});
 const P=wild(pd,14),M=wild(md,14);I.dip=P.map((x,i)=>x==null?null:100*x/(I.atr[i]||1));I.dim=M.map((x,i)=>x==null?null:100*x/(I.atr[i]||1));
 let s=0;I.obv=c.map((x,i)=>s+=i?Math.sign(x-c[i-1])*v[i]:0);I.obvm=roll(I.obv,20,mean);
 const mf=c.map((x,i)=>h[i]==l[i]?0:((x-l[i])-(h[i]-x))/(h[i]-l[i])*v[i]),mfs=roll(mf,20,x=>x.reduce((a,b)=>a+b,0)),vs=roll(v,20,x=>x.reduce((a,b)=>a+b,0));
 I.cmf=c.map((_,i)=>mfs[i]==null||!vs[i]?null:mfs[i]/vs[i]);
 let a=0,b=0;I.vwap=c.map((x,i)=>{if(intra){if(!i||day[i]!=day[i-1]){a=0;b=0}a+=(h[i]+l[i]+x)/3*v[i];b+=v[i];return b?a/b:x}
  if(i<19)return null;let p=0,q=0;for(let j=i-19;j<=i;j++){p+=(h[j]+l[j]+c[j])/3*v[j];q+=v[j]}return q?p/q:x});
 I.va=c.map((_,i)=>i<20?null:mean(v.slice(i-20,i)));
 const sm=roll(c,20,mean),sdv=roll(c,20,sd);I.sq=c.map((_,i)=>sm[i]==null||I.atr[i]==null?false:2*sdv[i]<1.5*I.atr[i]);
 return I}
function votes(I,c,i){const s=(x)=>x>0?1:x<0?-1:0;if(i<21)return[]; // a new listing gets the indicators that already have their candles
 const ab=(x,y)=>x>y?'above':'below',ud=x=>x>0?'rising':'falling';
 return[['EMA 9/21',s(I.e9[i]-I.e21[i]),ab(I.e9[i],I.e21[i])],['EMA 20',s(c[i]-I.e20[i]),ab(c[i],I.e20[i])],...(i<50?[]:[['EMA 50',s(c[i]-I.e50[i]),ab(c[i],I.e50[i])]]),
 ['VWAP',s(c[i]-I.vwap[i]),ab(c[i],I.vwap[i])],['RSI 14',s(I.rsi[i]-I.rsi[i-1]),ud(I.rsi[i]-I.rsi[i-1]),I.rsi[i]],
 ...(i<35?[]:[['MACD',s(I.hist[i]-I.hist[i-1]),ud(I.hist[i]-I.hist[i-1])]]),['stoch',s(I.k[i]-I.d[i]),ab(I.k[i],I.d[i]),I.k[i]],
 ['DMI',s(I.dip[i]-I.dim[i]),ab(I.dip[i],I.dim[i])],['OBV',s(I.obv[i]-I.obvm[i]),ab(I.obv[i],I.obvm[i])],['flow',s(I.cmf[i]),I.cmf[i]>0?'plus':'minus']]}
// Every trade is computed as a long one; a short trade uses the mirrored series.
function view(d,s){return s>0?{o:d.o,h:d.h,l:d.l,c:d.c}:{o:d.o.map(x=>-x),h:d.l.map(x=>-x),l:d.h.map(x=>-x),c:d.c.map(x=>-x)}}
function trade(x,e9,d,i,stop){const en=x.c[i],R=en-stop;let arm=false;
 for(let j=i+1;j<x.c.length;j++){
  if(x.l[j]<=stop){const p=Math.min(x.o[j],stop);return{out:j,px:p,r:(p-en)/R,why:'stop'}}
  if(x.h[j]>=en+2*R)arm=true;
  if(arm&&x.c[j]<e9[j])return{out:j,px:x.c[j],r:(x.c[j]-en)/R,why:'ema'};
  if(d.intra&&j+1<x.c.length&&d.day[j+1]!=d.day[j])return{out:j,px:x.c[j],r:(x.c[j]-en)/R,why:'day'}}
 return{out:null,px:null,r:null,why:'open'}}
// A pattern looks back 32 candles at least (20 for the bands, 12 for the calm before a breakout); a scan shows volume and averages from MIN.
const K=5,FROM=33,MIN=25,AHEAD=30,YOUNG=61+AHEAD;
function run(d){const I=ind(d),n=d.c.length,sig=[];
 for(const s of[1,-1]){const x=view(d,s),e9=s>0?I.e9:I.e9.map(v=>-v);let used=-1,usedSweep=-1;const busy={};
  let pl=-1;
  const add=(typ,i,stop,ex)=>{const at=I.atr[i],R=x.c[i]-stop;if(!(R>.25*at)||R>6*at||(busy[typ]??-1)>=i)return;
   if(d.intra&&i+1<n&&d.day[i+1]!=d.day[i])return;
   const t=trade(x,e9,d,i,stop);busy[typ]=t.out??n;sig.push({typ,side:s,i,en:d.c[i],stop:s*stop,Ratr:R/at,...t,px:t.px==null?null:s*t.px,ex})};
  for(let i=FROM;i<n;i++){const p=i-K;let ok=true;for(let j=p-K;j<=i;j++)if(x.l[j]<x.l[p]||(j<p&&x.l[j]==x.l[p])){ok=false;break}
   // liquidity sweep: under the last confirmed low, close above it, high volume
   if(pl>=0&&pl!=usedSweep&&i-pl<=120&&x.l[i]<x.l[pl]){if(x.c[i]>x.l[pl]&&d.v[i]>=1.5*I.va[i]){add('sweep',i,x.l[i]-.1*I.atr[i],{lvl:d[s>0?'l':'h'][pl],p:pl,vol:d.v[i]/I.va[i]})}if(x.c[i]<x.l[pl]||x.c[i]>x.l[pl])usedSweep=pl}
   if(ok)pl=p;
   // squeeze breakout: Bollinger Bands inside the Keltner Channel, then a close beyond the last ten candles
   let q=0;for(let j=i-12;j<i;j++)q+=I.sq[j]?1:0;const top=Math.max(...x.h.slice(i-10,i));
   if(q>=6&&x.c[i]>top&&x.c[i-1]<=top)add('squeeze',i,Math.min(...x.l.slice(i-10,i+1))-.1*I.atr[i],{q,lvl:s*top});
   // Fibonacci pullback: rise A -> confirmed high B, 50-78.6% given back, then a turn
   let B=-1;for(let b=i-K;b>Math.max(K,i-40);b--){let g=true;for(let j=b-K;j<=i;j++)if(x.h[j]>x.h[b]){g=false;break}if(g){B=b;break}}
   if(B>0&&B!=used){const from=Math.max(0,B-60);let A=from;for(let j=from;j<=B;j++)if(x.l[j]<=x.l[A])A=j;const leg=x.h[B]-x.l[A];
    if(B-A>=5&&leg>=3*I.atr[i]){let lo=Infinity;for(let j=B+1;j<=i;j++)lo=Math.min(lo,x.l[j]);const re=(x.h[B]-lo)/leg;
     if(re>.786)used=B;else if(re>=.5&&x.c[i]>x.h[i-1]&&x.c[i]>x.o[i]){used=B;add('fib',i,lo-.1*I.atr[i],{re,A,B,a:s>0?d.l[A]:d.h[A],b:s>0?d.h[B]:d.l[B]})}}}
  }}
 sig.sort((a,b)=>a.i-b.i);return{I,sig}}
// Per setup: net result in R of every finished signal beside 20 random entries of the same stock with the same side, stop distance
// in ATR, exit and cost. Row = [signals, winners, sum R, random n, random winners, random sum, {entry month: sum of (signal - mean of its randoms)}].
function stats(d,res,cost){let z=12345;const rnd=()=>(z=(z*1103515245+12345)%2147483648)/2147483648,n=d.c.length,X={1:view(d,1),[-1]:view(d,-1)},E={1:res.I.e9,[-1]:res.I.e9.map(x=>-x)},o={};
 for(const k of['fib','sweep','squeeze','all'])o[k]=[0,0,0,0,0,0,{}];
 for(const s of res.sig){if(s.r==null)continue;const r=s.r-cost*s.en/Math.abs(s.en-s.stop),q=[];
  for(let j=0;j<20;j++){const i=FROM+Math.floor(rnd()*(n-FROM-2)),at=res.I.atr[i];if(!(at>0)||d.intra&&d.day[i+1]!=d.day[i])continue;const t=trade(X[s.side],E[s.side],d,i,X[s.side].c[i]-s.Ratr*at);if(t.r!=null)q.push(t.r-cost*d.c[i]/(s.Ratr*at))}
  const m=new Date(d.t[s.i]*1e3).toISOString().slice(0,7);
  for(const k of[s.typ,'all']){const a=o[k];a[0]++;a[1]+=r>0?1:0;a[2]+=r;a[3]+=q.length;a[4]+=q.filter(x=>x>0).length;a[5]+=q.reduce((x,y)=>x+y,0);if(q.length)a[6][m]=(a[6][m]||0)+r-mean(q)}}
 return o}
// Signals of many stocks share dates, so t clusters the differences by entry month.
function pool(list){const o={};for(const k of['fib','sweep','squeeze','all']){const a=[0,0,0,0,0,0,{}];for(const s of list){for(let i=0;i<6;i++)a[i]+=s[k][i];for(const m in s[k][6])a[6][m]=(a[6][m]||0)+s[k][6][m]}
  const v=Object.values(a[6]),e=Math.sqrt(v.reduce((x,y)=>x+y*y,0));o[k]={n:a[0],win:a[0]?a[1]/a[0]:null,avg:a[0]?a[2]/a[0]:null,rwin:a[3]?a[4]/a[3]:null,ravg:a[3]?a[5]/a[3]:null,t:v.length>=12&&e?v.reduce((x,y)=>x+y,0)/e:null}}return o}
function looks(d,I,a,b){const out=[];
 for(let i=Math.max(a,20);i<=b;i++)if(I.va[i]&&d.v[i]>=4*I.va[i]&&!(d.intra&&(d.day[i]!=d.day[i-1]||d.day[i+1]!=d.day[i])))out.push({typ:'vol',i,x:d.v[i]/I.va[i],later:i+10<d.c.length?d.c[i+10]/d.c[i]-1:null});
 out.sort((p,q)=>q.x-p.x);const v=out.slice(0,1);
 // resistance: at least three highs at one price, then the first close above it
 let best=null;const H=[];for(let i=Math.max(a+3,3);i<=b-3;i++){if(d.h[i]>=Math.max(...d.h.slice(i-3,i))&&d.h[i]>Math.max(...d.h.slice(i+1,i+4)))H.push(i)}
 for(const p of H){const tol=.35*(I.atr[p]||0),lv=d.h[p];let br=-1;for(let j=p+1;j<=b;j++)if(d.c[j]>lv+tol){br=j;break}if(br<0)continue;const t=H.filter(q=>q>=p&&q+3<=br&&Math.abs(d.h[q]-lv)<=tol);if(t.length>=3&&(!best||t.length>best.t.length))best={typ:'break',i:br,lvl:lv,t}}
 if(best)v.push(best);return v}
function guess(d,I,H=AHEAD){const n=d.c.length,mv=[],fw=[];const score=i=>mean(votes(I,d.c,i).map(x=>x[1]));
 for(let i=60;i+H<n;i++){if(d.intra&&d.day[i+H]!=d.day[i])continue;const r=d.c[i+H]/d.c[i]-1;mv.push(Math.abs(r));if(i%5==0){const s=score(i);fw.push([s,r])}}
 const s=score(n-1),q=quant(mv,.8),side=s>=.2?1:s<=-.2?-1:0,same=fw.filter(x=>side&&Math.sign(x[0])==side&&Math.abs(x[0])>=.2);
 return{s,q,n:mv.length,side,lo:d.c[n-1]*(1-q),hi:d.c[n-1]*(1+q),hit:same.length?mean(same.map(x=>Math.sign(x[1])==side?1:0)):null,hn:same.length,base:side&&fw.length?mean(fw.map(x=>Math.sign(x[1])==side?1:0)):null}}
return{run,stats,pool,looks,guess,votes,ind,FROM,MIN,YOUNG}})();
if(typeof module!='undefined'){module.exports=Scan;
 if(require.main===module){ // stdin {"cost":x,"stocks":{ticker:{t,o,h,l,c,v}},"done":[rows]} -> {"rows":{ticker:row},"pool":...}
  const q=JSON.parse(require('fs').readFileSync(0,'utf8')),rows={};for(const k in q.stocks){const d=q.stocks[k];d.day=d.t;rows[k]=Scan.stats(d,Scan.run(d),q.cost)}
  process.stdout.write(JSON.stringify({rows,pool:Scan.pool([...Object.values(rows),...(q.done||[])])}))}}
