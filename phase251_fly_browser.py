"""Browser gate for localized FLY pages; all external requests stay intercepted.

Run against the built _site in CI. Contact clicks never navigate or launch an app;
the GA loader is fulfilled locally with inert JavaScript, not fetched from Google.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit
import os
import re
import shutil
import tempfile

from playwright.sync_api import sync_playwright


CONSENT_KEY = "ivm_analytics_consent_v1"
MEASUREMENT_ID = "G-C21ZKM1V3K"
SERVICE_CONTEXT = "Private aviation coordination in Ibiza"
IMAGE = "/assets/images/aviation.jpg"
ROUTES = {
    "en": "/private-aviation-ibiza/",
    "es": "/es/aviacion-privada-ibiza/",
    "fr": "/fr/aviation-privee-ibiza/",
    "de": "/de/private-aviation-ibiza/",
    "ar": "/ar/private-aviation-ibiza/",
    "ru": "/ru/private-aviation-ibiza/",
    "zh-Hans": "/zh/private-aviation-ibiza/",
}
REFERENCES = (
    "/ibiza-intelligence/private-aviation-ground-coordination/",
    "/case-studies/private-aviation-arrival-seven-guests/",
)
CONTACTS = (
    ("https://wa.me/34600703303", "whatsapp_click", "hero"),
    ("mailto:partnership@ibizavipmove.com", "email_click", "hero"),
    ("tel:+34600703303", "phone_click", "footer"),
)
# These patterns verify an actionable request, without copying editorial wording
# or confusing a translated destination name with the complete travel brief.
BRIEF_FIELDS = {
    "ru": {
        "route": r"маршрут|откуда|место подачи|аэропорт.{0,12}вылета|город.{0,12}вылета",
        "direction": r"в одну сторону|туда.{0,8}обратно|прил[её]т|направлени|прибытие.{0,8}вылет",
        "date": r"дат[аы]|дата.{0,8}время",
        "passengers": r"пассажир|гостей|человек",
        "luggage": r"багаж",
        "ground destination": r"вилл|отел|адрес|марин|наземн|трансфер|пункт назначения",
    },
    "zh-Hans": {
        "route": r"出发|出發|航线|航線|航程|始发|接送地点",
        "direction": r"单程|往返|抵达|到达|离岛|离境|方向",
        "date": r"日期|时间",
        "passengers": r"人数|乘客|旅客",
        "luggage": r"行李",
        "ground destination": r"别墅|酒店|码头|目的地|抵达地址",
    },
}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def assert_brief(text, lang):
    assert text.strip(), "empty localized contact prefill"
    assert not re.search(r"%[0-9a-f]{2}", text, re.I), "double-encoded prefill"
    assert "\ufffd" not in text, "broken Unicode in prefill"
    for field, pattern in BRIEF_FIELDS[lang].items():
        assert re.search(pattern, text, re.I), f"{lang} prefill missing {field}"
    script = r"[А-Яа-яЁё]" if lang == "ru" else r"[\u3400-\u9fff]"
    assert len(re.findall(script, text)) >= 15, f"{lang} prefill is not localized"


def assert_contact_prefills(page, lang):
    bodies = []
    for section in (".ivm-local-hero", ".closing-simple"):
        actions = page.locator(section + " .ivm-local-actions a")
        assert actions.count() == 2, f"two contact actions required in {section}"
        expected_first = "https://wa.me/" if lang == "ru" else "mailto:"
        assert actions.first.get_attribute("href").startswith(expected_first), "CTA priority"
        assert all(a.is_visible() and a.inner_text().strip() for a in actions.all())
        wa = page.locator(section + ' .ivm-local-actions a[href^="https://wa.me/"]')
        email = page.locator(section + ' .ivm-local-actions a[href^="mailto:"]')
        assert wa.count() == email.count() == 1, "one WhatsApp and one email action"
        wa_url = urlsplit(wa.get_attribute("href"))
        assert (wa_url.scheme, wa_url.netloc, wa_url.path) == (
            "https", "wa.me", "/34600703303"
        ), "unexpected WhatsApp recipient"
        wa_query = parse_qs(wa_url.query, keep_blank_values=True, strict_parsing=True)
        assert set(wa_query) == {"text"} and len(wa_query["text"]) == 1
        email_url = urlsplit(email.get_attribute("href"))
        assert email_url.scheme == "mailto" and email_url.path == "partnership@ibizavipmove.com"
        email_query = parse_qs(email_url.query, keep_blank_values=True, strict_parsing=True)
        assert set(email_query) == {"subject", "body"}
        assert len(email_query["subject"]) == len(email_query["body"]) == 1
        assert "Ibiza VIP Move" in email_query["subject"][0]
        assert wa_query["text"][0] == email_query["body"][0], "contact briefs differ"
        assert_brief(wa_query["text"][0], lang)
        bodies.append(wa_query["text"][0])
    assert bodies[0] == bodies[1], "hero and closing briefs differ"
    return bodies[0]


def click_contact_without_navigation(page, prefix):
    page.evaluate("""prefix => {
      const a = Array.from(document.querySelectorAll('a[href]')).find(
        el => el.getAttribute('href').startsWith(prefix));
      if (!a) throw new Error('Missing contact link');
      // The site's capture listener still runs. Only the default handoff is stopped.
      document.addEventListener('click', event => event.preventDefault(), {once: true});
      a.click();
    }""", prefix)


def conversion_events(page):
    return page.evaluate("() => dataLayer.filter(x => x[0] === 'event').map(x => [x[1], x[2]])")


def assert_no_analytics(page, ga_requests):
    assert not conversion_events(page), "conversion before consent or after withdrawal"
    assert page.locator("#ivm-ga4-script").count() == 0, "GA script without consent"
    assert not ga_requests, "GA loader requested without consent"


def assert_cjk_font(page, context, width):
    required = os.environ.get("IVM_REQUIRE_CJK_FONT") == "1" or os.environ.get("CI", "").lower() in ("1", "true", "yes")
    if not required:
        return
    page.evaluate("document.fonts.ready")
    session = context.new_cdp_session(page)
    try:
        session.send("DOM.enable")
        session.send("CSS.enable")
        root = session.send("DOM.getDocument")["root"]["nodeId"]
        for selector in ("h1", ".ivm-fly-body .ivm-local-faq article h3", ".ivm-consent-copy", ".ivm-consent .ivm-accept"):
            node = session.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
            assert node, selector
            fonts = session.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
            assert any("Noto Sans CJK" in f["familyName"] and f["glyphCount"] > 0 for f in fonts), (selector, fonts)
        print(f"PASS Phase 251 Chinese glyph fonts at {width}px")
    finally:
        session.detach()


def assert_content_and_layout(page, lang):
    assert page.locator("html").get_attribute("lang") == lang
    assert page.locator("h1").count() == 1 and page.locator("h1").is_visible()
    assert "\ufffd" not in page.locator("body").inner_text(), "broken Unicode in visible copy"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "horizontal overflow"
    photo = page.locator(".ivm-local-hero img")
    assert photo.count() == 1 and photo.is_visible()
    dimensions = photo.evaluate("""img => ({
      loaded: img.complete, width: img.naturalWidth, height: img.naturalHeight,
      declaredWidth: Number(img.getAttribute('width')),
      declaredHeight: Number(img.getAttribute('height')),
      source: new URL(img.currentSrc).pathname
    })""")
    assert dimensions["loaded"] and dimensions["width"] > 0 and dimensions["height"] > 0
    assert dimensions["source"] == IMAGE, "wrong aviation hero image"
    assert dimensions["declaredWidth"] == dimensions["width"] and dimensions["declaredHeight"] == dimensions["height"], dimensions
    assert photo.get_attribute("alt").strip(), "missing localized hero alt"
    assert page.locator("link[rel=icon]").get_attribute("href") == "/favicon.png"

    language_links = page.locator(".ivm-local-top .ivm-local-langs a")
    assert language_links.count() == len(ROUTES), "seven service language alternatives required"
    observed = [(a.get_attribute("hreflang"), a.get_attribute("href")) for a in language_links.all()]
    assert sorted(observed) == sorted(ROUTES.items()), observed
    assert all(a.is_visible() and a.inner_text().strip() for a in language_links.all())

    assert page.locator(".ivm-fly-body .ivm-local-faq article").count() == 6
    assert page.locator(".ivm-fly-scope article").count() == 4
    assert page.locator(".ivm-fly-services article").count() == 4
    assert page.locator(".ivm-fly-process article").count() == 3
    prefix = "/ru/" if lang == "ru" else "/zh/"
    links = page.locator(".ivm-fly-services article a")
    expected = {prefix + slug + "/" for slug in (
        "private-chauffeur-ibiza", "luxury-villas-ibiza", "yacht-charter-ibiza", "private-concierge-ibiza"
    )}
    assert links.count() == 4 and {a.get_attribute("href") for a in links.all()} == expected
    labels = [a.inner_text().strip() for a in links.all()]
    assert all(labels) and len(set(labels)) == 4, "distinct descriptive service anchors"
    assert all(a.is_visible() and a.get_attribute("hreflang") == lang for a in links.all())
    for target in REFERENCES:
        link = page.locator(f'a[href="{target}"]')
        assert link.count() == 1 and link.is_visible() and link.get_attribute("hreflang") == "en", target
        assert link.inner_text().strip(), target
    assert page.locator(".ivm-breadcrumb a").get_attribute("href") == prefix
    assert page.locator(".ivm-local-top > a").get_attribute("href") == prefix
    for selector in ("h1", ".ivm-fly-scope", ".ivm-fly-services", ".ivm-fly-process", ".ivm-fly-body .ivm-local-faq"):
        box = page.locator(selector).bounding_box()
        assert box and box["x"] >= -1 and box["x"] + box["width"] <= page.viewport_size["width"] + 1, selector


def check_page(browser, origin, path, lang, width, height, evidence):
    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
    ga_requests, blocked, failures, page_errors, popups = [], [], [], [], []

    def mock_network(route):
        url = route.request.url
        if url.startswith(origin + "/"):
            route.continue_()
        elif url.startswith("https://www.googletagmanager.com/gtag/js?"):
            ga_requests.append(url)
            route.fulfill(status=200, content_type="application/javascript", body="/* inert GA mock */")
        else:
            blocked.append(url)
            route.abort()

    context.route("**/*", mock_network)
    page = context.new_page()
    page.on("response", lambda r: failures.append(r.url) if r.url.startswith(origin + "/") and r.status >= 400 else None)
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on("popup", lambda popup: popups.append(popup.url))
    try:
        response = page.goto(origin + path, wait_until="load")
        assert response and response.ok, path
        assert_content_and_layout(page, lang)
        brief = assert_contact_prefills(page, lang)
        page.wait_for_function("Boolean(window.IVMCookieConsent)")
        consent = page.locator(".ivm-consent")
        assert consent.is_visible()
        expected_accept = "Разрешить аналитику" if lang == "ru" else "同意分析"
        assert consent.locator(".ivm-accept").inner_text() == expected_accept
        assert page.evaluate("key => localStorage.getItem(key)", CONSENT_KEY) is None
        if lang == "zh-Hans":
            assert_cjk_font(page, context, width)
        assert_no_analytics(page, ga_requests)
        page.screenshot(path=str(evidence / f"{lang}-{width}-consent.png"), animations="disabled")
        for prefix, _, _ in CONTACTS:
            click_contact_without_navigation(page, prefix)
        assert_no_analytics(page, ga_requests)

        consent.locator(".ivm-reject").click()
        assert page.evaluate("window.IVMCookieConsent.status()") == "denied"
        assert page.evaluate("key => localStorage.getItem(key)", CONSENT_KEY) == "denied"
        page.reload(wait_until="load")
        assert page.evaluate("window.IVMCookieConsent.status()") == "denied"
        assert page.locator(".ivm-consent:visible").count() == 0, "denied preference not retained"
        for prefix, _, _ in CONTACTS:
            click_contact_without_navigation(page, prefix)
        assert_no_analytics(page, ga_requests)

        page.locator(".ivm-cookie-settings").click()
        consent.locator(".ivm-accept").click()
        page.wait_for_function("Boolean(document.getElementById('ivm-ga4-script'))")
        page.wait_for_load_state("networkidle")
        assert len(ga_requests) == 1 and parse_qs(urlsplit(ga_requests[0]).query) == {"id": [MEASUREMENT_ID]}
        assert page.evaluate("key => localStorage.getItem(key)", CONSENT_KEY) == "granted"
        page.locator(".ivm-cookie-settings").click()
        consent.locator(".ivm-accept").click()
        assert len(ga_requests) == 1 and page.locator("#ivm-ga4-script").count() == 1, "duplicate GA loader"
        consent_defaults = page.evaluate("() => dataLayer.filter(x => x[0] === 'consent').map(x => x[2])")
        assert consent_defaults == [{"analytics_storage": "granted", "ad_storage": "denied", "ad_user_data": "denied", "ad_personalization": "denied"}]

        # A reload must preserve consent without creating duplicate handlers.
        page.reload(wait_until="load")
        page.wait_for_load_state("networkidle")
        assert len(ga_requests) == 2 and page.locator("#ivm-ga4-script").count() == 1
        assert page.evaluate("window.IVMCookieConsent.status()") == "granted"
        assert page.locator(".ivm-consent:visible").count() == 0
        # A synthetic itinerary query must not leak into conversion metadata.
        page.evaluate("path => history.replaceState(null, '', path + '?flight=FLY_GATE_PRIVATE&passengers=7&email=qa%40example.invalid#private-brief')", path)
        for prefix, _, _ in CONTACTS:
            click_contact_without_navigation(page, prefix)
        events = conversion_events(page)
        assert [event[0] for event in events] == [event for _, event, _ in CONTACTS], events
        for (_, params), (_, _, placement) in zip(events, CONTACTS):
            # Exact allowlist + values exclude URL, email, phone, message text,
            # itinerary, passenger counts and other user-provided request data.
            assert params == {
                "page_path": path, "page_language": lang,
                "service_context": SERVICE_CONTEXT,
                "cta_placement": placement, "transport_type": "beacon",
            }, params
            assert brief not in str(params) and "FLY_GATE_PRIVATE" not in str(params)
        page.evaluate("path => history.replaceState(null, '', path)", path)

        page.locator(".ivm-cookie-settings").click()
        with page.expect_navigation(wait_until="load"):
            consent.locator(".ivm-reject").click()
        assert page.evaluate("window.IVMCookieConsent.status()") == "denied"
        assert len(ga_requests) == 2 and page.locator("#ivm-ga4-script").count() == 0
        assert page.evaluate("id => window['ga-disable-' + id]", MEASUREMENT_ID) is True
        for prefix, _, _ in CONTACTS:
            click_contact_without_navigation(page, prefix)
        assert not conversion_events(page), "events persisted after withdrawal"
        assert page.url == origin + path and not popups, "contact click caused navigation"
        assert not any("google-analytics.com" in url or "wa.me/" in url or url.startswith(("mailto:", "tel:")) for url in blocked), blocked
        assert not failures and not page_errors, (failures, page_errors)
        assert_content_and_layout(page, lang)
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=str(evidence / f"{lang}-{width}-hero.png"), animations="disabled")
        page.screenshot(path=str(evidence / f"{lang}-{width}-full.png"), full_page=True, animations="disabled")
        print(f"PASS Phase 251 browser {path} {width}x{height}; seven languages, localized briefs, 6 FAQ, 4 services, 3 process cards; consent, three PII-free events and withdrawal; no outbound contact or GA network")
    finally:
        context.close()


def check_legacy_language_navigation(browser, origin, width, height):
    """Optional focused visual regression on the five existing FLY siblings."""
    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
    # Keep existing pages in denied state; no interaction or external traffic.
    context.add_init_script("localStorage.setItem('ivm_analytics_consent_v1', 'denied')")
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
    page = context.new_page()
    try:
        for lang in ("en", "es", "fr", "de", "ar"):
            path = ROUTES[lang]
            response = page.goto(origin + path, wait_until="load")
            assert response and response.ok, path
            assert page.locator("html").get_attribute("lang") == lang
            assert page.locator("h1").count() == 1 and page.locator("h1").is_visible(), path
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "legacy overflow " + path
            links = page.locator(".ivm-language-links a")
            assert links.count() == 7, "legacy language alternatives " + path
            observed = []
            for link in links.all():
                href = urlsplit(link.get_attribute("href"))
                assert not href.netloc or href.netloc == "ibizavipmove.com", "unexpected language host"
                observed.append((link.get_attribute("hreflang"), href.path))
                assert link.is_visible() and link.inner_text().strip(), path
                box = link.bounding_box()
                assert box and box["x"] >= -1 and box["x"] + box["width"] <= width + 1, (path, box)
            assert sorted(observed) == sorted(ROUTES.items()), (path, observed)
            print(f"PASS Phase 251 existing FLY navigation {path} {width}x{height}; seven language links, single H1, no overflow")
    finally:
        context.close()


def main():
    chrome = next((shutil.which(name) for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser") if shutil.which(name)), None)
    assert chrome, "Chromium missing"
    site = Path("_site").resolve()
    assert site.is_dir(), "build _site before running this gate"
    evidence = Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "ivm-fly-review"
    evidence.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(site)))
    Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True)
            try:
                for width, height in ((390, 844), (1366, 768)):
                    for lang in ("ru", "zh-Hans"):
                        check_page(browser, origin, ROUTES[lang], lang, width, height, evidence)
                    if os.environ.get("IVM_CHECK_LEGACY_FLY") == "1":
                        check_legacy_language_navigation(browser, origin, width, height)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
