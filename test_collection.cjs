const assert=require("node:assert/strict");const data=new Map();globalThis.localStorage={getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)};require("./static/collection-store.js");const s=globalThis.ComicStore;assert.equal(s.normalize("owned").owned,true);assert.equal(s.normalize({owned:"false"}).owned,false);assert.equal(s.normalize({duplicate:true}).owned,true);s.save({"old-1":{owned:true},"new-1":false});const merged=s.merge({"new-1":{owned:true},"new-2":{owned:true}});assert.equal(merged["old-1"].owned,true);assert.equal(merged["new-1"].owned,false);assert.equal(merged["new-2"].owned,true);console.log("Collection storage tests passed");

const Search=require("./static/comic-search.js");
const comic=(title,series_name,series)=>({title,series_name,series,number:1});
const asterix=comic("Ο Αστερίξ και η Κλεοπάτρα","Αστερίξ","asterix"),lucky=comic("Η κληρονομιά του Ραντανπλάν","Λούκυ Λουκ","lucky-luke"),batman=comic("Batman: Year One","DC Comics","dc-comics");
for(const [item,query,expected] of [[asterix,"Αστερίξ",true],[asterix,"ΑΣΤΕΡΙΞ",true],[asterix,"asterix",true],[asterix,"kleopatra",true],[asterix,"batman",false],[asterix,"12",false],[asterix,"",true],[lucky,"lucky luke",true],[lucky,"louky louk",true],[batman,"Μπάτμαν",true],[batman,"zzzqq",false]]){
  if(Search.comic(item,query)!==expected)throw new Error("Search failed: "+item.title+" / "+query);
}
console.log("Search tests passed");
