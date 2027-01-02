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
// Forecast drawn in the chart (owner, 2 Jan 2027): how far all stocks moved over the next candles, in units of ATR x sqrt(candles),
// and how often they rose, per reading of the indicators. Older candles (before SPLIT) set the ranges that later ones then check.
const HZ=[1,2,3,5,10],BIN=.1,NB=81,SPLIT=Date.UTC(2025,0,1)/1e3,GAPS=[-1.5,-.75,-.25,.25,.75,1.5],rows=(...n)=>n.length>1?Array.from({length:n[0]},()=>rows(...n.slice(1))):Array(n[0]).fill(0);
const level=s=>s<=-.6?0:s<=-.2?1:s<.2?2:s<.6?3:4,gapOf=z=>GAPS.filter(x=>z>=x).length,lean=(I,c,i)=>mean(votes(I,c,i).map(x=>x[1]));
// z = [horizon][older, later][bins], u = [level][horizon][older n, older up, later n, later up], m = [level]{month:[n, up]} at the
// last horizon, g = [gap]{n, closed above the close before, closed above its own open}
function fcast(d,I){const n=d.c.length,F={z:rows(5,2,NB),u:rows(5,5,4),m:[{},{},{},{},{}],g:rows(7,3)};
 for(let i=MIN-1;i+1<n;i++){const at=I.atr[i]/d.c[i];if(!(at>0))continue;const k=level(lean(I,d.c,i)),w=d.t[i]<SPLIT?0:1,G=F.g[gapOf((d.o[i+1]/d.c[i]-1)/at)];
  G[0]++;G[1]+=d.c[i+1]>d.c[i]?1:0;G[2]+=d.c[i+1]>d.o[i+1]?1:0;
  HZ.forEach((h,j)=>{if(i+h>=n||(!w&&d.t[i+h]>=SPLIT))return;const r=Math.log(d.c[i+h]/d.c[i]),z=r/(at*Math.sqrt(h)),up=r>0?1:0;F.z[j][w][Math.max(0,Math.min(NB-1,Math.round(z/BIN)+(NB>>1)))]++;F.u[k][j][2*w]++;F.u[k][j][2*w+1]+=up;
   if(h==10){const m=new Date(d.t[i]*1e3).toISOString().slice(0,7),q=F.m[k][m]=F.m[k][m]||[0,0];q[0]++;q[1]+=up}})}
 return F}
// What the studies measured before and the usual oscillators, as conditions of one candle (owner, 2 Jan 2027). Every input uses candles
// up to i only. COND = name -> true/false/null (not enough candles yet); FEAT = numbers of the forecast model, 0 while unknown.
function extras(d,I){if(I.x)return I.x;const{o,h,l,c,v}=d,n=c.length,X={};const tp=c.map((x,i)=>(h[i]+l[i]+x)/3);
 const m20=roll(c,20,mean),s20=roll(c,20,sd);X.bb=c.map((x,i)=>m20[i]==null?null:s20[i]?(x-m20[i])/s20[i]:0);
 const tm=roll(tp,20,mean),td=roll(tp,20,a=>{const m=mean(a);return mean(a.map(x=>Math.abs(x-m)))});X.cci=c.map((_,i)=>tm[i]==null?null:td[i]?(tp[i]-tm[i])/(.015*td[i]):0);
 X.mfi=c.map((_,i)=>{if(i<14)return null;let p=0,q=0;for(let j=i-13;j<=i;j++){const f=tp[j]*v[j];if(tp[j]>tp[j-1])p+=f;else if(tp[j]<tp[j-1])q+=f}return p+q?100*p/(p+q):50});
 let s=0;const cs=[0];for(const x of c)cs.push(s+=x);X.m200=c.map((_,i)=>i<199?null:(cs[i+1]-cs[i-199])/200);
 X.stage=c.map((x,i)=>i<219?null:x>X.m200[i]?(X.m200[i]>X.m200[i-20]?2:1):X.m200[i]>X.m200[i-20]?3:4);
 X.top=c.map((x,i)=>i<251?null:x/Math.max(...h.slice(i-251,i+1))-1);const r=c.map((x,i)=>i?Math.log(x/c[i-1]):0);
 X.sig=c.map((_,i)=>{if(i<61)return null;const w=sd(r.slice(i-60,i));return w?r[i]/w:0});X.vr=c.map((_,i)=>I.va[i]?v[i]/I.va[i]:null);
 X.ham=c.map((x,i)=>{const b=Math.abs(x-o[i]),w=Math.min(x,o[i])-l[i],u=h[i]-Math.max(x,o[i]);return h[i]>l[i]&&w>=2*b&&u<=.25*(h[i]-l[i])&&i>=10&&x<c[i-10]});
 // Ichimoku 9/26/52 with the cloud drawn 26 candles ahead; ADX = the smoothed distance of the two DMI lines
 const mid=k=>c.map((_,i)=>{if(i<k-1)return null;let a=-1/0,b=1/0;for(let j=i-k+1;j<=i;j++){a=Math.max(a,h[j]);b=Math.min(b,l[j])}return(a+b)/2});X.tk=mid(9);X.kj=mid(26);const sb=mid(52),J=i=>i>=77;
 X.ct=c.map((_,i)=>J(i)?Math.max((X.tk[i-26]+X.kj[i-26])/2,sb[i-26]):null);X.cb=c.map((_,i)=>J(i)?Math.min((X.tk[i-26]+X.kj[i-26])/2,sb[i-26]):null);
 let ad=null;X.adx=c.map((_,i)=>{const p=I.dip[i],m=I.dim[i];if(p==null)return null;const q=100*Math.abs(p-m)/((p+m)||1);ad=ad==null?q:(ad*13+q)/14;return i<27?null:ad});return I.x=X}
const COND=['rsi-','rsi+','sto-','sto+','cci-','cci+','mfi-','mfi+','bb-','bb+','macd+','macd-','st1','st2','st3','st4','top','far','fall3','rise3','vol+','vol-','ham','ic+','ic0','ic-','tk+','tk-','icb+','icb-','adx+','adx-','adx0'];
function conds(d,I,i){const X=extras(d,I),u=(x,f)=>x==null?null:f(x),R=I.rsi[i],K=I.k[i],C=X.cci[i],M=X.mfi[i],B=X.bb[i],H=i<35?null:I.hist[i],S=X.stage[i],T=X.top[i],Z=X.sig[i],V=X.vr[i],up=d.c[i]>d.c[i-1],c=d.c[i],W=X.ct[i],w=X.cb[i],q=i>=78,A=X.adx[i],dm=I.dip[i]>I.dim[i];
 return[u(R,x=>x<=30),u(R,x=>x>=70),u(K,x=>x<=20),u(K,x=>x>=80),u(C,x=>x<=-100),u(C,x=>x>=100),u(M,x=>x<=20),u(M,x=>x>=80),u(B,x=>x<=-2),u(B,x=>x>=2),u(H,x=>x>0),u(H,x=>x<0),
  u(S,x=>x==1),u(S,x=>x==2),u(S,x=>x==3),u(S,x=>x==4),u(T,x=>x>=-.05),u(T,x=>x<=-.4),u(Z,x=>x<=-3),u(Z,x=>x>=3),u(V,x=>x>=2&&up),u(V,x=>x>=2&&!up),X.ham[i]&&u(V,x=>x>=2),
  u(W,x=>c>x),u(W,x=>c<=x&&c>=w),u(w,x=>c<x),q?X.tk[i]>X.kj[i]&&X.tk[i-1]<=X.kj[i-1]:null,q?X.tk[i]<X.kj[i]&&X.tk[i-1]>=X.kj[i-1]:null,
  q?c>W&&d.c[i-1]<=X.ct[i-1]:null,q?c<w&&d.c[i-1]>=X.cb[i-1]:null,u(A,x=>x>=25&&dm),u(A,x=>x>=25&&!dm),u(A,x=>x<20)]}
const NF=48,FULL=252,MH=[1,5,10];
function feat(d,I,i){const X=extras(d,I),c=d.c,at=I.atr[i],ap=at/c[i],cl=(x,m=3)=>x==null||!Number.isFinite(x)?0:Math.max(-m,Math.min(m,x)),B=x=>x?1:0,C=conds(d,I,i),z=k=>B(C[COND.indexOf(k)]),ret=k=>i<k?null:Math.log(c[i]/c[i-k])/(ap*Math.sqrt(k));
 return[1,cl((I.rsi[i]-50)/20),z('rsi-'),z('rsi+'),cl(i<19?null:(I.rsi[i]-I.rsi[i-5])/10),cl((I.k[i]-50)/30),z('sto-'),z('sto+'),cl((I.k[i]-I.d[i])/10),cl(i<35?null:5*I.hist[i]/at),cl((I.dip[i]-I.dim[i])/20),cl(4*I.cmf[i]),
  cl((c[i]-I.e20[i])/at/2),cl((c[i]-I.e50[i])/at/4),cl(X.cci[i]/100),cl((X.mfi[i]-50)/20),z('mfi-'),z('mfi+'),cl(X.bb[i]),z('bb-'),z('bb+'),cl(ret(1)),cl(ret(5)),cl(ret(20)),cl(i<251?null:Math.log(c[i-21]/c[i-251])/.3),
  z('st1'),z('st2'),z('st4'),cl(X.top[i]==null?null:X.top[i]/.25),z('fall3'),z('rise3'),B(z('rise3')&&z('rsi+')&&z('vol+')),B(z('fall3')&&z('rsi-')),z('vol+'),z('vol-'),cl(ap/.03),z('ham'),
  cl(X.ct[i]==null?null:(c[i]-(X.ct[i]+X.cb[i])/2)/at/4),z('ic+'),z('ic-'),cl((X.tk[i]-X.kj[i])/at/2),z('tk+'),z('tk-'),z('icb+'),z('icb-'),cl(X.adx[i]/25),z('adx+'),z('adx-')]}
// Sums for a least-squares model of "higher after 1, 5, 10 candles", for three periods (before 2025, 2025, later): they add up over stocks,
// so a stock that is already online needs no second reading. Only candles with a full year behind them count: otherwise "no 200-day
// average yet" would only tell the model which year it is. xx = upper triangle of X'X, xy = X'y per horizon.
const YEAR=Date.UTC(2026,0,1)/1e3,part=t=>t<SPLIT?0:t<YEAR?1:2,num=x=>+x.toPrecision(8);
function fit1(d,I){const n=d.c.length,xx=rows(3,NF*(NF+1)/2),xy=rows(3,3,NF),cn=rows(COND.length+1,4);
 for(let i=MIN-1;i+10<n;i++){if(!(I.atr[i]>0))continue;const w=part(d.t[i]);if(part(d.t[i+10])!=w)continue;const up=d.c[i+10]>d.c[i]?1:0,y=w?2:0;[...conds(d,I,i),true].forEach((q,a)=>{if(q){cn[a][y]++;cn[a][y+1]+=up}});if(i<FULL-1)continue;const x=feat(d,I,i),A=xx[w];let k=0;for(let a=0;a<NF;a++){const q=x[a];if(!q){k+=NF-a;continue}for(let b=a;b<NF;b++)A[k++]+=q*x[b]}
  MH.forEach((h,j)=>{if(d.c[i+h]>d.c[i])for(let a=0;a<NF;a++)xy[w][j][a]+=x[a]})}
 return{xx:xx.map(a=>a.map(num)),xy:xy.map(a=>a.map(b=>b.map(num))),cn}}
function solve(tri,y){const A=rows(NF,NF+1);let k=0;for(let a=0;a<NF;a++)for(let b=a;b<NF;b++){A[a][b]=A[b][a]=tri[k++]}const dg=A.map((r,a)=>r[a]);
 // columns scaled to one, 1% ridge on everything but the constant; a column without cases stays at zero
 const sc=dg.map(x=>x>0?1/Math.sqrt(x):0);for(let a=0;a<NF;a++){for(let b=0;b<NF;b++)A[a][b]*=sc[a]*sc[b];A[a][a]=sc[a]?1+(a?.01:0):1;A[a][NF]=y[a]*sc[a]}
 for(let a=0;a<NF;a++){let p=a;for(let r=a+1;r<NF;r++)if(Math.abs(A[r][a])>Math.abs(A[p][a]))p=r;[A[a],A[p]]=[A[p],A[a]];for(let r=a+1;r<NF;r++){const f=A[r][a]/A[a][a];if(f)for(let q=a;q<=NF;q++)A[r][q]-=f*A[a][q]}}
 const b=Array(NF).fill(0);for(let a=NF-1;a>=0;a--){let s=A[a][NF];for(let q=a+1;q<NF;q++)s-=A[a][q]*b[q];b[a]=s/A[a][a]}return b.map((x,a)=>x*sc[a])}
const sse=(tri,xy,b)=>{let s=xy[0],k=0;for(let a=0;a<NF;a++){s-=2*b[a]*xy[a];for(let q=a;q<NF;q++)s+=(q==a?1:2)*b[a]*b[q]*tri[k++]}return s};
// Learned before 2025, then checked on 2025 and on the time since 2026. ok = the squared error beat the plain share in both; only then it is used.
function fitpool(list){if(!list.length)return null;let F=list[0];list.slice(1).forEach(x=>{F={xx:add(F.xx,x.xx),xy:add(F.xy,x.xy),cn:add(F.cn,x.cn)}});const all=F.xx[0].map((x,i)=>x+F.xx[1][i]+F.xx[2][i]);if(!all[0])return null;
 const skill=MH.map((_,j)=>{const n0=F.xx[0][0];if(!n0)return[null,null];const b=solve(F.xx[0],F.xy[0][j]),p=F.xy[0][j][0]/n0;return[1,2].map(w=>{const n=F.xx[w][0],u=F.xy[w][j][0];return n?1-sse(F.xx[w],F.xy[w][j],b)/(n*p*p-2*p*u+u):null})});
 return{n:F.xx.map(x=>x[0]),skill,ok:skill.map(s=>s.every(x=>x!=null&&x>0)),b:MH.map((_,j)=>solve(all,all.map((_,i)=>i<NF?F.xy[0][j][i]+F.xy[1][j][i]+F.xy[2][j][i]:0)).map(num)),
  cn:F.cn.map(x=>[x[0],x[0]?x[1]/x[0]:null,x[2],x[2]?x[3]/x[2]:null]),base:[0,2].map(w=>{const q=F.cn[COND.length];return q[w]?q[w+1]/q[w]:null})}}
function add(x,y){if(Array.isArray(x))return x.map((v,i)=>add(v,y[i]));return x+y}
// quantile inside a histogram, linear within a bin; lo/hi limit it to falls or rises
function hq(a,q,lo=-1/0,hi=1/0){const e=i=>(i-(NB>>1)-.5)*BIN,part=a.map((n,i)=>{const l=Math.max(lo,e(i)),r=Math.min(hi,e(i+1));return r>l?[n*(r-l)/BIN,l,r]:[0,0,0]});let k=q*part.reduce((s,x)=>s+x[0],0);
 for(const[n,l,r]of part){if(n&&k<=n)return l+(r-l)*k/n;k-=n}return null}
function inside(a,lo,hi){let s=0,n=0;a.forEach((x,i)=>{n+=x;const l=(i-(NB>>1)-.5)*BIN,r=l+BIN;s+=x*Math.max(0,Math.min(hi,r)-Math.max(lo,l))/BIN});return n?s/n:null}
function fpool(list){if(!list.length)return null;let F=list[0];const M=[{},{},{},{},{}];list.forEach((x,i)=>{if(i)F={z:add(F.z,x.z),u:add(F.u,x.u),g:add(F.g,x.g)};x.m.forEach((o,k)=>{for(const m in o){const q=M[k][m]=M[k][m]||[0,0];q[0]+=o[m][0];q[1]+=o[m][1]}})});
 const both=F.z.map(x=>add(x[0],x[1]));if(!both[4].some(x=>x))return null;const rate=(a,b)=>b?a/b:null,tot=(j,w)=>F.u.reduce((s,x)=>s+x[j][w],0),base=HZ.map((_,j)=>rate(tot(j,1)+tot(j,3),tot(j,0)+tot(j,2)));
 const t=M.map(o=>{const v=Object.values(o).map(([n,u])=>u-base[4]*n),e=Math.sqrt(v.reduce((s,x)=>s+x*x,0));return v.length>=12&&e?v.reduce((s,x)=>s+x,0)/e:null});
 let check=null;if(tot(4,0)&&tot(4,2)){const a=F.z[4][0],b=F.z[4][1],p0=tot(4,1)/tot(4,0);let x=0,y=0;F.u.forEach(v=>{const[n0,u0,n,u]=v[4],p=n0?u0/n0:p0;x+=u*(1-p)**2+(n-u)*p*p;y+=u*(1-p0)**2+(n-u)*p0*p0});
  check={n:tot(4,2),c80:inside(b,hq(a,.1),hq(a,.9)),c50:inside(b,hq(a,.25),hq(a,.75)),skill:y?1-x/y:null,old:F.u.map(v=>rate(v[4][1],v[4][0])),late:F.u.map(v=>rate(v[4][3],v[4][2]))}}
 return{q:both.map(a=>[.1,.25,.5,.75,.9].map(q=>hq(a,q))),side:both.map(a=>[hq(a,.5,-1/0,0),hq(a,.5,0)]),p:F.u.map(v=>v.map(x=>rate(x[1]+x[3],x[0]+x[2]))),n:F.u.map(v=>v[4][0]+v[4][2]),base,t,check,g:F.g.map(x=>[x[0],rate(x[1],x[0]),rate(x[2],x[0])])}}
// The next ten candles from the last close: prices of the 10/25/50/75/90% marks, the middle rise and the middle fall, and their shares.
function ahead(d,I,P){const n=d.c.length-1,at=I.atr[n]/d.c[n];if(!P||d.intra||!(at>0)||n+1<MIN)return null;const s=lean(I,d.c,n),k=level(s),px=(z,h)=>d.c[n]*Math.exp(z*at*Math.sqrt(h));
 const M=n+1>=FULL?P.model:null,C=P.model,x=M?feat(d,I,n):null,mp=M?MH.map((_,j)=>M.ok[j]?Math.max(.05,Math.min(.95,M.b[j].reduce((s,q,a)=>s+q*x[a],0))):null):[null,null,null],p=mp[2]??P.p[k][4]??P.base[4];
 const now=C?conds(d,I,n).map((q,a)=>q&&C.cn[a][0]>=200&&C.cn[a][2]>=200?[COND[a],...C.cn[a]]:null).filter(Boolean):[];return{mp,skill:C&&C.skill,now,cbase:C&&C.base,s,k,h:HZ,q:P.q.map((v,j)=>v.map(z=>px(z,HZ[j]))),side:P.side.map((v,j)=>v.map(z=>px(z,HZ[j]))),p,p1:P.p[k][0]??P.base[0],base:P.base[4],n:P.n[k],t:P.t[k],check:P.check}}
function gap(d,I,P,price){const n=d.c.length-1,at=I.atr[n]/d.c[n];if(!P||!(at>0))return null;const z=(price/d.c[n]-1)/at,[m,above,on]=P.g[gapOf(z)];return m<200?null:{z,n:m,above,on}}
return{run,stats,pool,looks,guess,votes,ind,fcast,fpool,fit1,fitpool,conds,feat,COND,NF,FULL,ahead,gap,FROM,MIN,YOUNG}})();
if(typeof module!='undefined'){module.exports=Scan;
 if(require.main===module){ // stdin {"cost":x,"stocks":{ticker:{t,o,h,l,c,v}},"done":[rows]} -> {"rows":{ticker:row},"pool":...}
  const q=JSON.parse(require('fs').readFileSync(0,'utf8')),rows={};for(const k in q.stocks){const d=q.stocks[k];d.day=d.t;const r=Scan.run(d);rows[k]={...Scan.stats(d,r,q.cost),fc:Scan.fcast(d,r.I),fit:Scan.fit1(d,r.I)}}
  const all=[...Object.values(rows),...(q.done||[])];const fc=Scan.fpool(all.map(x=>x.fc).filter(Boolean));process.stdout.write(JSON.stringify({rows,pool:{...Scan.pool(all),fc:fc&&{...fc,model:Scan.fitpool(all.map(x=>x.fit).filter(Boolean))}}}))}}
