"""Independent, offline preservation gate for the additive RU/ZH FLY stage.

Run --capture after phase 250 verifies its 182-URL output, then --verify after
phase 251. Run the generator again and --verify again to compare a second
output with the first verified candidate. This module never writes into _site
and does not import the generator or any earlier build stage.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


BASE = "https://ibizavipmove.com"
BASE_COMMIT = "ddd90f4e0e0c4d5c2d27da744c4009dfe8aae1e8"
OLD_ROUTES = {
    "en": "/private-aviation-ibiza/",
    "es": "/es/aviacion-privada-ibiza/",
    "fr": "/fr/aviation-privee-ibiza/",
    "de": "/de/private-aviation-ibiza/",
    "ar": "/ar/private-aviation-ibiza/",
}
NEW_ROUTES = {"ru": "/ru/private-aviation-ibiza/", "zh-Hans": "/zh/private-aviation-ibiza/"}
HOMES = {"ru": "/ru/", "zh-Hans": "/zh/"}
DISCOVERY_ROUTES = {
    f"/{prefix}/{slug}" if slug else f"/{prefix}/": lang
    for prefix, lang in (("ru", "ru"), ("zh", "zh-Hans"))
    for slug in ("", "private-concierge-ibiza/", "luxury-villas-ibiza/",
                 "yacht-charter-ibiza/", "private-chauffeur-ibiza/")
}
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
MAPS_URL = "https://maps.app.goo.gl/z1z9RaegNvDc8YFb9?g_st=ic"
CONSENT_FILE = "assets/phase251-fly-consent.js"
CONSENT_SOURCE = "assets/phase244-local-consent.js"
CONSENT_CONTEXT = "Private aviation coordination in Ibiza"
MARKER_NAMES = ("alternates", "languages", "discovery")
GEO_ADDITION = (
    "\n## Localized private aviation coordination\n"
    "- [Частная авиация на Ибице](https://ibizavipmove.com/ru/private-aviation-ibiza/)\n"
    "- [伊维萨私人航空礼宾](https://ibizavipmove.com/zh/private-aviation-ibiza/)\n"
    "Russian and Simplified Chinese also have private aviation coordination pages; "
    "the existing service catalog and business identity remain unchanged.\n"
)


class GateError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise GateError(message)


def page_path(route):
    return route.strip("/") + "/index.html" if route != "/" else "index.html"


OLD_PAGES = {page_path(route) for route in OLD_ROUTES.values()}
DISCOVERY_PAGES = {page_path(route): lang for route, lang in DISCOVERY_ROUTES.items()}
ALLOWED_EXISTING = OLD_PAGES | set(DISCOVERY_PAGES) | {"sitemap.xml", "llms.txt"}
NEW_FILES = {page_path(route) for route in NEW_ROUTES.values()} | {CONSENT_FILE}
EXPECTED_ALTERNATES = {**{k: BASE + p for k, p in OLD_ROUTES.items()},
                       **{k: BASE + p for k, p in NEW_ROUTES.items()},
                       "x-default": BASE + OLD_ROUTES["en"]}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def read_files(root):
    require(root.is_dir(), f"missing site root: {root}")
    paths = sorted(root.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "symlinks are outside the preservation contract")
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in paths if p.is_file()}


def sitemap_urls(content):
    try:
        tree = ET.fromstring(content)
    except ET.ParseError as exc:
        raise GateError(f"invalid sitemap XML: {exc}") from exc
    require(tree.tag == f"{{{SITEMAP_NAMESPACE}}}urlset", "unexpected sitemap root")
    rows = [node.text for node in tree.findall(
        f"{{{SITEMAP_NAMESPACE}}}url/{{{SITEMAP_NAMESPACE}}}loc")]
    require(all(isinstance(u, str) and u.startswith(BASE + "/") for u in rows),
            "sitemap contains a missing or foreign URL")
    require(len(rows) == len(set(rows)), "duplicate sitemap URL")
    for url in rows:
        parts = urlsplit(url)
        require(parts.scheme == "https" and parts.netloc == "ibizavipmove.com"
                and not parts.query and not parts.fragment and parts.path.endswith("/"),
                f"noncanonical sitemap URL: {url}")
    return rows


class Page(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title = []
        self.h1 = []
        self.canonicals = []
        self.alternates = []
        self.metas = []
        self.links = []
        self.scripts = []
        self.schemas = []
        self._title = False
        self._h1 = False
        self._json = None
        self.feed(content.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._title = True
            self.title.append("")
        elif tag == "h1":
            self._h1 = True
            self.h1.append("")
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonicals.append(a.get("href"))
        elif tag == "link" and a.get("rel") == "alternate" and a.get("hreflang"):
            self.alternates.append([a["hreflang"], a.get("href")])
        elif tag == "meta":
            self.metas.append(sorted(attrs))
        elif tag == "a":
            self.links.append(sorted(attrs))
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(a["src"])
            if a.get("type") == "application/ld+json":
                self._json = ""

    def handle_endtag(self, tag):
        if tag == "title":
            self._title = False
        elif tag == "h1":
            self._h1 = False
        elif tag == "script" and self._json is not None:
            try:
                self.schemas.append(json.loads(self._json))
            except json.JSONDecodeError as exc:
                raise GateError(f"invalid JSON-LD: {exc}") from exc
            self._json = None

    def handle_data(self, data):
        if self._title:
            self.title[-1] += data
        if self._h1:
            self.h1[-1] += data
        if self._json is not None:
            self._json += data

    def critical(self):
        # JSON normalization makes capture and a later process compare the same
        # value types, including HTMLParser attribute tuples.
        return json.loads(json.dumps({
            "lang": self.lang, "title": self.title, "h1": self.h1,
            "canonicals": self.canonicals, "alternates": self.alternates,
            "metas": self.metas, "links": self.links, "scripts": self.scripts,
            "schema_sha256": digest(json.dumps(self.schemas, ensure_ascii=False,
                                               sort_keys=True).encode("utf-8")),
        }, ensure_ascii=False))


def check_indexable_page(content, url, explicit_robots=False):
    p = Page(content)
    require(p.canonicals == [url], f"self-canonical drift: {url}")
    require(len(p.title) == 1 and p.title[0].strip(), f"title missing/duplicated: {url}")
    require(len(p.h1) == 1 and p.h1[0].strip(), f"H1 missing/duplicated: {url}")
    robots = [dict(attrs).get("content", "") for attrs in p.metas
              if dict(attrs).get("name", "").lower() == "robots"]
    # Legacy pages can omit this optional tag; a few baseline pages also have
    # identical repeated index,follow tags. Exact byte/critical comparisons
    # preserve that existing state rather than silently repairing it here.
    tokens = {x.strip().lower() for value in robots for x in value.split(",")}
    require(not ({"noindex", "none"} & tokens), f"noindex introduced: {url}")
    if explicit_robots:
        require(len(robots) == 1 and {"index", "follow"} <= tokens,
                f"new page requires explicit index,follow: {url}")
    return p


class StrictFragment(HTMLParser):
    """Record all markup; reject comments, declarations and duplicate attrs."""
    def __init__(self, fragment):
        super().__init__(convert_charrefs=True)
        self.events = []
        self.feed(fragment)
        self.close()

    def handle_starttag(self, tag, attrs):
        require(len(attrs) == len(dict(attrs)), "duplicate attribute in an insertion")
        self.events.append(("start", tag, dict(attrs)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag != "link":
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        self.events.append(("end", tag))

    def handle_data(self, data):
        if data.strip():
            self.events.append(("text", data))

    def handle_comment(self, data):
        raise GateError("nested comment in an insertion")

    def handle_decl(self, decl):
        raise GateError("declaration in an insertion")

    def handle_pi(self, data):
        raise GateError("processing instruction in an insertion")


def validate_insertion(name, text, lang=None):
    events = StrictFragment(text).events
    if name == "alternates":
        expected = [("start", "link", {"rel": "alternate", "hreflang": k,
                     "href": BASE + route}) for k, route in NEW_ROUTES.items()]
        require(events == expected, "alternate insertion contains more than the two authorized tags")
    elif name == "languages":
        expected = []
        for k, route, code, label in (("ru", NEW_ROUTES["ru"], "RU", "Русский"),
                                     ("zh-Hans", NEW_ROUTES["zh-Hans"], "ZH", "简体中文")):
            expected += [
                ("start", "a", {"href": BASE + route, "hreflang": k, "lang": k}),
                ("start", "b", {}), ("text", code), ("end", "b"),
                ("start", "small", {}), ("text", label), ("end", "small"),
                ("end", "a"),
            ]
        require(events == expected, "language insertion differs from the two authorized visible links")
    else:
        require(lang in NEW_ROUTES, "discovery insertion has no known language")
        require(len(events) == 5, "discovery insertion must contain one paragraph and one text link")
        require(events[0][0:2] == ("start", "p"), "discovery paragraph missing")
        require(events[0][2] in ({}, {"class": "ivm-local-fly-link"}),
                "unexpected attributes on the discovery paragraph")
        require(events[1][0:2] == ("start", "a"), "discovery anchor missing")
        a = events[1][2]
        require(a in ({"href": NEW_ROUTES[lang]},
                      {"href": NEW_ROUTES[lang], "hreflang": lang}),
                "discovery anchor destination/attributes changed")
        require(events[2][0] == "text" and events[2][1].strip(), "empty discovery label")
        require(events[3:] == [("end", "a"), ("end", "p")],
                "extra markup in discovery insertion")


def strip_authorized_insertions(content, path):
    text = content.decode("utf-8")
    required = {"alternates", "languages"} if path in OLD_PAGES else {"discovery"}
    require(path in OLD_PAGES or path in DISCOVERY_PAGES, "unlisted HTML insertion target")
    for name in MARKER_NAMES:
        start = f"<!-- ivm-fly251-{name} -->"
        end = f"<!-- /ivm-fly251-{name} -->"
        count = 1 if name in required else 0
        require(text.count(start) == count and text.count(end) == count,
                f"insertion marker cardinality drift: {path} / {name}")
        if not count:
            continue
        first = text.index(start)
        last = text.index(end)
        require(first < last, f"reversed insertion markers: {path}")
        if name == "alternates":
            require(text.index("<head>") < first < last < text.index("</head>"),
                    f"alternates outside head: {path}")
        else:
            require(text.index("</head>") < first < last < text.index("</body>"),
                    f"visible insertion outside body: {path}")
        validate_insertion(name, text[first + len(start):last], DISCOVERY_PAGES.get(path))
        text = text[:first] + text[last + len(end):]
    require(not re.search(r"<!--\s*/?ivm-fly251-", text), f"unrecognized insertion marker: {path}")
    return text.encode("utf-8")


def check_maps(files):
    for name, kind in (("index.html", "home"), ("contact/index.html", "contact")):
        require(name in files, f"Maps anchor page missing: {name}")
        content = files[name].decode("utf-8")
        require(content.count(MAPS_URL) == 1
                and content.count(f'data-ivm-google-maps-profile="{kind}"') == 1,
                f"existing Maps link changed: {name}")
    # This gate preserves published links and identity; it does not inspect or
    # claim anything about the external Business Profile's status or ranking.


def check_new_pages(files):
    banned_keys = {"aggregateRating", "review", "reviews", "offers", "price", "priceRange",
                   "priceCurrency", "address", "geo", "hasMap", "sameAs", "contactPoint",
                   "availableLanguage", "knowsLanguage", "openingHours"}

    def check_keys(value):
        if isinstance(value, dict):
            require(not (set(value) & banned_keys), "unapproved business identity/offer expansion in new schema")
            for child in value.values():
                check_keys(child)
        elif isinstance(value, list):
            for child in value:
                check_keys(child)

    for lang, route in NEW_ROUTES.items():
        url = BASE + route
        p = check_indexable_page(files[page_path(route)], url, explicit_robots=True)
        require(p.lang == lang, f"new page language drift: {route}")
        require(len(p.alternates) == 8 and dict(p.alternates) == EXPECTED_ALTERNATES,
                f"new page reciprocal alternatives differ: {route}")
        require(p.scripts == ["/" + CONSENT_FILE + "?v=1"], f"duplicate/foreign script on FLY: {route}")
        require(len(p.schemas) == 1 and isinstance(p.schemas[0], dict), f"new schema count: {route}")
        graph = p.schemas[0].get("@graph", [])
        require(len(graph) == 3 and {n.get("@type") for n in graph}
                == {"WebPage", "Service", "BreadcrumbList"}, f"new schema types: {route}")
        check_keys(graph)
        nodes = {n["@type"]: n for n in graph}
        web, service, crumb = (nodes[k] for k in ("WebPage", "Service", "BreadcrumbList"))
        org = {"@id": BASE + "/#organization"}
        require(web.get("url") == url and web.get("@id") == url + "#webpage"
                and web.get("inLanguage") == lang and web.get("publisher") == org
                and web.get("isPartOf") == {"@id": BASE + "/#website"}
                and web.get("about") == {"@id": url + "#service"}
                and web.get("breadcrumb") == {"@id": url + "#breadcrumb"},
                f"new WebPage identity drift: {route}")
        require(service.get("url") == url and service.get("@id") == url + "#service"
                and service.get("provider") == org
                and service.get("areaServed") == {"@type": "Place", "name": "Ibiza, Balearic Islands, Spain"}
                and service.get("name") and service.get("serviceType"), f"new Service identity drift: {route}")
        require(crumb.get("@id") == url + "#breadcrumb", f"breadcrumb identity drift: {route}")
        items = crumb.get("itemListElement", [])
        require(len(items) == 2 and [x.get("item") for x in items] == [BASE + HOMES[lang], url]
                and [x.get("position") for x in items] == [1, 2], f"breadcrumb path drift: {route}")
        links = [dict(attrs).get("href", "") for attrs in p.links]
        for prefix in ("https://wa.me/34600703303?text=", "mailto:partnership@ibizavipmove.com?", "tel:+34600703303"):
            require(any(h.startswith(prefix) for h in links), f"public contact changed/missing: {route} / {prefix}")
        require(all("ibizaprivatedrivers.com" not in h for h in links), f"cross-brand link introduced: {route}")

    source = files[CONSENT_SOURCE]
    needle = b"service_context: 'Private concierge in Ibiza'"
    require(source.count(needle) == 1, "unexpected shared consent source context")
    expected = source.replace(needle, f"service_context: '{CONSENT_CONTEXT}'".encode("utf-8"), 1)
    require(files[CONSENT_FILE] == expected, "FLY consent differs beyond its authorized context")


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def capture(root, evidence):
    files = read_files(root)
    require(len(files) >= 182, "baseline is missing compiled files")
    require(ALLOWED_EXISTING <= files.keys(), "baseline allowed-file list is incomplete")
    require(not (NEW_FILES & files.keys()), "FLY output already exists before capture")
    urls = sitemap_urls(files["sitemap.xml"])
    require(len(urls) == 182, f"baseline must contain 182 unique URLs, found {len(urls)}")
    require(not ({BASE + p for p in NEW_ROUTES.values()} & set(urls)), "FLY URLs already in baseline")
    critical = {}
    for url in urls:
        name = page_path(urlsplit(url).path)
        require(name in files, f"baseline sitemap page missing: {name}")
        critical[name] = check_indexable_page(files[name], url).critical()
    for path in ALLOWED_EXISTING:
        require(b"ivm-fly251-" not in files[path], f"FLY marker already present before capture: {path}")
    for route in OLD_ROUTES.values():
        p = Page(files[page_path(route)])
        expected = {**{k: BASE + v for k, v in OLD_ROUTES.items()}, "x-default": BASE + OLD_ROUTES["en"]}
        require(len(p.alternates) == 6 and dict(p.alternates) == expected,
                f"baseline aviation alternatives drift: {route}")
    check_maps(files)
    snapshot = {
        "format_version": 1, "base_commit": BASE_COMMIT, "captured_at": now(),
        "root": str(root), "file_count": len(files), "url_count": len(urls),
        "urls": urls, "hashes": {name: digest(b) for name, b in files.items()},
        "allowed_bytes_base64": {name: base64.b64encode(files[name]).decode("ascii")
                                 for name in sorted(ALLOWED_EXISTING)},
        "critical": critical,
    }
    write_json(evidence / "preservation-baseline.json", snapshot)
    for name in ("preservation-first-verified.json", "preservation-summary.json", "preservation-failure.json"):
        (evidence / name).unlink(missing_ok=True)
    print(f"PASS Phase 251 preservation capture: {len(files)} files, 182 URLs, 17 allowed original byte snapshots; no site writes")


def verify(root, evidence):
    path = evidence / "preservation-baseline.json"
    require(path.is_file(), "capture the phase-250 baseline before verifying FLY")
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    require(snapshot.get("format_version") == 1 and snapshot.get("base_commit") == BASE_COMMIT,
            "baseline version/commit mismatch")
    require(isinstance(snapshot.get("file_count"), int) and snapshot["file_count"] >= 182
            and snapshot.get("url_count") == 182,
            "baseline manifest count mismatch")
    hashes = snapshot["hashes"]
    originals = {name: base64.b64decode(value, validate=True)
                 for name, value in snapshot["allowed_bytes_base64"].items()}
    require(set(originals) == ALLOWED_EXISTING and len(hashes) == snapshot["file_count"], "baseline manifest scope mismatch")
    require(all(digest(content) == hashes[name] for name, content in originals.items()),
            "baseline original bytes/hash mismatch")
    files = read_files(root)
    require(set(hashes) <= files.keys(), "an existing compiled file was deleted")
    require(files.keys() - hashes.keys() == NEW_FILES, "unexpected new/missing compiled files")
    require(len(files) == snapshot["file_count"] + 3, "candidate file count must equal the captured baseline plus three")
    changed = {name for name, old_hash in hashes.items() if digest(files[name]) != old_hash}
    require(changed == ALLOWED_EXISTING, "changed compiled files differ from the 17-file allowlist: "
            + repr(sorted(changed ^ ALLOWED_EXISTING)))
    normalized = {}
    for name in sorted(OLD_PAGES | set(DISCOVERY_PAGES)):
        normalized[name] = strip_authorized_insertions(files[name], name)
        require(normalized[name] == originals[name], f"existing page changed beyond authorized insertions: {name}")
    sm = files["sitemap.xml"]
    for route in NEW_ROUTES.values():
        entry = f"<url><loc>{BASE}{route}</loc><lastmod>2026-12-02</lastmod></url>".encode("utf-8")
        require(sm.count(entry) == 1, "new sitemap record differs from its approved URL/date")
        sm = sm.replace(entry, b"", 1)
    require(sm == originals["sitemap.xml"], "old sitemap bytes/order/lastmod changed")
    require(files["llms.txt"] == originals["llms.txt"] + GEO_ADDITION.encode("utf-8"),
            "llms.txt differs beyond the exact appended FLY note")
    urls = sitemap_urls(files["sitemap.xml"])
    require(len(urls) == 184 and set(urls) == set(snapshot["urls"]) | {BASE + p for p in NEW_ROUTES.values()},
            "final sitemap is not exactly the original 182 plus two FLY URLs")
    for url in urls:
        name = page_path(urlsplit(url).path)
        require(name in files, f"final sitemap page missing: {name}")
        check_indexable_page(files[name], url)
        if name in snapshot["critical"]:
            current = Page(normalized.get(name, files[name])).critical()
            require(current == snapshot["critical"][name], f"existing SEO/schema/link signals drift: {name}")
    for route in OLD_ROUTES.values():
        p = Page(files[page_path(route)])
        require(len(p.alternates) == 8 and dict(p.alternates) == EXPECTED_ALTERNATES,
                f"legacy aviation hreflang reciprocity drift: {route}")
    check_maps(files)
    check_new_pages(files)
    candidate_hashes = {name: digest(content) for name, content in files.items()}
    first_path = evidence / "preservation-first-verified.json"
    repeated = first_path.is_file()
    if repeated:
        first = json.loads(first_path.read_text(encoding="utf-8"))
        require(first["hashes"] == candidate_hashes, "candidate output changed after its first successful verification")
    else:
        write_json(first_path, {"verified_at": now(), "hashes": candidate_hashes})
    summary = {
        "status": "pass", "verified_at": now(), "base_commit": BASE_COMMIT,
        "baseline_files": len(hashes), "candidate_files": len(files), "baseline_urls": 182, "candidate_urls": 184,
        "unchanged_existing_files": len(hashes) - len(changed), "authorized_changed_existing_files": sorted(changed),
        "new_files": sorted(NEW_FILES), "originals_preserved_after_exact_insertions": True,
        "maps_home_contact_unchanged": True, "all_original_self_canonicals_preserved": True,
        "all_original_seo_schema_and_links_preserved_except_explicit_insertions": True,
        "seven_language_fly_hreflang_verified": True, "localized_identity_and_single_consent_verified": True,
        "repeat_output_identical": repeated,
        "repeat_note": "Compare after rerunning the generator to establish idempotence; the checker itself does not run it.",
        "network_used": False, "site_writes": False,
    }
    write_json(evidence / "preservation-summary.json", summary)
    (evidence / "preservation-failure.json").unlink(missing_ok=True)
    suffix = "; repeated output byte-identical" if repeated else "; first candidate snapshot recorded"
    print(f"PASS Phase 251 preservation: {len(hashes)} existing files retained; "
          f"{len(hashes) - len(changed)} byte-identical; "
          "17 exact authorized deltas; 3 new files; 182 to 184 URLs; Maps/NAP/schema protected" + suffix)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--capture", action="store_true")
    action.add_argument("--verify", action="store_true")
    parser.add_argument("--root", "--site-root", type=Path, default=Path("_site"))
    parser.add_argument("--evidence-dir", "--evidencedir", type=Path,
                        default=Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "ivm-fly-review")
    args = parser.parse_args(argv)
    root, evidence = args.root.resolve(), args.evidence_dir.resolve()
    try:
        require(evidence != root and root not in evidence.parents, "evidence directory must remain outside the generated site")
        evidence.mkdir(parents=True, exist_ok=True)
        if args.capture:
            capture(root, evidence)
        else:
            verify(root, evidence)
    except (GateError, KeyError, ValueError, UnicodeError, OSError) as exc:
        if evidence.is_dir() and evidence != root and root not in evidence.parents:
            write_json(evidence / "preservation-failure.json", {"status": "fail", "at": now(), "reason": str(exc)})
        print("FAIL Phase 251 preservation: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
