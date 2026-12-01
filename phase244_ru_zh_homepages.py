"""Add exactly two localized homepages after the legacy five-language build.
Existing page bytes may change only by two reciprocal alternate tags and a
footer language pathway on the five equivalent homepages. Preserve all services.
"""
from pathlib import Path
from html import escape, unescape
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path("_site")
BASE = "https://ibizavipmove.com"
HOMES = {"en": "/", "es": "/es/", "fr": "/fr/", "de": "/de/", "ar": "/ar/", "ru": "/ru/", "zh-Hans": "/zh/"}
LABELS = ["English", "Español", "Français", "Deutsch", "العربية", "Русский", "简体中文"]
NEW = {"ru": "/ru/", "zh-Hans": "/zh/"}
DATA = json.loads(Path("editorial-assets/ru-zh-homepages.json").read_text(encoding="utf-8"))
ORG = BASE + "/#organization"
WA = "https://wa.me/34600703303"
MAIL = "partnership@ibizavipmove.com"
CONSENT_SOURCE = Path("phase244-local-consent.js")
CONSENT_ASSET = ROOT / "assets/phase244-local-consent.js"
CONSENT_TAG = '<script defer src="/assets/phase244-local-consent.js?v=1"></script>'
TEL = "tel:+34600703303"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
ALT_RE = re.compile(r'<link\b[^>]*\brel="alternate"[^>]*\bhreflang="([^"]+)"[^>]*\bhref="([^"]+)"[^>]*>', re.I)
NEW_ALT = ''.join(f'<link rel="alternate" hreflang="{k}" href="{BASE}{p}">' for k,p in NEW.items())
NAV_ADD = '<div class="ivm-ru-zh-languages" style="display:flex;flex-wrap:wrap;justify-content:center;gap:16px;padding:12px"><a lang="ru" hreflang="ru" href="/ru/">Русский</a><a lang="zh-Hans" hreflang="zh-Hans" href="/zh/">简体中文</a></div>'
LLMS_ADD = '\n## Additional localized homepages\n- [Russian homepage](https://ibizavipmove.com/ru/)\n- [Simplified Chinese homepage](https://ibizavipmove.com/zh/)\nThese two languages currently have homepages only; detailed service pages remain in the original five languages.\n'


def require(ok, msg):
    if not ok:
        raise SystemExit("Phase 244: " + msg)


def page(path):
    return ROOT / path.strip("/") / "index.html" if path != "/" else ROOT / "index.html"


def read(path):
    return path.read_bytes().decode("utf-8")


def write(path, html):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(html.encode("utf-8"))


def sitemap_urls(xml):
    root = ET.fromstring(xml)
    rows = [x.text for x in root.findall("s:url/s:loc", NS)]
    require(len(rows) == len(set(rows)), "duplicate sitemap entries")
    return set(rows)


def expected_alts():
    return {**{k: BASE + p for k,p in HOMES.items()}, "x-default": BASE + "/"}


def alts(html):
    rows = ALT_RE.findall(html)
    require(len(rows) == len(dict(rows)), "duplicate hreflang")
    return dict(rows)


def extend_home(html, lang):
    require(f'<link rel="canonical" href="{BASE}{HOMES[lang]}">' in html, "home canonical drift")
    require(alts(html) == {k:v for k,v in expected_alts().items() if k not in NEW}, "legacy home alternates changed")
    require(html.count("</head>") == 1 and html.count("</footer>") == 1 and NAV_ADD not in html, "unexpected home boundaries")
    out = html.replace("</head>", NEW_ALT + "</head>", 1).replace("</footer>", NAV_ADD + "</footer>", 1)
    require(out.replace(NEW_ALT,"",1).replace(NAV_ADD,"",1) == html, "unrelated existing homepage byte drift")
    require(alts(out) == expected_alts(), "new home hreflang mismatch")
    return out


def render(t, route, stylesheet):
    e = escape
    url = BASE + route
    lang = t["lang"]
    wa = WA + "?text=" + quote(t["message"])
    email = "mailto:" + MAIL + "?subject=" + quote("Ibiza VIP Move — " + t["h1"]) + "&body=" + quote(t["message"])
    links = ''.join(f'<a lang="{k}" hreflang="{k}" href="{p}"' + (' aria-current="page"' if k == lang else '') + f'>{label}</a>' for (k,p),label in zip(HOMES.items(),LABELS))
    alt_tags = ''.join(f'<link rel="alternate" hreflang="{k}" href="{p}">' for k,p in expected_alts().items())
    schema = {"@context":"https://schema.org","@type":"WebPage","@id":url+"#webpage","url":url,"name":t["title"],"description":t["desc"],"inLanguage":lang,"isPartOf":{"@id":BASE+"/#website"},"about":{"@id":ORG},"publisher":{"@id":ORG}}
    def btn(href, label, cls="dark"):
        return f'<a class="btn {cls}" href="{e(href,quote=True)}">{e(label)}</a>'
    def cards(items):
        return ''.join(f'<div><h3>{e(a)}</h3><p>{e(b)}</p></div>' for a,b in items)
    def section(heading, text):
        return f'<section class="editorial"><div><h2>{e(heading)}</h2></div><div><p>{e(text)}</p></div></section>'
    actions = btn(email,t["mail"],"gold") + btn(wa,"WhatsApp 24/7")
    if lang == "ru":
        actions = btn(wa,t["cta"],"gold") + btn(email,t["mail"])
    css = '''<style>.ivm-local-home{font-family:Manrope,Arial,"Noto Sans","Noto Sans SC","Microsoft YaHei","PingFang SC",sans-serif}.ivm-local-home h1,.ivm-local-home h2,.ivm-local-home h3{font-family:inherit;overflow-wrap:anywhere;letter-spacing:normal}.ivm-local-home .ivm-local-top{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;padding:16px 5%;background:#090e13;color:#fff}.ivm-local-home .ivm-local-top a{color:inherit}.ivm-local-home .ivm-local-top img{width:160px;height:auto;max-width:100%}.ivm-local-home .ivm-local-langs,.ivm-local-home .ivm-local-actions{display:flex;flex-wrap:wrap;gap:12px;align-items:center}.ivm-local-home .ivm-local-hero{background:#090e13;color:#fff;padding:40px 5%;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-items:center;gap:28px}.ivm-local-home .ivm-local-hero img{width:100%;height:auto;display:block}.ivm-local-home .ivm-local-hero h1{font-size:clamp(2rem,4vw,3.8rem);line-height:1.15;color:inherit}.ivm-local-home .ivm-local-hero p{color:inherit}.ivm-local-home .ivm-local-actions a{white-space:normal;max-width:100%;overflow-wrap:anywhere}.ivm-local-home .ivm-local-hero .btn.dark{background:#fff;color:#090e13}.ivm-local-home .ivm-local-faq{padding:40px 5%}.ivm-local-home .ivm-local-faq article{margin:16px 0}.ivm-local-home footer a{overflow-wrap:anywhere}.ivm-local-home .ivm-local-top a:focus-visible,.ivm-local-home a:focus-visible{outline:2px solid #c5a36b;outline-offset:3px}@media(max-width:700px){.ivm-local-home .ivm-local-hero{grid-template-columns:1fr;padding:28px 5%}.ivm-local-home .ivm-local-langs{font-size:14px}.ivm-local-home .ivm-local-actions{align-items:flex-start}}</style>'''
    image = "/assets/images/hero-desktop.jpg"
    head = f'<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>{e(t["title"])}</title><meta name="description" content="{e(t["desc"],quote=True)}"><meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{url}">{alt_tags}<link rel="icon" type="image/png" href="/favicon.png"><meta property="og:type" content="website"><meta property="og:site_name" content="Ibiza VIP Move"><meta property="og:title" content="{e(t["title"],quote=True)}"><meta property="og:description" content="{e(t["desc"],quote=True)}"><meta property="og:url" content="{url}"><meta property="og:locale" content="{t["locale"]}"><meta property="og:image" content="{BASE}{image}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(t["title"],quote=True)}"><meta name="twitter:description" content="{e(t["desc"],quote=True)}"><meta name="twitter:image" content="{BASE}{image}"><link rel="stylesheet" href="{stylesheet}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False)}</script>{css}'
    header = f'<a class="ivm-skip-link" href="#main-content">{e(t["skip"])}</a><header class="ivm-local-top"><a href="{route}"><img src="/assets/brand-logo.svg" alt="Ibiza VIP Move" width="160" height="35"></a><div class="ivm-local-langs" aria-label="{e(t["language"])}">{links}</div></header>'
    hero = f'<section class="ivm-local-hero"><div><div class="kicker light">{e(t["kicker"])}</div><h1>{e(t["h1"])}</h1><p>{e(t["lead"])}</p><div class="ivm-local-actions">{actions}</div></div><picture><source media="(max-width:700px)" srcset="/assets/images/hero-mobile.jpg" width="900" height="1250"><img src="{image}" alt="{e(t["heroAlt"])}" width="2000" height="1273" decoding="async" fetchpriority="high"></picture></section>'
    experiences = f'<section class="dark-panel"><h2>{e(t["introHeading"])}</h2><p>{e(t["intro"])}</p><div class="trust-grid">{cards(t["experiences"])}</div></section>'
    services = f'<section class="dark-panel"><h2>{e(t["servicesHeading"])}</h2><div class="trust-grid">{cards(t["services"])}</div><p><a href="/services/" hreflang="en">{e(t["english"])}</a></p></section>'
    proof = f'<section class="editorial"><div><h2>{e(t["proofHeading"])}</h2></div><div><p>{e(t["proof"])}</p><a class="text-link" href="/case-studies/weekend-concierge-two-guests/" hreflang="en">{e(t["proofLink"])}</a></div></section>'
    steps = ''.join(f'<article><span>{i:02d}</span><p>{e(s)}</p></article>' for i,s in enumerate(t["steps"],1))
    process = f'<section class="process"><h2>{e(t["processHeading"])}</h2><div class="process-grid">{steps}</div></section>'
    faq = '<section class="ivm-local-faq"><h2>'+e(t["faqHeading"])+'</h2>'+''.join(f'<article><h3>{e(q)}</h3><p>{e(a)}</p></article>' for q,a in t["faq"])+'</section>'
    closing = f'<section class="closing-simple"><h2>{e(t["closing"])}</h2><p>{e(t["closingText"])}</p><div class="ivm-local-actions" style="justify-content:center">{actions}</div></section>'
    footer = f'<footer><div class="footer-grid"><div><strong>Ibiza VIP Move</strong><p>{e(t["serviceArea"])}</p></div><div><h4>{e(t["contact"])}</h4><a href="{TEL}">+34 600 703 303</a><a href="mailto:{MAIL}">{MAIL}</a><a href="{WA}">WhatsApp 24/7</a></div><div><h4>{e(t["language"])}</h4><div class="ivm-local-langs">{links}</div><a href="/privacy/" hreflang="en">{e(t["privacy"])}</a><a href="/terms/" hreflang="en">{e(t["terms"])}</a></div></div><div class="footer-bottom">© 2026 Ibiza VIP Move</div></footer>'
    return '<!doctype html><html lang="'+lang+'" dir="ltr"><head>'+head+'</head><body class="ivm-local-home">'+header+'<main id="main-content">'+hero+experiences+services+section(t["trustHeading"],t["trust"])+section(t["officeHeading"],t["office"])+proof+process+faq+closing+'</main>'+footer+CONSENT_TAG+'</body></html>'


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.hrefs = []
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.append(dict(attrs).get("href",""))


def verify():
    urls = sitemap_urls(read(ROOT/"sitemap.xml"))
    require(len(urls) == 172 and all(BASE+p in urls for p in NEW.values()), "expected 170 existing + 2 new canonicals")
    for lang,route in HOMES.items():
        html = read(page(route))
        require(alts(html) == expected_alts(), "reciprocal home alternates: "+route)
        require(f'<link rel="canonical" href="{BASE}{route}">' in html, "canonical: "+route)
        if lang not in NEW:
            require(html.count(NAV_ADD)==1, "language discovery missing: "+route)
            continue
        require(f'<html lang="{lang}"' in html and html.count("<h1>")==1, "language or H1")
        schemas = [json.loads(s) for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>',html,re.S)]
        require(len(schemas)==1 and schemas[0]["inLanguage"]==lang and schemas[0]["about"]["@id"]==ORG, "schema identity")
        require(html.count(CONSENT_TAG)==1 and '/assets/analytics-consent.js' not in html, "localized consent must be unique")
        require('href="/favicon.png"' in html and 'srcset="/assets/images/hero-mobile.jpg"' in html, "responsive image/favicon")
        require((ROOT/"favicon.png").is_file() and (ROOT/"assets/images/hero-mobile.jpg").is_file(), "missing responsive assets")
        hrefs = Links(html).hrefs
        require(any(h.startswith(WA+"?text=") for h in hrefs) and any(h.startswith("mailto:"+MAIL+"?") for h in hrefs), "contact routes")
        for href in hrefs:
            if href.startswith("/"):
                require(page(urlsplit(href).path).exists(), "missing destination "+href)
        for tag in re.findall(r'<img\b[^>]*src="([^"]+)"',html):
            require((ROOT/tag.lstrip("/")).exists(), "missing image "+tag)
    require(CONSENT_ASSET.is_file() and CONSENT_ASSET.read_bytes()==CONSENT_SOURCE.read_bytes(), "localized consent asset drift")
    require(LLMS_ADD in read(ROOT/"llms.txt"), "GEO discovery missing")
    print("PASS Phase 244: 172 URLs, seven reciprocal homepage alternatives, localized schema, links and contact routes")


def run():
    sm = ROOT/"sitemap.xml"
    llms = ROOT/"llms.txt"
    original_sm = read(sm)
    old_urls = sitemap_urls(original_sm)
    if len(old_urls)==172:
        verify()
        return
    require(len(old_urls)==170 and not any(BASE+p in old_urls for p in NEW.values()), "unexpected baseline sitemap")
    require(not any(page(p).exists() for p in NEW.values()), "new pages already exist")
    original_llms = read(llms)
    require(LLMS_ADD not in original_llms and "Languages published: English, Spanish, French, German and Arabic" in original_llms, "unexpected llms baseline")
    existing = {page(p): read(page(p)) for k,p in HOMES.items() if k not in NEW}
    css = re.findall(r'<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"',existing[page("/fr/")],re.I)
    css = [x for x in css if x.startswith("/assets/bundles/")]
    require(len(css)==1 and (ROOT/urlsplit(css[0]).path.lstrip("/")).exists(), "existing CSS bundle missing")
    changes = {page(p):extend_home(existing[page(p)],k) for k,p in HOMES.items() if k not in NEW}
    for k,p in NEW.items():
        changes[page(p)] = render(DATA["ru" if k=="ru" else "zh"],p,css[0])
    addition = ''.join(f'<url><loc>{BASE}{p}</loc><lastmod>2026-12-01</lastmod></url>' for p in NEW.values())
    require(original_sm.count("</urlset>")==1, "sitemap closure")
    updated_sm = original_sm.replace("</urlset>",addition+"</urlset>",1)
    require(sitemap_urls(updated_sm)==old_urls|{BASE+p for p in NEW.values()}, "sitemap lost URLs")
    # Keep the existing five-language catalog text intact; qualify it explicitly.
    updated_llms = original_llms.replace("Languages published: English, Spanish, French, German and Arabic", "Languages published: English, Spanish, French, German and Arabic (full service catalog); Russian and Simplified Chinese (homepages only)",1)+LLMS_ADD
    require(updated_llms.count(LLMS_ADD)==1, "GEO update")
    require(not CONSENT_ASSET.exists(), "unexpected localized consent asset already exists")
    require(CONSENT_SOURCE.is_file(), "localized consent source missing")
    allowed = set(changes)|{sm,llms,CONSENT_ASSET}
    protected = {p:hashlib.sha256(p.read_bytes()).digest() for p in ROOT.rglob("*") if p.is_file() and p not in allowed}
    for p,html in changes.items():
        write(p,html)
    write(sm,updated_sm)
    write(llms,updated_llms)
    CONSENT_ASSET.write_bytes(CONSENT_SOURCE.read_bytes())
    require(all(p.is_file() and hashlib.sha256(p.read_bytes()).digest()==digest for p,digest in protected.items()), "unrelated built files changed")
    verify()
    print("PASS Phase 244: all other generated files byte-identical; only five home alternate/navigation additions, two new homes, sitemap and llms.txt")


if __name__ == "__main__":
    if sys.argv[1:] == ["--verify"]:
        verify()
    elif not sys.argv[1:]:
        run()
    else:
        raise SystemExit("Usage: phase244_ru_zh_homepages.py [--verify]")
