#!/usr/bin/env python3
"""Fix rows written by the older page script, in place, keeping links agents found by search.

Fixes: TikTok rows labelled X, App Store rows labelled unknown, blank lengths.
Usage: python3 -I tools/repair_pages.py [page ...]   (no pages = all)
"""
import glob, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scrape_refs_page as sp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def durations(pg):
    page = sp.get(f"https://refs.video/archive/launch?page={pg}").decode("utf-8", "replace")
    part = page[page.find('id="archive"'):]
    out = {}
    for c in re.split(r'class="ax-cw group/card', part)[1:]:
        out[sp.g(r'data-id="([^"]+)"', c)] = sp.text(sp.g(r'class="ax-d ax-num[^"]*">(.*?)</span>', c))
    return out


def main():
    want = {int(a) for a in sys.argv[1:]}
    total = {"tiktok": 0, "appstore": 0, "duration": 0}
    for f in sorted(glob.glob(os.path.join(ROOT, "launch-page*-videos.json"))):
        pg = int(re.search(r"page(\d+)-", f).group(1))
        if want and pg not in want:
            continue
        rows, changed = json.load(open(f)), False
        for r in rows:
            vid = r["refs_url"].rsplit("/", 1)[-1]
            if vid.startswith("tt-") and r["source"] != "TikTok":
                r.update(source="TikTok", video_url=f"https://www.tiktok.com/@_/video/{vid[3:]}",
                         verified=False, found_by="TikTok – not checked")
                total["tiktok"] += 1; changed = True
            elif vid.startswith("as-") and r["source"] != "App Store":
                ok = sp.as_ok(vid[3:])
                r.update(source="App Store", video_url=f"https://apps.apple.com/app/id{vid[3:]}",
                         verified=ok, found_by="direct id" if ok else "App Store – app not found")
                total["appstore"] += 1; changed = True
        if any(not r["duration"] for r in rows):
            try:
                d = durations(pg)
                for r in rows:
                    new = d.get(r["refs_url"].rsplit("/", 1)[-1], "")
                    if not r["duration"] and new:
                        r["duration"] = new; total["duration"] += 1; changed = True
            except Exception as e:
                print(f"page {pg}: could not refetch lengths ({e})")
        if changed:
            json.dump(rows, open(f, "w"), indent=1, ensure_ascii=False)
            sp.write_md(pg, rows, ROOT)
    print("fixed:", total)


if __name__ == "__main__":
    main()
