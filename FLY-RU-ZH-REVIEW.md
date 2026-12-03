# FLY in Russian and Simplified Chinese — draft review

## Purpose and commercial scope

Two localized service pages help visitors coordinate the ground arrangements
around an already confirmed private flight to or from Ibiza:

- /ru/private-aviation-ibiza/
- /zh/private-aviation-ibiza/

They describe arrival/departure coordination, passengers and luggage, chauffeur
transport, and handovers to villas, hotels and marinas. Ibiza VIP Move remains
the same concierge business. These pages do not offer aircraft operation, an
owned aircraft fleet, guaranteed airside access, airport slots, or an unconfirmed
charter brokerage service.

The original five FLY pages remain the equivalent service in their languages.
The existing guide and seven-guest arrival case remain separate English
reference content, explicitly labelled as English on the new pages.

Native Russian and Chinese editorial review remains pending. Automated content
checks do not replace that review.

## Existing SEO, GEO and Maps protection

The implementation starts from main commit
ddd90f4e0e0c4d5c2d27da744c4009dfe8aae1e8, following merged PR #250.
The baseline contains 182 canonical sitemap URLs. The intended result is the
same set plus exactly the two routes above: 184 canonical URLs.

The existing URL paths, titles, descriptions, H1s, canonicals, robots directives,
body copy, structured data, contact details, redirects and shared assets are
preserved. The only existing HTML additions allowed are:

1. Two reciprocal hreflang links and two links in the existing language selector
   on the five original FLY pages.
2. One contextual FLY link on each RU/ZH homepage, concierge, villas, yachts and
   chauffeur page: ten links in total.

The sitemap receives only two new entries. The existing bytes of llms.txt
receive one appended FLY discovery block. This file is maintained for
consistency; it is not presented as a Google ranking factor or a guarantee of
inclusion in AI answers.

No Google Business Profile operation is part of this change. The existing Maps
links on the English homepage and Contact page, and the business identity and
contacts throughout the old output, remain unchanged. The new schema references
https://ibizavipmove.com/#organization; it does not invent an airport office,
address, geographic coordinates, ratings, flight inventory or additional
languages spoken by staff.

The ACCESS hub, RU/ZH VIP tables pages, Pacha, Hï, Ushuaïa, security pages and
other service clusters are protected by the same file comparison.
PR #249 remains an independent draft under legal hold and is not included.

## Build and verification design

All existing build steps and historical stage checks remain in their current
order. Phase 251 runs only after Phase 250 has successfully verified 182 URLs.
The new preservation checker captures that exact build before the new stage
and compares it after generation, then compares it again after a second run.

Commands added at that point:

    python3 phase251_fly_preservation.py --capture
    python3 phase251_ru_zh_fly.py
    python3 phase251_ru_zh_fly.py --verify
    python3 phase251_fly_preservation.py --verify
    python3 phase251_ru_zh_fly.py
    python3 phase251_fly_preservation.py --verify

The independent checker rejects removed files, unexpected new files,
unapproved changes, malformed additions, lost URLs, changed existing canonical
identity, or a non-idempotent second run. Only two new HTML files and one
isolated consent asset may be added.

The pre-existing validate/deploy recipes have a difference: deploy includes
phase226_home_hero_webp.py, while validate does not. This change does not alter
that existing behavior. Each preservation comparison uses its own same-recipe
baseline, so unrelated differences between recipes cannot hide FLY changes.

The local reproduction uses the available Pillow runtime. GitHub CI retains
the repository's pinned Pillow 12.3.0 and Playwright 1.57.0 requirements.
Record actual local and CI outcomes in the pull request; do not infer them from
the existence of the tests.

## Browser and conversion checks

The phase251_fly_browser.py gate checks both new pages at 390×844 and 1366×768:

- Loaded aviation image with its actual dimensions; readable content and no
  horizontal overflow.
- Seven service language links, one H1, four scope cards, four related services,
  three process cards and six visible FAQ.
- Correct localized WhatsApp and email recipients, URI encoding and useful
  prefills; WhatsApp first for RU and email first for ZH.
- Consent unset, rejection and persistence, acceptance and persistence,
  idempotent acceptance, and withdrawal.
- Exactly the three intended conversion events after consent, with approved
  non-personal dimensions and no itinerary, email, message or query leakage.
- Actual CJK glyphs in the relevant Chinese text when running the CI gate.

With IVM_CHECK_LEGACY_FLY=1, it also checks the five existing FLY language
selectors at both widths. External requests are intercepted; GA is replaced
with an inert test script and contact clicks do not send messages or open apps.
These checks do not prove receipt of live Analytics events or a real sale.

Evidence belongs in the runner's ivm-fly-review directory, outside _site.
The validation workflow uploads it separately from the website artifact.

## Publication and indexing

This work is a draft. Do not merge or deploy without a separate user instruction.
The deployment trigger remains restricted to pushes to main or an explicit
workflow dispatch; a feature branch and draft PR do not deploy the site.
No deployment workflow is to be dispatched during preparation.

After a separately authorized publication:

1. Audit the two new live URLs and the complete 184-URL sitemap; confirm the
   182 old URLs retain their status, canonical and protected content.
2. Confirm reciprocal FLY hreflang, internal links, indexability, contact routes
   and localized consent on the live pages.
3. Inspect the two new URLs in Google Search Console. If a manual indexing
   request is appropriate, provide the exact URLs and use the Search Console
   interface with the applicable user authorization. Do not treat URL Inspection
   API reads as indexing submissions.
4. Review discovery, indexing and search performance separately. A crawl,
   sitemap entry or indexing request is not a ranking guarantee.

Do not submit unpublished draft URLs, bulk-request the unchanged 182 URLs,
change Maps, or mix Ibiza Private Drivers into this work.

Official indexing references:

- https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl
- https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect
