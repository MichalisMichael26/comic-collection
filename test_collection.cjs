const assert=require("node:assert/strict");const data=new Map();globalThis.localStorage={getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)};require("./static/collection-store.js");const s=globalThis.ComicStore;assert.equal(s.normalize("owned").owned,true);assert.equal(s.normalize({owned:"false"}).owned,false);assert.equal(s.normalize({duplicate:true}).owned,true);s.save({"old-1":{owned:true},"new-1":false});const merged=s.merge({"new-1":{owned:true},"new-2":{owned:true}});assert.equal(merged["old-1"].owned,true);assert.equal(merged["new-1"].owned,false);assert.equal(merged["new-2"].owned,true);console.log("Collection storage tests passed");

const Search=require("./static/comic-search.js");
const comic=(title,series_name,series)=>({title,series_name,series,number:1});
const asterix=comic("Ο Αστερίξ και η Κλεοπάτρα","Αστερίξ","asterix"),lucky=comic("Η κληρονομιά του Ραντανπλάν","Λούκυ Λουκ","lucky-luke"),batman=comic("Batman: Year One","DC Comics","dc-comics");
for(const [item,query,expected] of [[asterix,"Αστερίξ",true],[asterix,"ΑΣΤΕΡΙΞ",true],[asterix,"asterix",true],[asterix,"kleopatra",true],[asterix,"batman",false],[asterix,"12",false],[asterix,"",true],[lucky,"lucky luke",true],[lucky,"louky louk",true],[batman,"Μπάτμαν",true],[batman,"zzzqq",false]]){
  if(Search.comic(item,query)!==expected)throw new Error("Search failed: "+item.title+" / "+query);
}
console.log("Search tests passed");

require("./static/value-estimate.js");
const Value=globalThis.ComicValue;
const sale=(price,more={})=>({date:"2026-01-05",price,currency:"EUR",grade:"VF",edition:"Αστερίξ 1",url:"https://example.com/"+price,...more});
for(const [grade,key] of [["NM","top"],["Near Mint","top"],["VF/NM","top"],["very fine","very"],["Πολύ καλή","very"],["Άριστη","top"],["καλή","mid"],["FN 6.0","mid"],["VG+","mid"],["Μέτρια","low"],["good","low"],["8.5","very"],["9,2","top"],["10","top"],["NM, 2 tears","top"],["CGC 9.4","certified:top"],["CGC 3.5","certified:low"],["όχι καλή","text:ΟΧΙ ΚΑΛΗ"],["1988","text:1988"]])assert.equal(Value.condition(grade).key,key,grade);
let [g]=Value.groups([sale(20),sale(12)]);assert.equal(g.enough,false);
[g]=Value.groups([sale(20),sale(12),sale(15,{date:"2026-11-02",grade:"8.0",edition:"ΑΣΤΕΡΙΞ  1"})]);
assert.deepEqual([g.enough,g.low,g.high,g.count,g.last],[true,12,20,3,"2026-11-02"]);
[g]=Value.groups([10,11,12,13,500].map(p=>sale(p)));assert.deepEqual([g.low,g.high],[11,13]);
assert.equal(Value.groups([sale(20),sale(20),sale(20)])[0].count,1);
assert.equal(Value.groups([sale(1),sale(2,{currency:"USD"}),sale(3,{grade:"NM"}),sale(4,{edition:"Αστερίξ 2"}),sale(5,{grade:"CGC 8.0"})]).length,5);
assert.deepEqual(Value.groups([null,{},sale(-1),sale("5"),sale(NaN)]),[]);assert.deepEqual(Value.groups(undefined),[]);
const known={enough:true,currency:"EUR",low:10,high:20};
assert.deepEqual(Value.total([known,known,undefined,{...known,enough:false},{...known,currency:"USD"}]),[{currency:"EUR",low:20,high:40,count:2},{currency:"USD",low:10,high:20,count:1}]);
console.log("Value estimate tests passed");

// Sales are combined when two devices change them; other differences still ask the user.
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b),rec=(sales,more={})=>({owned:true,...more,...(sales.length?{sales}:{})});
assert.deepEqual(s.mergeSales(rec([1,2]),rec([1,2,3]),rec([2,4]),same),rec([2,3,4]));
assert.deepEqual(s.mergeSales(undefined,rec([1]),rec([1,2]),same),rec([1,2]));
assert.deepEqual(s.mergeSales(rec([1]),rec([1,2]),rec([1],{rating:5}),same),rec([1,2],{rating:5}));
assert.deepEqual(s.mergeSales(rec([1]),rec([]),rec([],{rating:5}),same),rec([],{rating:5}));
assert.equal(s.mergeSales(rec([1]),rec([1,2],{rating:4}),rec([1],{rating:5}),same),null);
assert.deepEqual(s.normalize({owned:true,sales:[1]}).sales,[1]);
assert.equal(s.backupData().other_sales,undefined);
data.set("comicverse-sales-evidence-v1",'{"legend/x":[1]}');assert.deepEqual(s.backupData().other_sales,{"legend/x":[1]});
console.log("Sales sync tests passed");
