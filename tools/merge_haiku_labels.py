#!/usr/bin/env python3
"""Merge Haiku's label files (one JSON list per batch) into haiku-labels.json.

Usage: python3 -I tools/merge_haiku_labels.py <dir with batch*.json outputs>

Haiku labels the films refs.video's lists never showed us (mostly vertical, sitemap-only), from their
thumbnail + caption: a descriptive title, brand, category, industry, styles, tags, confidence.
Keys outside refs.video's groups are dropped. Only ids from all-films.json are kept.
Then run tools/build_site.py.
"""
import glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATS = {"launch", "explainers", "film-music", "motion", "product-demos", "teasers", "talking-head", "interactive-3d"}
INDS = {"saas", "app", "yc", "crypto", "developer-tools", "fintech", "robotics", "hardware", "cars"}
STYLES = {"kinetic-type", "ui-animation", "app-store", "3d-animation", "animated-explainers"}
TAGS = {"product-reveal", "data-visualization", "before-after", "logo-reveal"}


def main():
    src = sys.argv[1]
    known = {r["id"] for r in json.load(open(os.path.join(ROOT, "all-films.json")))}
    out_path = os.path.join(ROOT, "haiku-labels.json")
    labels = json.load(open(out_path)) if os.path.exists(out_path) else {}
    bad_files, dropped = [], 0
    for f in sorted(glob.glob(os.path.join(src, "batch*.json"))):
        try:
            rows = json.load(open(f))
        except Exception:
            bad_files.append(os.path.basename(f))
            continue
        for r in rows:
            i = str(r.get("id", ""))
            if i not in known:
                dropped += 1
                continue
            cat = r.get("category") if r.get("category") in CATS else ""
            labels[i] = {
                "title": str(r.get("title") or "").strip()[:90],
                "brand": str(r.get("brand") or "").strip()[:60],
                "category": cat,
                "industry": r.get("industry") if r.get("industry") in INDS else "",
                "styles": [s for s in r.get("styles") or [] if s in STYLES],
                "tags": [t for t in r.get("tags") or [] if t in TAGS],
                "confidence": r.get("confidence") if r.get("confidence") in ("high", "medium", "low") else "",
            }
    json.dump(labels, open(out_path, "w"), ensure_ascii=False, indent=1)
    cats = {}
    for v in labels.values():
        cats[v["category"] or "(none)"] = cats.get(v["category"] or "(none)", 0) + 1
    print(f"{len(labels)} films labelled -> haiku-labels.json · dropped {dropped} unknown ids · unreadable files: {bad_files or 'none'}")
    print("categories:", ", ".join(f"{k} {n}" for k, n in sorted(cats.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
