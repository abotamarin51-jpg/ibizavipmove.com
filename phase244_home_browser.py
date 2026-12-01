"""Read-only local browser gate for the two localized homes; no external sends."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import shutil
from playwright.sync_api import sync_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def main():
    chrome = next((shutil.which(n) for n in ("google-chrome","google-chrome-stable","chromium","chromium-browser") if shutil.which(n)), None)
    assert chrome, "Chromium missing"
    server = ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(Path("_site").resolve())))
    Thread(target=server.serve_forever,daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome,headless=True)
            for width,height in ((390,844),(1366,768)):
                context = browser.new_context(viewport={"width":width,"height":height},service_workers="block")
                context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
                page = context.new_page()
                failures = []
                page.on("response", lambda r: failures.append(r.url) if r.url.startswith(origin+"/") and r.status>=400 else None)
                for path,lang in (("/ru/","ru"),("/zh/","zh-Hans")):
                    assert page.goto(origin+path,wait_until="load").ok
                    assert page.locator("html").get_attribute("lang")==lang
                    assert page.locator("h1").count()==1 and page.locator("h1").is_visible()
                    assert page.locator(".ivm-local-hero img").evaluate("img => img.complete && img.naturalWidth > 0")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "horizontal overflow "+path
                    for a in page.locator(".ivm-local-hero .ivm-local-actions a").all():
                        assert a.is_visible() and a.get_attribute("href").startswith(("https://wa.me/34600703303?","mailto:partnership@ibizavipmove.com?"))
                    language_link = page.locator(".ivm-local-top .ivm-local-langs a[href='/ru/'][hreflang='ru']")
                    assert language_link.count() == 1 and language_link.is_visible(), "missing or duplicate language link: ru"
                    language_link = page.locator(".ivm-local-top .ivm-local-langs a[href='/zh/'][hreflang='zh-Hans']")
                    assert language_link.count() == 1 and language_link.is_visible(), "missing or duplicate language link: zh-Hans"
                    assert not failures, failures
                    print(f"PASS Phase 244 browser {path} {width}x{height}; no outbound contact")
                context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

if __name__=="__main__":
    main()
