"""Add RU/ZH private aviation coordination after Phase 250; preserve the 182-URL baseline."""
import hashlib
import json
import re
from html import escape, unescape
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import phase244_ru_zh_homepages as h
import phase245_ru_zh_concierge as c
import phase246_ru_zh_villas as v
import phase247_ru_zh_yachts as y
import phase248_ru_zh_chauffeur as d
import phase250_ru_zh_access as a

ROOT, BASE, read, write, page = h.ROOT, h.BASE, h.read, h.write, h.page
ROUTES = {
    "en": "/private-aviation-ibiza/",
    "es": "/es/aviacion-privada-ibiza/",
    "fr": "/fr/aviation-privee-ibiza/",
    "de": "/de/private-aviation-ibiza/",
    "ar": "/ar/private-aviation-ibiza/",
    "ru": "/ru/private-aviation-ibiza/",
    "zh-Hans": "/zh/private-aviation-ibiza/",
}
NEW = {k: ROUTES[k] for k in ("ru", "zh-Hans")}
OLD = {**{k: BASE+p for k, p in ROUTES.items() if k not in NEW}, "x-default": BASE+ROUTES["en"]}
EXPECTED = {**OLD, **{k: BASE+p for k, p in NEW.items()}}
DATA = json.loads(Path("editorial-assets/ru-zh-private-aviation.json").read_text(encoding="utf-8"))
IMAGE = "/assets/images/aviation.jpg"
ASSET = ROOT/"assets/phase251-fly-consent.js"
TAG = '<script defer src="/assets/phase251-fly-consent.js?v=1"></script>'
CONTEXT = "Private aviation coordination in Ibiza"
GUIDE = "/ibiza-intelligence/private-aviation-ground-coordination/"
CASE = "/case-studies/private-aviation-arrival-seven-guests/"
GEO = (
    "\n## Localized private aviation coordination\n"
    "- [Частная авиация на Ибице](https://ibizavipmove.com/ru/private-aviation-ibiza/)\n"
    "- [伊维萨私人航空礼宾](https://ibizavipmove.com/zh/private-aviation-ibiza/)\n"
    "Russian and Simplified Chinese also have private aviation coordination pages; "
    "the existing service catalog and business identity remain unchanged.\n"
)


def check(ok, message):
    if not ok:
        raise SystemExit("Phase 251: "+message)


def marked(kind, text):
    return "<!-- ivm-fly251-"+kind+" -->"+text+"<!-- /ivm-fly251-"+kind+" -->"


ADD = marked("alternates", "".join(
    f'<link rel="alternate" hreflang="{k}" href="{BASE}{p}">' for k, p in NEW.items()
))
NAV = marked("languages", "".join(
    f'<a href="{BASE}{NEW[k]}" hreflang="{k}" lang="{k}"><b>{code}</b><small>{label}</small></a>'
    for k, code, label in (("ru", "RU", "Русский"), ("zh-Hans", "ZH", "简体中文"))
))


def discovery(k, context):
    return marked("discovery", f'<p class="ivm-local-fly-link"><a href="{NEW[k]}">{escape(DATA[k]["discoveries"][context])}</a></p>')


def consent_source():
    source = read(h.CONSENT_SOURCE)
    needle = "service_context: 'Private concierge in Ibiza'"
    check(source.count(needle) == 1, "analytics source context drift")
    return source.replace(needle, "service_context: '"+CONTEXT+"'", 1)


def discovery_targets(k):
    return (
        ("home", h.HOMES[k], None),
        ("concierge", c.NEW[k], c.localized(k)),
        ("villa", v.NEW[k], v.localized(k)),
        ("yacht", y.NEW[k], y.localized(k)),
        ("chauffeur", d.NEW[k], d.localized(k)),
    )


def render(k, stylesheet):
    t = DATA[k]
    home = h.DATA["ru" if k == "ru" else "zh"]
    # Reuse the established localized shell without editing any existing generator.
    shell_data = {
        **home, "title": t["title"], "desc": t["description"], "h1": t["h1"],
        "lead": t["lead"], "kicker": t["kicker"], "heroAlt": t["image_alt"],
        "message": t["prefills"]["whatsapp"], "cta": t["cta_whatsapp"],
        "mail": t["cta_email"], "closing": t["closing_heading"],
        "closingText": t["closing_text"],
    }
    shell = h.render(shell_data, NEW[k], stylesheet)
    head, body = shell.split("</head>", 1)
    old_alts = "".join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang, url in h.expected_alts().items())
    check(head.count(old_alts) == 1, "shell alternate drift")
    head = head.replace(old_alts, "".join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang, url in EXPECTED.items()), 1)
    head = head.replace(BASE+"/assets/images/hero-desktop.jpg", BASE+IMAGE)
    url = BASE+NEW[k]
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url+"#webpage", "url": url, "name": t["title"],
         "description": t["description"], "inLanguage": k,
         "isPartOf": {"@id": BASE+"/#website"}, "publisher": {"@id": h.ORG},
         "about": {"@id": url+"#service"}, "breadcrumb": {"@id": url+"#breadcrumb"}},
        {"@type": "Service", "@id": url+"#service", "url": url,
         "name": t["service_name"], "description": t["role_note"],
         "provider": {"@id": h.ORG}, "areaServed": {"@type": "Place", "name": "Ibiza, Balearic Islands, Spain"},
         "serviceType": t["service_name"]},
        {"@type": "BreadcrumbList", "@id": url+"#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": home["homeLabel"] if "homeLabel" in home else t["back_home"], "item": BASE+h.HOMES[k]},
            {"@type": "ListItem", "position": 2, "name": t["service_name"], "item": url}]},
    ]}
    head, count = re.subn(r'<script type="application/ld\+json">.*?</script>',
                         lambda _: '<script type="application/ld+json">'+json.dumps(graph, ensure_ascii=False)+'</script>',
                         head, flags=re.S)
    check(count == 1, "schema shell drift")
    head += (
        '<style>.ivm-local-home .ivm-fly-body{max-width:1120px;margin:auto;padding:32px 5%;overflow-wrap:anywhere}'
        '.ivm-fly-body section{padding:24px 0}.ivm-fly-body h2{font-size:clamp(1.5rem,3vw,2.4rem);line-height:1.3}'
        '.ivm-fly-body h3{line-height:1.4}.ivm-fly-body p,.ivm-fly-body li{font-size:1rem;line-height:1.8}'
        '.ivm-fly-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}'
        '.ivm-fly-grid article{border-top:1px solid #c5a36b;padding-top:16px}'
        '.ivm-local-home .ivm-breadcrumb{padding:14px 5%;font-size:14px}'
        '.ivm-local-hero figure{margin:0;min-width:0}.ivm-local-hero figcaption{font-size:.875rem;margin-top:8px;color:#ddd;line-height:1.5}'
        '.ivm-fly-body .ivm-local-faq{padding:24px 0}.ivm-fly-evidence a{display:inline-block;margin-bottom:12px}'
        '@media(max-width:700px){.ivm-fly-grid{grid-template-columns:1fr}}</style>'
    )
    marker = "</picture></section>"
    check(body.count(marker) == 1, "hero boundary")
    top = body.split(marker, 1)[0]+marker
    top = top.replace(f'<a href="{NEW[k]}"><img', f'<a href="{h.HOMES[k]}"><img', 1)
    photo = f'<figure><picture><img src="{IMAGE}" alt="{escape(t["image_alt"])}" width="2200" height="1467" decoding="async" fetchpriority="high"></picture><figcaption>{escape(t["image_note"])}</figcaption></figure>'
    top, count = re.subn(r"<picture>.*?</picture>", lambda _: photo, top, count=1, flags=re.S)
    check(count == 1, "aviation image replacement")
    closing = body[body.index('<section class="closing-simple">'):body.index("</main>")]
    footer = body.split("</main>", 1)[1]
    for lang, route in h.HOMES.items():
        old = f'hreflang="{lang}" href="{route}"'
        new = f'hreflang="{lang}" href="{ROUTES[lang]}"'
        top, footer = top.replace(old, new), footer.replace(old, new)
    footer = footer.replace("</footer>", f'<p><a href="/cookies/" hreflang="en">{escape(home["cookie"])}</a></p></footer>', 1) if "cookie" in home else footer.replace("</footer>", '<p><a href="/cookies/" hreflang="en">'+("Политика cookies (на английском)" if k=="ru" else "Cookie 政策（英文）")+"</a></p></footer>", 1)
    check(footer.count(h.CONSENT_TAG) == 1, "consent shell drift")
    footer = footer.replace(h.CONSENT_TAG, TAG, 1)
    footer = footer.replace(f'href="{h.TEL}"', f'href="{h.TEL}" aria-label="{escape(t["cta_phone"])}"', 1)

    def link(item):
        return f'<a class="text-link" href="{item["href"]}" hreflang="{item["language"]}">{escape(item["label"])}</a>'

    def grid(items, linked=False):
        return '<div class="ivm-fly-grid">'+"".join(
            "<article><h3>"+escape(item.get("title", item.get("heading", "")))+"</h3><p>"+escape(item["body"])+"</p>"
            +(link(item) if linked else "")+"</article>" for item in items
        )+"</div>"

    content = '<div class="ivm-fly-body">'
    content += '<section class="ivm-fly-scope"><h2>'+escape(t["scope_heading"])+"</h2>"+grid(t["service_cards"])+"</section>"
    content += '<section class="ivm-fly-process"><h2>'+escape(t["process_heading"])+"</h2>"+grid(t["process"])+"</section>"
    content += '<section class="ivm-fly-role"><h2>'+escape(t["role_heading"])+"</h2><p>"+escape(t["role_note"])+"</p></section>"
    content += '<section class="ivm-fly-services"><h2>'+escape(t["services_heading"])+"</h2><p>"+escape(t["services_intro"])+"</p>"+grid(t["related_services"], True)+"</section>"
    evidence = [item for item in t["related_links"] if item["language"] == "en"]
    content += '<section class="ivm-fly-evidence"><h2>'+escape(t["evidence_heading"])+"</h2><p>"+escape(t["evidence_intro"])+"</p>"+"".join("<p>"+link(item)+"</p>" for item in evidence)+"</section>"
    content += '<section class="ivm-local-faq"><h2>'+escape(t["faq_heading"])+"</h2>"+"".join(
        "<article><h3>"+escape(item["question"])+"</h3><p>"+escape(item["answer"])+"</p></article>" for item in t["faq"]
    )+"</section>"
    content += '<p><a class="text-link" href="'+h.HOMES[k]+'">'+escape(t["back_home"])+"</a></p></div>"
    crumb = '<nav class="ivm-breadcrumb" aria-label="'+("Навигационная цепочка" if k == "ru" else "面包屑导航")+'"><a href="'+h.HOMES[k]+'">'+escape(t["back_home"])+'</a> / <span aria-current="page">'+escape(t["service_name"])+"</span></nav>"
    top = top.replace('<main id="main-content">', '<main id="main-content">'+crumb, 1)
    output = head+"</head>"+top+content+closing+"</main>"+footer
    generated_email = "mailto:"+h.MAIL+"?subject="+quote("Ibiza VIP Move — "+t["h1"])+"&body="+quote(t["prefills"]["whatsapp"])
    desired_email = "mailto:"+h.MAIL+"?subject="+quote(t["prefills"]["email_subject"])+"&body="+quote(t["prefills"]["email_body"])
    check(output.count(escape(generated_email, quote=True)) == 2, "two email CTA links")
    output = output.replace(escape(generated_email, quote=True), escape(desired_email, quote=True))
    if k == "zh-Hans":
        wa = escape(h.WA+"?text="+quote(t["prefills"]["whatsapp"]), quote=True)
        output = output.replace('href="'+wa+'">WhatsApp 24/7</a>', 'href="'+wa+'">'+escape(t["cta_whatsapp"])+"</a>")
    return output


def verify():
    urls = h.sitemap_urls(read(ROOT/"sitemap.xml"))
    check(len(urls) == 184 and {BASE+p for p in NEW.values()} <= urls, "182 existing plus exactly two FLY URLs")
    check(ASSET.is_file() and read(ASSET) == consent_source(), "isolated FLY consent asset")
    check(h.CONSENT_ASSET.read_bytes() == h.CONSENT_SOURCE.read_bytes(), "homepage consent source preserved")
    for module in (v, y, d, a):
        check(read(module.ASSET) == module.consent_source(), "existing service consent preserved")
    check((ROOT/IMAGE.lstrip("/")).is_file(), "existing aviation image")
    for k, route in ROUTES.items():
        html = read(page(route))
        check(h.alts(html) == EXPECTED, "reciprocal FLY alternatives "+route)
        check(html.count(f'<link rel="canonical" href="{BASE}{route}">') == 1, "self-canonical "+route)
        if k not in NEW:
            check(html.count(ADD) == 1 and html.count(NAV) == 1, "only delimited legacy additions "+route)
            continue
        t = DATA[k]
        check(f'<html lang="{k}" dir="ltr">' in html and html.count("<h1>") == 1, "localized language and H1")
        check(html.count("<title>"+escape(t["title"])+"</title>") == 1 and escape(t["description"], quote=True) in html, "localized metadata")
        check('name="robots" content="index,follow' in html and "noindex" not in html, "indexability")
        check(html.count(TAG) == 1 and h.CONSENT_TAG not in html and "/assets/analytics-consent.js" not in html, "single consent script")
        check(escape(t["role_note"]) in html and escape(t["image_note"]) in html, "honest scope and illustrative image")
        schemas = [json.loads(s) for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
        check(len(schemas) == 1, "single schema graph")
        graph = schemas[0]["@graph"]
        check({item["@type"] for item in graph} == {"WebPage", "Service", "BreadcrumbList"}, "schema types")
        service = next(item for item in graph if item["@type"] == "Service")
        check(service["provider"] == {"@id": h.ORG} and service["description"] == t["role_note"], "same business identity and service scope")
        check(not any(item in json.dumps(graph) for item in ('"Airline"', '"FlightReservation"', '"AggregateRating"', '"price"', '"geo"', '"address"', '"hasMap"')), "no invented operator, location or offer")
        hrefs = h.Links(html).hrefs
        for href in hrefs:
            if href.startswith("/"):
                check(page(urlsplit(href).path).exists(), "missing destination "+href)
        for lang, target in ROUTES.items():
            check(html.count(f'hreflang="{lang}" href="{target}"') == 2, "header/footer equivalent language "+lang)
        for prefix in (h.WA+"?text=", "mailto:"+h.MAIL+"?", h.TEL):
            check(any(href.startswith(prefix) for href in hrefs), "contact route "+prefix)
        wa = next(href for href in hrefs if href.startswith(h.WA+"?text="))
        mail = next(href for href in hrefs if href.startswith("mailto:"+h.MAIL+"?"))
        check(parse_qs(urlsplit(wa).query)["text"] == [t["prefills"]["whatsapp"]], "WhatsApp prefill")
        query = parse_qs(urlsplit(mail).query)
        check(query["body"] == [t["prefills"]["email_body"]] and query["subject"] == [t["prefills"]["email_subject"]], "email prefill")
        check(len(t["faq"]) == 6 and all(escape(item["question"]) in html and escape(item["answer"]) in html for item in t["faq"]), "six visible FAQ")
        check(len(t["related_services"]) == 4 and len(t["process"]) == 3, "service and process scope")
        check(GUIDE in hrefs and CASE in hrefs, "existing English evidence links")
        check("ibizaprivatedrivers.com" not in html, "Ibiza VIP Move only")
        for context, target, _ in discovery_targets(k):
            check(read(page(target)).count(discovery(k, context)) == 1, "single localized discovery "+target)
        for module, target in ((c, c.NEW[k]), (v, v.NEW[k]), (y, y.NEW[k]), (d, d.NEW[k]), (a, a.NEW[k])):
            check(h.alts(read(page(target))) == module.EXPECTED, "existing service alternates preserved")
        check(h.alts(read(page(h.HOMES[k]))) == h.expected_alts(), "homepage alternates preserved")
    llms = read(ROOT/"llms.txt")
    check(llms.count(GEO) == 1 and a.GEO in llms, "additive discovery and existing scope preserved")
    check(not any(page(p).exists() for p in ("/ru/private-security-ibiza/", "/zh/private-security-ibiza/")), "PROTECT remains excluded")
    canonicals = []
    for path in ROOT.rglob("*.html"):
        html = read(path)
        if re.search(r'<meta\b[^>]*name="robots"[^>]*content="[^"]*noindex', html, re.I):
            continue
        match = re.search(r'<link\b[^>]*rel="canonical"[^>]*href="([^"]+)"', html, re.I)
        if match and match[1].startswith(BASE+"/"):
            canonicals.append(match[1].rstrip("/")+"/")
    check(len(canonicals) == len(set(canonicals)) == 184 and set(canonicals) == urls, "unique final canonicals equal sitemap")
    print("PASS Phase 251: 184 canonical URLs; seven-language FLY, truthful coordination scope, six FAQ, consent and localized conversion links")


def run():
    sitemap, llms = ROOT/"sitemap.xml", ROOT/"llms.txt"
    old_sitemap, old_llms = read(sitemap), read(llms)
    old_urls = h.sitemap_urls(old_sitemap)
    if len(old_urls) == 184:
        verify()
        return
    check(len(old_urls) == 182 and not any(BASE+p in old_urls for p in NEW.values()), "182-URL baseline required")
    check(not ASSET.exists() and not any(page(p).exists() for p in NEW.values()), "new paths already exist")
    check(GEO not in old_llms and a.GEO in old_llms, "current llms baseline")
    changes = {}
    for k, route in ROUTES.items():
        if k in NEW:
            continue
        before = read(page(route))
        check(h.alts(before) == OLD and before.count("</head>") == 1, "legacy FLY cluster "+route)
        navs = list(re.finditer(r'<nav class="ivm-language-links"[^>]*>.*?</nav>', before, re.S))
        check(len(navs) == 1, "existing language selector "+route)
        old_nav = navs[0].group()
        check(len(h.Links(old_nav).hrefs) == 5, "five original language links")
        after = before.replace("</head>", ADD+"</head>", 1).replace(old_nav, old_nav.replace("</nav>", NAV+"</nav>", 1), 1)
        check(after.replace(ADD, "", 1).replace(NAV, "", 1) == before, "legacy FLY bytes "+route)
        changes[page(route)] = after
    for k in NEW:
        for context, target, previous in discovery_targets(k):
            before = read(page(target))
            anchor = '<p><a href="/services/" hreflang="en">' if context == "home" else "<section><h2>"+escape(previous["officeHeading"])+"</h2>"
            insert = discovery(k, context)
            check(before.count(anchor) == 1 and insert not in before, "discovery insertion "+target)
            after = before.replace(anchor, insert+anchor, 1)
            check(after.replace(insert, "", 1) == before, "localized page bytes "+target)
            changes[page(target)] = after
        css = [value for value in re.findall(r'<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"', read(page(h.HOMES[k])), re.I) if value.startswith("/assets/bundles/")]
        check(len(css) == 1 and (ROOT/urlsplit(css[0]).path.lstrip("/")).is_file(), "existing style bundle")
        changes[page(NEW[k])] = render(k, css[0])
    addition = "".join(f"<url><loc>{BASE}{route}</loc><lastmod>2026-12-02</lastmod></url>" for route in NEW.values())
    check(old_sitemap.count("</urlset>") == 1, "sitemap closure")
    changes[sitemap] = old_sitemap.replace("</urlset>", addition+"</urlset>", 1)
    check(h.sitemap_urls(changes[sitemap]) == old_urls | {BASE+p for p in NEW.values()}, "sitemap additions only")
    changes[llms] = old_llms+GEO
    changes[ASSET] = consent_source()
    before_files = {p: hashlib.sha256(p.read_bytes()).digest() for p in ROOT.rglob("*") if p.is_file()}
    for path, content in changes.items():
        write(path, content)
    check(all(p.exists() and (p in changes or hashlib.sha256(p.read_bytes()).digest() == digest) for p, digest in before_files.items()), "unrelated file drift")
    check({p for p in ROOT.rglob("*") if p.is_file()}-set(before_files) == {page(p) for p in NEW.values()} | {ASSET}, "unexpected added files")
    verify()
    print("PASS Phase 251: protected existing bytes; only five FLY alternate/language additions, ten discovery links, two new pages, isolated consent, sitemap and appended llms block")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--verify"]:
        verify()
    elif not sys.argv[1:]:
        run()
    else:
        raise SystemExit("usage: phase251_ru_zh_fly.py [--verify]")
