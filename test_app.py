import json
import re,unittest
from pathlib import Path
from urllib.parse import unquote
from app import app, categories, get_all_comics, get_comics
from cover_quality import inspect_cover, key
class ComicTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
    def test_browsers_get_smaller_covers_and_originals_stay_available(self):
        url="/static/covers/iznogoud/001.png"
        original=self.client.get(url)
        small=self.client.get(url,headers={"Accept":"image/avif,image/webp,*/*"})
        self.assertEqual(original.mimetype,"image/png")
        self.assertEqual(small.mimetype,"image/webp")
        self.assertLess(len(small.data),len(original.data)/2)
        for response in (original,small):
            self.assertIn("max-age=86400",response.headers["Cache-Control"])
            self.assertIn("Accept",response.headers["Vary"])
        again=self.client.get(url,headers={"Accept":"image/webp","If-None-Match":small.headers["ETag"]})
        self.assertEqual(again.status_code,304)
        for path in ("/static/covers/none.png","/static/covers/../../app.py"):
            self.assertEqual(self.client.get(path,headers={"Accept":"image/webp"}).status_code,404)

    def test_routes(self):
        for url in ["/","/vault","/missing","/rare","/cover-quality"]+["/category/"+c["slug"] for c in categories]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.get("/category/nonexistent").status_code,404)
    def test_public_home(self):
        r=self.client.get("/research")
        self.assertEqual(r.status_code,200)
        self.assertIn(b"comic-home",r.data)
        self.assertIn(b'href="/museum"',r.data)
        self.assertIn(b'href="/vault"',r.data)
        self.assertIn(b'id="home-spotlight"',r.data)
        self.assertIn(b'id="cw-book-thumbnails"',r.data)
        self.assertIn(b'id="cv-lobby-scene"',r.data)
        self.assertIn(b'href="/museum?room=10"',r.data)
        self.assertIn(b'href="/museum?room=11"',r.data)
        self.assertIn(b'id="cv-research"',r.data)
        self.assertIn(b'id="museum-legends"',self.client.get("/museum?room=8").data)
        self.assertNotIn(b"museum-3d.mjs",r.data)
        self.assertNotIn(b"collection-store.js",r.data)
        self.assertNotIn(b'"owned"',r.data)
    def test_catalog_metrics_distinguish_source_links_from_exact_cover_matches(self):
        self.client.get("/?lang=el")
        greek = self.client.get("/research")
        self.assertEqual(greek.status_code, 200)
        quality = self.client.get("/api/catalog-quality").get_json()["totals"]
        source_linked = quality["recorded_cover_source"]
        representative = quality["representative_covers"]
        unlinked = quality["with_cover"] - source_linked - representative
        for count in (source_linked, representative, unlinked):
            self.assertIn(str(count).encode(), greek.data)
        self.assertIn("δεν αποδεικνύει αντιστοίχιση με την ακριβή έκδοση".encode(), greek.data)
        self.assertIn("αντιπροσωπευτικές σειράς".encode(), greek.data)
        self.client.get("/?lang=en")
        english = self.client.get("/research")
        self.assertIn(b"does not prove an exact-edition match", english.data)
        public_home = self.client.get("/")
        self.assertIn(b"With image (including representative images)", public_home.data)
        self.assertIn(b"Recorded image source (not exact-edition verification)", public_home.data)
        self.client.get("/?lang=el")
        greek_home = self.client.get("/")
        self.assertIn("Πηγή εικόνας καταγεγραμμένη".encode(), greek_home.data)

    def test_shared_navigation(self):
        import re
        expected = [b"home",b"explore",b"collections",b"catalog",b"archive",b"legends",b"museum",b"lab",b"report",b"vault"]
        for url in ("/","/research","/museum","/museum?classic=1","/museum/legends","/museum/world-archive","/report","/vault","/category/arkas","/missing","/cover-quality"):
            with self.subTest(url=url):
                r=self.client.get(url)
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.data.count(b'id="cv-global-header"'),1)
                self.assertEqual(re.findall(rb'data-cv-nav="([^"]+)"',r.data),expected)
        self.client.get("/?lang=el")
        self.assertIn("Κύρια πλοήγηση".encode(),self.client.get("/museum/legends").data)
        self.assertIn(b'<html lang="el"',self.client.get("/").data)
        self.client.get("/?lang=en")
        self.assertIn(b'Main navigation',self.client.get("/research").data)
    def test_daily_discovery(self):
        from daily_discovery import daily_discovery
        from datetime import date
        rows=[{"series":"a","number":1,"image":"/a.jpg","cover_status":"publisher","new":False},{"series":"b","number":2,"image":"/b.jpg","cover_status":"publisher","new":True},{"series":"c","number":3,"image":"/c.jpg","cover_status":"review"}]
        legends=[{"date":"17 December 1999","title":"Test historical record"},{"date":"1990","title":"Undated record"}]
        a=daily_discovery(rows,date(2026,12,17),legends)
        b=daily_discovery(rows,date(2026,12,18),legends)
        self.assertNotEqual(a["featured"],b["featured"])
        self.assertTrue(a["anniversary"])
        self.assertFalse(b["anniversary"])
        self.assertEqual(a["recent"],[rows[1]])
        self.assertEqual(a["eligible"],2)
        r=self.client.get("/")
        self.assertIn(b"COMIC OF THE DAY",r.data)
        self.assertIn(b'id="ce-history-title"',r.data)
    def test_arkas_publisher_edition_dossiers(self):
        expected={"arkas/24":8,"arkas/25":10,"arkas/26":2,"arkas/2":1,"arkas/3":1,"arkas/4":1,"arkas/9":1,"arkas/10":1,"arkas/11":1,"arkas/20":1,"arkas/27":1}
        for key,count in expected.items():
            series,number=key.split("/")
            with self.subTest(key=key):
                data=self.client.get(f"/api/edition-dossier/{series}/{number}?lang=el").get_json()
                self.assertEqual(len(data["editions"]),count)
                for edition in data["editions"]:
                    self.assertTrue(edition["isbn"].isdigit() and len(edition["isbn"])==13)
                    self.assertTrue(edition["source"].startswith("https://"))
                    self.assertEqual(edition["publisher"],"Εκδόσεις Πατάκη")
                    self.assertEqual(edition["language"],"Ελληνικά")
                self.assertFalse(data["exact_copy_confirmed"])

    def test_edition_dossiers(self):
        from edition_dossiers import valid_isbn13
        self.assertTrue(valid_isbn13("9780785131724"))
        self.assertFalse(valid_isbn13("9780785131725"))
        a=self.client.get("/api/edition-dossier/marvel/7").get_json()
        self.assertEqual(len(a["editions"]),3)
        self.assertFalse(a["exact_copy_confirmed"])
        self.assertEqual(a["editions"][0]["pages"],224)
        b=self.client.get("/api/edition-dossier/dc-comics/12").get_json()
        self.assertEqual(len(b["editions"]),2)
        self.assertEqual(b["editions"][1]["pages"],448)
        self.assertEqual(self.client.get("/api/edition-dossier/missing/999").status_code,404)
        self.assertIn(b"comic-dossier.js",self.client.get("/").data)
    def test_brand_assets(self):
        from PIL import Image
        from io import BytesIO
        for name,size in [("icon-96",(96,96)),("icon-180",(180,180)),("icon-512",(512,512)),("social",(1200,630))]:
            r=self.client.get("/brand/"+name+".png")
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.mimetype,"image/png")
            self.assertEqual(Image.open(BytesIO(r.data)).size,size)
        self.assertEqual(self.client.get("/favicon.ico").status_code,200)
        self.assertEqual(self.client.get("/brand/unknown.png").status_code,404)
        self.assertIn(b"/brand/logo.webp?v=2",self.client.get("/").data)
        logo=self.client.get("/brand/logo.webp")
        self.assertEqual(logo.status_code,200)
        self.assertEqual(logo.mimetype,"image/webp")
        self.assertEqual(Image.open(BytesIO(logo.data)).size,(600,400))
        from pathlib import Path
        import hashlib
        raw=(Path(__file__).parent/"static"/"comicverse-logo-approved.png").read_bytes()
        self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest(),"60f20d0517f231fb8d29ede0bd287ed4214b9d20")
        self.assertIn(b"og:image",self.client.get("/").data)
        self.assertIn(b"application/ld+json",self.client.get("/").data)
        self.assertIn(b"/sitemap.xml",self.client.get("/robots.txt").data)
        self.assertIn(b"/museum/legends",self.client.get("/sitemap.xml").data)
    def test_editorial_main(self):
        r=self.client.get("/")
        self.assertEqual(r.status_code,200)
        self.assertIn(b'<html lang="en"',r.data)
        self.assertIn(b"Discover stories, creators",r.data)
        self.assertIn(b'<html lang="el"',self.client.get("/?lang=el").data)
        for marker in (b"cv-editorial",b'id="ce-query"',b'href="/museum"',b'id="ce-exhibit"'):
            self.assertIn(marker,r.data)
        for marker in (b"museum-3d.mjs",b'id="tour-stage"',b'id="cv-lobby-scene"',b'"owned"'):
            self.assertNotIn(marker,r.data)
    def test_immersive_main(self):
        r=self.client.get("/museum")
        self.assertEqual(r.status_code,200)
        for marker in (b"cv-immersive",b'id="tour-stage"',b'id="museum-research-desk"',b'id="cv-terminal"',b'id="museum-legends"',b"museum-3d.mjs",b"museum-immersive.js"):
            self.assertIn(marker,r.data)
        self.assertNotIn(b'id="comic-home"',r.data)
        self.assertNotIn(b'"owned"',r.data)
        self.assertEqual(self.client.get("/?room=10").status_code,200)
    def test_cover_audit_caches_repeated_checks(self):
        from cover_quality import inspect_cover
        inspect_cover.cache_clear()
        inspect_cover("arkas",1)
        first=inspect_cover.cache_info()
        inspect_cover("arkas",1)
        second=inspect_cover.cache_info()
        self.assertEqual(second.hits,first.hits+1)
        self.assertGreaterEqual(second.currsize,1)

    def test_catalog(self):
        with app.test_request_context():
            comics=get_all_comics()
            ids=[(c["series"],key(c["number"])) for c in comics]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertTrue(all(c["title"] and isinstance(c["owned"],bool) for c in comics))
            for c in comics:
                info=inspect_cover(c["series"],c["number"])
                if info["path"]:
                    self.assertTrue(c["image"].startswith("/static/covers/"))
                    self.assertTrue(info["path"].is_file())
                elif info["status"] == "representative":
                    self.assertTrue(c["image"].startswith("https://"))
                else:
                    self.assertFalse(c["image"])
    def test_source_label_requires_matching_provenance(self):
        from cover_quality import ROOT,has_recorded_source
        from urllib.parse import urlparse
        rows=self.client.get("/api/museum").get_json()
        for row in rows:
            if row["cover_status"]=="publisher":
                with self.subTest(title=row["title"]):
                    path=ROOT.parent.parent / urlparse(row["image"]).path.lstrip("/")
                    self.assertTrue(has_recorded_source(row["series"],key(row["number"]),path))
                    self.assertTrue(row["source"])
    def test_every_local_cover_is_served(self):
        rows=self.client.get("/api/museum").get_json()
        self.assertTrue(rows)
        urls={row["image"] for row in rows if row["image"]}
        self.assertTrue(urls)
        for row in rows:
            if row["cover_status"] == "representative":
                with self.subTest(cover=row["image"]):
                    self.assertIn("representative_title",row["subseries"])
                    self.assertTrue(row["source"].startswith("https://"))
                    if row["image"].startswith("/static/covers/"):
                        response=self.client.head(row["image"])
                        self.assertEqual(response.status_code,200)
                        self.assertTrue(response.mimetype.startswith("image/"))
                    else:
                        self.assertTrue(row["image"].startswith("https://"))
                continue
            if not row["image"]:
                continue
            with self.subTest(cover=row["image"]):
                self.assertTrue(row["image"].startswith("/static/covers/"))
                response=self.client.head(row["image"])
                self.assertEqual(response.status_code,200)
                self.assertTrue(response.mimetype.startswith("image/"))
                self.assertGreater(response.content_length or 0,0)
                response.close()
    def test_representative_series_covers_and_quality_metrics(self):
        rows=self.client.get("/api/museum").get_json()
        representatives=[r for r in rows if r["cover_status"]=="representative"]
        self.assertEqual({(r["series"],str(r["number"])) for r in representatives},{("arkas","24"),("arkas","25"),("arkas","26")})
        for row in representatives:
            self.assertTrue(row["image"].startswith(("https://","/static/covers/")))
            self.assertTrue(row["subseries"]["representative_title"])
            self.assertTrue(row["source"].startswith("https://"))
        quality=self.client.get("/api/catalog-quality").get_json()
        self.assertEqual(quality["totals"]["representative_covers"],3)
        newsstand=next(g for g in quality["series"] if g["series"]=="greek-newsstand")  # No covers yet.
        self.assertEqual(quality["totals"]["with_cover"]-newsstand["with_cover"],quality["totals"]["records"]-newsstand["records"]-2)
        self.assertEqual(quality["duplicate_catalogue_keys"],[])
        self.assertEqual(len(quality["series"]),len(categories))

    def test_marvel_dc_publisher_edition_dossiers(self):
        expected={"marvel/5":1,"marvel/6":2,"marvel/7":3,"marvel/8":2,"marvel/9":1,"marvel/13":2,
                  "dc-comics/1":1,"dc-comics/2":2,"dc-comics/3":3,"dc-comics/10":1,"dc-comics/11":1,"dc-comics/12":2,"dc-comics/13":2}
        for key_name,count in expected.items():
            series,number=key_name.split("/")
            with self.subTest(key=key_name):
                data=self.client.get(f"/api/edition-dossier/{series}/{number}").get_json()
                self.assertEqual(len(data["editions"]),count)
                for edition in data["editions"]:
                    isbn=edition["isbn"]
                    self.assertTrue(isbn.isdigit() and len(isbn)==13)
                    self.assertEqual(sum(int(ch)*(1 if i%2==0 else 3) for i,ch in enumerate(isbn))%10,0)
                    self.assertTrue(edition["source"].startswith("https://prhcomics.com/book/"))
                    self.assertIn(edition["publisher"],("Marvel","DC Comics"))
                self.assertFalse(data["exact_copy_confirmed"])
        quality=self.client.get("/api/catalog-quality").get_json()
        # Per series, so that new editions of other series do not break this test.
        by_series={row["series"]:row for row in quality["series"]}
        for series,(records,editions) in {"marvel":(11,6),"dc-comics":(12,7)}.items():
            self.assertEqual(by_series[series]["documented_edition_records"],records)
            self.assertEqual(by_series[series]["documented_editions"],editions)

    def test_zelda_publisher_edition_dossiers(self):
        for number in range(1,5):
            with self.subTest(number=number):
                data=self.client.get(f"/api/edition-dossier/zelda/{number}").get_json()
                self.assertEqual(len(data["editions"]),1)
                edition=data["editions"][0]
                self.assertEqual(edition["publisher"],"VIZ Media")
                self.assertEqual(edition["writer"],"Akira Himekawa")
                self.assertEqual(edition["artist"],"Akira Himekawa")
                self.assertTrue(edition["source"].startswith("https://www.viz.com/"))
                isbn=edition["isbn"]
                self.assertEqual(sum(int(ch)*(1 if i%2==0 else 3) for i,ch in enumerate(isbn))%10,0)
                self.assertFalse(data["exact_copy_confirmed"])
        quality=self.client.get("/api/catalog-quality").get_json()
        # Per series, so that new editions of other series do not break this test.
        by_series={row["series"]:row for row in quality["series"]}
        for series,(records,editions) in {"zelda":(4,4)}.items():
            self.assertEqual(by_series[series]["documented_edition_records"],records)
            self.assertEqual(by_series[series]["documented_editions"],editions)

    def test_every_asterix_title_has_a_documented_edition(self):
        quality=self.client.get("/api/catalog-quality").get_json()
        row=next(r for r in quality["series"] if r["series"]=="asterix")
        self.assertEqual(row["documented_editions"],row["records"])

    def test_manifest_source_is_exposed_without_claiming_exact_edition(self):
        rows=self.client.get("/api/museum").get_json()
        by_id={r["series"]+"/"+str(r["number"]):r for r in rows}
        for ident in ("arkas/1","marvel/1"):
            with self.subTest(ident=ident):
                row=by_id[ident]
                self.assertEqual(row["cover_status"],"publisher")
                self.assertTrue(row["source"].startswith("https://"))
                self.assertFalse(row.get("exact_copy_confirmed",False))
        quality=self.client.get("/api/catalog-quality").get_json()
        self.assertGreater(quality["totals"]["recorded_cover_source"],21)
        newsstand=next(g for g in quality["series"] if g["series"]=="greek-newsstand")  # No covers yet.
        self.assertEqual(quality["totals"]["with_cover"]-newsstand["with_cover"],quality["totals"]["records"]-newsstand["records"]-2)

    def test_every_catalogue_entry_has_its_own_working_cover(self):
        rows=self.client.get("/api/catalog").get_json()
        by_series={}
        for row in rows:by_series.setdefault(row["series"],set()).add(str(row["number"]))
        self.assertTrue({"90","91"}<=by_series["lucky-luke"])
        self.assertIn("5",by_series["sherlock-holmes"])
        self.assertIn("5",by_series["zelda"])
        # These two show the placeholder: the shop's picture is of another edition.
        without={row["title"] for row in rows if not row["image"] and row["series"]!="greek-newsstand"}  # Newsstand issues have no covers yet.
        self.assertEqual(without,{"The Amazing Spider-Man: Civil War","Ultimate Iron Man: Τα Πρώτα Βήματα"})
        images=[row["image"] for row in rows if row["image"]]
        self.assertEqual(len(images),len(set(images)))
        for image in images:
            # Local copies only: hotlinked shop images can disappear or be refused.
            self.assertTrue(image.startswith("/static/covers/"),image)
            with self.client.get(image) as reply:self.assertEqual(reply.status_code,200,image)

    def test_hachette_marvel_reference_candidates_are_not_exact_copy_claims(self):
        from edition_dossiers import read_json
        candidates=read_json("catalog_edition_candidates.json")["candidates"]
        expected=[2,3,4,5,6,7,9,10,11,13,14,15,19,20,22,24,25,26,27,32,35,37,42,43,44,45,46,47,51,52,53,54,55,56,58,60,62,63,64,65,66,67,69,71,72,73,75,76,78,79,83,84,86,87,88,91,92,93,96,100,101,102,103,104,106,107,108,109,110,111,112,113,116,117,118,119,120]
        self.assertEqual(len(expected),77)
        for number in expected:
            key=f"marvel-graphic-novel/{number}"
            with self.subTest(key=key):
                row=self.client.get(f"/api/edition-dossier/marvel-graphic-novel/{number}").get_json()
                self.assertEqual(len(row["candidates"]),1)
                candidate=row["candidates"][0]
                if candidate.get("series_issue_number") is not None:
                    self.assertEqual(candidate["series_issue_number"],number)
                    self.assertTrue(candidate.get("original_title"))
                else:
                    self.assertIn(f"Τόμος {number}",candidate["title"])
                self.assertEqual(candidate["publisher"],"Hachette Fascicoli SRL")
                self.assertEqual(candidate["language"],"Greek")
                self.assertEqual(candidate["format"],"Hardcover")
                self.assertEqual(candidate["pages"],168)
                self.assertEqual(candidate["dimensions"],"17.6 × 26.5 cm")
                self.assertEqual(candidate["series_issn"],"2612-775X")
                self.assertTrue(candidate["source"].startswith("https://www.greekcomics.gr/"))
                self.assertFalse(row["exact_copy_confirmed"])
        for key in ("lucky-luke/1","lucky-luke/6","iznogoud/1","iznogoud/8","iznogoud/30","rantanplan/17"):
            series,number=key.split("/")
            row=self.client.get(f"/api/edition-dossier/{series}/{number}").get_json()
            self.assertTrue(row["candidates"])
            for candidate in row["candidates"]:
                if candidate.get("isbn"):
                    self.assertEqual(len(candidate["isbn"]),13)

    def test_marvel_hachette_references_expose_issue_metadata(self):
        for number in (2,3,4,5,6,7,9,10,11,13,14,15,19,20,22,24,25,26,27):
            with self.subTest(number=number):
                row=self.client.get(f"/api/edition-dossier/marvel-graphic-novel/{number}").get_json()
                self.assertEqual(len(row["candidates"]),1)
                ref=row["candidates"][0]
                self.assertEqual(ref["series_issue_number"],number)
                self.assertTrue(ref["original_title"])
                self.assertTrue(ref["creators"])
                self.assertEqual(ref["publisher"],"Hachette Fascicoli SRL")
                self.assertEqual(ref["language"],"Greek")
                self.assertEqual(ref["pages"],168)
                self.assertEqual(ref["format"],"Hardcover")
                self.assertEqual(ref["dimensions"],"17.6 × 26.5 cm")
                self.assertTrue(ref["source"].startswith("https://www.greekcomics.gr/"))
                self.assertFalse(row["exact_copy_confirmed"])

    def test_remaining_hachette_references_include_release_and_creator_metadata(self):
        for number in (32,35,37,42,43,44,45,46,47,51,52,53,54,55,56,58,60,62,63,64,65,66,67,69,71,72,73,75,76,78,79,83,84,86,87,88,91,92,93,96,100,101,102,103,104,106,107,108,109,110,111,112,113,116,117,118,119,120):
            with self.subTest(number=number):
                row=self.client.get(f"/api/edition-dossier/marvel-graphic-novel/{number}").get_json()
                ref=row["candidates"][0]
                self.assertEqual(ref["series_issue_number"],number)
                self.assertTrue(ref["original_title"])
                self.assertTrue(ref["creators"])
                self.assertTrue(ref["original_year"])
                self.assertTrue(ref["release_date"])
                self.assertEqual(ref["series_issn"],"2612-775X")
                self.assertFalse(row["exact_copy_confirmed"])

    def test_first_four_hachette_cover_images_have_visual_reference_sources(self):
        rows=self.client.get("/api/museum").get_json()
        by_id={f'{r["series"]}/{r["number"]}':r for r in rows}
        for number in (1,2,3,4):
            with self.subTest(number=number):
                row=by_id[f"marvel-graphic-novel/{number}"]
                self.assertEqual(row["cover_status"],"publisher")
                self.assertTrue(row["source"].startswith("https://www.greekcomics.gr/forums/"))
                self.assertFalse(row.get("exact_copy_confirmed",False))

    def test_all_120_hachette_volumes_have_collection_reference_records(self):
        for number in range(1,121):
            with self.subTest(number=number):
                row=self.client.get(f"/api/edition-dossier/marvel-graphic-novel/{number}").get_json()
                self.assertEqual(len(row["candidates"]),1)
                ref=row["candidates"][0]
                self.assertEqual(ref["series_issue_number"],number)
                self.assertTrue(ref["original_title"])
                self.assertTrue(ref["creators"])
                self.assertTrue(ref["original_year"])
                self.assertTrue(ref["release_date"])
                self.assertEqual(ref["publisher"],"Hachette Fascicoli SRL")
                self.assertEqual(ref["language"],"Greek")
                self.assertEqual(ref["format"],"Hardcover")
                self.assertEqual(ref["pages"],168)
                self.assertEqual(ref["dimensions"],"17.6 × 26.5 cm")
                self.assertEqual(ref["series_issn"],"2612-775X")
                self.assertTrue(ref["source"].startswith("https://www.greekcomics.gr/"))
                self.assertFalse(row["exact_copy_confirmed"])

    def test_cover_review_queue_exposes_edition_evidence(self):
        page=self.client.get("/cover-quality")
        self.assertEqual(page.status_code,200)
        for marker in (b'id="quality-queue"',b'data-has-source=',b'data-has-editions=',b'data-has-legacy=',b'quality-evidence'):
            self.assertIn(marker,page.data)
        dossier=self.client.get("/api/edition-dossier/arkas/2").get_json()
        self.assertEqual(dossier["editions"][0]["isbn"],"9789601697765")
        self.assertFalse(dossier["exact_copy_confirmed"])
        quality=self.client.get("/api/catalog-quality").get_json()
        self.assertGreaterEqual(quality["totals"]["bibliographic_reference_records"],77)
        self.assertGreaterEqual(quality["totals"]["bibliographic_reference_dossiers"],77)

    def test_difference_hash_is_stable(self):
        from audit_catalog_integrity import difference_hash
        from PIL import Image, ImageDraw
        image=Image.new("RGB",(120,180),"white")
        ImageDraw.Draw(image).rectangle((20,30,90,150),fill="black")
        self.assertEqual(difference_hash(image),difference_hash(image.copy()))

    def test_duplicate_image_source_detector(self):
        from repair_covers import duplicate_image_source_ids
        result=duplicate_image_source_ids([("lucky-luke/23","https://img.example/cover.jpg"),
                                           ("lucky-luke/24","https://img.example/cover.jpg"),
                                           ("lucky-luke/25","https://img.example/other.jpg")])
        self.assertEqual(result,{"lucky-luke/23","lucky-luke/24"})

    def test_catalog_api(self):
        r=self.client.get("/api/catalog")
        self.assertEqual(r.status_code,200)
        comics=r.get_json()
        self.assertEqual(len(comics),len({(c["series"],str(c["number"])) for c in comics}))
        self.assertTrue(all(c["title"] and c["series_name"] for c in comics))
    def test_vault_shell(self):
        for url in ("/vault","/missing","/rare","/cover-quality","/category/arkas"):
            response=self.client.get(url)
            self.assertIn(b"vault-sidebar",response.data)
            self.assertIn(b"vault.js",response.data)
    def test_collector_controls(self):
        self.assertIn(b"collector-hub",self.client.get("/vault").data)
        response=self.client.get("/category/arkas")
        self.assertIn(b"collector-detail",response.data)
        self.assertIn(b"collector-shelf",response.data)
        self.assertEqual(self.client.get("/static/collector.js").status_code,200)
    def test_interactive_pages(self):
        for url,control in [("/vault",b"universe-search"),("/category/arkas",b"series-random"),("/missing",b"hunt-mode"),("/cover-quality",b"quality-gallery")]:
            response=self.client.get(url)
            self.assertEqual(response.status_code,200)
            self.assertIn(control,response.data)
            self.assertIn(b"vault-interactions.js",response.data)
        self.assertEqual(self.client.get("/static/vault-interactions.js").status_code,200)
    def test_automation_routes(self):
        self.assertEqual(self.client.get("/api/releases").status_code,200)
        self.assertEqual(self.client.get("/api/sync/status").status_code,200)
        self.assertIn(b"release-status",self.client.get("/vault").data)
    def test_sync_covers_every_catalogue_series(self):
        import cloud_sync
        from pathlib import Path
        with app.test_request_context():
            comics=get_all_comics()
        keys={f"{c['series']}-{c['number']}":{"owned":True} for c in comics}
        self.assertTrue(cloud_sync.valid_collection(keys))
        self.assertEqual(set(cloud_sync.SCOPE),{c["series"] for c in comics})
        script=(Path(__file__).parent/"static"/"collection-store.js").read_text(encoding="utf-8")
        self.assertIn("KEYS=/^("+"|".join(cloud_sync.SCOPE)+")-",script)
        self.assertFalse(cloud_sync.valid_collection({"unknown-1":{"owned":True}}))
    def test_sync_has_room_for_a_large_collection(self):
        import cloud_sync,json
        entry=lambda:{"owned":True,"wishlist":False,"duplicate":False,"read":True,"favorite":False,"rating":4,"price":12.5,"acquired":"2026-01-01","edition":"","notes":""}
        for size in (2001,5000,cloud_sync.MAX_ENTRIES):
            keys={f"marvel-{n}":entry() for n in range(1,size+1)}
            self.assertTrue(cloud_sync.valid_collection(keys),size)
            self.assertLess(len(json.dumps({"version":1,"collection":keys})),cloud_sync.MAX_BYTES,size)
        self.assertFalse(cloud_sync.valid_collection({f"marvel-{n}":{} for n in range(1,cloud_sync.MAX_ENTRIES+2)}))
    def test_public_museum_is_read_only(self):
        for url in ("/museum?classic=1","/museum/asterix"):
            r=self.client.get(url)
            self.assertEqual(r.status_code,200)
            self.assertIn(b"museum-results",r.data)
            self.assertNotIn(b"collection-store.js",r.data)
            self.assertNotIn(b"cloud-sync.js",r.data)
            self.assertNotIn(b'"owned"',r.data)
        self.assertIn(b"collection-store.js",self.client.get("/museum").data)
        self.assertNotIn(b"cloud-sync.js",self.client.get("/museum").data)
        self.assertNotIn(b'"owned"',self.client.get("/museum").data)
        self.assertEqual(self.client.get("/museum/not-a-series").status_code,404)
        rows=self.client.get("/api/museum").get_json()
        self.assertTrue(rows)
        allowed={"series","series_name","number","title","image","cover_status","isbn","source","new"}
        self.assertTrue(all(set(c)-{"language","publisher","year","issue"} in (allowed,allowed|{"subseries","entry_kind"}) for c in rows))
        groups=[c for c in rows if c.get("entry_kind")=="series"]
        self.assertEqual({str(c["number"]) for c in groups},{"24","25","26"})
        self.assertTrue(all(c["series"]=="arkas" and c["subseries"]["items"] for c in groups))
        for c in groups:
            for edition in c["subseries"]["items"]:
                self.assertTrue(edition["source"].startswith("https://www.patakis.gr/books/"))
                self.assertNotIn("owned",edition)
        self.assertEqual(self.client.post("/api/museum",json={}).status_code,405)
    def test_edition_archive(self):
        from unittest.mock import patch
        from world_archive import edition_transform
        row=edition_transform({"key":"/books/OL123M","title":"Collected edition","isbn_13":["9781779512031"],"covers":[-1,12],"publishers":["DC Comics"],"languages":[{"key":"/languages/eng"}],"publish_date":"2021"})
        self.assertEqual(row["isbn"],["9781779512031"])
        self.assertEqual(row["languages"],["eng"])
        self.assertEqual(row["source"],"https://openlibrary.org/books/OL123M")
        self.assertIn("/12-M.jpg",row["image"])
        self.assertEqual(row["cover_images"],[row["image"]])
        self.assertEqual(self.client.get("/static/collector-research.js").status_code,200)
        self.assertIsNone(edition_transform({"key":"/works/OL123W"}))
        self.assertEqual(self.client.get("/api/world-archive/editions/invalid").status_code,400)
        self.assertEqual(self.client.get("/api/world-archive/editions/OL123W?page=0").status_code,400)
        with patch("world_archive.query_editions",return_value={"total":1,"results":[row],"page":1,"limit":24}):
            self.assertEqual(self.client.get("/api/world-archive/editions/OL123W").get_json()["results"][0]["id"],"/books/OL123M")
    def test_legends(self):
        r=self.client.get("/museum/legends")
        self.assertEqual(r.status_code,200)
        self.assertIn(b"legend-timeline",r.data)
        self.assertIn(b"legends.js",r.data)
        rows=self.client.get("/api/legends").get_json()
        self.assertGreaterEqual(len(rows),45)
        self.assertIn(b"legend-decade",r.data)
        self.assertIn(b"legend-more",r.data)
        self.assertIn(b"legend-random",r.data)
        self.assertIn(b"legend-favorites",r.data)
        self.assertIn(b"legend-compare-dialog",r.data)
        self.assertIn("Disney Classics",{row["era"] for row in rows})
        self.assertIn("Bronze Age",{r["era"] for r in rows})
        self.assertIn(b"legend-milestones",r.data)
        self.assertEqual(len({r["id"] for r in rows}),len(rows))
        self.assertTrue(all(r["source"].startswith("https://") and r["source_name"] for r in rows))
        self.assertTrue({"North America","Europe","Asia","Greece","South America"} <= {r["region"] for r in rows})
        self.assertEqual(min(r["year"] for r in rows),1895)
        self.assertTrue({"book","issue","serialization"} <= {r["kind"] for r in rows})
        self.assertIn(b"legend-region",r.data)
        self.assertIn("serialization",{r["kind"] for r in rows})
        self.assertEqual(self.client.post("/api/legends",json={}).status_code,405)
    def test_world_archive_finds_greek_names_under_latin_titles(self):
        from world_archive import search_text
        self.assertEqual(search_text("Αστερίξ",""),"(Αστερίξ) OR (Asterix)")
        self.assertEqual(search_text("ΜΙΚΡΟΣ ΗΡΩΣ","gre"),"(ΜΙΚΡΟΣ ΗΡΩΣ) OR (O mikros ēros)")
        self.assertEqual(search_text("Batman",""),"Batman")
        for text in ("Ελληνικά κόμικς","Greek comics","κόμικς"):
            self.assertEqual(search_text(text,"gre"),"")
        self.assertEqual(search_text("κόμικς",""),"comics")

    def test_world_archive(self):
        from unittest.mock import patch
        from world_archive import transform
        self.assertEqual(self.client.get("/museum/world-archive").status_code,200)
        self.assertEqual(self.client.get("/api/world-archive?q=x").status_code,400)
        row=transform({"key":"/works/OL123W","title":"Test","cover_i":123})
        self.assertEqual(row["source"],"https://openlibrary.org/works/OL123W")
        self.assertIsNone(transform({"key":"https://example.com","title":"X"}))
        with patch("world_archive.query_archive",return_value={"total":1,"results":[row],"page":1,"limit":24}):
            self.assertEqual(self.client.get("/api/world-archive?q=Batman").get_json()["total"],1)
    def test_asia_archive(self):
        from unittest.mock import patch
        from world_archive import asia_transform
        self.assertEqual(self.client.get("/api/asia-archive?type=novel").status_code,400)
        row=asia_transform({"mal_id":123,"type":"Manga","title":"Test","published":{}})
        self.assertEqual(row["source"],"https://myanimelist.net/manga/123")
        self.assertIsNone(asia_transform({"mal_id":123,"type":"Manga","explicit_genres":[{}]}))
        with patch("world_archive.query_asia",return_value={"total":1,"results":[row],"page":1,"limit":24}):
            self.assertEqual(self.client.get("/api/asia-archive?type=manga").get_json()["total"],1)
        self.assertIn(b"comic-atlas",self.client.get("/museum/world-archive").data)
    def test_archive_last_known_good(self):
        from unittest.mock import patch
        from collections import OrderedDict
        import requests
        from world_archive import resilient_lookup
        args=("Batman","eng",1)
        payload={"total":1,"results":[{"id":"test"}]}
        with patch("world_archive.LAST_GOOD",OrderedDict()):
            fresh=resilient_lookup("books",args,lambda *a:payload)
            self.assertFalse(fresh["stale"])
            def unavailable(*a):
                raise requests.ConnectionError("offline")
            cached=resilient_lookup("books",args,unavailable)
            self.assertTrue(cached["stale"])
            self.assertEqual(cached["results"],payload["results"])
            with self.assertRaises(requests.ConnectionError):
                resilient_lookup("books",("other","eng",1),unavailable)
    def test_catalogue_feedback(self):
        from unittest.mock import patch
        from catalog_feedback import validate_report
        report={"title":"Test","kind":"cover","details":"Incorrect cover shown","source":"https://example.org/edition"}
        self.assertIsNotNone(validate_report(report))
        self.assertIsNone(validate_report(dict(report,source="javascript:alert(1)")))
        self.assertIsNone(validate_report(dict(report,details="short")))
        with patch.dict("os.environ",{"COMIC_DATABASE_URL":""}):
            self.assertEqual(self.client.get("/report?title=Test").status_code,200)
            self.assertEqual(self.client.post("/api/catalog-feedback",json=report).status_code,503)
        self.assertEqual(self.client.get("/api/catalog-feedback/review").status_code,403)
    def test_global_database_public_scope(self):
        from unittest.mock import patch
        from global_database import public_rows, cache_key, database_status
        rows=public_rows([{"series":"asterix","title":"Test","number":1,"owned":True,"notes":"private"}])
        self.assertEqual(rows,[{"series":"asterix","title":"Test","number":1}])
        self.assertNotEqual(cache_key("books",("x","eng",1)),cache_key("books",("x","eng",2)))
        self.assertNotEqual(cache_key("books",("x","eng",1)),cache_key("asia",("x","eng",1)))
        with patch.dict("os.environ",{"COMIC_DATABASE_URL":""}):
            self.assertEqual(database_status(),{"configured":False,"connected":False})
    def test_reject_generic_cover_source(self):
        from cover_quality import BAD_SOURCE
        for url in ("https://example.com/assets/images/placeholders/blank_page_cover.jpg",
                    "https://example.com/blank-cover.jpg",
                    "https://example.com/no-image.png"):
            self.assertIsNotNone(BAD_SOURCE.search(url))
        self.assertIsNone(BAD_SOURCE.search("https://example.com/books/9789603212386.jpg"))
    def test_key(self):
        self.assertEqual(key("001"),"1")
        self.assertEqual(key("special"),"SPECIAL")

class OwnCopiesTests(unittest.TestCase):
    """Pages must work without files from other hosts."""
    def test_3d_library_is_served_here(self):
        client=app.test_client()
        source=client.get("/static/museum-3d.mjs").get_data(as_text=True)
        path=re.search(r'import\("\./([^"]+)"\)',source)[1]
        for name in (path,path.replace("three.module","three.core")):
            r=client.get("/static/"+name);self.assertEqual(r.status_code,200,name);self.assertIn("javascript",r.mimetype)
        self.assertIn(b"MIT License",client.get("/static/"+path.rsplit("/",1)[0]+"/LICENSE").data)
    def test_no_outside_scripts_styles_or_images(self):
        root=Path(app.root_path)
        for f in [*root.glob("templates/*.html"),*root.glob("static/*.css"),*root.glob("static/*.js"),*root.glob("static/*.mjs")]:
            text=f.read_text(encoding="utf-8")
            self.assertNotRegex(text,r'<(?:script|img|iframe|source)\b[^>]*\bsrc=["\']https?://',f.name)
            self.assertNotRegex(text,r'<link\b[^>]*rel=["\'](?:stylesheet|preload|modulepreload)["\'][^>]*href=["\']https?://',f.name)
            self.assertNotRegex(text,r'url\(["\']?https?://|@import\s+["\']https?://|(?:import|from)\s*\(?["\']https?://',f.name)
    def test_every_catalogue_cover_is_local(self):
        with app.test_request_context():comics=get_all_comics()
        for c in (c for c in comics if c["image"]):
            self.assertTrue(c["image"].startswith("/static/covers/"),c["title"])
            self.assertTrue((Path(app.root_path)/unquote(c["image"].split("?")[0]).lstrip("/")).is_file(),c["title"])

class CollectedEditionsTests(unittest.TestCase):
    def setUp(self):
        from edition_dossiers import read_json
        self.client=app.test_client();self.rows=read_json("collected_editions.json")
    def test_first_entries_keep_their_numbers(self):
        from marvel_data import MARVEL_COMICS
        from dc_comics_data import DC_COMICS
        with app.test_request_context():
            for slug,first in (("marvel",MARVEL_COMICS),("dc-comics",DC_COMICS)):
                shown=get_comics(slug)
                self.assertEqual([(c["number"],c["title"],c["owned"]) for c in shown[:len(first)]],[(c["number"],c["title"],c["owned"]) for c in first])
                self.assertEqual([c["number"] for c in shown],list(range(1,len(shown)+1)))
                self.assertFalse(any(c["owned"] for c in shown[len(first):]))
    def test_new_entries_are_complete_and_unique(self):
        isbns=[c["isbn"] for c in self.rows if "isbn" in c]
        self.assertEqual(len(isbns),len(set(isbns)))
        for isbn in isbns:
            self.assertRegex(isbn,r"^97[89]\d{10}$")
            self.assertEqual(sum(int(d)*(3 if i%2 else 1) for i,d in enumerate(isbn))%10,0,isbn)
        self.assertEqual(len({(c["series"],c["title"],c["language"]) for c in self.rows}),len(self.rows))
        for c in self.rows:
            self.assertTrue(c["source"].startswith("https://"));self.assertIn(c["language"],("Ελληνικά","Αγγλικά"))
            if c["language"]=="Αγγλικά":self.assertTrue(c.get("isbn") and c.get("publisher"),c["title"])
    def test_first_entries_show_only_a_confirmed_edition(self):
        with app.test_request_context():
            shown={(s,c["number"]):(c.get("language"),c.get("publisher")) for s,n in (("marvel",14),("dc-comics",16)) for c in get_comics(s)[:n]}
        self.assertEqual({k for k,v in shown.items() if v[0]},{("marvel",2),("marvel",3),("marvel",5),("marvel",12),("dc-comics",4),("dc-comics",5),("dc-comics",6),("dc-comics",11),("dc-comics",15)})
        self.assertEqual(shown["marvel",12],("Ελληνικά","Οξύ"));self.assertEqual(shown["dc-comics",4],("Ελληνικά",None))
        self.assertEqual(shown["marvel",6],(None,None))
    def test_filters_follow_the_page_language(self):
        page=self.client.get("/category/marvel?lang=en").get_data(as_text=True)
        self.assertIn('<option value="Αγγλικά">English</option>',page);self.assertIn('id="vault-publisher"',page)
        self.assertIn('<option value="Αγγλικά">Αγγλικά</option>',self.client.get("/category/dc-comics?lang=el").get_data(as_text=True))
        self.assertNotIn('id="vault-language"',self.client.get("/category/arkas").get_data(as_text=True))
    def test_search_data_has_the_edition(self):
        found=next(c for c in self.client.get("/api/catalog?lang=en").get_json() if c.get("isbn")=="9789606230608")
        self.assertEqual((found["title"],found["publisher"],found["year"],found["language"]),("Joker","Anubis",2018,"Greek"))

class NewsstandTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
        with app.test_request_context():self.rows=get_comics("greek-newsstand")
    def test_ownership_keys_are_stable_and_can_sync(self):
        from cloud_sync import KEY
        from newsstand import FILE
        runs=json.loads(FILE.read_text(encoding="utf-8"))
        # A run id is part of stored ownership keys: append runs, never change these.
        self.assertEqual({r["id"]:(r["name"],r["publisher"]) for r in runs if r["id"] in (1,10,22,35)},
            {1:("Σούπερμαν","Anglo-Hellenic Agency"),10:("Flash","Modern Times"),22:("Ultimate X-Men","Anubis"),35:("Έξτρα Σουπερήρωες","Μαμούθ Κόμιξ")})
        numbers=[c["number"] for c in self.rows]
        self.assertEqual(numbers,sorted(set(numbers)));self.assertEqual(len({r["id"] for r in runs}),len(runs))
        for run in runs:
            self.assertTrue(all(0<int(n)<1000 for n in run["issues"]));self.assertTrue(run["source"].startswith("https://"))
        for c in self.rows:
            self.assertRegex(f"greek-newsstand-{c['number']}",KEY);self.assertFalse(c["owned"]);self.assertEqual(c["number"]%1000,c["issue"])
    def test_every_issue_names_its_title_and_can_be_found(self):
        self.assertEqual(len({(c["run"],c["issue"]) for c in self.rows}),len(self.rows))
        found=next(c for c in self.client.get("/api/catalog?lang=el").get_json() if c["series"]=="greek-newsstand" and c["number"]==10003)
        self.assertEqual((found["title"],found["issue"],found["publisher"]),("Flash #3: Στο Άντρο Του Υπόκοσμου",3,"Modern Times"))
    def test_pages_group_the_issues_by_title(self):
        page=self.client.get("/category/greek-newsstand?lang=en").get_data(as_text=True)
        self.assertIn("Greek newsstand issues",page);self.assertIn('id="vault-run"',page);self.assertIn('data-run="Flash (Modern Times, 1996)"',page)
        self.assertNotIn('id="vault-run"',self.client.get("/category/marvel").get_data(as_text=True))
        missing=self.client.get("/missing").get_data(as_text=True)
        self.assertNotIn("greek-newsstand-10003",missing)  # The cards are loaded on demand.
        cards=self.client.get("/missing?cards=greek-newsstand").get_data(as_text=True)
        self.assertEqual(cards.count('class="comic-card"'),len(self.rows));self.assertIn("missing-greek-newsstand-10003",cards)
        self.assertEqual(missing.count('<details class="hunt-run"'),len({c["run"] for c in self.rows}));self.assertEqual(missing.count("<details"),missing.count("</details>"))
        self.assertEqual(self.client.get("/museum/greek-newsstand").status_code,200)

if __name__=="__main__":
    unittest.main()
