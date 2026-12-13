#!/usr/bin/env python3
"""Find the playable MP4 for every X video (and App Store preview stream) and write videos-reference/media.js.
Covers the launch pages and all-films.json.

Usage: python3 -I tools/fetch_x_media.py
Results are cached in videos-reference/media.json, so reruns only fetch new videos.
"""
import glob, json, os, re, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "videos-reference")
CACHE = os.path.join(SITE, "media.json")


def pick(variants):
    """Best variant whose short side is at most 720px (what refs.video plays); else the smallest."""
    def short_side(v):
        m = re.search(r"/(\d+)x(\d+)/", v["url"])
        return min(int(m.group(1)), int(m.group(2))) if m else 0
    ok = [v for v in variants if short_side(v) <= 720]
    if ok:
        return max(ok, key=lambda v: (short_side(v), v.get("bitrate", 0)))["url"]
    return min(variants, key=lambda v: v.get("bitrate", 0))["url"]


def mp4_for(tid):
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"https://cdn.syndication.twimg.com/tweet-result?id={tid}&token=a",
                                         headers={"User-Agent": "Mozilla/5.0"})
            d = json.load(urllib.request.urlopen(req, timeout=15))
            for m in d.get("mediaDetails", []):
                v = [x for x in m.get("video_info", {}).get("variants", []) if x.get("content_type") == "video/mp4"]
                if v:
                    return pick(v)
            return ""  # post exists but has no video
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None  # could not reach it; try again next run


def appstore_stream(vid):
    """App Store preview video stream (.m3u8) from the app's store page."""
    app = vid[3:]
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"https://apps.apple.com/us/app/id{app}", headers={"User-Agent": "Mozilla/5.0"})
            h = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
            m = re.findall(r'https://[^"\\ ]+?\.m3u8', h)
            return m[0] if m else ""
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ""
            time.sleep(1.5 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None


def fetch_one(vid):
    return appstore_stream(vid) if vid.startswith("as-") else mp4_for(vid)


def main():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    ids = set()
    for f in glob.glob(os.path.join(ROOT, "launch-page*-videos.json")):
        for r in json.load(open(f)):
            vid = r["refs_url"].rsplit("/", 1)[-1]
            if vid.isdigit() or vid.startswith("as-"):
                ids.add(vid)
    other = os.path.join(ROOT, "all-films.json")  # the non-launch films (tools/collect_all_films.py)
    for r in (json.load(open(other)) if os.path.exists(other) else []):
        if r["verified"] and (r["id"].isdigit() or r["id"].startswith("as-")):
            ids.add(r["id"])
    todo = sorted(i for i in ids if i not in cache)
    with ThreadPoolExecutor(8) as ex:
        for tid, url in zip(todo, ex.map(fetch_one, todo)):
            if url is not None:
                cache[tid] = url
    json.dump(cache, open(CACHE, "w"), indent=0)
    with open(os.path.join(SITE, "media.js"), "w") as out:
        out.write("window.MEDIA = ")
        json.dump({k: v for k, v in cache.items() if v}, out, separators=(",", ":"))
        out.write(";\n")
    print(f"{len(ids)} X + App Store videos · {sum(1 for i in ids if cache.get(i))} playable · "
          f"{len(todo)} fetched this run · {sum(1 for i in ids if i not in cache)} unreachable (retry later)")


if __name__ == "__main__":
    main()
