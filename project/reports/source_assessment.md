# Task 1 — Data-Source Discovery & Assessment

**Target dataset:** Software-development companies in **Dubai, United Arab Emirates**.

Seven public sources were evaluated. Findings below come from live probes:
fetching each `robots.txt` (with a real browser User-Agent, since Cloudflare
returns 403 to bare Python clients and a robots parser then mis-reads that as
"disallow all"), and inspecting whether listing pages are server-rendered with
extractable fields.

| # | Source | URL | Info available | Approx. records (Dubai/UAE) | Permits automated access? | Expected quality | Difficulty | Limitations / risks | Selected? | Reason |
|---|--------|-----|----------------|------------------------------|----------------------------|------------------|------------|---------------------|-----------|--------|
| 1 | **OpenStreetMap (Overpass API)** | https://overpass-api.de/api/interpreter | Name, phone, website, email, address, lat/lon for `office=it` / `craft=software` | ~75 software-tagged in Dubai bbox | **Yes** — public open API, automation is its purpose | Medium-High (structured tags, but variable completeness) | Low | Coverage uneven; some non-software offices tagged generically; addr:city sometimes Arabic/district | **Yes** | Open API, structured, richest field set (web+phone+email), no ToS conflict |
| 2 | **Yellow Pages UAE** | https://www.yellowpages-uae.com/uae/software-companies | Name, phone, city, category | ~139 across software/IT slugs (89 Dubai) | **Yes** — `robots.txt` `User-agent: *` → `Allow: /`; only `/*?*` and named bad-bots disallowed | Medium (phone-rich, no website/email on listing) | Low-Medium | Tailwind markup (brittle selectors); query-string URLs disallowed; mixed emirates | **Yes** | Robots-permitted, phone coverage 100%, adds source diversity to OSM |
| 3 | TechBehemoths | https://techbehemoths.com/companies/software-development/dubai | Name, profile URL, website (on detail pages) | ~67 listed | Yes (robots allows listing; only `/pages/`,`/dashboard/`,query params blocked) | Medium | Medium | Contacts only on per-company detail pages → 67 extra requests; heavier crawl | No | Redundant with selected two; contact data needs N detail fetches for marginal gain |
| 4 | DesignRush | https://www.designrush.com/agency/software-development/ae/dubai | Name, rating, location | ~50 | Yes (robots only blocks `/cdn-cgi/`) | Medium | Medium | Listing is review-oriented; contact data sparse without detail pages | No | Lower contact-field yield than selected sources |
| 5 | Clutch | https://clutch.co/ae/agencies/software-developers | Name, reviews, location | ~100s | **No** — returns **HTTP 403** to scripted clients (anti-bot) | High (if accessible) | High (blocked) | Bypassing the block would violate the "do not bypass technical controls" rule | No | Access-controlled; respecting the 403, excluded |
| 6 | GoodFirms | https://www.goodfirms.co/.../uae | Name, reviews, location | ~100s | Unclear (probe URL 404; Cloudflare-fronted) | Medium-High | High | Needs correct path discovery + likely JS rendering | No | Higher effort, no advantage over OSM + YP |
| 7 | Sortlist | https://www.sortlist.com/.../dubai-ae | Name, services, location | ~50s | Unclear (probe URL 404) | Medium | Medium-High | JS-heavy, login walls for contact details | No | Contact data gated; not worth the effort |

## Selection summary

**Selected: OpenStreetMap (Overpass API)** and **Yellow Pages UAE** — two
independent public sources, both collected by script, with complementary
strengths (OSM = website + email; YP = phone). Both clearly permit automated
access. This satisfies "≥2 sources, ≥1 scripted" while staying inside every
ethical boundary in the brief.

**Rejected on ethics, not convenience:** Clutch returns 403 to automated
clients — that is a technical access control, so it was excluded rather than
bypassed.

## Responsible-collection measures applied
- Identifying `User-Agent` with a contact address on every request.
- 1.5 s minimum delay between requests; bounded retry with backoff on 429/5xx.
- Only robots-permitted paths fetched (no query-string URLs on Yellow Pages).
- No logins, CAPTCHAs, paywalls, or rate limits bypassed.
- Raw responses saved unmodified under `data/raw/`.
