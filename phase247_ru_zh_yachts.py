"""Phase 247: Russian and Simplified Chinese yachts, additive after Phase 246."""
import hashlib
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
import phase244_ru_zh_homepages as h
import phase245_ru_zh_concierge as c
import phase246_ru_zh_villas as v

ROOT, BASE, read, write, page = h.ROOT,h.BASE,h.read,h.write,h.page
ROUTES = {"en":"/yacht-charter-ibiza/","es":"/es/yate-privado-ibiza/","fr":"/fr/location-yacht-ibiza/","de":"/de/yachtcharter-ibiza/","ar":"/ar/yacht-charter-ibiza/","ru":"/ru/yacht-charter-ibiza/","zh-Hans":"/zh/yacht-charter-ibiza/"}
NEW = {k:ROUTES[k] for k in ("ru","zh-Hans")}
DATA = json.loads(Path("editorial-assets/ru-zh-yacht-charter.json").read_text(encoding="utf-8"))
OLD = {**{k:BASE+p for k,p in ROUTES.items() if k not in NEW},"x-default":BASE+ROUTES["en"]}
EXPECTED = {**OLD,**{k:BASE+p for k,p in NEW.items()}}
ADD = ''.join(f'<link rel="alternate" hreflang="{k}" href="{BASE}{p}">' for k,p in NEW.items())
OLD_SCOPE = v.NEW_SCOPE
NEW_SCOPE = "Russian and Simplified Chinese (homepages, private concierge, luxury villas and yacht charter)"
OLD_DETAIL = v.NEW_DETAIL
NEW_DETAIL = "Russian and Simplified Chinese have homepages and dedicated private concierge, luxury villa and yacht charter pages; the full service catalog remains in the original five languages."
GEO = '\n## Localized yacht charter services\n- [Аренда яхт на Ибице и Форментере]('+BASE+NEW["ru"]+')\n- [伊比萨岛与福门特拉岛私人游艇租赁]('+BASE+NEW["zh-Hans"]+')\n'
ASSET = ROOT/"assets/phase247-yachts-consent.js"
TAG = '<script defer src="/assets/phase247-yachts-consent.js?v=1"></script>'
IMAGE = "/assets/images/yacht.jpg"
AVIF = "/assets/images/yacht-priority.avif"
WEBP = "/assets/images/yacht-priority.webp"
def check(ok,msg):
    h.require(ok,"Phase 247: "+msg)
def localized(k):
    return DATA["ru" if k=="ru" else "zh"]
def consent_source():
    old=read(h.CONSENT_SOURCE)
    needle="service_context: 'Private concierge in Ibiza'"
    check(old.count(needle)==1,"analytics source context drift")
    return old.replace(needle,"service_context: 'Yacht charter in Ibiza'",1)
def discovery(k,context):
    label=localized(k)[{"home":"homeLink","concierge":"conciergeLink","villa":"villaLink"}[context]]
    return f'<p class="ivm-local-yachts-link"><a href="{NEW[k]}">{escape(label)}</a></p>'
def render(k,css):
    t={**h.DATA["ru" if k=="ru" else "zh"],**localized(k)}
    e=escape
    # Keep tested site chrome, consent UI and CTA ordering. Only render new pages.
    shell=h.render({**t,"services":[x[:2] for x in t["services"]]},NEW[k],css)
    head,body=shell.split("</head>",1)
    old_alt=''.join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang,url in h.expected_alts().items())
    check(head.count(old_alt)==1,"shell alternate drift")
    head=head.replace(old_alt,''.join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang,url in EXPECTED.items()),1)
    head=head.replace(BASE+"/assets/images/hero-desktop.jpg",BASE+IMAGE)
    url=BASE+NEW[k]
    org={"@id":h.ORG}
    graph={"@context":"https://schema.org","@graph":[{"@type":"WebPage","@id":url+"#webpage","url":url,"name":t["title"],"description":t["desc"],"inLanguage":k,"isPartOf":{"@id":BASE+"/#website"},"publisher":org,"about":{"@id":url+"#service"},"breadcrumb":{"@id":url+"#breadcrumb"}},{"@type":"Service","@id":url+"#service","url":url,"name":t["serviceName"],"description":t["desc"],"provider":org,"areaServed":[{"@type":"Place","name":"Ibiza, Balearic Islands, Spain"},{"@type":"Place","name":"Formentera, Balearic Islands, Spain"}],"serviceType":t["serviceName"]},{"@type":"BreadcrumbList","@id":url+"#breadcrumb","itemListElement":[{"@type":"ListItem","position":1,"name":t["homeLabel"],"item":BASE+h.HOMES[k]},{"@type":"ListItem","position":2,"name":t["serviceName"],"item":url}]}]}
    head,n=re.subn(r'<script type="application/ld\+json">.*?</script>',lambda _: '<script type="application/ld+json">'+json.dumps(graph,ensure_ascii=False)+'</script>',head,flags=re.S)
    check(n==1,"schema shell drift")
    head+='<style>.ivm-local-home .ivm-yachts-body{max-width:1120px;margin:auto;padding:32px 5%;overflow-wrap:anywhere}.ivm-yachts-body section{padding:24px 0}.ivm-yachts-body h2{font-size:clamp(1.5rem,3vw,2.4rem);line-height:1.3}.ivm-yachts-body h3{line-height:1.4}.ivm-yachts-body p,.ivm-yachts-body li{line-height:1.8}.ivm-yachts-body .ivm-yachts-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}.ivm-yachts-body .ivm-yachts-grid article{border-top:1px solid #c5a36b;padding-top:16px}.ivm-local-home .ivm-breadcrumb{padding:14px 5%;font-size:14px}.ivm-local-hero figure{margin:0;min-width:0}.ivm-local-hero figcaption{font-size:.8rem;margin-top:8px;color:#ddd;line-height:1.5}@media(max-width:700px){.ivm-yachts-body .ivm-yachts-grid{grid-template-columns:1fr}}</style>'
    marker='</picture></section>'
    check(body.count(marker)==1,"hero boundary")
    top=body.split(marker,1)[0]+marker
    top=top.replace(f'<a href="{NEW[k]}"><img',f'<a href="{h.HOMES[k]}"><img',1)
    photo=f'<figure><picture><source srcset="{AVIF}" type="image/avif"><source srcset="{WEBP}" type="image/webp"><img src="{IMAGE}" alt="{e(t["heroAlt"])}" width="1800" height="1200" decoding="async" fetchpriority="high"></picture><figcaption>{e(t["imageNote"])}</figcaption></figure>'
    top,n=re.subn(r'<picture>.*?</picture>',lambda _:photo,top,count=1,flags=re.S)
    check(n==1,"yacht image replacement")
    footer=body.split("</main>",1)[1]
    closing=body[body.index('<section class="closing-simple">'):body.index("</main>")]
    def nav(s):
        for lang,route in h.HOMES.items():
            s=s.replace(f'hreflang="{lang}" href="{route}"',f'hreflang="{lang}" href="{ROUTES[lang]}"')
        return s
    top=nav(top)
    footer=nav(footer).replace('</footer>',f'<p><a href="/cookies/" hreflang="en">{e(t["cookie"])}</a></p></footer>',1)
    check(footer.count(h.CONSENT_TAG)==1,"consent shell drift")
    footer=footer.replace(h.CONSENT_TAG,TAG,1)
    def link(path,label,lang):
        return f'<a class="text-link" href="{path}" hreflang="{lang}">{e(label)}</a>'
    def section(heading,text,extra=""):
        return f'<section><h2>{e(heading)}</h2><p>{e(text)}</p>{extra}</section>'
    def grid(items):
        return '<div class="ivm-yachts-grid">'+''.join(f'<article><h3>{e(a)}</h3><p>{e(b)}</p></article>' for a,b in items)+'</div>'
    cards=''.join(f'<article><h3>{e(a)}</h3><p>{e(b)}</p>{link(p,label,lang)}</article>' for a,b,p,label,lang in t["services"])
    faq=''.join(f'<article><h3>{e(q)}</h3><p>{e(a)}</p></article>' for q,a in t["faq"])
    content='<div class="ivm-yachts-body">'
    content+=section(t["introHeading"],t["intro"],'<ul>'+''.join(f'<li>{e(x)}</li>' for x in t["types"])+'</ul><p>'+e(t["typesNote"])+'</p>')
    content+=section(t["routeHeading"],t["routeText"])
    content+=section(t["luxuryHeading"],t["luxuryText"])
    content+=f'<section class="ivm-yachts-areas"><h2>{e(t["areaHeading"])}</h2>{grid(t["areas"])}<p>{e(t["areaNote"])}</p></section>'
    content+=f'<section class="ivm-yachts-services"><h2>{e(t["servicesHeading"])}</h2><div class="ivm-yachts-grid">{cards}</div><p>{e(t["servicesNote"])}</p></section>'
    content+=f'<section class="ivm-yachts-process"><h2>{e(t["processHeading"])}</h2>{grid(t["timeline"])}</section>'
    content+=section(t["priceHeading"],t["price"],'<ul>'+''.join(f'<li>{e(x)}</li>' for x in t["priceItems"])+'</ul><p>'+e(t["priceNote"])+'</p>')
    content+=section(t["officeHeading"],t["office"],link("/private-office/",t["officeLink"],"en"))
    content+=section(t["guideHeading"],t["guide"],link("/ibiza-intelligence/ibiza-formentera-yacht-day/",t["guideLink"],"en"))
    content+=f'<section class="ivm-local-faq"><h2>{e(t["faqHeading"])}</h2>{faq}</section>'
    content+=f'<p>{link(h.HOMES[k],t["back"],k)}</p></div>'
    crumb=f'<nav class="ivm-breadcrumb" aria-label="{e(t["homeLabel"])}"><a href="{h.HOMES[k]}">{e(t["homeLabel"])}</a> / <span aria-current="page">{e(t["serviceName"])}</span></nav>'
    top=top.replace('<main id="main-content">','<main id="main-content">'+crumb,1)
    return head+'</head>'+top+content+closing+'</main>'+footer
def verify():
    urls=h.sitemap_urls(read(ROOT/"sitemap.xml"))
    check(len(urls)==178 and all(BASE+p in urls for p in NEW.values()),"178 canonical sitemap URLs")
    check(ASSET.is_file() and read(ASSET)==consent_source(),"isolated yacht consent")
    check(h.CONSENT_ASSET.read_bytes()==h.CONSENT_SOURCE.read_bytes() and read(v.ASSET)==v.consent_source(),"existing consent assets protected")
    for image in (IMAGE,AVIF,WEBP):
        check((ROOT/image.lstrip("/")).is_file(),"missing yacht image "+image)
    for k,p in ROUTES.items():
        html=read(page(p))
        check(h.alts(html)==EXPECTED and html.count(f'<link rel="canonical" href="{BASE}{p}">')==1,"alternate/canonical "+p)
        if k not in NEW: continue
        t=localized(k)
        check(f'<html lang="{k}"' in html and html.count("<h1>")==1 and 'name="robots" content="index,follow' in html,"localized indexability")
        check(html.count(TAG)==1 and h.CONSENT_TAG not in html and "/assets/analytics-consent.js" not in html,"single isolated consent")
        check(all(x in html for x in (IMAGE,AVIF,WEBP,escape(t["imageNote"]))),"yacht media")
        graph=[json.loads(s) for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>',html,re.S)]
        check(len(graph)==1 and {o["@type"] for o in graph[0]["@graph"]}=={"WebPage","Service","BreadcrumbList"},"schema types")
        service=next(o for o in graph[0]["@graph"] if o["@type"]=="Service")
        check(service["provider"]["@id"]==h.ORG and service["url"]==BASE+p,"shared entity")
        hrefs=h.Links(html).hrefs
        for href in hrefs:
            if href.startswith("/"): check(page(urlsplit(href).path).exists(),"missing link "+href)
        for prefix in (h.WA+"?text=","mailto:"+h.MAIL+"?",h.TEL):
            check(any(x.startswith(prefix) for x in hrefs),"missing contact "+prefix)
        check(len(t["faq"])==8 and all(escape(q) in html and escape(a) in html for q,a in t["faq"]),"eight visible FAQ")
        check(len(t["services"])==6 and len({x[3] for x in t["services"]})==6,"distinct services")
        for _,_,target,label,lang in t["services"]:
            check(f'href="{target}" hreflang="{lang}">{escape(label)}</a>' in html,"descriptive service "+target)
        for context,route in (("home",h.HOMES[k]),("concierge",c.NEW[k]),("villa",v.NEW[k])):
            check(read(page(route)).count(discovery(k,context))==1,"incoming localized link "+route)
        check(h.alts(read(page(h.HOMES[k])))==h.expected_alts(),"homepage alternates protected")
        check(h.alts(read(page(c.NEW[k])))==c.EXPECTED,"concierge alternates protected")
        check(h.alts(read(page(v.NEW[k])))==v.EXPECTED,"villa alternates protected")
        check(all(escape(t[x]) in html for x in ("routeHeading","routeText","luxuryHeading","luxuryText","priceNote")),"visible route, superyacht and pricing content")
    llms=read(ROOT/"llms.txt")
    check(GEO in llms and NEW_SCOPE in llms and NEW_DETAIL in llms and c.GEO in llms and v.GEO in llms,"GEO scope")
    canonicals=[]
    for f in ROOT.rglob("*.html"):
        html=read(f)
        if re.search(r'<meta\b[^>]*name="robots"[^>]*content="[^"]*noindex',html,re.I): continue
        match=re.search(r'<link\b[^>]*rel="canonical"[^>]*href="([^"]+)"',html,re.I)
        if match and match[1].startswith(BASE+"/"): canonicals.append(match[1].rstrip("/")+"/")
    check(set(canonicals)==urls,"final canonical/sitemap equality")
    print("PASS Phase 247: 178 canonical URLs; seven-language yachts, localized links, schema, eight FAQ, isolated analytics and GEO")
def run():
    sm=ROOT/"sitemap.xml"; llms=ROOT/"llms.txt"
    original_sm=read(sm); old_urls=h.sitemap_urls(original_sm)
    if len(old_urls)==178:
        verify(); return
    check(len(old_urls)==176 and not any(BASE+p in old_urls for p in NEW.values()),"176 URL baseline")
    check(not ASSET.exists() and not any(page(p).exists() for p in NEW.values()),"new paths already exist")
    original_llms=read(llms)
    check(original_llms.count(OLD_SCOPE)==1 and original_llms.count(OLD_DETAIL)==1,"GEO baseline")
    changes={}
    for k,p in ROUTES.items():
        if k in NEW: continue
        old=read(page(p))
        check(h.alts(old)==OLD and old.count("</head>")==1,"legacy yachts cluster "+p)
        new=old.replace("</head>",ADD+"</head>",1)
        check(new.replace(ADD,"",1)==old,"legacy yacht bytes")
        changes[page(p)]=new
    for k in NEW:
        old=read(page(h.HOMES[k]))
        anchor='<p><a href="/services/" hreflang="en">'
        insert=discovery(k,"home")
        check(old.count(anchor)==1 and insert not in old,"localized home insertion")
        new=old.replace(anchor,insert+anchor,1)
        check(new.replace(insert,"",1)==old,"localized home bytes")
        changes[page(h.HOMES[k])]=new
        for context,route,previous in (("concierge",c.NEW[k],c.localized(k)),("villa",v.NEW[k],v.localized(k))):
            existing=read(page(route))
            anchor='<section><h2>'+escape(previous["officeHeading"])+'</h2>'
            insert=discovery(k,context)
            check(existing.count(anchor)==1 and insert not in existing,"localized insertion "+route)
            updated=existing.replace(anchor,insert+anchor,1)
            check(updated.replace(insert,"",1)==existing,"localized bytes "+route)
            changes[page(route)]=updated
        css=[x for x in re.findall(r'<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"',old,re.I) if x.startswith("/assets/bundles/")]
        check(len(css)==1 and (ROOT/urlsplit(css[0]).path.lstrip("/")).exists(),"stylesheet")
        changes[page(NEW[k])]=render(k,css[0])
    addition=''.join(f'<url><loc>{BASE}{p}</loc><lastmod>2026-12-02</lastmod></url>' for p in NEW.values())
    changes[sm]=original_sm.replace("</urlset>",addition+"</urlset>",1)
    check(h.sitemap_urls(changes[sm])==old_urls|{BASE+p for p in NEW.values()},"sitemap additions only")
    changes[llms]=original_llms.replace(OLD_SCOPE,NEW_SCOPE,1).replace(OLD_DETAIL,NEW_DETAIL,1)+GEO
    changes[ASSET]=consent_source()
    old_files={p:hashlib.sha256(p.read_bytes()).digest() for p in ROOT.rglob("*") if p.is_file()}
    for p,html in changes.items(): write(p,html)
    check(all(p.exists() and (p in changes or hashlib.sha256(p.read_bytes()).digest()==d) for p,d in old_files.items()),"unrelated file drift")
    check({p for p in ROOT.rglob("*") if p.is_file()}-set(old_files)=={page(p) for p in NEW.values()}|{ASSET},"unexpected new files")
    verify()
    print("PASS Phase 247: all unrelated files byte-identical; five yachts heads, six localized discovery links, two new pages, isolated consent, sitemap and llms.txt")
if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--verify"]: verify()
    elif not sys.argv[1:]: run()
    else: raise SystemExit("usage: phase247_ru_zh_yachts.py [--verify]")
