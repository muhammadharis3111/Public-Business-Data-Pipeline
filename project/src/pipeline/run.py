import os
import csv
import json
import logging
from datetime import date
from collections import Counter

from src.collectors import osm, yellowpages
from src.cleaning.record import clean_record
from src.matching.dedupe import find_duplicates
from src.scoring.score import enrich, is_valid
from src import health

log = logging.getLogger("pipeline")

FINAL_COLUMNS = [
    "business_name", "business_category", "website", "phone", "email",
    "city", "state_region", "country", "recommended_contact_method",
    "contactable", "data_quality_score", "verification_status",
    "confirmed_by_multiple_sources", "duplicate_group", "merged_record_count",
    "source_category", "area", "domain", "postal_code", "source_name",
    "source_url", "date_collected", "notes",
]

_OTHER_EMIRATES = {"abu dhabi", "sharjah", "ajman", "ras al khaimah",
                   "umm al quwain", "fujairah", "al ain"}


def _off_market(rec):
    city = rec.get("city")
    if city:
        city_lower = city.strip().lower()
        if city_lower in _OTHER_EMIRATES:
            return True
    
    state = rec.get("state_region")
    if state:
        state_lower = state.strip().lower()
        if state_lower in _OTHER_EMIRATES:
            return True
    
    return False


def _write_csv(path, rows):
    file = open(path, "w", newline="", encoding="utf-8-sig")
    writer = csv.DictWriter(file, fieldnames=FINAL_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    
    for row in rows:
        writer.writerow(row)
    
    file.close()


def run(cfg, base_dir):
    today = date.today().isoformat()
    raw_dir = os.path.join(base_dir, "data", "raw")
    region = cfg["country_code"]

    per_source = {}
    
    collectors = [(osm, "osm.json"), (yellowpages, "yellowpages.json")]
    
    for mod, fname in collectors:
        try:
            raw_path = os.path.join(raw_dir, fname)
            records = mod.collect(cfg, raw_path)
            per_source[mod.SOURCE_NAME] = records
        except Exception as e:
            log.error("collector %s crashed: %s", mod.SOURCE_NAME, e)
            per_source[mod.SOURCE_NAME] = []

    health_report_path = os.path.join(base_dir, "reports", "source_health.json")
    health.build_report(per_source, cfg["min_records_expected"],
                        cfg["source_health_min_phone_coverage"],
                        health_report_path)

    raw_all = []
    for source_name in per_source:
        records = per_source[source_name]
        for record in records:
            raw_all.append(record)
    
    log.info("collected %d raw records from %d sources", len(raw_all), len(per_source))

    cleaned = []
    for raw_record in raw_all:
        clean = clean_record(raw_record, region, cfg["category"])
        cleaned.append(clean)
    
    records_with_name = []
    for c in cleaned:
        if c["business_name"]:
            records_with_name.append(c)
    cleaned = records_with_name
    
    before_count = len(cleaned)
    dubai_only = []
    for c in cleaned:
        if not _off_market(c):
            dubai_only.append(c)
    cleaned = dubai_only
    
    if before_count != len(cleaned):
        dropped = before_count - len(cleaned)
        log.info("dropped %d off-market (non-Dubai) records", dropped)
    
    cleaned_path = os.path.join(base_dir, "data", "processed", "cleaned.json")
    file = open(cleaned_path, "w", encoding="utf-8")
    json.dump(cleaned, file, ensure_ascii=False, indent=2)
    file.close()

    merged, dup_count = find_duplicates(cleaned)

    for record in merged:
        enrich(record)
        record["date_collected"] = today
    
    merged.sort(key=lambda r: r["data_quality_score"], reverse=True)

    valid = []
    rejected = []
    for record in merged:
        if is_valid(record):
            valid.append(record)
        else:
            rejected.append(record)

    _write_csv(os.path.join(base_dir, "data", "final", "dataset.csv"), valid)
    _write_csv(os.path.join(base_dir, "data", "rejected", "rejected.csv"), rejected)
    
    all_records_path = os.path.join(base_dir, "data", "processed", "all_records.json")
    file = open(all_records_path, "w", encoding="utf-8")
    json.dump(merged, file, ensure_ascii=False, indent=2)
    file.close()

    summary = build_summary(cfg, raw_all, merged, valid, rejected, dup_count, per_source)
    reports_dir = os.path.join(base_dir, "reports")
    _write_summary(summary, reports_dir)
    
    log.info("DONE: %d valid, %d rejected, %d duplicates merged",
             len(valid), len(rejected), dup_count)
    return summary


def build_summary(cfg, raw_all, merged, valid, rejected, dup_count, per_source):
    n = len(merged)
    if n == 0:
        n = 1
    
    website_count = 0
    phone_count = 0
    email_count = 0
    multi_source_count = 0
    
    for r in merged:
        if r.get("website"):
            website_count = website_count + 1
        if r.get("phone"):
            phone_count = phone_count + 1
        if r.get("email"):
            email_count = email_count + 1
        if r.get("confirmed_by_multiple_sources"):
            multi_source_count = multi_source_count + 1
    
    pct_website = round(100 * website_count / n, 1)
    pct_phone = round(100 * phone_count / n, 1)
    pct_email = round(100 * email_count / n, 1)
    pct_multi = round(100 * multi_source_count / n, 1)
    
    methods = Counter()
    for r in merged:
        method = r["recommended_contact_method"]
        methods[method] = methods[method] + 1
    
    total_score = 0
    for r in merged:
        total_score = total_score + r["data_quality_score"]
    avg_score = round(total_score / n, 1)
    
    problems = []
    if pct_email < 50:
        problems.append("Email coverage low (most directory listings omit email).")
    if pct_website < 50:
        problems.append("Website coverage low for one source.")
    if dup_count:
        problems.append(str(dup_count) + " duplicate records merged across sources.")
    
    records_per_source = {}
    for source_name in per_source:
        records_per_source[source_name] = len(per_source[source_name])
    
    summary = {
        "category": cfg["category"],
        "city": cfg["city"],
        "country": cfg["country"],
        "total_collected_raw": len(raw_all),
        "unique_businesses_after_merge": len(merged),
        "valid_records": len(valid),
        "rejected_records": len(rejected),
        "duplicate_records_merged": dup_count,
        "pct_with_website": pct_website,
        "pct_with_phone": pct_phone,
        "pct_with_email": pct_email,
        "pct_confirmed_multi_source": pct_multi,
        "average_quality_score": avg_score,
        "contact_method_distribution": dict(methods),
        "records_per_source_raw": records_per_source,
        "main_data_quality_problems": problems,
    }
    
    return summary


def _write_summary(s, reports_dir):
    json_path = os.path.join(reports_dir, "summary.json")
    file = open(json_path, "w", encoding="utf-8")
    json.dump(s, file, ensure_ascii=False, indent=2)
    file.close()
    
    lines = []
    lines.append("# Summary Analysis — " + s["category"] + " in " + s["city"] + ", " + s["country"])
    lines.append("")
    lines.append("- Total records collected (raw): **" + str(s["total_collected_raw"]) + "**")
    lines.append("- Unique businesses after merge: **" + str(s["unique_businesses_after_merge"]) + "**")
    lines.append("- Valid records: **" + str(s["valid_records"]) + "**")
    lines.append("- Rejected records: **" + str(s["rejected_records"]) + "**")
    lines.append("- Duplicate records merged: **" + str(s["duplicate_records_merged"]) + "**")
    lines.append("- With website: **" + str(s["pct_with_website"]) + "%**")
    lines.append("- With phone: **" + str(s["pct_with_phone"]) + "%**")
    lines.append("- With email: **" + str(s["pct_with_email"]) + "%**")
    lines.append("- Confirmed by multiple sources: **" + str(s["pct_confirmed_multi_source"]) + "%**")
    lines.append("- Average quality score: **" + str(s["average_quality_score"]) + "**")
    lines.append("")
    lines.append("## Recommended contact method distribution")
    
    sorted_methods = sorted(s["contact_method_distribution"].items(), key=lambda x: -x[1])
    for method_name, count in sorted_methods:
        lines.append("- " + method_name + ": " + str(count))
    
    lines.append("")
    lines.append("## Records per source (raw)")
    for source_name in s["records_per_source_raw"]:
        count = s["records_per_source_raw"][source_name]
        lines.append("- " + source_name + ": " + str(count))
    
    lines.append("")
    lines.append("## Main data-quality problems")
    if len(s["main_data_quality_problems"]) > 0:
        for problem in s["main_data_quality_problems"]:
            lines.append("- " + problem)
    else:
        lines.append("- None notable.")
    
    md_path = os.path.join(reports_dir, "summary.md")
    file = open(md_path, "w", encoding="utf-8")
    file.write("\n".join(lines) + "\n")
    file.close()
