// Issues the collector has marked as rare, from every series.
(()=>{"use strict";
const $=s=>document.querySelector(s),el=(tag,cls,text)=>{const a=document.createElement(tag);if(cls)a.className=cls;if(text!==undefined)a.textContent=text;return a};
document.addEventListener("DOMContentLoaded",async()=>{
const list=$("#rare-list"),status=$("#rare-status"),series=$("#rare-series");
if(!list||!window.ComicStore||!window.ComicCollector)return;
let catalog,mode="all";
try{const r=await fetch("/api/catalog");if(!r.ok)throw Error();catalog=await r.json()}catch{status.textContent=cvT("Δεν είναι διαθέσιμος ο κατάλογος.");return}
function card(c,v){
 const box=el("article","quality-card rare-card"),art=el("div","quality-preview"),info=el("div","quality-info");
 if(c.image){const img=el("img");img.src=c.image;img.alt=c.title;img.loading="lazy";art.append(img)}else art.append(el("small","",cvT("Χωρίς εξώφυλλο")));
 info.append(el("small","",c.series_name+" / #"+(c.issue||c.number)),el("h2","",c.title),el("span","quality-pill",v.owned?cvT("Το έχω"):v.wishlist?"Wishlist":cvT("Το ψάχνω")),el("p","",ComicCollector.rareReason(v.rareReason)));
 const links=el("div","quality-links"),open=el("a","",cvT("Τεύχος")+" ›");open.href="/category/"+encodeURIComponent(c.series)+"#comic-"+encodeURIComponent(c.number);links.append(open);
 const source=ComicCollector.safeUrl(v.rareSource);
 if(source){const a=el("a","",cvT("Πηγή σπανιότητας")+" ↗");a.href=source;a.target="_blank";a.rel="noopener noreferrer";links.append(a)}
 const edit=el("button","collector-detail",cvT("Πληροφορίες τεύχους"));edit.type="button";edit.onclick=()=>ComicCollector.open(c);
 info.append(links,edit);box.append(art,info);return box;
}
function draw(){
 const data=ComicStore.load(),rare=catalog.map(c=>({c,v:ComicStore.normalize(data[c.series+"-"+c.number])})).filter(x=>x.v.rare===true),owned=rare.filter(x=>x.v.owned);
 $("#rare-total").textContent=rare.length;$("#rare-owned").textContent=owned.length;$("#rare-hunt").textContent=rare.length-owned.length;
 const shown=rare.filter(x=>(mode==="all"||x.v.owned===(mode==="owned"))&&(!series.value||x.c.series===series.value));
 list.replaceChildren(...shown.map(x=>card(x.c,x.v)));
 status.textContent=!rare.length?cvT("Δεν έχεις σημειώσει ακόμη σπάνια τεύχη. Άνοιξε μια σειρά, πάτησε «Πληροφορίες τεύχους» και διάλεξε «Σπάνιο»."):shown.length?"":cvT("Κανένα σπάνιο τεύχος με αυτά τα φίλτρα.");
}
const buttons=[...document.querySelectorAll("[data-rare-mode]")];
for(const b of buttons)b.addEventListener("click",()=>{mode=b.dataset.rareMode;for(const x of buttons)x.setAttribute("aria-pressed",String(x===b));draw()});
series.addEventListener("change",draw);
for(const name of ["comic-collection-change","storage"])window.addEventListener(name,draw);
draw();
});
})();
