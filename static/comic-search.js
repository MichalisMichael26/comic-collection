/* Shared title search. Matches Greek titles typed in Greek or Latin letters
   ("Αστερίξ", "asterix", "louky louk") and ignores accents. */
(()=>{"use strict";
const GREEK={α:"a",β:"v",γ:"g",δ:"d",ε:"e",ζ:"z",η:"i",θ:"th",ι:"i",κ:"k",λ:"l",μ:"m",ν:"n",ξ:"x",ο:"o",π:"p",ρ:"r",σ:"s",τ:"t",υ:"y",φ:"f",χ:"ch",ψ:"ps",ω:"o"};
const fold=s=>String(s??"").normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase().replace(/ς/g,"σ");
// One rough spelling for both alphabets, so common Greeklish variants meet.
const sound=s=>fold(s).replace(/[α-ω]/g,c=>GREEK[c]||c)
  .replace(/ou/g,"u").replace(/ks/g,"x").replace(/ph/g,"f").replace(/ch/g,"h").replace(/nt/g,"d").replace(/mp/g,"b")
  .replace(/y/g,"i").replace(/w/g,"o").replace(/c/g,"k").replace(/b/g,"v").replace(/([a-z])\1+/g,"$1");
function matches(text,query){
  const plain=fold(text),spoken=sound(text);
  return fold(query).trim().split(/\s+/).every(t=>{
    if(plain.includes(t))return true;
    const s=sound(t);
    return s.length>2&&spoken.includes(s);
  });
}
// The series slug carries the original name, such as "lucky-luke".
const text=c=>[c.title,c.series_name,c.series_name_local,String(c.series||"").replace(/-/g," "),c.number,c.isbn].filter(v=>v!==undefined&&v!==null).join(" ");
const api={matches,text,comic:(c,query)=>matches(text(c),query)};
if(typeof module!=="undefined"&&module.exports)module.exports=api;else window.ComicSearch=api;
})();
