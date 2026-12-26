(()=>{"use strict";
const KEY="comicverse-sales-evidence-v1";
const make=(tag,cls,t)=>{const a=document.createElement(tag);if(cls)a.className=cls;if(t!==undefined)a.textContent=t;return a};
const link=(text,url)=>{const a=make("a","museum-text-link",text);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a};
function read(){try{const d=JSON.parse(localStorage.getItem(KEY)||"{}");return d&&typeof d==="object"&&!Array.isArray(d)?d:{}}catch{return {}}}
const same=(a,b)=>["date","price","currency","grade","edition","url"].every(k=>a?.[k]===b?.[k]);
// The sales of a comic in the collection are saved in its record, so they sync and are backed up.
function comicKey(id){const at=id.indexOf("/"),key=id.slice(0,at)+"-"+id.slice(at+1);return at>0&&window.ComicStore?.KEYS.test(key)?key:""}
function sales(id){
 const key=comicKey(id),other=read()[id],loose=Array.isArray(other)?other:[];
 if(!key)return loose;
 const kept=ComicStore.load()[key]?.sales,rows=Array.isArray(kept)?kept:[];
 return [...rows,...loose.filter(x=>!rows.some(y=>same(x,y)))];
}
function put(data,key,rows){
 const prior=data[key],next=prior==null?{}:typeof prior==="object"&&!Array.isArray(prior)?{...prior}:ComicStore.normalize(prior);  // Ownership stays unset for a comic without a record.
 if(rows.length)next.sales=rows;else delete next.sales;
 data[key]=next;
}
function drop(ids){const d=read();for(const id of ids)delete d[id];localStorage.setItem(KEY,JSON.stringify(d))}
function write(id,rows){
 try{
  const key=comicKey(id);
  if(key){const data=ComicStore.load();put(data,key,rows);if(!ComicStore.save(data))return false;drop([id])}
  else{const d=read();d[id]=rows;localStorage.setItem(KEY,JSON.stringify(d))}
  window.dispatchEvent(new CustomEvent("comic-sales-change"));return true;
 }catch{return false}
}
// Sales recorded before they were part of the collection move into it once.
function move(){
 const ids=Object.keys(read()).filter(comicKey);if(!ids.length)return;
 const data=ComicStore.load();for(const id of ids)put(data,comicKey(id),sales(id));
 if(ComicStore.save(data))try{drop(ids)}catch{}
}
move();
function safeUrl(s){try{const u=new URL(s);return u.protocol==="https:"?u.href:""}catch{return ""}}
function download(rows,title){const blob=new Blob([JSON.stringify({title,records:rows},null,2)],{type:"application/json"}),u=URL.createObjectURL(blob),a=make("a");a.href=u;a.download="comicverse-sale-evidence.json";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
function panel(item){const root=make("details","collector-research"),summary=make("summary","",cvT("Collector research / Συλλεκτική τεκμηρίωση"));root.append(summary);
const details=make("div","collector-research-body"),sources=make("div","collector-research-links");
sources.append(link(cvT("GCD · Τεύχη και variants"),"https://www.comics.org/search/advanced/"),link(cvT("CGC · Καταγεγραμμένα πιστοποιημένα αντίτυπα"),"https://www.cgccomics.com/population-report/"),link(cvT("Heritage · Αρχείο πωλήσεων"),"https://comics.ha.com/comic-title-index/.s?id=0"));
details.append(make("p","",cvT("Πρώτη έκδοση, παραλλαγή και σπανιότητα: απαιτούν στοιχεία για το συγκεκριμένο τεύχος. Δεν συμπεραίνονται από την ηλικία ή τον αριθμό εικόνων.")),sources);
const id=String(item.id||item.series+"/"+item.number);let rows=sales(id);
const form=make("form","collector-evidence-form"),status=make("p",""),list=make("div","collector-evidence-list"),value=make("div","collector-value");status.setAttribute("role","status");
const field=(label,type,opts={})=>{const l=make("label","",label),i=make(type==="select"?"select":"input");if(type!=="select")i.type=type;Object.assign(i,opts);l.append(i);form.append(l);return i};
const day=field(cvT("Ημερομηνία πώλησης"),"date",{required:true}),price=field(cvT("Τελική τιμή"),"number",{required:true,min:"0.01",max:"1000000000",step:"0.01"}),currency=field(cvT("Νόμισμα"),"select"),grade=field(cvT("Κατάσταση / βαθμός"),"text",{required:true,maxLength:80,placeholder:cvT("π.χ. CGC 9.4")}),edition=field(cvT("Τεύχος / έκδοση / variant"),"text",{required:true,maxLength:200,value:item.title||""}),url=field(cvT("URL αποδεικτικού πώλησης"),"url",{required:true,maxLength:2000,placeholder:"https://…"});for(const code of ["EUR","USD","GBP","CAD","AUD","JPY","CHF"]){const opt=make("option","",code);opt.value=code;currency.append(opt)}
const save=make("button","museum-primary",cvT("Καταχώριση πώλησης")),exporter=make("button","museum-secondary",cvT("Εξαγωγή JSON"));save.type="submit";exporter.type="button";form.append(save);details.append(make("h4","",cvT("Προσωπικό αρχείο συγκρίσιμων πωλήσεων")),make("p","",comicKey(id)?cvT("Χειροκίνητες καταχωρίσεις μόνο. Αποθηκεύονται με τη συλλογή σου, στο αντίγραφο ασφαλείας και στον συγχρονισμό αν τον έχεις ενεργοποιήσει. Η πιθανή αξία υπολογίζεται μόνο από αυτές και δεν είναι επιβεβαιωμένη τιμή του ComicVerse."):cvT("Χειροκίνητες καταχωρίσεις μόνο. Αποθήκευση στον παρόντα browser. Η πιθανή αξία υπολογίζεται μόνο από αυτές και δεν είναι επιβεβαιωμένη τιμή του ComicVerse.")),...(!window.ComicStore&&!item.external&&id===item.series+"/"+item.number?[make("p","",cvT("Οι πωλήσεις που γράφεις εδώ περνούν στη συλλογή σου όταν ανοίξεις το Comic Vault. Εκεί βλέπεις και όσες έχεις ήδη αποθηκεύσει."))]:[]),form,status,value,list,exporter);root.append(details);
function draw(){value.replaceChildren();const groups=window.ComicValue?window.ComicValue.groups(rows):[];if(groups.length)value.append(make("h4","",cvT("Πιθανή αξία από τις πωλήσεις")));for(const g of groups)value.append(make("p",g.enough?"collector-value-known":"",window.ComicValue.describe(g)));list.replaceChildren();if(!rows.length)list.append(make("p","",cvT("Δεν έχουν καταγραφεί πωλήσεις.")));for(const r of rows){const box=make("div","collector-evidence-row");box.append(make("strong","",String(r.price)+" "+r.currency),make("small","",r.date+" · "+r.grade+" · "+r.edition));const source=safeUrl(r.url);if(source)box.append(link(cvT("Αποδεικτικό ›"),source));const remove=make("button","museum-secondary",cvT("Διαγραφή"));remove.type="button";remove.onclick=()=>{const now=sales(id),at=now.findIndex(x=>same(x,r)),next=now.filter((_,n)=>n!==at);if(write(id,next)){rows=next;draw()}else status.textContent=cvT("Η αποθήκευση απέτυχε.")};box.append(remove);list.append(box)}exporter.disabled=!rows.length}
form.onsubmit=e=>{e.preventDefault();const p=Number(price.value),u=safeUrl(url.value);if(!u||!Number.isFinite(p)||p<=0||!day.value||day.value>new Date().toISOString().slice(0,10)||!grade.value.trim()||!edition.value.trim()){status.textContent=cvT("Συμπλήρωσε έγκυρα στοιχεία και HTTPS πηγή πραγματικής πώλησης.");return}rows=sales(id);if(rows.length>=200){status.textContent=cvT("Όριο 200 εγγραφών ανά έκδοση.");return}const next=[{date:day.value,price:p,currency:currency.value,grade:grade.value.trim(),edition:edition.value.trim(),url:u},...rows];if(write(id,next)){rows=next;draw();status.textContent=cvT("Αποθηκεύτηκε τοπικά.");price.value="";url.value=""}else status.textContent=cvT("Η αποθήκευση απέτυχε.")};exporter.onclick=()=>download(rows,item.title);draw();return root}
window.ComicCollectorResearch={panel,sales};
})();
