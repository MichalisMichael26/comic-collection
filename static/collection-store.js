(function(root){
"use strict";
const KEY="comicCollection",OTHER_SALES="comicverse-sales-evidence-v1";
// Comics of the collection, which sync between devices; cloud_sync.py lists the same series.
const KEYS=/^(asterix|lucky-luke|rantanplan|idefix|arkas|iznogoud|sherlock-holmes|zelda|dc-comics|marvel|marvel-graphic-novel|greek-newsstand)-(?:[1-9]\d*|SPECIAL)$/;
let memory=null;
const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const flag=x=>x===true||x===1||(typeof x==="string"&&["true","1","yes","owned","have"].includes(x.toLowerCase().trim()));
function normalize(raw,fallback=false){
 let out={owned:flag(fallback),wishlist:false,duplicate:false};
 if(raw==null)return out;
 if(typeof raw==="boolean"){out.owned=raw;return out;}
 if(typeof raw==="string"||Array.isArray(raw)){
  const a=(Array.isArray(raw)?raw:[raw]).map(x=>String(x).toLowerCase().trim());
  if(a.some(x=>["owned","have","εχω","true"].includes(x)))out.owned=true;
  if(a.some(x=>["missing","false","not-owned"].includes(x)))out.owned=false;
  out.wishlist=a.some(x=>["wishlist","wish"].includes(x));
  out.duplicate=a.some(x=>["duplicate","double"].includes(x));
 }else if(object(raw)){
  out={...raw,...out};
  out.owned=flag(raw.owned??raw.have??raw.has??fallback);
  out.wishlist=flag(raw.wishlist??raw.wish??false);
  out.duplicate=flag(raw.duplicate??raw.double??raw.duplicates??false);
 }
 if(out.duplicate){out.owned=true;out.wishlist=false;}
 else if(out.wishlist){out.owned=false;out.duplicate=false;}
 return out;
}
function warn(){if(typeof document==="undefined"||document.querySelector("#storage-warning"))return;const el=document.createElement("div");el.id="storage-warning";el.setAttribute("role","alert");el.textContent="Η αποθήκευση στον browser δεν είναι διαθέσιμη. Εξαγάγετε αντίγραφο ασφαλείας πριν κλείσετε τη σελίδα.";el.style.cssText="padding:12px;background:#fff0c2;border:2px solid #222";document.body?.prepend(el);}
function load(){try{const raw=root.localStorage.getItem(KEY);if(!raw)return memory||{};const data=JSON.parse(raw);if(!object(data))throw Error("Invalid collection");memory=data;return data;}catch(e){warn();return memory||{};}}
function save(data){memory=data;try{const raw=root.localStorage.getItem(KEY);if(raw){let prior;try{prior=JSON.parse(raw);}catch(e){}if(!object(prior))root.localStorage.setItem(KEY+"-recovery",raw);}root.localStorage.setItem(KEY,JSON.stringify(data));if(typeof root.dispatchEvent==="function"&&typeof root.CustomEvent==="function")root.dispatchEvent(new root.CustomEvent("comic-collection-change"));return true;}catch(e){warn();return false;}}
function merge(defaults){const data=load();for(const [key,value] of Object.entries(defaults))data[key]=normalize(data[key],value.owned);save(data);return data;}
// Sales added or deleted on two devices are combined, unless something else in the record differs too.
function mergeSales(base,local,remote,same){
 if(!object(local)||!object(remote))return null;
 const rest=v=>{const {sales,...other}=v||{};return other},list=v=>Array.isArray(v?.sales)?v.sales:[];
 const b=rest(base),l=rest(local),r=rest(remote);
 const other=same(l,r)||same(r,b)?l:same(l,b)?r:null;
 if(!other)return null;
 const has=(rows,x)=>rows.some(y=>same(x,y)),old=list(base),here=list(local),there=list(remote);
 const sales=[...here.filter(x=>has(there,x)||!has(old,x)),...there.filter(x=>!has(here,x)&&!has(old,x))];
 return sales.length?{...other,sales}:other;
}
function otherSales(){try{const d=JSON.parse(root.localStorage.getItem(OTHER_SALES)||"{}");return object(d)?d:{};}catch(e){return {};}}
// Sales are part of each comic; those of legends and archive items are kept apart.
function backupData(){const data={version:1,collection:load()},other=otherSales();if(Object.keys(other).length)data.other_sales=other;return data;}
function backup(){const blob=new Blob([JSON.stringify(backupData(),null,2)],{type:"application/json"});const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="comic-vault-backup.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
root.ComicStore={KEYS,load,save,normalize,merge,mergeSales,backup,backupData};
})(typeof window==="undefined"?globalThis:window);
