#!/usr/bin/env python3
"""Collect every refs.video film that is not in the launch extraction -> all-films.json.

Usage: python3 -I tools/collect_all_films.py [--limit N]

Film ids come from refs.video/sitemap.xml (every /v/<id> page; 6,740 at 2026-12-13).
Card data (ref, brand, title, length, thumbnail) comes from taxonomy.json where refs.video's
lists showed the film. Vertical films' pages are blocked for scripts (403), so for films not in
any list we ask the source itself: X post data (cdn.syndication.twimg.com) and YouTube oEmbed.
Rules kept: TikTok links are stored but never checked or opened; refs.video /api/ paths
(disallowed in robots.txt) are never fetched; no Cloudflare workaround.

Also fills videos-reference/media.json with the 720p mp4 of each X film it reads.
Resumable: films already in all-films.json with verified=True are skipped.
"""
import html, json, os, re, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scrape_refs_page as sp  # noqa: E402
from fetch_x_media import pick  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "all-films.json")
THUMBS = "refs-other-thumbnails"
CACHE = os.path.join(ROOT, "videos-reference", "media.json")


def source_of(vid):
    return ("YouTube" if vid.startswith("yt-") else "App Store" if vid.startswith("as-")
            else "TikTok" if vid.startswith("tt-") else "X")


def retry(fn, tries=3):
    for a in range(tries):
        try:
            return fn()
        except Exception as e:
            if getattr(e, "code", 0) in (403, 404):
                return None
            time.sleep(1.5 * (a + 1))
    return None


def tidy(text):
    """An X caption as a short title: no links, entities decoded, cut at ~80 characters."""
    t = re.sub(r"https?://t\.co/\S+", "", html.unescape(text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return (t[:78].rsplit(" ", 1)[0] + "…") if len(t) > 80 else t


def save_thumb(vid, src):
    if not src or "refs.video/api/" in src or src.startswith("/"):
        return ""
    ext = (os.path.splitext(urllib.parse.urlparse(src).path)[1] or ".jpg")[:5]
    rel = f"{THUMBS}/{vid}{ext}"
    path = os.path.join(ROOT, rel)
    if os.path.exists(path):
        return rel
    data = retry(lambda: sp.get(src, 20))
    if not data:
        return ""
    open(path, "wb").write(data)
    return rel


def one(vid, card, media):
    src = source_of(vid)
    r = {"id": vid, "ref": card.get("ref", ""), "brand": card.get("brand", ""), "title": card.get("title", ""),
         "duration": card.get("duration", ""), "source": src, "video_url": "", "verified": False,
         "found_by": "", "aspect": "", "in_refs_list": bool(card), "thumbnail_src": card.get("thumbnail_src", ""),
         "thumbnail": ""}
    if src == "X":
        d = retry(lambda: json.loads(sp.get(f"https://cdn.syndication.twimg.com/tweet-result?id={vid}&token=a", 15)))
        if d and d.get("user"):
            r["video_url"] = f"https://x.com/{d['user']['screen_name']}/status/{vid}"
            r["verified"], r["found_by"] = True, "X post data"
            r["brand"] = r["brand"] or d["user"].get("name", "")
            r["title"] = r["title"] or tidy(d.get("text"))
            for m in d.get("mediaDetails", []):
                vi = m.get("video_info", {})
                v = [x for x in vi.get("variants", []) if x.get("content_type") == "video/mp4"]
                if v:
                    media[vid] = pick(v)
                    ar = vi.get("aspect_ratio") or [0, 0]
                    r["aspect"] = "9x16" if ar[1] > ar[0] else "1x1" if ar[0] == ar[1] else "16x9"
                    if not r["duration"] and vi.get("duration_millis"):
                        s = round(vi["duration_millis"] / 1000)
                        r["duration"] = f"{s // 60}:{s % 60:02d}"
                    r["thumbnail_src"] = r["thumbnail_src"] or m.get("media_url_https", "")
                    break
            else:
                media.setdefault(vid, "")
        else:
            r["video_url"], r["found_by"] = f"https://x.com/i/status/{vid}", "X post not found"
    elif src == "YouTube":
        y = vid[3:]
        r["video_url"] = f"https://www.youtube.com/watch?v={y}"
        # the /shorts/ form of the address makes oEmbed report the real shape (113x200 = vertical)
        code = [0]

        def oembed():
            try:
                return json.loads(sp.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/shorts/{y}&format=json", 15))
            except Exception as e:
                code[0] = getattr(e, "code", 0)
                raise
        o = retry(oembed)
        if o:
            r["verified"], r["found_by"] = True, "YouTube oEmbed"
            r["brand"] = r["brand"] or o.get("author_name", "")
            r["title"] = r["title"] or o.get("title", "")
            w, h = o.get("width") or 0, o.get("height") or 0
            r["aspect"] = "9x16" if h > w else "16x9"
            r["thumbnail_src"] = r["thumbnail_src"] or f"https://i.ytimg.com/vi/{y}/hqdefault.jpg"
        elif code[0] in (401, 403):  # exists, but the owner turned embedding off
            r["verified"], r["found_by"] = True, "YouTube (embedding off: opens on YouTube)"
            r["thumbnail_src"] = r["thumbnail_src"] or f"https://i.ytimg.com/vi/{y}/hqdefault.jpg"
        else:
            r["found_by"] = "YouTube video not found (private or removed)"
    elif src == "App Store":
        app = vid[3:]
        r["video_url"] = f"https://apps.apple.com/app/id{app}"
        lk = retry(lambda: json.loads(sp.get(f"https://itunes.apple.com/lookup?id={app}", 15)))
        if lk and lk.get("resultCount"):
            a = lk["results"][0]
            r["verified"], r["found_by"] = True, "App Store lookup"
            r["brand"] = r["brand"] or a.get("trackName", "")
            r["title"] = r["title"] or a.get("trackName", "")
            if not r["thumbnail_src"] or "/api/" in r["thumbnail_src"]:
                r["thumbnail_src"] = a.get("artworkUrl512", "")
        else:
            r["found_by"] = "App Store app not found"
    else:  # TikTok: keep the link, never check or open it
        r["video_url"] = f"https://www.tiktok.com/@_/video/{vid[3:]}"
        r["found_by"] = "TikTok – not checked"
        r["aspect"] = "9x16"
    if not r["title"]:
        r["title"] = f"{src} video {vid.split('-')[-1]}"
    if src != "TikTok":
        r["thumbnail"] = save_thumb(vid, r["thumbnail_src"])
    return r


def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    sm = sp.get("https://refs.video/sitemap.xml", 60).decode("utf-8", "replace")
    ids = list(dict.fromkeys(re.findall(r"<loc>https://refs\.video/v/([^<]+)</loc>", sm)))
    launch = set(json.load(open(os.path.join(ROOT, "taxonomy.json")))["groups"]["launch"]["ids"])
    cards = json.load(open(os.path.join(ROOT, "taxonomy.json")))["films"]
    prev = {r["id"]: r for r in json.load(open(OUT))} if os.path.exists(OUT) else {}
    todo = [i for i in ids if i not in launch and not (prev.get(i, {}).get("verified")
                                                     or prev.get(i, {}).get("source") == "TikTok")]
    if limit:
        todo = todo[:limit]
    os.makedirs(os.path.join(ROOT, THUMBS), exist_ok=True)
    media = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    print(f"sitemap {len(ids)} films · launch {len(launch)} · others {len(ids) - len(launch)} · to fetch {len(todo)}", flush=True)
    done = 0

    def save():
        order = {i: n for n, i in enumerate(ids)}
        rows = sorted(prev.values(), key=lambda r: order.get(r["id"], 1e9))
        json.dump(rows, open(OUT + ".tmp", "w"), ensure_ascii=False, indent=0)
        os.replace(OUT + ".tmp", OUT)
        json.dump(dict(media), open(CACHE + ".tmp", "w"), indent=0)
        os.replace(CACHE + ".tmp", CACHE)

    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(lambda i: one(i, cards.get(i, {}), media), todo):
            prev[r["id"]] = r
            done += 1
            if done % 200 == 0:
                save()
                print(f"  {done}/{len(todo)}", flush=True)
    save()
    rows = list(prev.values())
    by = {}
    for r in rows:
        k = (r["source"], "ok" if r["verified"] else "unconfirmed")
        by[k] = by.get(k, 0) + 1
    print(f"{len(rows)} other films -> all-films.json · " + " · ".join(f"{s} {k} {n}" for (s, k), n in sorted(by.items())))
    print(f"vertical: {sum(1 for r in rows if r['aspect'] == '9x16')} · thumbnails saved: {sum(1 for r in rows if r['thumbnail'])}")


if __name__ == "__main__":
    main()
