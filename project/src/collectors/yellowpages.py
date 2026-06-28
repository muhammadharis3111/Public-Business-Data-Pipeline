import re
import json
import logging

from bs4 import BeautifulSoup

from .base import PoliteSession

log = logging.getLogger("collector.yp")

SOURCE_NAME = "Yellow Pages UAE"
BASE = "https://www.yellowpages-uae.com"

CATEGORY_SLUGS = [
    "software-companies", "software-company", "software-developments",
    "software", "software-house", "it-solutions", "it-companies",
    "web-design", "web-development", "mobile-application-development",
    "erp-software", "crm",
]

_NAME_LINK_RE = re.compile(r"-\d+\?p=")


def _label_value(card, label):
    pattern = re.compile(r"^\s*" + label + r"\s*:", re.I)
    tag = card.find("span", string=pattern)
    
    if not tag:
        return ""
    
    sibling = tag.find_next_sibling("span")
    if sibling:
        return sibling.get_text(" ", strip=True)
    else:
        return ""


def _parse_card(anchor):
    card = anchor
    found_card = False
    
    for i in range(12):
        card = card.parent
        if card is None:
            return None
        
        city_label = card.find("span", string=re.compile(r"City\s*:", re.I))
        if city_label:
            found_card = True
            break
    
    if not found_card:
        return None
    
    tel_link = card.find("a", href=re.compile(r"^tel:"))
    
    if tel_link:
        phone = tel_link["href"].replace("tel:", "")
    else:
        phone = ""
    
    all_links = card.find_all("a", href=True)
    categories = []
    already_seen = set()
    
    for link in all_links:
        title = link.get("title")
        if title and "suppliers" in title:
            cat_text = link.get_text(strip=True)
            if cat_text not in already_seen:
                categories.append(cat_text)
                already_seen.add(cat_text)
    
    if len(categories) > 0:
        biz_category = ", ".join(categories)
    else:
        biz_category = "Software Company"
    
    city = _label_value(card, "City")
    if not city:
        city = "Dubai"
    
    area = _label_value(card, "Location")
    
    href = anchor["href"]
    source_url = BASE + href.split("?")[0]
    
    record = {
        "business_name": anchor.get_text(" ", strip=True),
        "business_category": biz_category,
        "website": "",
        "phone": phone,
        "email": "",
        "city": city,
        "state_region": city,
        "country": "United Arab Emirates",
        "postal_code": "",
        "area": area,
        "source_name": SOURCE_NAME,
        "source_url": source_url,
    }
    
    return record


def collect(cfg, raw_path):
    sess = PoliteSession(cfg["user_agent"], cfg["request_delay_seconds"])
    
    records = []
    seen = set()
    
    for slug in CATEGORY_SLUGS:
        url = BASE + "/uae/" + slug
        r = sess.get(url)
        
        if r is None or r.status_code != 200:
            status = "ERR"
            if r is not None:
                status = str(r.status_code)
            log.warning("yp: skip %s (status %s)", slug, status)
            continue
        
        soup = BeautifulSoup(r.text, "lxml")
        
        all_links = soup.find_all("a", href=True)
        anchors = []
        for link in all_links:
            if _NAME_LINK_RE.search(link["href"]):
                anchors.append(link)
        
        page_count = 0
        
        for a in anchors:
            try:
                rec = _parse_card(a)
            except Exception as e:
                log.warning("yp: bad card on %s: %s", slug, e)
                continue
            
            if not rec:
                continue
            if not rec["business_name"]:
                continue
            
            key = rec["source_url"]
            if key in seen:
                continue
            
            seen.add(key)
            records.append(rec)
            page_count = page_count + 1
        
        log.info("yp: %s -> %d records", slug, page_count)

    file = open(raw_path, "w", encoding="utf-8")
    json.dump(records, file, ensure_ascii=False, indent=2)
    file.close()
    
    log.info("yp: %d raw records across %d categories", len(records), len(CATEGORY_SLUGS))
    return records
