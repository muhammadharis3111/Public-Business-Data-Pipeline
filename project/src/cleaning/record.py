from .normalize import (normalize_name, normalize_website, normalize_phone,
                        normalize_email, normalize_text, normalize_city)


def clean_record(raw, region="AE", category="Software"):
    name = normalize_name(raw.get("business_name"))
    
    website, domain = normalize_website(raw.get("website"))
    
    phone, phone_ok = normalize_phone(raw.get("phone"), region)
    
    email, email_ok, email_generic = normalize_email(raw.get("email"))

    notes = []
    
    if raw.get("phone") and not phone_ok:
        notes.append("invalid_phone_dropped")
    
    if raw.get("website") and not website:
        notes.append("invalid_website_dropped")
    
    if raw.get("email") and not email_ok:
        notes.append("invalid_email_dropped")

    city = normalize_city(raw.get("city"))
    
    state = normalize_city(raw.get("state_region"))
    if not state:
        state = city
    
    country = raw.get("country")
    if not country:
        country = "United Arab Emirates"
    
    clean = {
        "business_name": name,
        "business_category": category,
        "source_category": normalize_text(raw.get("business_category")),
        "website": website,
        "domain": domain,
        "phone": phone,
        "email": email,
        "email_is_generic": email_generic,
        "city": city,
        "area": normalize_text(raw.get("area")),
        "state_region": state,
        "country": country,
        "postal_code": raw.get("postal_code", ""),
        "source_name": raw.get("source_name", ""),
        "source_url": raw.get("source_url", ""),
        "notes": "; ".join(notes),
    }
    
    return clean
