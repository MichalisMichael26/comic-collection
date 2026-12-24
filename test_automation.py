import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import requests
from bs4 import BeautifulSoup
import release_tracker
from release_tracker import numbered,allowed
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
        self.assertFalse(allowed("https://mamouthcomix.gr.evil.example/product/test","asterix"))
    def test_number_without_title(self):
        self.assertEqual(numbered("iznogoud","Ιζνογκούντ 31"),(31,""))
        self.assertEqual(numbered("sherlock-holmes","Σέρλοκ Χολμς 06: Νέα υπόθεση"),(6,"Νέα υπόθεση"))
        self.assertIsNone(numbered("lucky-luke","Λούκυ Λουκ Σκληρόδετο 3 - Το καραβάνι"))

NAMES={"asterix":("Αστερίξ",41),"lucky-luke":("Λούκυ Λουκ",91),"rantanplan":("Ραντανπλάν",17),
       "idefix":("Ο Ιντεφίξ και οι Ανυπότακτοι",2),"iznogoud":("Ιζνογκούντ",30),"sherlock-holmes":("Σέρλοκ Χολμς",5)}
class FakeSite:
    """Publisher listings: nine albums a page, oldest first, without a "next" link."""
    def __init__(self,extra=(),shop=(),shop_down=False):
        self.shop_down=shop_down;self.products={};self.lists={}
        for s,(name,last) in NAMES.items():
            self.lists[release_tracker.BASES[s]]=[self.add("mamouthcomix.gr",f"{name} {n:02d}") for n in range(1,last+1)]
        for s,label in extra:self.lists[release_tracker.BASES[s]].append(self.add("mamouthcomix.gr",label))
        self.lists[release_tracker.SHOP]=[self.add("mamouthcomix-eshop.gr",x) for x in ("Αστερίξ 41 - Ο Αστερίξ στην Λουζιτανία",*shop)]
    def add(self,host,label):
        url=f"https://{host}/product/p{len(self.products)}/";self.products[url]=label;return url
    def page(self,url):
        def fail(code):
            r=requests.Response();r.status_code=code;raise requests.HTTPError(str(code),response=r)
        if "patakis" in url:fail(403)
        if url in self.products:return BeautifulSoup(f"<h1>{self.products[url]}</h1>","html.parser"),url
        base,_,n=url.partition("page/");i=int(n.strip("/") or 1)
        if self.shop_down and base==release_tracker.SHOP:fail(503)
        rows=self.lists[base][(i-1)*9:i*9]
        if not rows:fail(404)
        html="".join(f'<a href="{u}"><h2>{self.products[u]}</h2></a><a href="{u}">Διαβάστε περισσότερα</a>' for u in rows)
        return BeautifulSoup(html,"html.parser"),url
class ReleaseCheckTests(unittest.TestCase):
    def run_check(self,site):
        release_tracker.shop_products.cache_clear()
        self.addCleanup(release_tracker.shop_products.cache_clear)
        with tempfile.TemporaryDirectory() as d:
            files=Path(d)/"new.json",Path(d)/"report.json"
            with patch.object(release_tracker,"page",site.page),patch.object(release_tracker,"FILE",files[0]),\
                 patch.object(release_tracker,"REPORT",files[1]),patch.object(release_tracker,"load_releases",lambda:[]),\
                 patch("app.load_releases",lambda:[]),patch("builtins.print"):
                release_tracker.main()
            return json.loads(files[1].read_text(encoding="utf-8"))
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
        report=self.run_check(FakeSite([("iznogoud","Ιζνογκούντ 31")],["Ιζνογκούντ 31 - Νέος Χαλίφης"]))
        self.assertEqual([(r["number"],r["title"]) for r in report["added"]],[(31,"Νέος Χαλίφης")])
        self.assertEqual(report["review"],[])
    def test_untitled_album_goes_to_review(self):
        report=self.run_check(FakeSite([("iznogoud","Ιζνογκούντ 31")]))
        self.assertEqual(report["added"],[]);self.assertEqual(report["review"][0]["number"],31)
    def test_partial_check_is_not_reported_as_ok(self):
        self.assertEqual(self.run_check(FakeSite(shop_down=True))["sources"]["asterix"]["status"],"incomplete")
        site=FakeSite();site.lists[release_tracker.BASES["lucky-luke"]]=site.lists[release_tracker.BASES["lucky-luke"]][:9]
        self.assertEqual(self.run_check(site)["sources"]["lucky-luke"]["status"],"incomplete")
if __name__=="__main__":unittest.main()
