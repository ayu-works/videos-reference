# Videos Reference (refs.video launch-film archive)

## Goal
Use refs.video's reference films to make exceptionally good videos of many types, with taste. The user is not a film producer or animator, so the work covers (1) analysing the references and (2) how that knowledge turns into real videos. The user treats **every film in the archive as a good example**: no taste ratings; formulas come from what films in a group share. Groups follow refs.video's own categories, industries and styles.

## Rules from the user
- **Don't install, run or vendor third-party open-source projects for the core work.** refs.video's analysis tool ("dissect", github.com/0xpratzyy/dissect, MIT) may be read to learn what it measures, never used. We build our own pipeline.
- Still open: may our pipeline use general building blocks (ffmpeg, a local speech-to-text model, vision/audio Python libraries, Apple Vision OCR), or ffmpeg only? Recommended: the building blocks. Ask before installing anything.
- Don't get around refs.video's Cloudflare check (e.g. with headless Chrome). An attempt was blocked; pages that return "Just a moment..." are skipped.
- TikTok is blocked in India: keep TikTok links, never check or open them.
- Use Sonnet agents (medium effort) for per-page/per-film agent work when the user asks for agents; prefer plain scripts for deterministic fetching.

## Data on disk (project root)
- `launch-page1..130-videos.json` / `.md`: one per refs.video launch archive page (`/archive/launch?page=N`, landscape only). 3,107 films. Fields: n, ref, brand, title, duration, source (X / YouTube / App Store / TikTok), video_url, verified, found_by, refs_url, thumbnail_src, thumbnail.
- `refs-launch-page<N>-thumbnails/NN_<id>.<ext>`: 3,107 thumbnails.
- `all-launch-videos.csv`: everything in one file.
- `taxonomy.json`: refs.video groups → film ids, plus card data for **every film seen in any list (5,788; 2,681 not in our launch set yet). refs.video categories do not overlap: Explainers, Motion, Teasers etc. have no launch films**.
- Film ids: numeric = X post id; `yt-` YouTube; `as-` App Store app id; `tt-` TikTok.
- Totals: X 1,859 · YouTube 1,148 · App Store 94 · TikTok 6. 29 links unconfirmed (deleted posts, private YouTube, TikTok).
- `all-films.json` + `refs-other-thumbnails/<id>.<ext>`: the other **3,633** refs.video films, so the site has all **6,740** (the number in refs.video/sitemap.xml). 2,681 have refs.video card data (from taxonomy.json); 952 (mostly vertical: their /v/ pages and `?ar=` lists are 403 for scripts and disallowed in robots.txt) take title/account/shape from X post data or YouTube oEmbed, so their titles are captions. Fields add `aspect` (16x9 / 9x16 / 1x1 / blank) and `in_refs_list`. Unconfirmed: X 7, YouTube 1, App Store 8; TikTok 407 never checked.
- `haiku-labels.json`: **our own** labels (Haiku, 29 agents, 2026-12-13) for the 721 sitemap-only X/YouTube films: descriptive title, brand, category, industry, styles, tags, confidence (high 268 · medium 390 · low 63). Made from thumbnail + caption only. refs.video's own groups always win; the film page says "labelled by Haiku" and keeps the original caption. The 231 sitemap-only TikTok films stay unlabelled.
- refs.video robots.txt: `/api/` (incl. `/api/thumb`) and `?ar= ?q= ?sort=` lists are disallowed: never fetch them. `/v/` pages and the sitemap are allowed.

## Tools (`tools/`, run with `python3 -I`)
- `scrape_refs_page.py <page>`: one archive page → thumbnails + json + md; `--rewrite-md <page>`.
- `repair_pages.py [pages]`: fixes older rows in place (TikTok/App Store labels, blank lengths).
- `fetch_x_media.py`: playable media per film → `videos-reference/media.json` (cache) + `media.js`. X: the **720p** mp4 (short side ≤720; never 4K). App Store: preview `.m3u8` from apps.apple.com.
- `scrape_taxonomy.py`: refs.video group lists → `taxonomy.json`. Path-based lists paginate fine; `?tag=` lists give page 1 only (later pages are Cloudflare-challenged).
- `collect_all_films.py [--limit N]`: sitemap ids minus launch → `all-films.json`, thumbnails, and X mp4s into media.json. Resumable. YouTube shape: oEmbed of the `/shorts/` address (113x200 = vertical); 403 there = embedding off, video exists.
- `merge_haiku_labels.py <dir>`: Haiku's batch outputs → `haiku-labels.json` (drops unknown ids and keys).
- `build_site.py`: launch page json + all-films.json + haiku-labels.json + taxonomy → `videos-reference/data.js` (`window.FILMS` with `launch`, `aspect`; `window.GROUPS` incl. the Launch category). Rerun after any data change; run `fetch_x_media.py` first when films were added.
- `serve.py [port]`: no-cache server for the project root. Site: **http://127.0.0.1:8765/videos-reference/**.

## Site (`videos-reference/`)
- **Public**: GitHub repo https://github.com/ayu-works/videos-reference (branch main), GitHub Pages at https://ayu-works.github.io/videos-reference/ (root index.html redirects to videos-reference/). Pages rebuilds on every push. `.gitignore` keeps out .env, thumbnail copies, videos/, and other projects' folders (refs-clone, scene, scripts, output, build, node_modules).
- Thumbnails: `thumb` = the source's own image (pbs.twimg / i.ytimg / mzstatic, as refs.video does); `thumb_local` = our copy, used only as fallback (works locally, not on Pages).
- `index.html`: archive grid of all 6,740 films in the refs.video layout (own name "Videos Reference", own branding). Search, source pills, Browse panel (categories incl. Launch films and "No category yet" / industry incl. "No industry yet" / style / launch tags / shape, then a Brands row), unconfirmed filter, grid/list, 24-per-page pagination in a floating bar at the bottom, state in the URL. Works at phone width (390px).
- `video.html?id=`: film page. X plays inline from video.twimg.com; App Store via hls.js (jsdelivr; Chrome's native HLS claims support but fails); YouTube via youtube-nocookie iframe (needs the http server, not file://); TikTok iframe attempt. Group tags, "Films like this" by shared groups. Analysis sections are placeholders.
- `analysis.html`: the analysis plan (our own pipeline; refs.video's public method as a checklist; Haiku vs Sonnet; time/cost; order of work).
- `discussion.html`: how to turn references into videos (paths A code-built/Remotion, B AI video, C screen recording, D hybrid, E hand to an editor) + 9 questions with answers saved in localStorage.
- Gotchas: every page needs `<meta name="referrer" content="no-referrer">` or video.twimg.com returns 403. Always use the 720p file. The server must send no-cache, or the browser keeps stale pages.

## State at end of session 1 (2026-12-13)
- Done: links + thumbnails for all 130 pages; inline playback; pagination; Analysis + Discussion tabs.
- Session 2 (2026-12-13): taxonomy run finished 15:44 (26 groups), site rebuilt, server and Browse filters checked. Steps below are kept for reference.
  1. `ps -eo pid,command | grep scrape_taxonomy` — if it's still running, wait for it to exit. When it's done, `taxonomy.json` has a `3d-animation` group and a fresh modification time. If it died or session 1 was closed before it finished, rerun `python3 -I tools/scrape_taxonomy.py` (about 15 min, saves only at the end).
  2. `python3 -I tools/build_site.py`.
  3. Make sure the site server answers on port 8765 (`curl -sI http://127.0.0.1:8765/videos-reference/`); if not, start `python3 -I tools/serve.py 8765` in the background.
  4. Screenshot the archive with the Browse panel open (headless Chrome is fine for our own local site) and check the filters work.
  5. Tell the user the group counts (which are complete, which stopped at 24 because of Cloudflare), then continue with "Next".
- Next:
  1. Get the user's answers on the Discussion page and the building-blocks question.
  2. Build our own measuring pipeline: shots and transitions → type on screen → colour and light → sound and voice → frame sheets (hook every 0.25 s for 3 s, one per shot, transition strips, timeline). Compare with refs.video's numbers on a few films.
  3. Trial on ~40 films (5 per group × 8), with 10 run through both Haiku and Sonnet, shown side by side on the film page.
  4. Then the full run by group, group formulas (Opus), and the "check a render against references" step.
  5. Optional: tag the `?tag=` groups (and categories for the 952 sitemap-only films) ourselves during analysis.
