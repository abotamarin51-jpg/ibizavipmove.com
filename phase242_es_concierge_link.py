"""One contextual link from Spanish Services to Spanish Private Concierge.

Fail closed on unexpected source, duplicate links, canonical or language drift.
No other generated page, metadata, tracking, sitemap or contact route is changed.
"""
from pathlib import Path
import re
import sys
from html.parser import HTMLParser

ROOT = Path("_site")
SOURCE = ROOT / "es/servicios/index.html"
DESTINATION = ROOT / "es/concierge-privado-ibiza/index.html"
ORIGIN = "https://ibizavipmove.com"
SOURCE_PATH = "/es/servicios/"
DEST_PATH = "/es/concierge-privado-ibiza/"
OLD = ("<p>Utiliza el concierge en lugar de gestionar cada categoría por separado. "
       "Comparte fechas, invitados y prioridades; aclaramos las piezas y continuamos en privado.</p>")
NEW = OLD.replace("el concierge", 'el <a class="text-link" href="/es/concierge-privado-ibiza/">concierge privado</a>', 1)


def require(condition, message):
    if not condition:
        raise SystemExit("Spanish concierge link: " + message)


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.canonicals = []
        self.noindex = False
        self.main_depth = 0
        self.main_count = 0
        self.target_links = 0
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href"))
        elif tag == "meta" and a.get("name", "").lower() in {"robots", "googlebot"}:
            self.noindex |= bool(re.search(r"\b(noindex|none)\b", a.get("content", ""), re.I))
        elif tag == "main":
            self.main_depth += 1
            self.main_count += 1
        elif tag == "a" and self.main_depth and a.get("href") in {DEST_PATH, ORIGIN + DEST_PATH}:
            self.target_links += 1

    def handle_endtag(self, tag):
        if tag == "main":
            self.main_depth -= 1


def identity(html, route):
    p = Page(html)
    require(p.lang == "es" and p.canonicals == [ORIGIN + route] and not p.noindex,
            "unexpected language, canonical or robots: " + route)
    require(p.main_count == 1 and p.main_depth == 0, "missing or unbalanced main: " + route)
    return p


def transform(html, destination):
    before = identity(html, SOURCE_PATH)
    identity(destination, DEST_PATH)
    if html.count(NEW) == 1 and html.count(OLD) == 0:
        require(before.target_links == 1, "duplicate or missing contextual link")
        return html
    require(html.count(OLD) == 1 and NEW not in html and before.target_links == 0,
            "expected one original paragraph and no main-content destination link")
    updated = html.replace(OLD, NEW, 1)
    require(updated.replace(NEW, OLD, 1) == html, "unrelated HTML drift")
    require(updated.split("</head>", 1)[0] == html.split("</head>", 1)[0],
            "metadata or structured data in head changed")
    require(identity(updated, SOURCE_PATH).target_links == 1, "expected exactly one main-content link")
    return updated


def enhance():
    original = SOURCE.read_bytes().decode("utf-8")
    destination = DESTINATION.read_bytes().decode("utf-8")
    updated = transform(original, destination)
    require(transform(updated, destination) == updated, "not idempotent")
    if updated != original:
        SOURCE.write_bytes(updated.encode("utf-8"))
    print("PASS: Spanish Services — single contextual Concierge link, unchanged head and other HTML, idempotent")


def verify():
    html = SOURCE.read_bytes().decode("utf-8")
    destination = DESTINATION.read_bytes().decode("utf-8")
    require(html.count(NEW) == 1 and html.count(OLD) == 0, "final compiled paragraph missing")
    require(transform(html, destination) == html, "final output not idempotent")
    print("PASS: final compiled Spanish Services and Concierge canonical/link verification")


if __name__ == "__main__":
    if sys.argv[1:] == ["--verify"]:
        verify()
    elif not sys.argv[1:]:
        enhance()
    else:
        raise SystemExit("Usage: phase242_es_concierge_link.py [--verify]")
