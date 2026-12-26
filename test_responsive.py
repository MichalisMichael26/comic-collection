import re
from playwright.sync_api import sync_playwright
from app import app
from threading import Thread
from werkzeug.serving import make_server

def run():
    server=make_server("127.0.0.1",8765,app)
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            errors=[]
            for w,h in [(320,640),(360,800),(390,844),(768,1024),(820,1180),(1024,768),(844,390),(1440,900)]:
                page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1,has_touch=w<=1100)
                expected_nav=["home","explore","collections","catalog","archive","legends","museum","lab","report","vault"]
                for path in ["/vault","/category/arkas","/missing","/rare","/cover-quality"]:
                    page.goto("http://127.0.0.1:8765"+path,wait_until="domcontentloaded")
                    page.wait_for_timeout(250)
                    assert page.locator(".cv-main-nav a").evaluate_all("(a)=>a.map(x=>x.dataset.cvNav)")==expected_nav
                    layout=page.evaluate("""() => ({vw:innerWidth, width:document.documentElement.scrollWidth, header:document.querySelector('.vault-top').getBoundingClientRect().right})""")
                    if layout["width"]>w+2 or layout["header"]>w+2:errors.append(f"{w}x{h} {path}: {layout}")
                    if w<=1100:
                        page.locator("#vault-menu-toggle").click()
                        assert page.locator("#vault-menu-toggle").get_attribute("aria-expanded")=="true"
                        page.locator("#vault-mobile-close").click()
                        assert page.locator("#vault-menu-toggle").get_attribute("aria-expanded")=="false"
                    page.locator("#vault-search-button").click()
                    assert page.locator("#vault-search").evaluate("(d)=>d.open")
                    page.locator("#vault-search-close").click()
                    if path not in ("/vault","/rare"):  # These two have no filter toolbar.
                        gap=page.evaluate("""() => {const t=document.querySelector('.vault-toolbar');let n=t.nextElementSibling;while(n&&!n.getBoundingClientRect().height)n=n.nextElementSibling;return n.getBoundingClientRect().top-t.getBoundingClientRect().bottom}""")
                        if gap<0:errors.append(f"{w}x{h} {path}: filters cover the content by {-gap}px")
                        filters=page.locator(".vault-filters-toggle")
                        assert filters.is_visible()==(w<=600)
                        if w<=600:
                            assert page.locator(".vault-toolbar select:visible").count()==0
                            filters.click()
                            assert filters.get_attribute("aria-expanded")=="true"
                            assert page.locator(".vault-toolbar select:visible").count()>0
                    if path=="/cover-quality":
                        page.locator("#quality-status").select_option("representative")
                        assert page.locator(".quality-card:visible").count()==3
                        page.locator("#quality-reset").click()
                # Three comparable sales give a likely value, which the vault then totals.
                page.goto("http://127.0.0.1:8765/category/asterix",wait_until="domcontentloaded")
                page.locator(".collector-detail").first.click()
                page.locator(".collector-research > summary").click()
                for price in ("12","20","15"):
                    page.locator('.collector-evidence-form input[type="date"]').fill("2026-01-05")
                    page.locator('.collector-evidence-form input[type="number"]').fill(price)
                    page.locator('.collector-evidence-form input[type="text"]').first.fill("VF")
                    page.locator('.collector-evidence-form input[type="url"]').fill("https://example.com/"+price)
                    page.locator(".collector-evidence-form button").click()
                    known=page.locator(".collector-value-known").count()
                    assert known==(1 if price=="15" else 0)
                assert "€12.00 – €20.00 · 3 sales · latest 01/2026" in page.locator(".collector-value-known").inner_text()
                page.locator(".collector-form label",has_text="Rare").locator("input[type=checkbox]").check()
                page.locator('select[name="rareReason"]').select_option("first")
                if page.locator(".collector-dialog").evaluate("(d)=>d.scrollWidth-d.clientWidth")>2:errors.append(f"{w}x{h} sales overflow")
                page.locator('select[name="saleGroup"]').select_option(index=1)
                page.locator(".collector-form button").click()
                page.evaluate("""()=>{const d=ComicStore.load(),k=Object.keys(d).find(k=>d[k].saleGroup);d[k].owned=true;ComicStore.save(d)}""")
                page.goto("http://127.0.0.1:8765/vault",wait_until="domcontentloaded")
                # The sales are part of the comic's record, so sync and backup include them.
                assert page.evaluate("Object.values(ComicStore.backupData().collection).filter(v=>v.sales).map(v=>v.sales.length)")==[3]
                page.locator(".collector-achievements").wait_for()
                page.locator('[data-collector-tab="reading"]').click()
                page.locator("#collector-content .collector-value-known").wait_for()
                assert "€12.00 – €20.00 (1 / " in page.locator("#collector-content .collector-value-known").inner_text()
                page.goto("http://127.0.0.1:8765/rare",wait_until="domcontentloaded")
                page.locator(".rare-card").wait_for()
                assert "First edition" in page.locator(".rare-card").inner_text()
                page.locator('[data-rare-mode="hunt"]').click()
                assert page.locator(".rare-card").count()==0
                page.locator('[data-rare-mode="owned"]').click()
                page.locator(".rare-card .collector-detail").click()
                page.locator(".collector-form label",has_text="Rare").locator("input[type=checkbox]").uncheck()
                page.locator(".collector-form button").click()
                assert page.locator(".rare-card").count()==0
                page.evaluate("localStorage.clear()")
                page.goto("http://127.0.0.1:8765/",wait_until="domcontentloaded")
                assert page.locator("body.cv-editorial").count()==1
                assert page.locator(".cv-main-nav a").evaluate_all("(a)=>a.map(x=>x.dataset.cvNav)")==expected_nav
                assert page.locator('[data-cv-nav="home"]').get_attribute("aria-current")=="page"
                assert page.locator("#tour-stage").count()==0
                assert page.locator("#cv-lobby-scene").count()==0
                assert page.locator("html").get_attribute("lang")=="en"
                assert page.locator("#ce-query").get_attribute("placeholder")=="Search comics, titles or series…"
                assert page.locator("#ce-feature-image").evaluate("(e)=>e.getBoundingClientRect().bottom <= document.querySelector(\".ce-feature-caption\").getBoundingClientRect().top")
                original=page.locator("#ce-feature-title").inner_text()
                page.locator("#ce-next").click()
                assert page.locator("#ce-feature-title").inner_text()!=original
                page.locator("#ce-feature-open").click()
                assert page.locator("#ce-exhibit").evaluate("(d)=>d.open")
                page.locator("#ce-close").click()
                assert page.locator("#ce-feature-image").evaluate("(e)=>e.getBoundingClientRect().bottom <= document.querySelector(\".ce-feature-caption\").getBoundingClientRect().top")
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} editorial overflow")
                page.locator("#ce-query").fill("Asterix")
                page.locator(".ce-search button").click()
                page.locator("#cw-catalog").wait_for(state="visible")
                assert page.locator("#home-filter").input_value()=="Asterix"
                assert page.locator(".cv-main-nav a").evaluate_all("(a)=>a.map(x=>x.dataset.cvNav)")==expected_nav
                assert page.locator('[data-cv-nav="catalog"]').get_attribute("aria-current")=="page"
                page.goto("http://127.0.0.1:8765/research#catalog",wait_until="domcontentloaded")
                page.locator("#home-quality").wait_for(state="attached")
                page.locator("#home-quality").select_option("representative")
                assert page.locator("#home-results .museum-card").count()==3
                page.locator("#home-quality").select_option("")
                page.goto("http://127.0.0.1:8765/research",wait_until="domcontentloaded")
                assert page.locator("#comic-home").count()==1
                assert page.locator("#cv-lobby-scene").is_visible()
                assert page.locator(".cv-main-nav").is_visible()
                assert not page.locator("#cv-research").evaluate("(d)=>d.open")
                assert page.locator(".cv-wing:visible .cv-door").count()==3
                page.locator("#cv-look-right").click()
                assert page.locator("#cv-wing-status").inner_text()=="02 / 03"
                assert page.locator(".cv-wing:visible .cv-door",has_text="Manga Universe").is_visible()
                page.locator("#cv-look-right").click()
                assert page.locator(".cv-wing:visible .cv-door",has_text="Collector Studio").is_visible()
                page.locator("#cv-look-left").click()
                page.locator("#cv-look-left").click()
                assert page.locator("#cv-wing-status").inner_text()=="01 / 03"
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} spatial lobby overflow")
                page.locator("#cv-research-link").click()
                assert page.locator("#cv-research").evaluate("(d)=>d.open")
                assert page.locator(".cw-registry-card").count()>=40
                page.locator("#cw-registry-missing").click()
                assert page.locator("#home-missing-only").get_attribute("aria-pressed")=="true"
                assert page.locator("#home-results .cw-cover-placeholder").count()==2
                # Newsstand issues have no covers yet: listed only when their series is chosen.
                page.locator("#home-series").select_option("greek-newsstand")
                assert page.locator("#home-results .cw-cover-placeholder").count()==24
                page.locator("#home-series").select_option("")
                assert not page.locator("#home-empty").is_visible()
                page.locator('.cv-main-nav a[href="/research"]').click()
                page.locator("#cw-home-panel").wait_for(state="visible")
                if not page.locator("#cv-research").evaluate("(d)=>d.open"):
                    page.locator("#cv-research-link").click()
                assert page.locator('link[href*="comic-geek.css"]').count()==1
                assert page.locator(".cw-ink-panel img").count()==6
                assert page.locator(".cw-showcase-label").is_visible()
                assert page.locator('link[href*="comic-identity.css"]').count()==1
                assert page.locator("#tour-stage").count()==0
                assert page.locator("#cw-book-thumbnails button").count()>=5
                assert "Αστερίξ" not in page.locator("#cw-book-series").inner_text()
                assert page.locator(".cu-portal").count()==6
                assert page.locator("#cu-quick-worlds button").count()==6
                assert page.locator(".cu-portal .cu-illustration svg").count()==6
                page.locator('.cu-portal[data-universe="dc"]').click()
                page.locator("#cu-world").wait_for(state="visible")
                assert page.locator("#cu-world-title").inner_text()=="DC Universe"
                assert page.locator(".cu-world-card").count()>0
                page.locator('.cv-main-nav a[href="/research"]').click()
                page.locator("#cw-home-panel").wait_for(state="visible")
                if not page.locator("#cv-research").evaluate("(d)=>d.open"):
                    page.locator("#cv-research-link").click()
                page.route("**/api/asia-archive?*",lambda route:route.fulfill(json={"total":1,"limit":24,"has_next":False,"source":"MyAnimeList via Jikan","results":[{"id":123,"title":"Test Manhwa","type":"Manhwa","authors":["Creator"],"image":"","source":"https://myanimelist.net/manga/123"}]}))
                page.locator(".cw-registry-card",has_text="Manhwa").first.click()
                page.locator("#cu-world").wait_for(state="visible")
                page.locator(".cu-world-card").first.wait_for(state="visible")
                assert page.locator("#cu-search-form").is_visible()
                assert page.locator(".cu-world-card .cw-cover-placeholder").count()==1
                page.locator("#cu-search-input").fill("Test")
                with page.expect_request(lambda r:"/api/asia-archive?" in r.url and "type=manhwa" in r.url and "q=Test" in r.url):
                    page.locator('#cu-search-form button[type="submit"]').click()
                page.locator(".cu-world-card").first.wait_for(state="visible")
                page.locator(".cu-world-card").first.click()
                assert page.locator("#cu-external").evaluate("(d)=>d.open")
                page.locator("#cu-external-close").click()
                page.unroute("**/api/asia-archive?*")
                page.locator('.cv-main-nav a[href="/research"]').click()
                page.locator("#cw-home-panel").wait_for(state="visible")
                if not page.locator("#cv-research").evaluate("(d)=>d.open"):
                    page.locator("#cv-research-link").click()
                page.locator('.cl-invitation a[href="#lab"]').click()
                page.locator("#cw-lab").wait_for(state="visible")
                assert page.locator(".cl-shelf-book").count()==12
                page.locator(".cl-pick").nth(0).click()
                page.locator(".cl-pick").nth(1).click()
                page.locator('[data-cl-tab="compare"]').click()
                assert page.locator(".cl-comparison-art").count()==2
                page.locator('[data-cl-tab="quiz"]').click()
                page.locator("#cl-quiz-start").click()
                assert page.locator(".cl-answer").count()>=2
                page.locator(".cl-answer").first.click()
                assert page.locator("#cl-quiz-next").is_visible()
                page.locator("#cl-quiz-next").click()
                assert "2 /" in page.locator("#cl-quiz-step").inner_text()
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} lab overflow")
                page.locator('.cv-main-nav a[href="/research"]').click()
                page.locator("#cw-home-panel").wait_for(state="visible")
                if not page.locator("#cv-research").evaluate("(d)=>d.open"):
                    page.locator("#cv-research-link").click()
                assert page.locator(".cw-royal-tile").count()==4
                assert page.locator("#cw-hero-fan button").count()==4
                assert page.locator("#cw-royal-covers button").count()==6
                original_bg=page.locator(".cw-hero").evaluate("(e)=>getComputedStyle(e).backgroundImage")
                page.locator("#cw-book-next").click()
                assert page.locator(".cw-hero").evaluate("(e)=>getComputedStyle(e).backgroundImage")==original_bg
                assert page.locator("#cw-book-title").inner_text()
                page.locator("#cw-book-flip").click()
                assert "rotateY(156deg)" in page.locator("#cw-book").get_attribute("style")
                page.locator("#cw-book-open").click()
                assert page.locator("#home-exhibit").evaluate("(d)=>d.open")
                page.locator("#home-close").click()
                page.locator("#home-feature-open").click()
                assert page.locator("#home-exhibit").evaluate("(d)=>d.open")
                page.locator("#home-zoom-in").click()
                assert page.locator("#home-zoom-value").inner_text()=="125%"
                page.locator("#home-zoom-reset").click()
                page.locator("#home-close").click()
                page.locator("#cw-feature-next").click()
                assert page.locator("#cw-feature-dots button[aria-pressed=true]").count()==1
                page.locator('.cw-royal-featured a[href="#catalog"]').click()
                page.locator("#cw-catalog").wait_for(state="visible")
                assert page.locator("#cw-catalog").is_visible()
                assert not page.locator("#cw-home-panel").is_visible()
                assert page.locator('.cv-main-nav a[aria-current="page"]').count()==1
                page.locator('.cv-main-nav a[href="/research"]').click()
                page.locator("#cw-home-panel").wait_for(state="visible")
                if not page.locator("#cv-research").evaluate("(d)=>d.open"):
                    page.locator("#cv-research-link").click()
                assert page.locator("#cw-home-panel").is_visible()
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} home overflow")
                page.goto("http://127.0.0.1:8765/museum?immersive=1&classic=1",wait_until="domcontentloaded")
                page.wait_for_selector(".tour-portal")
                assert page.locator("body.cv-immersive").count()==1
                assert page.locator(".cv-main-nav").is_visible()
                assert page.locator("#tour-stage").evaluate("(e)=>Math.abs(e.getBoundingClientRect().bottom-innerHeight)<3 && Math.abs(e.getBoundingClientRect().top-document.querySelector(\"#cv-global-header\").getBoundingClientRect().bottom)<3"), page.locator("#tour-stage").evaluate("(e)=>({stage:e.getBoundingClientRect().toJSON(),header:document.querySelector(\"#cv-global-header\").getBoundingClientRect().toJSON(),vh:innerHeight})")
                page.evaluate("window.__sameScene=document.querySelector('#tour-stage')")
                page.route("**/api/world-archive?*",lambda route:route.fulfill(json={"total":1,"limit":24,"results":[{"id":"/works/OL1W","title":"Test Comic","authors":["Creator"],"image":"","source":"https://openlibrary.org/works/OL1W"}]}))
                page.locator(".tour-portal",has_text="Marvel Universe").click()
                assert page.locator("#tour-title").inner_text()=="Marvel Universe"
                page.locator(".tour-frame").first.click()
                assert page.locator("#museum-exhibit").evaluate("(d)=>d.open")
                page.locator(".cv-exhibit-actions button").click()
                assert page.locator(".cv-exhibit-actions button").get_attribute("aria-pressed")=="true"
                page.locator("#museum-close").click()
                page.locator("#tour-home-hud").click()
                page.locator(".tour-portal",has_text="Hall of Legends").click()
                assert page.locator("#tour-title").inner_text()=="Hall of Legends"
                page.locator("#tour-room-console").click()
                assert page.locator("#cv-terminal-title").inner_text()=="Hall of Legends"
                page.locator("#cv-terminal-close").click()
                page.locator("#tour-research-hud").click()
                assert page.locator("#museum-research-desk").evaluate("(d)=>d.open")
                page.locator('#museum-research-desk [data-cv-panel="archive"]').click()
                assert page.locator("#cv-terminal-title").inner_text()=="World Archive"
                page.locator("#cv-terminal-query").fill("Test Comic")
                page.locator('#cv-terminal-search button[type="submit"]').click()
                page.locator(".cv-terminal-card").first.wait_for(state="visible")
                page.locator(".cv-terminal-card").first.click()
                assert page.locator("#museum-exhibit-title").inner_text()=="Test Comic"
                page.locator("#museum-close").click()
                assert page.evaluate("window.__sameScene===document.querySelector('#tour-stage')")
                assert page.evaluate("location.pathname")=="/museum"
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} immersive overflow")
                page.unroute("**/api/world-archive?*")
                page.goto("http://127.0.0.1:8765/museum?classic=1",wait_until="domcontentloaded")
                page.wait_for_timeout(200)
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} museum overflow")
                page.route("**/api/world-archive?*",lambda route:route.fulfill(json={"total":0,"limit":24,"results":[]}))
                page.locator("#tour-directory button",has_text="European Comics").click()
                assert "European Comics" in page.locator("#tour-title").inner_text()
                page.locator(".tour-frame").first.click()
                assert page.locator("#museum-exhibit").evaluate("(d)=>d.open")
                page.locator("#museum-close").click()
                page.locator("#tour-next").click()
                assert "2 /" in page.locator("#tour-progress").inner_text()
                page.locator("#tour-lobby").click()
                assert page.locator(".tour-portal").count()==4
                page.locator("#tour-terminal").click()
                assert page.locator("#museum-kiosk").evaluate("(d)=>d.open")
                page.locator("[data-kiosk-room=\"8\"]").click()
                assert "Hall of Legends" in page.locator("#tour-title").inner_text()
                page.locator(".tour-frame").first.click()
                assert "Yellow Kid" in page.locator("#museum-exhibit-title").inner_text()
                page.locator("#museum-close").click()
                page.locator("#tour-lobby").click()
                page.locator("#tour-directory button",has_text="Marvel Universe").click()
                assert page.locator("#tour-title").inner_text()=="Marvel Universe"
                page.locator("#tour-directory button",has_text="DC Universe").click()
                assert page.locator("#tour-title").inner_text()=="DC Universe"
                page.unroute("**/api/world-archive?*")
                page.locator('[data-world="asterix"]').click()
                assert page.locator("#museum-series").input_value()=="asterix"
                page.locator(".museum-card").first.click()
                assert page.locator("#museum-exhibit").evaluate("(d)=>d.open")
                page.locator("#museum-close").click()
                page.goto("http://127.0.0.1:8765/museum/world-archive",wait_until="domcontentloaded")
                page.wait_for_selector(".atlas-country-shape")
                assert page.locator(".atlas-country-shape").count()>150
                page.locator("#atlas-zoom-in").click()
                assert page.locator("#atlas-scale").inner_text()!="100%"
                page.locator("#atlas-home").click()
                assert page.locator("#atlas-scale").inner_text()=="100%"
                page.locator("#atlas-country").select_option("JPN")
                assert "Manga" in page.locator("#atlas-title").inner_text()
                page.route("**/api/asia-archive?*",lambda route:route.fulfill(json={"total":1,"limit":24,"has_next":False,"results":[{"title":"Test Manga","authors":["Creator"],"type":"Manga","source":"https://myanimelist.net/manga/1","image":"","volumes":3}]}))
                page.locator("#atlas-explore").click()
                page.locator(".archive-result").first.click()
                assert page.locator("#archive-exhibit").evaluate("(d)=>d.open")
                assert page.locator("#archive-exhibit-title").inner_text()=="Test Manga"
                page.locator("#archive-close").click()
                page.route("**/api/gcd-archive?*",lambda route:route.fulfill(json={"resource":"series","total":1,"page":1,"page_size":20,"has_next":False,"results":[{"id":61067,"resource":"series","title":"Batman","year":"2011","facts":[{"label":"Publisher","value":"DC Comics"}],"source":"https://www.comics.org/series/61067/","cover_available":False}],"source":"Grand Comics Database","license":"CC BY-SA 4.0","stale":False}))
                page.route("**/api/gcd-archive/series/61067",lambda route:route.fulfill(json={"result":{"id":61067,"title":"Batman","facts":[{"label":"Publisher","value":"DC Comics"}],"source":"https://www.comics.org/series/61067/"},"stale":False}))
                page.route("**/api/gcd-archive/series/61067/issues*",lambda route:route.fulfill(json={"total":1,"page":1,"page_size":20,"has_next":False,"results":[{"id":878149,"title":"Issue 1","facts":[{"label":"Key date","value":"2011-11"}],"source":"https://www.comics.org/issue/878149/","cover_available":True}],"stale":False}))
                page.route("**/api/gcd-archive/issues/878149",lambda route:route.fulfill(json={"result":{"id":878149,"title":"Issue 1","facts":[{"label":"Key date","value":"2011-11"}],"source":"https://www.comics.org/issue/878149/","cover_available":True},"stories":[{"id":999,"title":"Batman story","facts":[{"label":"Story type","value":"Story"}],"source":"https://www.comics.org/story/999/"}],"stale":False}))
                page.locator("#gcd-query").fill("Batman")
                with page.expect_request(lambda r:"/api/gcd-archive?" in r.url and "resource=series" in r.url and "q=Batman" in r.url):
                    page.locator("#gcd-submit").click()
                page.locator(".gcd-result-card").first.wait_for()
                page.locator(".gcd-result-card").first.click()
                page.locator("#gcd-exhibit").wait_for(state="visible")
                assert page.locator("#gcd-exhibit").evaluate("(d)=>d.open")
                page.locator(".gcd-issue-row button").first.wait_for()
                page.locator(".gcd-issue-row button").first.click()
                page.locator("#gcd-issue-detail .gcd-story-card").wait_for()
                assert page.locator("#gcd-issue-detail .gcd-story-card").count()==1
                assert page.locator("#gcd-exhibit-content img[src*='comics.org']").count()==0
                page.locator("#gcd-exhibit-close").click()
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} archive overflow")
                page.close()
            browser.close()
            if errors:raise AssertionError("\n".join(errors))
    finally:server.shutdown()
if __name__=="__main__":run()
