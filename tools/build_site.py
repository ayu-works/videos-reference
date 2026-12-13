#!/usr/bin/env python3
"""Build videos-reference/data.js from every launch-page<N>-videos.json plus all-films.json
(the other refs.video films, from tools/collect_all_films.py).

Usage: python3 -I tools/build_site.py
Rerun any time more pages finish (or analysis files land in videos-reference/analysis/).
"""
import glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "videos-reference")


def remote(src):
    """Thumbnails load from the source's own image server (X, YouTube, Apple), as refs.video does.
    refs.video's own /api/ copies (TikTok) are not used; those cards fall back to the local copy."""
    return src if src.startswith("https://") and "refs.video" not in src else ""


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "launch-page*-videos.json")),
                   key=lambda f: int(re.search(r"page(\d+)-", f).group(1)))
    tax = {}
    tpath = os.path.join(ROOT, "taxonomy.json")
    if os.path.exists(tpath):
        tax = json.load(open(tpath))["groups"]
    member = {}
    for key, g in tax.items():
        for i in g["ids"]:
            member.setdefault(i, []).append(key)
    # our own labels for films refs.video's lists never showed (tools/merge_haiku_labels.py)
    hpath = os.path.join(ROOT, "haiku-labels.json")
    haiku = json.load(open(hpath)) if os.path.exists(hpath) else {}
    for i, lab in haiku.items():
        if i in member:
            continue  # refs.video's own groups win
        keys = [lab.get("category"), lab.get("industry"), *lab.get("styles", []), *lab.get("tags", [])]
        member[i] = [k for k in keys if k and k in tax]
    seen, films = set(), []
    for f in files:
        page = int(re.search(r"page(\d+)-", f).group(1))
        for r in json.load(open(f)):
            vid = r["refs_url"].rsplit("/", 1)[-1]
            if vid in seen:
                continue
            seen.add(vid)
            a = os.path.join(SITE, "analysis", f"{vid}.json")
            films.append({
                "id": vid, "page": page, "n": r["n"], "ref": r["ref"], "brand": r["brand"],
                "title": r["title"], "duration": r["duration"], "source": r["source"],
                "url": r["video_url"], "verified": r["verified"], "status": r.get("found_by", ""),
                "thumb": remote(r.get("thumbnail_src", "")),
                "thumb_local": ("../" + r["thumbnail"]) if r.get("thumbnail") else "",
                "analysed": os.path.exists(a), "launch": True, "aspect": "16x9",
                "groups": member.get(vid, []),
            })
    other = os.path.join(ROOT, "all-films.json")
    for n, r in enumerate(json.load(open(other)) if os.path.exists(other) else [], 1):
        vid = r["id"]
        if vid in seen:
            continue
        seen.add(vid)
        a = os.path.join(SITE, "analysis", f"{vid}.json")
        films.append({
            "id": vid, "page": 0, "n": n, "ref": r["ref"], "brand": r["brand"], "title": r["title"],
            "duration": r["duration"], "source": r["source"], "url": r["video_url"], "verified": r["verified"],
            "status": r.get("found_by", ""), "thumb": remote(r.get("thumbnail_src", "")),
            "thumb_local": ("../" + r["thumbnail"]) if r.get("thumbnail") else "",
            "analysed": os.path.exists(a), "launch": False, "aspect": r.get("aspect", ""),
            "in_lists": r.get("in_refs_list", False), "groups": member.get(vid, []),
        })
        lab = haiku.get(vid)
        if lab and not r.get("in_refs_list"):
            films[-1].update({"caption": r["title"], "title": lab.get("title") or r["title"],
                              "brand": lab.get("brand") or r["brand"], "labelled_by": "haiku",
                              "label_confidence": lab.get("confidence", "")})
    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, "data.js"), "w") as out:
        out.write("window.FILMS = ")
        json.dump(films, out, ensure_ascii=False, separators=(",", ":"))
        out.write(";\n")
        ids = {f["id"] for f in films}
        groups = [{"key": k, "label": g["label"], "kind": g["kind"], "url": g["url"],
                   "count_site": g["count_shown"], "count": sum(1 for f in films if k in f["groups"]),
                   "complete": len(g["ids"]) >= int((g["count_shown"] or "0").replace(",", "") or 0)}
                  for k, g in tax.items()]
        out.write("window.GROUPS = ")
        json.dump(groups, out, ensure_ascii=False, separators=(",", ":"))
        out.write(";\n")
    tagged = sum(1 for f in films if f["groups"])
    nl = sum(1 for f in films if f["launch"])
    print(f"{len(films)} films ({nl} launch from {len(files)} pages + {len(films) - nl} others) -> "
          f"videos-reference/data.js ({tagged} with at least one group)")


if __name__ == "__main__":
    main()
