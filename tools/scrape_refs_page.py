#!/usr/bin/env python3
"""Scrape one page of refs.video/archive/launch.

Usage: python3 -I tools/scrape_refs_page.py <page> [out_dir]

Writes into out_dir (default: current project folder):
  refs-launch-page<N>-thumbnails/NN_<id>.<ext>
  launch-page<N>-videos.json   (all fields, incl. verified flag)
  launch-page<N>-videos.md     (table)
Prints a JSON summary with the rows that still need a fallback search.
"""
import html, json, os, re, sys, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def get(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def g(pat, s, d=""):
    m = re.search(pat, s, re.S)
    return m.group(1) if m else d


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<!--.*?-->", "", s))).strip()


def x_link(tid):
    import time
    for attempt in range(4):
        try:
            d = json.loads(get(f"https://cdn.syndication.twimg.com/tweet-result?id={tid}&token=a", 15))
            return f"https://x.com/{d['user']['screen_name']}/status/{tid}", True
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return f"https://x.com/i/status/{tid}", False


def as_ok(app_id):
    try:
        return json.loads(get(f"https://itunes.apple.com/lookup?id={app_id}", 15)).get("resultCount", 0) > 0
    except Exception:
        return False


def yt_ok(vid):
    try:
        get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json", 15)
        return True
    except Exception:
        return False


def main():
    pg = int(sys.argv[1])
    out = sys.argv[2] if len(sys.argv) > 2 else os.getcwd()
    page = get(f"https://refs.video/archive/launch?page={pg}").decode("utf-8", "replace")
    i = page.find('id="archive"')
    if i < 0:
        print(json.dumps({"page": pg, "error": "archive section not found (blocked or empty page)"}))
        sys.exit(1)
    cards = re.split(r'class="ax-cw group/card', page[i:])[1:]
    tdir = os.path.join(out, f"refs-launch-page{pg}-thumbnails")
    os.makedirs(tdir, exist_ok=True)
    rows = []
    for n, c in enumerate(cards, 1):
        vid = g(r'data-id="([^"]+)"', c)
        src = html.unescape(g(r'<img[^>]*src="([^"]+)"', c))
        ref, _, brand = [x.strip() for x in text(g(r'<p class="ax-id">(.*?)</p>', c)).partition("·")]
        title = html.unescape(g(r'<h3 class="ax-t" title="([^"]*)"', c))
        dur = text(g(r'class="ax-d ax-num[^"]*">(.*?)</span>', c))
        found_by = ""
        if vid.startswith("yt-"):
            url, ok, source = f"https://www.youtube.com/watch?v={vid[3:]}", yt_ok(vid[3:]), "YouTube"
        elif vid.startswith("tt-"):
            # TikTok is blocked in India, so the link is built from the ID and not checked.
            url, ok, source = f"https://www.tiktok.com/@_/video/{vid[3:]}", False, "TikTok"
            found_by = "TikTok – not checked"
        elif vid.startswith("as-"):
            # App Store app preview video: link to the app's store page.
            url, ok, source = f"https://apps.apple.com/app/id{vid[3:]}", as_ok(vid[3:]), "App Store"
        elif vid.isdigit():
            (url, ok), source = x_link(vid), "X"
        else:
            url, ok, source = f"https://refs.video/v/{vid}", False, "unknown"
            found_by = f"unknown source type '{vid.split('-')[0]}'"
        thumb = ""
        if src:
            ext = "webp" if ".webp" in src else ("png" if ".png" in src else "jpg")
            thumb = os.path.join(tdir, f"{n:02d}_{vid}.{ext}")
            try:
                open(thumb, "wb").write(get(src))
            except Exception:
                thumb = ""
        rows.append(dict(n=n, ref=ref, brand=brand, title=title, duration=dur, source=source,
                         video_url=url, verified=ok, found_by="direct id" if ok else found_by,
                         refs_url=f"https://refs.video/v/{vid}", thumbnail_src=src,
                         thumbnail=os.path.relpath(thumb, out) if thumb else ""))
    json.dump(rows, open(os.path.join(out, f"launch-page{pg}-videos.json"), "w"), indent=1, ensure_ascii=False)
    write_md(pg, rows, out)
    print(json.dumps({"page": pg, "count": len(rows),
                      "needs_fallback": [r for r in rows if not r["verified"] and r["source"] in ("X", "YouTube", "App Store")],
                      "tiktok_not_checked": [r["n"] for r in rows if r["source"] == "TikTok"]},
                     ensure_ascii=False, indent=1))


def write_md(pg, rows, out):
    md = [f"# refs.video · Launch archive · page {pg}\n",
          f"Source: https://refs.video/archive/launch?page={pg}\n",
          "| # | Title | Brand | Length | Video | Status | Thumbnail |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        status = "verified" if r["verified"] else (r.get("found_by") or "unverified")
        md.append(f"| {r['n']} | {r['title']} | {r['brand']} | {r['duration']} | "
                  f"[{r['source']}]({r['video_url']}) | {status} | `{os.path.basename(r['thumbnail'])}` |")
    open(os.path.join(out, f"launch-page{pg}-videos.md"), "w").write("\n".join(md) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--rewrite-md":
        # python3 -I tools/scrape_refs_page.py --rewrite-md <page> [out_dir]
        pg = int(sys.argv[2]); out = sys.argv[3] if len(sys.argv) > 3 else os.getcwd()
        write_md(pg, json.load(open(os.path.join(out, f"launch-page{pg}-videos.json"))), out)
    else:
        main()
