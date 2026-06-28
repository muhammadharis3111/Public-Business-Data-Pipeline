WEIGHTS = {
    "name": 10,
    "website": 20,
    "phone": 20,
    "email": 20,
    "location": 10,
    "multi_source": 10,
    "contact_page": 10,
}

MIN_VALID_SCORE = 30


def score_record(rec):
    score = 0
    
    if rec.get("business_name"):
        score = score + WEIGHTS["name"]
    
    if rec.get("website"):
        score = score + WEIGHTS["website"]
        score = score + WEIGHTS["contact_page"]
    
    if rec.get("phone"):
        score = score + WEIGHTS["phone"]
    
    if rec.get("email"):
        if rec.get("email_is_generic"):
            score = score + WEIGHTS["email"] // 2
        else:
            score = score + WEIGHTS["email"]
    
    if rec.get("city") and rec.get("country"):
        score = score + WEIGHTS["location"]
    
    if rec.get("confirmed_by_multiple_sources"):
        score = score + WEIGHTS["multi_source"]
    
    if score > 100:
        score = 100
    
    return score


def recommended_contact_method(rec):
    has_phone = False
    if rec.get("phone"):
        has_phone = True
    
    has_good_email = False
    if rec.get("email") and not rec.get("email_is_generic"):
        has_good_email = True
    
    has_any_email = False
    if rec.get("email"):
        has_any_email = True
    
    has_website = False
    if rec.get("website"):
        has_website = True
    
    has_social = False
    if rec.get("linkedin") or rec.get("facebook"):
        has_social = True

    channel_count = 0
    if has_phone:
        channel_count = channel_count + 1
    if has_any_email:
        channel_count = channel_count + 1
    if has_website:
        channel_count = channel_count + 1
    
    if channel_count >= 2:
        return "Multiple methods"
    elif has_phone:
        return "Phone"
    elif has_good_email:
        return "Email"
    elif has_any_email:
        return "Email (generic)"
    elif has_website:
        return "Website contact form"
    elif has_social:
        return "Company social profile"
    else:
        return "No reliable contact method"


def enrich(rec):
    rec["data_quality_score"] = score_record(rec)
    rec["recommended_contact_method"] = recommended_contact_method(rec)
    
    if rec.get("phone") or rec.get("email") or rec.get("website"):
        rec["contactable"] = True
    else:
        rec["contactable"] = False
    
    if rec.get("confirmed_by_multiple_sources"):
        rec["verification_status"] = "confirmed_multi_source"
    else:
        rec["verification_status"] = "single_source"
    
    return rec


def is_valid(rec):
    has_name = False
    if rec.get("business_name"):
        has_name = True
    
    is_contactable = rec.get("contactable")
    
    has_good_score = rec["data_quality_score"] >= MIN_VALID_SCORE
    
    if has_name and is_contactable and has_good_score:
        return True
    else:
        return False


if __name__ == "__main__":
    r = {"business_name": "X", "website": "https://x.com", "phone": "+9711",
         "email": "info@x.com", "email_is_generic": True, "city": "Dubai",
         "country": "UAE", "confirmed_by_multiple_sources": True}
    enrich(r)
    
    assert r["data_quality_score"] == 90, r["data_quality_score"]
    assert r["recommended_contact_method"] == "Multiple methods"
    assert is_valid(r)
    
    empty = {"business_name": "Y"}
    enrich(empty)
    assert not is_valid(empty)
    assert empty["recommended_contact_method"] == "No reliable contact method"
    
    print("score.py self-check OK")
