// Likely value of a comic, only from the sales the collector has recorded.
// Sales are compared when edition, condition and currency match.
(function(root){
"use strict";
const MINIMUM=3;
const plain=s=>String(s??"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toUpperCase().replace(/\s+/g," ").trim();
const WORDS=[
 ["top",/^(NM|MT|MINT|NEW)$|^(ΑΡΙΣΤ|ΚΑΙΝΟΥΡ)/],
 ["very",/^VF$/],
 ["mid",/^(FN|FINE|VG)$/],
 ["low",/^(GD|GOOD|FR|FAIR|PR|POOR)$|^(ΜΕΤΡΙ|ΚΑΚ|ΦΘΑΡΜ)/],
];
function band(text){
 const joined=text.replace(/VERY FINE/g,"VF").replace(/VERY GOOD/g,"VG").replace(/ΠΟΛΥ ΚΑΛ[Α-Ω]*/g,"VF");
 const words=joined.split(/[^A-ZΑ-Ω]+/).filter(Boolean);
 if(words.some(w=>w==="NOT"||w==="ΟΧΙ"))return "";
 for(const [name,pattern] of WORDS)if(words.some(w=>pattern.test(w)))return name;
 return words.some(w=>/^ΚΑΛ/.test(w))?"mid":"";
}
function number(text){
 const m=text.match(/(?<![\d.,])(10(?:[.,]0)?|\d(?:[.,]\d)?)(?![\d.,]*\d)/);
 if(!m)return "";
 const n=Number(m[1].replace(",","."));
 return n>=9?"top":n>=7?"very":n>=4?"mid":n>0?"low":"";
}
// Certified copies sell at other prices, so they are never mixed with the rest.
function condition(grade){
 const text=plain(grade),certified=/(^|[^A-Z])(CGC|CBCS|PGX|EGS|PSA)([^A-Z]|$)/.test(text);
 const name=certified?number(text)||band(text):band(text)||number(text);
 return {key:(certified?"certified:":"")+(name||"text:"+text),band:name,certified};
}
function valid(r){return r&&typeof r==="object"&&typeof r.price==="number"&&Number.isFinite(r.price)&&r.price>0&&/^[A-Z]{3}$/.test(r.currency)&&/^\d{4}-\d{2}-\d{2}$/.test(r.date)&&plain(r.grade)&&plain(r.edition)}
function quantile(sorted,q){const at=(sorted.length-1)*q,i=Math.floor(at);return sorted[i]+((sorted[i+1]??sorted[i])-sorted[i])*(at-i)}
// Up to four sales give the whole range; more give the middle half, so that one odd sale does not stretch it.
function groups(rows){
 const found=new Map(),seen=new Set();
 for(const r of Array.isArray(rows)?rows:[]){
  if(!valid(r))continue;
  const sale=JSON.stringify([r.url,r.date,r.price,r.currency]);
  if(seen.has(sale))continue;  // The same sale recorded twice is one sale.
  seen.add(sale);
  const c=condition(r.grade),key=[r.currency,c.key,plain(r.edition)].join("|");
  if(!found.has(key))found.set(key,{key,currency:r.currency,band:c.band,certified:c.certified,grade:r.grade,edition:r.edition,prices:[],last:""});
  const g=found.get(key);g.prices.push(r.price);if(r.date>g.last)g.last=r.date;
 }
 return [...found.values()].map(({prices,...g})=>{
  prices.sort((a,b)=>a-b);const cut=prices.length>4?.25:0;
  return {...g,count:prices.length,enough:prices.length>=MINIMUM,low:quantile(prices,cut),high:quantile(prices,1-cut)};
 }).sort((a,b)=>b.count-a.count||b.last.localeCompare(a.last));
}
function total(chosen){
 const sums={};
 for(const g of chosen){if(!g||!g.enough)continue;const s=sums[g.currency]||={currency:g.currency,low:0,high:0,count:0};s.low+=g.low;s.high+=g.high;s.count++}
 return Object.values(sums).sort((a,b)=>b.count-a.count);
}
function range(g){
 const f=new Intl.NumberFormat(document.documentElement.lang==="el"?"el-CY":"en-GB",{style:"currency",currency:g.currency}),low=f.format(g.low),high=f.format(g.high);
 return low===high?low:low+" – "+high;
}
function conditionLabel(g){
 const name={top:cvT("Άριστη κατάσταση"),very:cvT("Πολύ καλή κατάσταση"),mid:cvT("Καλή κατάσταση"),low:cvT("Μέτρια ή κακή κατάσταση")}[g.band]||g.grade;
 return name+(g.certified?" · "+cvT("πιστοποιημένο"):"");
}
function describe(g){
 const about=conditionLabel(g)+" · "+g.edition;
 if(!g.enough)return cvT("Δεν υπάρχουν αρκετά στοιχεία")+" ("+g.count+" / "+MINIMUM+cvT(" πωλήσεις")+") · "+about;
 return range(g)+" · "+g.count+cvT(" πωλήσεις")+" · "+cvT("τελευταία ")+g.last.slice(5,7)+"/"+g.last.slice(0,4)+" · "+about;
}
root.ComicValue={MINIMUM,condition,groups,total,range,describe};
})(typeof window==="undefined"?globalThis:window);
