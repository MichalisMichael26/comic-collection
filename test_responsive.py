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
                for path in ["/","/category/arkas","/missing","/cover-quality"]:
                    page.goto("http://127.0.0.1:8765"+path,wait_until="domcontentloaded")
                    page.wait_for_timeout(250)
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
                page.goto("http://127.0.0.1:8765/museum",wait_until="domcontentloaded")
                page.wait_for_timeout(200)
                if page.evaluate("document.documentElement.scrollWidth")>w+2:errors.append(f"{w}x{h} museum overflow")
                page.locator('[data-world="asterix"]').click()
                assert page.locator("#museum-series").input_value()=="asterix"
                page.locator(".museum-card").first.click()
                assert page.locator("#museum-exhibit").evaluate("(d)=>d.open")
                page.locator("#museum-close").click()
                page.close()
            browser.close()
            if errors:raise AssertionError("\n".join(errors))
    finally:server.shutdown()
if __name__=="__main__":run()
