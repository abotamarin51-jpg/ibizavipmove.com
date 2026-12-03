"""Phase 245: two localized concierge service pages; strictly additive baseline."""
import hashlib
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
import phase244_ru_zh_homepages as h

ROOT, BASE, read, write, page, require = h.ROOT,h.BASE,h.read,h.write,h.page,h.require
ROUTES = {"en":"/private-concierge-ibiza/","es":"/es/concierge-privado-ibiza/","fr":"/fr/conciergerie-privee-ibiza/","de":"/de/privater-concierge-ibiza/","ar":"/ar/private-concierge-ibiza/","ru":"/ru/private-concierge-ibiza/","zh-Hans":"/zh/private-concierge-ibiza/"}
NEW = {"ru":ROUTES["ru"],"zh-Hans":ROUTES["zh-Hans"]}
DATA = json.loads(Path("editorial-assets/ru-zh-private-concierge.json").read_text(encoding="utf-8"))
OLD = {**{k:BASE+p for k,p in ROUTES.items() if k not in NEW},"x-default":BASE+ROUTES["en"]}
EXPECTED = {**OLD,**{k:BASE+p for k,p in NEW.items()}}
ADD = ''.join(f'<link rel="alternate" hreflang="{k}" href="{BASE}{p}">' for k,p in NEW.items())
OLD_SCOPE = "Russian and Simplified Chinese (homepages only)"
NEW_SCOPE = "Russian and Simplified Chinese (homepages and private concierge service)"
OLD_DETAIL = "These two languages currently have homepages only; detailed service pages remain in the original five languages."
NEW_DETAIL = "Russian and Simplified Chinese have homepages and dedicated private concierge pages; the full service catalog remains in the original five languages."
GEO = '\n## Localized private concierge services\n- [Частный консьерж на Ибице]('+BASE+NEW["ru"]+')\n- [伊比萨岛私人礼宾服务]('+BASE+NEW["zh-Hans"]+')\n'
def check(ok,msg):
    require(ok,"Phase 245: "+msg)
def localized(k):
    return DATA["ru" if k=="ru" else "zh"]
def home_add(k):
    return '<p class="ivm-local-concierge-link"><a href="'+NEW[k]+'">'+escape(localized(k)["homeLink"])+'</a></p>'
def render(k,css):
    t = {**h.DATA["ru" if k=="ru" else "zh"],**localized(k)}
    # Render the existing, tested header/hero/footer and consent shell; replace only the main content.
    shell = h.render({**t,"services":[x[:2] for x in t["services"]]},NEW[k],css)
    head = shell.split('</head>',1)[0]
    old_alt = ''.join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang,url in h.expected_alts().items())
    check(head.count(old_alt)==1,"home shell alternate tags drift")
    head=head.replace(old_alt,''.join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang,url in EXPECTED.items()),1)
    url=BASE+NEW[k]
    org={"@id":h.ORG}
    graph={"@context":"https://schema.org","@graph":[{"@type":"WebPage","@id":url+"#webpage","url":url,"name":t["title"],"description":t["desc"],"inLanguage":k,"isPartOf":{"@id":BASE+"/#website"},"publisher":org,"about":{"@id":url+"#service"},"breadcrumb":{"@id":url+"#breadcrumb"}},{"@type":"Service","@id":url+"#service","url":url,"name":t["serviceName"],"description":t["desc"],"provider":org,"areaServed":{"@type":"Place","name":"Ibiza, Balearic Islands, Spain"},"serviceType":t["serviceName"]},{"@type":"BreadcrumbList","@id":url+"#breadcrumb","itemListElement":[{"@type":"ListItem","position":1,"name":t["homeLabel"],"item":BASE+h.HOMES[k]},{"@type":"ListItem","position":2,"name":t["serviceName"],"item":url}]}]}
    head,n=re.subn(r'<script type="application/ld\+json">.*?</script>',lambda _: '<script type="application/ld+json">'+json.dumps(graph,ensure_ascii=False)+'</script>',head,flags=re.S)
    check(n==1,"schema shell drift")
    head += '<style>.ivm-local-home .ivm-concierge-body{max-width:1120px;margin:auto;padding:32px 5%;overflow-wrap:anywhere}.ivm-concierge-body section{padding:24px 0}.ivm-concierge-body h2{font-size:clamp(1.5rem,3vw,2.4rem);line-height:1.3}.ivm-concierge-body h3{line-height:1.4}.ivm-concierge-body p,.ivm-concierge-body li{line-height:1.8}.ivm-concierge-body .ivm-concierge-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}.ivm-concierge-body .ivm-concierge-grid article{border-top:1px solid #c5a36b;padding-top:16px}.ivm-concierge-body a{overflow-wrap:anywhere}.ivm-local-home .ivm-breadcrumb{padding:14px 5%;font-size:14px}@media(max-width:700px){.ivm-concierge-body .ivm-concierge-grid{grid-template-columns:1fr}}</style>'
    body=shell.split('</head>',1)[1]
    hero_end='</picture></section>'
    check(body.count(hero_end)==1,"hero shell boundary")
    top=body.split(hero_end,1)[0]+hero_end
    # Link the logo back to the local homepage; the language selector targets equivalent service pages.
    top=top.replace(f'<a href="{NEW[k]}"><img',f'<a href="{h.HOMES[k]}"><img',1)
    footer=body.split('</main>',1)[1]
    closing=body[body.index('<section class="closing-simple">'):body.index('</main>')]
    def change_nav(s):
        for lang,route in h.HOMES.items():
            s=s.replace(f'hreflang="{lang}" href="{route}"',f'hreflang="{lang}" href="{ROUTES[lang]}"')
        # h.render sets aria-current on the same language.
        return s
    top=change_nav(top)
    footer=change_nav(footer)
    footer=footer.replace('</footer>',f'<p><a href="/cookies/" hreflang="en" lang="en">{escape(t["cookie"])}</a></p></footer>',1)
    e=escape
    def link(path,label,english=True):
        return f'<a class="text-link" href="{path}"'+(' hreflang="en"' if english else '')+f'>{e(label)}</a>'
    def section(heading,paragraph,extra=""):
        return f'<section><h2>{e(heading)}</h2><p>{e(paragraph)}</p>{extra}</section>'
    cards=''.join(f'<article><h3>{e(a)}</h3><p>{e(b)}</p>{link(p,label)}</article>' for (a,b,p),label in zip(t["services"],t["serviceLinks"]))
    timeline=''.join(f'<article><h3>{e(a)}</h3><p>{e(b)}</p></article>' for a,b in t["timeline"])
    faq=''.join(f'<article><h3>{e(q)}</h3><p>{e(a)}</p></article>' for q,a in t["faq"])
    content='<div class="ivm-concierge-body">'
    content+=section(t["introHeading"],t["intro"])
    content+=f'<section><h2>{e(t["servicesHeading"])}</h2><div class="ivm-concierge-grid">{cards}</div></section>'
    content+=section(t["officeHeading"],t["office"],link("/private-office/",t["officeLink"]))
    content+=f'<section><h2>{e(t["processHeading"])}</h2>{timeline}</section>'
    content+=section(t["trustHeading"],t["trust"])
    content+=section(t["areaHeading"],t["areaText"],'<ul>'+''.join(f'<li>{e(x)}</li>' for x in t["areas"])+'</ul>')
    content+=section(t["proofHeading"],t["proof"],link("/case-studies/weekend-concierge-two-guests/",t["proofLink"]))
    content+=section(t["priceHeading"],t["price"])
    content+=f'<section class="ivm-local-faq"><h2>{e(t["faqHeading"])}</h2>{faq}</section>'
    content+=f'<p>{link(h.HOMES[k],t["back"],False)}</p></div>'
    crumb=f'<nav class="ivm-breadcrumb" aria-label="{e(t["homeLabel"])}"><a href="{h.HOMES[k]}">{e(t["homeLabel"])}</a> / <span aria-current="page">{e(t["serviceName"])}</span></nav>'
    top=top.replace('<main id="main-content">','<main id="main-content">'+crumb,1)
    return head+'</head>'+top+content+closing+'</main>'+footer

def verify():
    urls=h.sitemap_urls(read(ROOT/"sitemap.xml"))
    check(len(urls)==174 and all(BASE+p in urls for p in NEW.values()),"174 distinct canonicals")
    for k,p in ROUTES.items():
        html=read(page(p))
        check(h.alts(html)==EXPECTED,"reciprocity "+p)
        check(f'<link rel="canonical" href="{BASE}{p}">' in html,"canonical "+p)
        if k not in NEW: continue
        t=localized(k)
        check(f'<html lang="{k}"' in html and html.count("<h1>")==1 and 'name="robots" content="index,follow' in html,"indexable localized page")
        check(html.count(h.CONSENT_TAG)==1 and "/assets/analytics-consent.js" not in html,"unique localized consent")
        schemas=[json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>',html,re.S)]
        check(len(schemas)==1 and {o["@type"] for o in schemas[0]["@graph"]}=={"WebPage","Service","BreadcrumbList"},"schema types")
        service=next(o for o in schemas[0]["@graph"] if o["@type"]=="Service")
        check(service["provider"]["@id"]==h.ORG and service["url"]==BASE+p,"shared entity")
        hrefs=h.Links(html).hrefs
        for href in hrefs:
            if href.startswith("/"): check(page(urlsplit(href).path).exists(),"missing link "+href)
        for prefix in (h.WA+"?text=","mailto:"+h.MAIL+"?",h.TEL):
            check(any(x.startswith(prefix) for x in hrefs),"missing contact "+prefix)
        check(all(escape(q) in html and escape(a) in html for q,a in t["faq"]),"visible FAQ")
        check(len(t["serviceLinks"])==len(t["services"])==6 and len(set(t["serviceLinks"]))==6,"distinct descriptive service anchors")
        for (_,_,target),label in zip(t["services"],t["serviceLinks"]):
            check(f'href="{target}" hreflang="en">{escape(label)}</a>' in html,"localized descriptive anchor "+target)
        check(read(page(h.HOMES[k])).count(home_add(k))==1,"localized homepage discovery")
        check(h.alts(read(page(h.HOMES[k])))==h.expected_alts(),"homepage alternates preserved")
        check((ROOT/"assets/images/hero-mobile.jpg").is_file() and h.CONSENT_ASSET.read_bytes()==h.CONSENT_SOURCE.read_bytes(),"shared assets")
    llms=read(ROOT/"llms.txt")
    check(GEO in llms and NEW_SCOPE in llms and NEW_DETAIL in llms and OLD_DETAIL not in llms,"GEO scope")
    # Validate that the final sitemap represents exactly the indexable canonical documents.
    canonicals=[]
    for f in ROOT.rglob("*.html"):
        html=read(f)
        if re.search(r'<meta\b[^>]*name="robots"[^>]*content="[^"]*noindex',html,re.I): continue
        match=re.search(r'<link\b[^>]*rel="canonical"[^>]*href="([^"]+)"',html,re.I)
        if match and match[1].startswith(BASE+"/"): canonicals.append(match[1].rstrip("/")+"/")
    check(set(canonicals)==urls,"final canonical/sitemap equality")
    print("PASS Phase 245: 174 canonicals; seven reciprocal concierge alternates; localized links, schema, FAQ, consent and GEO")

def run():
    sm=ROOT/"sitemap.xml"; llms=ROOT/"llms.txt"
    original_sm=read(sm); old_urls=h.sitemap_urls(original_sm)
    if len(old_urls)==174:
        verify(); return
    check(len(old_urls)==172 and not any(BASE+p in old_urls for p in NEW.values()),"baseline sitemap")
    check(not any(page(p).exists() for p in NEW.values()),"new paths already exist")
    original_llms=read(llms)
    check(original_llms.count(OLD_SCOPE)==1 and original_llms.count(OLD_DETAIL)==1,"GEO baseline")
    changes={}
    for k,p in ROUTES.items():
        if k in NEW: continue
        old=read(page(p))
        check(h.alts(old)==OLD and old.count("</head>")==1,"legacy service cluster "+p)
        new=old.replace("</head>",ADD+"</head>",1)
        check(new.replace(ADD,"",1)==old,"legacy service bytes")
        changes[page(p)]=new
    for k in NEW:
        old=read(page(h.HOMES[k]))
        anchor='<p><a href="/services/" hreflang="en">'
        check(old.count(anchor)==1 and home_add(k) not in old,"localized home insertion")
        new=old.replace(anchor,home_add(k)+anchor,1)
        check(new.replace(home_add(k),"",1)==old,"localized home bytes")
        changes[page(h.HOMES[k])]=new
        css=[x for x in re.findall(r'<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"',old,re.I) if x.startswith("/assets/bundles/")]
        check(len(css)==1 and (ROOT/urlsplit(css[0]).path.lstrip("/")).exists(),"stylesheet")
        changes[page(NEW[k])]=render(k,css[0])
    addition=''.join(f'<url><loc>{BASE}{p}</loc><lastmod>2026-12-01</lastmod></url>' for p in NEW.values())
    changes[sm]=original_sm.replace("</urlset>",addition+"</urlset>",1)
    check(h.sitemap_urls(changes[sm])==old_urls|{BASE+p for p in NEW.values()},"sitemap additions only")
    changes[llms]=original_llms.replace(OLD_SCOPE,NEW_SCOPE,1).replace(OLD_DETAIL,NEW_DETAIL,1)+GEO
    old_files={p:hashlib.sha256(p.read_bytes()).digest() for p in ROOT.rglob("*") if p.is_file()}
    for p,html in changes.items(): write(p,html)
    check(all(p.exists() and (p in changes or hashlib.sha256(p.read_bytes()).digest()==d) for p,d in old_files.items()),"unrelated file drift")
    check({p for p in ROOT.rglob("*") if p.is_file()}-set(old_files)=={page(p) for p in NEW.values()},"unexpected new files")
    verify()
    print("PASS Phase 245: all other generated files byte-identical; five service head-only changes, two localized home links, two new pages, sitemap and llms.txt")

if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--verify"]: verify()
    elif not sys.argv[1:]: run()
    else: raise SystemExit("usage: phase245_ru_zh_concierge.py [--verify]")
