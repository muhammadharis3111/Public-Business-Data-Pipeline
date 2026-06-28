import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

import phonenumbers

_TRACKING_PREFIXES = ("utm_",)
_TRACKING_KEYS = {"fbclid", "gclid", "gbraid", "wbraid", "msclkid", "mc_cid",
                  "mc_eid", "ref", "ref_src", "igshid", "_ga"}

_GENERIC_LOCALPARTS = {"info", "contact", "support", "sales", "hello", "admin",
                       "office", "enquiry", "enquiries", "inquiry", "help",
                       "service", "services", "mail", "team", "marketing",
                       "hr", "careers", "no-reply", "noreply"}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_KEEP_UPPER = {"IT", "LLC", "FZ", "FZE", "FZC", "FZCO", "LLP", "DMCC", "DWC",
               "UAE", "CRM", "ERP", "AI", "ICT", "BPO", "HR", "API", "SaaS"}


def normalize_name(raw):
    if not raw:
        return ""
    
    name = str(raw)
    name = re.sub(r"\s+", " ", name)
    name = name.strip(" \t-|,")
    
    name = re.sub(r"\s*(More Info|Read More\.*|View Profile)\s*$", "", name, flags=re.I)
    
    just_letters = re.sub(r"[^A-Za-z]", "", name)
    
    if just_letters and just_letters.isupper():
        words = name.split(" ")
        new_words = []
        for word in words:
            if word.upper() in _KEEP_UPPER:
                new_words.append(word)
            else:
                new_words.append(word.capitalize())
        name = " ".join(new_words)
    
    name = name.strip()
    return name


def normalize_website(raw):
    if not raw:
        return "", ""
    
    url = str(raw).strip()
    
    has_scheme = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url)
    if not has_scheme:
        url = "https://" + url
    
    try:
        s = urlsplit(url)
    except ValueError:
        return "", ""
    
    host = s.hostname
    if host is None:
        host = ""
    host = host.lower()
    host = host.lstrip(".")
    
    if "." not in host or " " in host:
        return "", ""
    
    if s.scheme == "http" or s.scheme == "https" or s.scheme == "":
        scheme = "https"
    else:
        scheme = s.scheme
    
    all_params = parse_qsl(s.query)
    kept_params = []
    for key, value in all_params:
        is_tracking = False
        
        if key.lower() in _TRACKING_KEYS:
            is_tracking = True
        
        for prefix in _TRACKING_PREFIXES:
            if key.lower().startswith(prefix):
                is_tracking = True
        
        if not is_tracking:
            kept_params.append((key, value))
    
    kept_params.sort()
    query = urlencode(kept_params)
    
    path = s.path.rstrip("/")
    
    clean = urlunsplit((scheme, host, path, query, ""))
    
    if host.startswith("www."):
        domain = host[4:]
    else:
        domain = host
    
    return clean, domain


def normalize_phone(raw, region="AE"):
    if not raw:
        return "", False
    
    text = str(raw).strip()
    
    try:
        if text.startswith("+"):
            num = phonenumbers.parse(text, None)
        else:
            num = phonenumbers.parse(text, region)
    except phonenumbers.NumberParseException:
        return "", False
    
    is_valid = phonenumbers.is_valid_number(num)
    if not is_valid:
        return "", False
    
    formatted = phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)
    return formatted, True


def normalize_email(raw):
    if not raw:
        return "", False, False
    
    email = str(raw)
    email = re.sub(r"\s+", "", email)
    email = email.lower()
    email = email.strip(".,;<>()[]")
    email = email.replace("mailto:", "")
    
    if not _EMAIL_RE.match(email):
        return "", False, False
    
    local_part = email.split("@", 1)[0]
    
    is_generic = False
    if local_part in _GENERIC_LOCALPARTS:
        is_generic = True
    
    local_without_plus = local_part.split("+")[0]
    if local_without_plus in _GENERIC_LOCALPARTS:
        is_generic = True
    
    return email, True, is_generic


def normalize_text(raw):
    if not raw:
        return ""
    
    text = str(raw)
    text = re.sub(r"\s+", " ", text)
    text = text.strip(" \t-,")
    
    if text.isupper() or text.islower():
        text = text.title()
    
    return text


def normalize_city(raw, fallback="Dubai"):
    text = normalize_text(raw)
    
    if not text:
        return fallback
    
    if not text.isascii():
        return fallback
    
    return text


if __name__ == "__main__":
    assert normalize_name("  ACME   SOFTWARE LLC ") == "Acme Software LLC"
    assert normalize_name("iSoftStone") == "iSoftStone"
    assert normalize_name("Foo Corp More Info") == "Foo Corp"
    
    assert normalize_website("Example.com/?utm_source=x&id=7") == (
        "https://example.com?id=7", "example.com")
    assert normalize_website("http://www.test.co.uk/") == (
        "https://www.test.co.uk", "test.co.uk")
    assert normalize_website("sub.domain.com/path/") == (
        "https://sub.domain.com/path", "sub.domain.com")
    assert normalize_website("not a url") == ("", "")
    
    assert normalize_phone("055 581 2319", "AE") == ("+971555812319", True)
    assert normalize_phone("+971 4 3886998") == ("+97143886998", True)
    assert normalize_phone("12345") == ("", False)
    
    assert normalize_email("  INFO@Example.COM ") == ("info@example.com", True, True)
    assert normalize_email("ceo@example.com") == ("ceo@example.com", True, False)
    assert normalize_email("bad@@x") == ("", False, False)
    
    print("normalize.py self-check OK")
