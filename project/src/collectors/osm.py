import json
import logging

from .base import PoliteSession

log = logging.getLogger("collector.osm")

SOURCE_NAME = "OpenStreetMap (Overpass API)"
SOURCE_URL = "https://overpass-api.de/api/interpreter"

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

_QUERY = """[out:json][timeout:90];
(
  nwr["office"="it"]({bbox});
  nwr["craft"="software"]({bbox});
  nwr["office"="company"]["name"~"soft|tech|IT |digital|systems|solutions|infotech|cyber|cloud|data",i]({bbox});
);
out center tags;"""

_SOFTWARE_HINT = ("soft", "tech", " it", "it ", "digital", "system", "solution",
                  "infotech", "cyber", "cloud", "data", "app", "web", "ict",
                  "computer", "consult", "develop", "information")


def _looks_software(tags):
    if tags.get("office") == "it":
        return True
    if tags.get("craft") == "software":
        return True
    
    name_text = str(tags.get("name", ""))
    office_text = str(tags.get("office", ""))
    desc_text = str(tags.get("description", ""))
    all_text = (name_text + " " + office_text + " " + desc_text).lower()
    
    for hint in _SOFTWARE_HINT:
        if hint in all_text:
            return True
    
    return False


def collect(cfg, raw_path):
    sess = PoliteSession(cfg["user_agent"], cfg["request_delay_seconds"])
    
    query = _QUERY.format(bbox=cfg["osm_bbox"])
    
    data = None
    for ep in ENDPOINTS:
        r = sess.post(ep, data={"data": query})
        
        if r is not None and r.status_code == 200:
            try:
                data = r.json()
                break
            except json.JSONDecodeError:
                log.error("non-JSON from %s", ep)
    
    if data is None:
        log.error("OSM: all endpoints failed; returning nothing")
        return []

    elements = data.get("elements", [])
    records = []
    
    for el in elements:
        t = el.get("tags", {})
        name = t.get("name")
        
        if not name:
            continue
        if not _looks_software(t):
            continue
        
        website = t.get("website")
        if not website:
            website = t.get("contact:website")
        if not website:
            website = t.get("url", "")
        
        phone = t.get("phone")
        if not phone:
            phone = t.get("contact:phone")
        if not phone:
            phone = t.get("contact:mobile", "")
        
        email = t.get("email")
        if not email:
            email = t.get("contact:email", "")
        
        biz_category = t.get("office")
        if not biz_category:
            biz_category = t.get("craft")
        if not biz_category:
            biz_category = "software"
        
        state = t.get("addr:state")
        if not state:
            state = "Dubai"
        
        record = {
            "business_name": name,
            "business_category": biz_category,
            "website": website,
            "phone": phone,
            "email": email,
            "city": t.get("addr:city", ""),
            "state_region": state,
            "country": "United Arab Emirates",
            "postal_code": t.get("addr:postcode", ""),
            "source_name": SOURCE_NAME,
            "source_url": "https://www.openstreetmap.org/" + el["type"] + "/" + str(el["id"]),
        }
        records.append(record)

    file = open(raw_path, "w", encoding="utf-8")
    json.dump(records, file, ensure_ascii=False, indent=2)
    file.close()
    
    log.info("OSM: %d raw software records from %d elements", len(records), len(elements))
    return records
