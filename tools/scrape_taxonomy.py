#!/usr/bin/env python3
"""Collect refs.video's categories, industries, styles and tags, and which films sit in each.

Usage: python3 -I tools/scrape_taxonomy.py
Writes taxonomy.json: {"groups": {key: {...label, kind, url, count_shown, ids}}, "films": {id: card fields}}
"films" holds every film seen in any list (title, brand, ref, duration, thumbnail_src), including
ones that are not in the launch extraction, so they can be added later.
"""
import html, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scrape_refs_page as sp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GROUPS = [
    # kind, key, label, path (refs.video list)
    ("category", "launch", "Launch films", "/archive/launch"),
    ("category", "explainers", "Explainers", "/archive/explainers"),
    ("category", "film-music", "Film + music", "/archive/films"),
    ("category", "motion", "Motion design", "/archive/motion"),
    ("category", "product-demos", "Product demos", "/archive/demo"),
    ("category", "teasers", "Teasers", "/archive/teaser"),
    ("category", "talking-head", "Talking head", "/archive?tag=talking-head"),
    ("category", "interactive-3d", "Interactive + 3D", "/archive/interactive"),
    ("industry", "saas", "SaaS", "/archive/launch/saas"),
    ("industry", "app", "Apps", "/archive/launch/app"),
    ("industry", "cars", "Cars", "/archive?tag=automotive"),
    ("industry", "yc", "YC startups", "/archive?tag=yc"),
    ("industry", "developer-tools", "Developer tools", "/archive?tag=developer-tools"),
    ("industry", "fintech", "Fintech", "/archive?tag=fintech"),
    ("industry", "hardware", "Hardware", "/archive?tag=hardware"),
    ("industry", "robotics", "Robotics", "/archive?tag=robotics"),
    ("industry", "crypto", "Crypto", "/archive?tag=crypto"),
    ("style", "kinetic-type", "Kinetic type", "/archive?tag=kinetic-type"),
    ("style", "ui-animation", "UI animation", "/archive?tag=ui-animation"),
    ("style", "app-store", "App Store videos", "/archive/app-store-previews"),
    ("style", "3d-animation", "3D animation", "/archive?tag=3d-animation"),
    ("style", "animated-explainers", "Animated explainers", "/archive/explainers/animated"),
    ("tag", "product-reveal", "Product reveal", "/archive?tag=product-reveal"),
    ("tag", "data-visualization", "Data visualisation", "/archive?tag=data-visualization"),
    ("tag", "before-after", "Before and after", "/archive?tag=before-after"),
    ("tag", "logo-reveal", "Logo reveal", "/archive?tag=logo-reveal"),
]


def page_url(path, n):
    if n == 1:
        return "https://refs.video" + path
    return "https://refs.video" + path + ("&" if "?" in path else "?") + f"page={n}"


def fetch(url):
    for attempt in range(4):
        try:
            return sp.get(url).decode("utf-8", "replace")
        except Exception:
            time.sleep(2 * (attempt + 1))
    return ""


def cards(h):
    i = h.find('id="archive"')
    out = []
    for c in re.split(r'class="ax-cw group/card', h[i:] if i >= 0 else "")[1:]:
        vid = sp.g(r'data-id="([^"]+)"', c)
        if not vid:
            continue
        ref, _, brand = [x.strip() for x in sp.text(sp.g(r'<p class="ax-id">(.*?)</p>', c)).partition("·")]
        out.append({"id": vid, "ref": ref, "brand": brand,
                    "title": html.unescape(sp.g(r'<h3 class="ax-t" title="([^"]*)"', c)),
                    "duration": sp.text(sp.g(r'class="ax-d ax-num[^"]*">(.*?)</span>', c)),
                    "thumbnail_src": html.unescape(sp.g(r'<img[^>]*src="([^"]+)"', c))})
    return out


def main():
    groups, films = {}, {}
    for kind, key, label, path in GROUPS:
        first = fetch(page_url(path, 1))
        shown = sp.text(sp.g(r'<b class="ax-num">([\d,]+)</b>', first))
        # page links look like /archive/x?page=N#archive or /archive?tag=y&amp;page=N#archive,
        # sometimes on a different path than the one asked for: follow what the page links to.
        links = [html.unescape(l) for l in re.findall(r'href="(/archive[^"#]*?[?&](?:amp;)?page=\d+)[^"]*"', first)]
        pages = max([int(re.search(r"page=(\d+)", l).group(1)) for l in links] + [1])
        base = re.sub(r"([?&])page=\d+", r"\1page={n}", links[0]) if links else None
        htmls = [first]
        if base:
            with ThreadPoolExecutor(6) as ex:
                htmls += list(ex.map(fetch, ["https://refs.video" + base.format(n=n) for n in range(2, pages + 1)]))
        ids = []
        for h in htmls:
            for c in cards(h):
                films.setdefault(c["id"], c)
                ids.append(c["id"])
        ids = list(dict.fromkeys(ids))
        groups[key] = {"kind": kind, "label": label, "url": "https://refs.video" + path,
                       "count_shown": shown, "pages": pages, "ids": ids,
                       "empty_pages": sum(1 for h in htmls if not h)}
        print(f"{kind:9} {label:22} shown {shown:>6}  pages {pages:>3}  got {len(ids):>5}", flush=True)
    json.dump({"groups": groups, "films": films}, open(os.path.join(ROOT, "taxonomy.json"), "w"),
              ensure_ascii=False)
    print(f"{len(films)} distinct films across all lists -> taxonomy.json")


if __name__ == "__main__":
    main()
