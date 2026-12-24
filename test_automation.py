import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import requests
from bs4 import BeautifulSoup
import release_listing,release_tracker
from release_tracker import numbered,shop_numbered,allowed
from repair_covers import product_image
from release_catalog import SCOPE
from cloud_sync import valid_collection
class AutomationTests(unittest.TestCase):
    def test_number(self):
        self.assertEqual(numbered("asterix","Αστερίξ 42 – Νέα ιστορία"),(42,"Νέα ιστορία"))
        self.assertEqual(numbered("idefix","Ο Ιντεφίξ και οι Ανυπότακτοι # 03 – Νέο τεύχος"),(3,"Νέο τεύχος"))
        self.assertIsNone(numbered("asterix","60 Παιχνίδια με τον Αστερίξ-01 – Παιχνίδια"))
        self.assertIsNone(numbered("rantanplan","Λούκυ Λουκ 89 – Η Κιβωτός του Ραντανπλάν"))
    def test_scope(self):
        self.assertEqual(len(SCOPE),7)
        self.assertTrue(valid_collection({"arkas-27":{"owned":True}}))
        self.assertTrue(valid_collection({"marvel-1":{"owned":True}}))
        self.assertTrue(allowed("https://comicon-shop.gr/shop/test","asterix"))
        self.assertFalse(allowed("https://comicon-shop.gr/shop/test","arkas"))
        self.assertFalse(allowed("https://mamouthcomix.gr.evil.example/product/test","asterix"))
    def test_number_without_title(self):
        self.assertEqual(numbered("iznogoud","Ιζνογκούντ 31"),(31,""))
        self.assertEqual(numbered("sherlock-holmes","Σέρλοκ Χολμς 06: Νέα υπόθεση"),(6,"Νέα υπόθεση"))
        self.assertIsNone(numbered("lucky-luke","Λούκυ Λουκ Σκληρόδετο 3 - Το καραβάνι"))

FIXTURES=Path(__file__).parent/"test_fixtures"
class ShopMarkupTests(unittest.TestCase):
    """Real answers of comicon-shop.gr, saved 2026-12-24."""
    def test_feed_labels(self):
        rows=json.loads((FIXTURES/"comicon_feed.json").read_text(encoding="utf-8"))
        release_tracker.shop_read.cache_clear();self.addCleanup(release_tracker.shop_read.cache_clear)
        with patch.object(release_tracker,"feed",lambda category,i:(rows,len(rows))):
            found={s:{n:t for n,_,t in release_tracker.shop_albums(s)} for s in NAMES}
        self.assertEqual(found["lucky-luke"],{87:"Μπελάδες Στις Φυτείες",89:"Η Κιβωτός Του Ρανταπλαν",91:"Άγιος Λούκυ Λουκ"})
        self.assertEqual(found["asterix"],{27:"Η Οδύσσεια Του Αστερίξ",31:"Ο Αστερίξ Και Η Λατραβιάτα",41:"Ο Asterix Στη Λουζιτανία"})
        self.assertEqual(found["rantanplan"],{17:"Επί Ποδός Πολέμου"})
        self.assertEqual(found["idefix"],{1:"Κανένας Οίκτος Για Τους Λατίνους",2:"Ο Ιντεφίξ και ο Δρουίδης"})
        self.assertEqual(found["iznogoud"],{29:"Ο Ιζνογκούντ Πρόεδρος",30:"Από Πατέρα Σε Γιό"})
        self.assertEqual(sorted(found["sherlock-holmes"]),[1,2,3,4,5])
    def test_not_albums(self):
        for label in ("Σύρματα Στα Λιβάδια – Σκληρόδετο Λούκυ Λουκ 95","Παζλ – Λούκυ Λουκ 95","Προπαραγγελία: Νέο – Λούκυ Λουκ 95","Λούκυ Λουκ – Ημερολόγιο 2027"):
            self.assertIsNone(shop_numbered("lucky-luke",label),label)
        self.assertIsNone(shop_numbered("asterix","60 Παιχνίδια Με Τον Αστερίξ 8+"))
    def test_product_page(self):
        soup=BeautifulSoup((FIXTURES/"comicon_product.html").read_text(encoding="utf-8"),"html.parser")
        self.assertEqual(shop_numbered("lucky-luke",soup.select_one("h1.product_title").get_text(" ",strip=True)),(91,"Άγιος Λούκυ Λουκ"))
        self.assertEqual(product_image(soup,"https://comicon-shop.gr/shop/x"),"https://comicon-shop.gr/wp-content/uploads/2026/12/λουκυ-001-rotated.jpg")
    def test_human_check_is_a_failed_read(self):
        # What the publisher's own shop answers to every request.
        soup=BeautifulSoup((FIXTURES/"eshop_challenge.html").read_text(encoding="utf-8"),"html.parser")
        with patch.object(release_tracker,"page",lambda url:(soup,"https://mamouthcomix.gr/check")),self.assertRaisesRegex(ValueError,'page says "Security Check"'):
            release_tracker.crawl(release_tracker.BASES["asterix"],"asterix")
    def test_short_feed_is_a_failed_read(self):
        rows=[{"id":1,"name":"Αστερίξ 1","permalink":"https://comicon-shop.gr/shop/1"}]
        with patch.object(release_tracker,"feed",lambda category,i:(rows if i==1 else [],2)),patch.object(release_tracker.time,"sleep"),self.assertRaisesRegex(ValueError,"1 of 2"):
            release_tracker.read_shop("x")

NAMES={"asterix":("Αστερίξ",41),"lucky-luke":("Λούκυ Λουκ",91),"rantanplan":("Ραντανπλάν",17),
       "idefix":("Ο Ιντεφίξ και οι Ανυπότακτοι",2),"iznogoud":("Ιζνογκούντ",30),"sherlock-holmes":("Σέρλοκ Χολμς",5)}
class FakeSite:
    """Publisher listings: nine albums a page, oldest first, without a "next" link."""
    def __init__(self,extra=(),shop=(),shop_down=False,arkas=(),heroes=()):
        self.shop_down=shop_down;self.shop=[];self.arkas=["Ημερολόγιο 2027 Αρκάς","Λουκρητία Η Διαχρονική",*arkas];self.heroes=["Batman Hush",*heroes];self.products={};self.lists={}
        for s,(name,last) in NAMES.items():
            self.lists[release_tracker.BASES[s]]=[self.add("mamouthcomix.gr",f"{name} {n:02d}") for n in range(1,last+1)]
        for s,label in extra:self.lists[release_tracker.BASES[s]].append(self.add("mamouthcomix.gr",label))
        for label in (*(f"Τίτλος {n} – {name} {n}" for name,last in NAMES.values() for n in range(1,last+1) if name[0]!="Ο"),
                      *(f"Ο Ιντεφίξ και οι Ανυπότακτοι, νο {n} – Τίτλος" for n in (1,2)),*shop):
            self.shop.append((label,self.add("comicon-shop.gr",label)))
    def feed(self,category,i):
        if self.shop_down:raise requests.ConnectionError("shop down")
        own={release_tracker.SHOP_CATEGORY[k]:[(x,f"https://comicon-shop.gr/shop/{k}-{n}") for n,x in enumerate(v)] for k,v in (("arkas",self.arkas),("marvel-dc",self.heroes))}
        rows=own.get(category,self.shop)
        return [{"name":x,"permalink":u} for x,u in rows[(i-1)*100:i*100]],len(rows)
    def add(self,host,label):
        url=f"https://{host}/product/p{len(self.products)}/";self.products[url]=label;return url
    def page(self,url):
        def fail(code):
            r=requests.Response();r.status_code=code;raise requests.HTTPError(str(code),response=r)
        if "patakis" in url:fail(403)
        if url in self.products:return BeautifulSoup(f"<h1>{self.products[url]}</h1>","html.parser"),url
        base,_,n=url.partition("page/");i=int(n.strip("/") or 1)
        rows=self.lists[base][(i-1)*9:i*9]
        if not rows:fail(404)
        html="".join(f'<a href="{u}"><h2>{self.products[u]}</h2></a><a href="{u}">Διαβάστε περισσότερα</a>' for u in rows)
        return BeautifulSoup(html,"html.parser"),url
class ReleaseCheckTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup);self.folder=Path(folder.name)
    def run_check(self,site):
        release_tracker.shop_read.cache_clear()
        self.addCleanup(release_tracker.shop_read.cache_clear)
        d=self.folder
        with patch.object(release_tracker,"page",site.page),patch.object(release_tracker,"feed",site.feed),patch.object(release_tracker.time,"sleep"),\
             patch.object(release_tracker,"FILE",d/"new.json"),patch.object(release_tracker,"REPORT",d/"report.json"),patch.object(release_listing,"FILE",d/"listing.json"),\
             patch.object(release_tracker,"load_releases",lambda:[]),patch("app.load_releases",lambda:[]),patch("builtins.print"):
            release_tracker.main()
        return json.loads((d/"report.json").read_text(encoding="utf-8"))
    def listing(self):return json.loads((self.folder/"listing.json").read_text(encoding="utf-8"))
    def test_nothing_new_reads_every_page(self):
        report=self.run_check(FakeSite())
        self.assertEqual(report["added"],[]);self.assertEqual(report["review"],[])
        for s,(_,last) in NAMES.items():
            self.assertEqual((report["sources"][s]["status"],report["sources"][s]["highest"]),("ok",last),s)
        self.assertEqual(report["sources"]["arkas"]["status"],"error")
    def test_finds_new_album_on_last_page(self):
        report=self.run_check(FakeSite([("lucky-luke","Λούκυ Λουκ 92 - Δοκιμή"),("sherlock-holmes","Σέρλοκ Χολμς 06 - Υπόθεση")]))
        self.assertEqual([(r["series"],r["number"],r["title"]) for r in report["added"]],[("lucky-luke",92,"Δοκιμή"),("sherlock-holmes",6,"Υπόθεση")])
    def test_shop_supplies_missing_title_once(self):
        report=self.run_check(FakeSite([("iznogoud","Ιζνογκούντ 31")],["Νέος Χαλίφης – Ιζνογκούντ 31"]))
        self.assertEqual([(r["number"],r["title"]) for r in report["added"]],[(31,"Νέος Χαλίφης")])
        self.assertEqual(report["review"],[])
    def test_untitled_album_goes_to_review(self):
        report=self.run_check(FakeSite([("iznogoud","Ιζνογκούντ 31")]))
        self.assertEqual(report["added"],[]);self.assertEqual(report["review"][0]["number"],31)
    def test_partial_check_is_not_reported_as_ok(self):
        self.assertEqual(self.run_check(FakeSite(shop_down=True))["sources"]["asterix"]["status"],"incomplete")
        site=FakeSite();site.lists[release_tracker.BASES["lucky-luke"]]=site.lists[release_tracker.BASES["lucky-luke"]][:9]
        site.shop=[x for x in site.shop if "Λούκυ" not in x[0]]
        self.assertEqual(self.run_check(site)["sources"]["lucky-luke"]["status"],"incomplete")
    def test_shop_covers_a_catalogue_that_lags(self):
        site=FakeSite();site.lists[release_tracker.BASES["lucky-luke"]]=site.lists[release_tracker.BASES["lucky-luke"]][:89]
        source=self.run_check(site)["sources"]["lucky-luke"]
        self.assertEqual((source["status"],source["highest"]),("ok",91))
    def test_failed_source_keeps_what_we_knew(self):
        self.run_check(FakeSite());before=self.listing()
        report=self.run_check(FakeSite(shop_down=True));after=self.listing()
        self.assertEqual(report["sources"]["asterix"]["status"],"incomplete")
        self.assertRegex(report["sources"]["asterix"]["reason"],r"shop: shop down \(last read \d{4}-\d\d-\d\d: 41 products, highest 41\)")
        self.assertEqual([i for i in before["items"] if i["source"]=="comicon-shop.gr"],[i for i in after["items"] if i["source"]=="comicon-shop.gr"])
        self.assertEqual(before["sources"]["comicon-shop.gr"],after["sources"]["comicon-shop.gr"])
        for key in ("series","number","title","url","first_seen","last_seen"):self.assertIn(key,after["items"][0])
    def test_delisted_album_is_remembered(self):
        self.run_check(FakeSite());count=len(self.listing()["items"])
        site=FakeSite();site.shop=[x for x in site.shop if not x[0].endswith("Αστερίξ 7")];self.run_check(site)
        self.assertEqual(len(self.listing()["items"]),count)
    def test_damaged_listing_is_not_overwritten(self):
        (self.folder/"listing.json").write_text("{broken")
        with self.assertRaises(ValueError):self.run_check(FakeSite())
        self.assertEqual((self.folder/"listing.json").read_text(),"{broken")
    def test_new_arkas_in_shop_needs_confirmation(self):
        self.assertEqual(self.run_check(FakeSite())["review"],[])
        for _ in range(2): # stays in the report until it is confirmed
            report=self.run_check(FakeSite(arkas=["Δοκιμαστικός Τίτλος","Ο Κόκκορας","Ημερολόγιο 2028 Αρκάς"]))
            self.assertEqual([r["title"] for r in report["review"]],["Δοκιμαστικός Τίτλος"])
            self.assertEqual((report["added"],report["sources"]["arkas"]["status"]),([],"error"))
    def test_new_superhero_book_is_only_reported(self):
        self.assertEqual(self.run_check(FakeSite())["review"],[])
        report=self.run_check(FakeSite(heroes=["Superman: Δοκιμή","Batman, φιγούρα"]))
        self.assertEqual([(r["series"],r["title"]) for r in report["review"]],[("marvel-dc","Superman: Δοκιμή")])
        self.assertEqual((report["added"],report["sources"]["marvel-dc"]),([],{"status":"ok","products":3}))
        self.assertEqual(self.run_check(FakeSite(shop_down=True))["sources"]["marvel-dc"]["status"],"error")
if __name__=="__main__":unittest.main()
