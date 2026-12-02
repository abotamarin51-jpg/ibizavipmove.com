"""Read-only local browser gate for the two localized PROTECT information pages; no external sends."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import shutil
import os
import tempfile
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
                ga_requests = []
                def mock_network(route):
                    url = route.request.url
                    if url.startswith(origin+"/"):
                        route.continue_()
                    elif url.startswith("https://www.googletagmanager.com/gtag/js?"):
                        ga_requests.append(url)
                        route.fulfill(status=200,content_type="application/javascript",body="/* mocked; no GA network */")
                    else:
                        route.abort()
                context.route("**/*",mock_network)
                page = context.new_page()
                failures = []
                page.on("response", lambda r: failures.append(r.url) if r.url.startswith(origin+"/") and r.status>=400 else None)
                for path,lang in (("/ru/private-security-ibiza/","ru"),("/zh/private-security-ibiza/","zh-Hans")):
                    page.goto(origin+"/",wait_until="domcontentloaded")
                    page.evaluate("localStorage.removeItem('ivm_analytics_consent_v1')")
                    ga_requests.clear()
                    assert page.goto(origin+path,wait_until="load").ok
                    assert page.locator("html").get_attribute("lang")==lang
                    assert page.locator("h1").count()==1 and page.locator("h1").is_visible()
                    assert page.locator(".ivm-local-hero img").evaluate("img => img.complete && img.naturalWidth > 0")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "horizontal overflow "+path
                    for a in page.locator(".ivm-local-hero .ivm-local-actions a").all():
                        assert a.is_visible() and a.get_attribute("href").startswith(("https://wa.me/34600703303?","mailto:partnership@ibizavipmove.com?"))
                    language_link = page.locator(".ivm-local-top .ivm-local-langs a[href='/ru/private-security-ibiza/'][hreflang='ru']")
                    assert language_link.count() == 1 and language_link.is_visible(), "missing or duplicate language link: ru"
                    language_link = page.locator(".ivm-local-top .ivm-local-langs a[href='/zh/private-security-ibiza/'][hreflang='zh-Hans']")
                    assert language_link.count() == 1 and language_link.is_visible(), "missing or duplicate language link: zh-Hans"
                    assert page.locator("link[rel=icon]").get_attribute("href")=="/favicon.png"
                    assert page.locator(".ivm-local-hero img").evaluate("img => /security\.jpg$/.test(img.currentSrc)")
                    assert page.locator('a[href*="/contact/?service=security"]').count()==0
                    assert "Private%20concierge" in page.locator('.ivm-local-hero a[href^="mailto:"]').get_attribute("href")
                    assert page.locator('script[type="application/ld+json"]').count()==1
                    assert '"@type": "Service"' not in page.locator('script[type="application/ld+json"]').text_content()
                    primary = page.locator(".ivm-local-hero .ivm-local-actions a").first.get_attribute("href")
                    assert primary.startswith("https://wa.me/" if lang=="ru" else "mailto:")
                    page.wait_for_function("Boolean(window.IVMCookieConsent)")
                    consent = page.locator(".ivm-consent")
                    assert consent.is_visible()
                    expected = "Разрешить аналитику" if lang=="ru" else "同意分析"
                    assert consent.locator(".ivm-accept").inner_text()==expected
                    if lang=="zh-Hans" and os.environ.get("IVM_REQUIRE_CJK_FONT")=="1":
                        page.evaluate("document.fonts.ready")
                        session=context.new_cdp_session(page)
                        session.send("DOM.enable")
                        session.send("CSS.enable")
                        root=session.send("DOM.getDocument")["root"]["nodeId"]
                        for selector in ("h1",".ivm-consent-copy",".ivm-consent .ivm-accept"):
                            node=session.send("DOM.querySelector",{"nodeId":root,"selector":selector})["nodeId"]
                            assert node, selector
                            fonts=session.send("CSS.getPlatformFontsForNode",{"nodeId":node})["fonts"]
                            assert any("Noto Sans CJK" in f["familyName"] and f["glyphCount"]>0 for f in fonts), (selector,fonts)
                            print(f"PASS Phase 249 Chinese glyph font {width} {selector}: {fonts}")
                        session.detach()
                    assert not ga_requests and page.locator("#ivm-ga4-script").count()==0
                    evidence=Path(os.environ.get("RUNNER_TEMP",tempfile.gettempdir()))/"ivm-protect-review"
                    evidence.mkdir(parents=True,exist_ok=True)
                    page.screenshot(path=str(evidence/f"{lang}-{width}-consent.png"),animations="disabled")
                    # Prevent link navigation/app handoff but let the capture tracking handler run.
                    probe = """() => {
                      document.addEventListener('click', e => e.preventDefault(), {once:true});
                      document.querySelector('.ivm-local-hero a[href^="https://wa.me/"]').click();
                    }"""
                    event_count = """() => window.dataLayer.filter(x => x[0]==='event').length"""
                    page.evaluate(probe)
                    assert page.evaluate(event_count)==0 and not ga_requests
                    consent.locator(".ivm-reject").click()
                    assert page.evaluate("window.IVMCookieConsent.status()")=="denied"
                    page.evaluate(probe)
                    assert page.evaluate(event_count)==0 and not ga_requests
                    page.locator(".ivm-cookie-settings").click()
                    consent.locator(".ivm-accept").click()
                    page.wait_for_function("Boolean(document.getElementById('ivm-ga4-script'))")
                    page.wait_for_load_state("networkidle")
                    assert len(ga_requests)==1 and "G-C21ZKM1V3K" in ga_requests[0]
                    for prefix in ("https://wa.me/","mailto:","tel:"):
                        page.evaluate("""prefix => {
                          const a = Array.from(document.querySelectorAll('a[href]')).find(el => el.getAttribute('href').startsWith(prefix));
                          document.addEventListener('click', e => e.preventDefault(), {once:true});
                          a.click();
                        }""",prefix)
                    events = page.evaluate("() => dataLayer.filter(x=>x[0]==='event').map(x=>[x[1],x[2]])")
                    assert [x[0] for x in events]==["whatsapp_click","email_click","phone_click"], events
                    assert all(x[1]["page_language"]==lang and x[1]["page_path"]==path and x[1]["service_context"]=="Concierge information - PROTECT" and "link_url" not in x[1] for x in events)
                    assert all(set(x[1])<= {"page_path","page_language","service_context","cta_placement","transport_type"} for x in events)
                    page.locator(".ivm-cookie-settings").click()
                    with page.expect_navigation(wait_until="load"):
                        consent.locator(".ivm-reject").click()
                    assert page.evaluate("window.IVMCookieConsent.status()")=="denied"
                    assert page.locator("#ivm-ga4-script").count()==0 and len(ga_requests)==1
                    page.evaluate(probe)
                    assert page.evaluate(event_count)==0
                    assert page.locator('.ivm-protect-body .ivm-local-faq article').count()==8
                    assert page.locator('.ivm-protect-areas article').count()==4
                    assert page.locator('.ivm-protect-process article').count()==4
                    links = page.locator('.ivm-protect-services article a')
                    labels = links.all_inner_texts()
                    assert len(labels)==6 and len(set(labels))==6
                    assert all(a.is_visible() and a.get_attribute('hreflang') in ('en',lang) for a in links.all())
                    local=links.filter(has_text=labels[-1]).first
                    assert local.get_attribute('href')==('/ru/private-concierge-ibiza/' if lang=='ru' else '/zh/private-concierge-ibiza/')
                    assert links.filter(has_text=labels[-2]).first.get_attribute("href")==("/ru/luxury-villas-ibiza/" if lang=="ru" else "/zh/luxury-villas-ibiza/")
                    assert links.filter(has_text=labels[-3]).first.get_attribute("href")==("/ru/yacht-charter-ibiza/" if lang=="ru" else "/zh/yacht-charter-ibiza/")
                    assert links.first.get_attribute("href")==("/ru/private-chauffeur-ibiza/" if lang=="ru" else "/zh/private-chauffeur-ibiza/")
                    for target in ("https://www.boe.es/buscar/act.php?id=BOE-A-2014-3649","https://www.interior.gob.es/opencms/es/servicios-al-ciudadano/tramites-y-gestiones/seguridad/empresas-de-seguridad/proteccion-de-personas/","/case-studies/principal-chauffeur-security-three-days/"):
                        assert page.locator(f'a[href="{target}"]').count()==1
                    page.evaluate("window.scrollTo(0,0)")
                    page.screenshot(path=str(evidence/f"{lang}-{width}-hero.png"),animations="disabled")
                    page.screenshot(path=str(evidence/f"{lang}-{width}-full.png"),full_page=True,animations="disabled")
                    assert page.locator('.ivm-breadcrumb a').get_attribute('href')==('/ru/' if lang=='ru' else '/zh/')
                    assert not failures, failures
                    print(f"PASS Phase 249 browser {path} {width}x{height}; localized consent, responsive image, three conversion events, withdrawal; no outbound contact or GA network")
                context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

if __name__=="__main__":
    main()
