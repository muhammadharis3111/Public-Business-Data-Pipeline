from difflib import SequenceMatcher

NAME_THRESHOLD = 0.88

_COMPLETENESS_FIELDS = ("website", "phone", "email", "city", "business_category")


class _UF:
    def __init__(self, n):
        self.p = []
        for i in range(n):
            self.p.append(i)

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)
        self.p[root_a] = root_b


def _name_key(name):
    clean = ""
    for c in name.lower():
        if c.isalnum():
            clean = clean + c
    return clean[:4]


def _completeness(rec):
    count = 0
    for field in _COMPLETENESS_FIELDS:
        if rec.get(field):
            count = count + 1
    return count


def find_duplicates(records):
    n = len(records)
    uf = _UF(n)

    for field in ("domain", "phone", "email"):
        buckets = {}
        for i in range(len(records)):
            value = records[i].get(field)
            if value:
                if value not in buckets:
                    buckets[value] = []
                buckets[value].append(i)
        
        for value in buckets:
            indexes = buckets[value]
            for j in range(1, len(indexes)):
                uf.union(indexes[0], indexes[j])

    blocks = {}
    for i in range(len(records)):
        if records[i].get("business_name"):
            name = records[i]["business_name"]
            city = records[i].get("city", "")
            key = (_name_key(name), city)
            if key not in blocks:
                blocks[key] = []
            blocks[key].append(i)
    
    for key in blocks:
        indexes = blocks[key]
        for a in range(len(indexes)):
            for b in range(a + 1, len(indexes)):
                i = indexes[a]
                j = indexes[b]
                
                name1 = records[i]["business_name"].lower()
                name2 = records[j]["business_name"].lower()
                
                similarity = SequenceMatcher(None, name1, name2).ratio()
                if similarity >= NAME_THRESHOLD:
                    uf.union(i, j)

    groups = {}
    for i in range(n):
        root = uf.find(i)
        if root not in groups:
            groups[root] = []
        groups[root].append(i)

    merged = []
    duplicate_count = 0
    group_number = 1
    
    for root in groups:
        indexes = groups[root]
        
        members = []
        for i in indexes:
            members.append(records[i])
        
        duplicate_count = duplicate_count + len(members) - 1
        
        best_record = members[0]
        best_score = _completeness(members[0])
        for m in members:
            score = _completeness(m)
            if score > best_score:
                best_record = m
                best_score = score
        
        out = {}
        for key in best_record:
            out[key] = best_record[key]
        
        for m in members:
            for key in m:
                value = m[key]
                if value and not out.get(key):
                    out[key] = value
        
        source_names = set()
        for m in members:
            source_names.add(m["source_name"])
        source_names = sorted(source_names)
        
        source_urls = set()
        for m in members:
            source_urls.add(m["source_url"])
        source_urls = sorted(source_urls)
        
        all_notes = []
        seen_notes = {}
        for m in members:
            note = m.get("notes", "")
            if note and note not in seen_notes:
                all_notes.append(note)
                seen_notes[note] = True
        
        out["source_name"] = " | ".join(source_names)
        out["source_url"] = " | ".join(source_urls)
        out["confirmed_by_multiple_sources"] = len(source_names) > 1
        out["duplicate_group"] = group_number
        out["merged_record_count"] = len(members)
        out["notes"] = "; ".join(all_notes)
        
        merged.append(out)
        group_number = group_number + 1

    return merged, duplicate_count


if __name__ == "__main__":
    recs = [
        {"business_name": "Acme Soft", "domain": "acme.com", "phone": "+9711", "city": "Dubai", "source_name": "A", "source_url": "a"},
        {"business_name": "Acme Software", "domain": "", "phone": "+9711", "city": "Dubai", "source_name": "B", "source_url": "b"},
        {"business_name": "Beta Systems", "domain": "beta.com", "phone": "", "city": "Dubai", "source_name": "A", "source_url": "c"},
    ]
    
    out, dups = find_duplicates(recs)
    assert dups == 1 and len(out) == 2, (dups, len(out))
    
    acme = None
    for r in out:
        if r["business_name"].startswith("Acme"):
            acme = r
            break
    
    assert acme["confirmed_by_multiple_sources"] and acme["domain"] == "acme.com"
    print("dedupe.py self-check OK")
