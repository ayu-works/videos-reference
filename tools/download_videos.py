#!/usr/bin/env python3
"""Download the playable films into videos/<Category>/<id> · <brand> · <title>/.

Usage: python3 -I tools/download_videos.py [--source X,"App Store"] [--limit N] [--workers 4]

Each film folder gets video.mp4 and info.json (id, title, brand, source, link, duration, shape, groups).
Category folder = the film's refs.video category (Launch films first), else Haiku's, else "No category yet".
X: the 720p mp4 from videos-reference/media.json. App Store: the preview stream saved to mp4 with ffmpeg
(no re-encode). YouTube needs a downloader and is not handled here yet. TikTok is never downloaded.
Resumable: a folder that already has video.mp4 is skipped. Writes to .part first, so a cut download is redone.
"""
import json, os, re, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "videos-reference")
OUT = os.path.join(ROOT, "videos")
CATS = [("launch", "Launch films"), ("explainers", "Explainers"), ("film-music", "Film + music"),
        ("motion", "Motion design"), ("product-demos", "Product demos"), ("teasers", "Teasers"),
        ("talking-head", "Talking head"), ("interactive-3d", "Interactive + 3D")]


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def safe(s, n):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", s or "")
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:n].strip()


def folder(f):
    cat = next((label for key, label in CATS if key in f["groups"]), "No category yet")
    name = " · ".join(x for x in [f["id"], safe(f["brand"], 30), safe(f["title"], 70)] if x)
    return os.path.join(OUT, cat, name)


def fetch(f, src):
    d = folder(f)
    final = os.path.join(d, "video.mp4")
    if os.path.exists(final):
        return "skip", 0
    os.makedirs(d, exist_ok=True)
    part = final + ".part"
    for attempt in range(3):
        try:
            if src.endswith(".m3u8"):
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-c", "copy",
                                "-bsf:a", "aac_adtstoasc", "-f", "mp4", part], check=True, timeout=300)
            else:
                req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as out:
                    while chunk := r.read(1 << 20):
                        out.write(chunk)
            os.replace(part, final)
            info = {k: f.get(k) for k in ("id", "title", "brand", "source", "url", "duration", "aspect", "groups",
                                           "caption", "labelled_by")}
            json.dump(info, open(os.path.join(d, "info.json"), "w"), ensure_ascii=False, indent=1)
            return "ok", os.path.getsize(final)
        except Exception:
            time.sleep(2 * (attempt + 1))
    if os.path.exists(part):
        os.remove(part)
    return "fail", 0


def main():
    sources = [s.strip() for s in arg("--source", "X,App Store").split(",")]
    limit, workers = int(arg("--limit", 0)), int(arg("--workers", 4))
    films = json.loads(open(os.path.join(SITE, "data.js")).read().split("window.FILMS = ", 1)[1].split(";\nwindow.GROUPS", 1)[0])
    media = json.load(open(os.path.join(SITE, "media.json")))
    todo = [(f, media[f["id"]]) for f in films
            if f["source"] in sources and f["source"] != "TikTok" and f["verified"] and media.get(f["id"])]
    if limit:
        todo = todo[:limit]
    print(f"{len(todo)} films to fetch ({', '.join(sources)}) -> videos/", flush=True)
    n, got, res = 0, 0, {"ok": 0, "skip": 0, "fail": 0}
    with ThreadPoolExecutor(workers) as ex:
        for status, size in ex.map(lambda t: fetch(*t), todo):
            n += 1
            res[status] += 1
            got += size
            if n % 100 == 0:
                print(f"  {n}/{len(todo)} · new {res['ok']} · skipped {res['skip']} · failed {res['fail']} · {got / 1e9:.1f} GB", flush=True)
    print(f"done: new {res['ok']} · already there {res['skip']} · failed {res['fail']} · {got / 1e9:.1f} GB this run")


if __name__ == "__main__":
    main()
