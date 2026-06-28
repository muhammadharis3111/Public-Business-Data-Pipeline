import json
import logging

log = logging.getLogger("health")

KEY_FIELDS = ("business_name", "phone", "website", "email")


def _coverage(records, field):
    if len(records) == 0:
        return 0.0
    
    count = 0
    for record in records:
        value = record.get(field)
        if value:
            count = count + 1
    
    result = count / len(records)
    return result


def assess_source(name, records, min_records, min_phone_cov):
    cov = {}
    for field in KEY_FIELDS:
        coverage_value = _coverage(records, field)
        coverage_value = round(coverage_value, 3)
        cov[field] = coverage_value
    
    if min_records:
        volume_factor = len(records) / min_records
        if volume_factor > 1.0:
            volume_factor = 1.0
    else:
        volume_factor = 1.0
    
    total_coverage = 0
    for field_name in cov:
        total_coverage = total_coverage + cov[field_name]
    field_factor = total_coverage / len(cov)
    
    reliability = 100 * (0.4 * volume_factor + 0.6 * field_factor)
    reliability = round(reliability, 1)

    if len(records) == 0:
        flag = "BROKEN"
    elif cov["phone"] < min_phone_cov and cov["website"] < min_phone_cov:
        flag = "BROKEN"
    elif len(records) < min_records * 0.25 or field_factor < 0.4:
        flag = "DEGRADED"
    else:
        flag = "OK"

    result = {
        "source": name,
        "record_count": len(records),
        "field_coverage": cov,
        "reliability_score": reliability,
        "health_flag": flag,
    }
    return result


def build_report(per_source_raw, min_records, min_phone_cov, out_path):
    report = []
    for name in per_source_raw:
        recs = per_source_raw[name]
        source_health = assess_source(name, recs, min_records, min_phone_cov)
        report.append(source_health)
    
    for r in report:
        if r["health_flag"] != "OK":
            log.warning("SOURCE HEALTH %s: %s (reliability %.0f, %d records)",
                        r["health_flag"], r["source"], r["reliability_score"],
                        r["record_count"])
    
    file = open(out_path, "w", encoding="utf-8")
    json.dump(report, file, ensure_ascii=False, indent=2)
    file.close()
    
    return report


if __name__ == "__main__":
    good = []
    for i in range(50):
        good.append({"business_name": "A", "phone": "+9711", "website": "a.com", "email": "a@a.com"})
    
    broken = []
    for i in range(50):
        broken.append({"business_name": "A"})
    
    import os
    null_path = os.devnull
    
    report_list = build_report({"good": good, "broken": broken}, 100, 0.05, null_path)
    
    rep = {}
    for x in report_list:
        rep[x["source"]] = x
    
    assert rep["good"]["health_flag"] == "OK", rep["good"]
    assert rep["broken"]["health_flag"] == "BROKEN", rep["broken"]
    print("health.py self-check OK")
