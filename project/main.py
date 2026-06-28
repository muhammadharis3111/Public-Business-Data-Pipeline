"""CLI entry point for the dataset pipeline.

    py main.py                 # run with config.json
    py main.py --city Toronto --category "Home services" --country-code CA

Overrides let you retarget the pipeline without editing config.json.
"""
import os
import sys
import json
import logging
import argparse


def load_config(path, args):
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    for key, val in (("city", args.city), ("category", args.category),
                     ("country_code", args.country_code), ("osm_bbox", args.bbox)):
        if val:
            cfg[key] = val
    return cfg


def main():
    p = argparse.ArgumentParser(description="Public business-dataset pipeline")
    p.add_argument("--config", default="config.json")
    p.add_argument("--city")
    p.add_argument("--category")
    p.add_argument("--country-code", dest="country_code")
    p.add_argument("--bbox", help="OSM bounding box 'S,W,N,E'")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s | %(message)s",
        datefmt="%H:%M:%S")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, base_dir)
    from src.pipeline.run import run

    cfg = load_config(os.path.join(base_dir, args.config), args)
    logging.info("Target: %s in %s, %s", cfg["category"], cfg["city"], cfg["country"])
    summary = run(cfg, base_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
