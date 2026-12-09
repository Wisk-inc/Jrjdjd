# CorX Labs site: notes for Claude Code

## House style for everything written here

Pages, release notes, feed items, llms.txt, blog posts and X posts all follow this. Nathan's own voice is short
and direct; the site should read the same way.

- **Short, plain sentences.** Say the thing. Numbers beat adjectives.
- **No em dashes in prose.** Use a comma, a colon, a full stop or brackets. Page titles keep the
  "Name — subtitle" form.
- **Don't praise the writing.** No "stated plainly", "honest about", "we say so plainly", "the honest answer".
  State the limit and move on. ("Honest" is fine as a model behaviour, e.g. CorX3.8's register.)
- **No "not just X, but Y"** and no "It's not X, it's Y".
- **Avoid these words:** delve, tapestry, testament, pivotal, underscore, showcase, seamless, robust, landscape,
  realm, crucial, vibrant, foster, enhance, meticulous, boast, groundbreaking, renowned, additionally,
  moreover, furthermore, "in summary", "it is important to note".
- **No trailing "-ing" clauses** that add significance ("…, highlighting how…").
- **Bold sparingly**, headings in sentence case.
- **Every claim from the project's own docs or benchmark files**, with losses next to wins.

Run `python3 tools/style-check.py` before committing; it lists what to fix.

## Automa releases

A new Automa APK goes on the site like this; the last "Automa 1.9.x" commit is the template. An hourly scheduled
check runs these steps when one appears.

1. The APK is in Wisk-inc/paperclip, branch `claude/automa-android-apk-uiimmy`, at
   `releases/android/Automa-<version>.apk`, from a commit named "Automa <version> (build <n>): release APK…" (or
   "Release Automa <version> (build <n>)"). The notes come from its entry in `ui/src/lib/release-history.ts`, its
   row in `AUTOMA.md` and that commit's message.
2. `python3 tools/automa-apk.py check <new.apk>` must say OK: same package, higher versionCode, same signing
   certificate. If it does not, publish nothing and tell Nathan why.
3. `git mv downloads/Automa-<old>.apk downloads/Automa-<new>.apk`, copy the new APK over it, then run
   `python3 tools/automa-apk.py redirects <new>` and `python3 tools/automa-apk.py card <new>` (the old card stays).
4. The version and APK links on `/automa/` (not inside "What's new"), `/`, `/models/`, `/nathan/`, `/blog/`,
   `/blog/automa-is-out/`, `llms.txt` and `llms-full.txt`, and under the download button on `/automa/` the size,
   version code and SHA-256 (`check` prints all three). Release dates are the release's; page dates
   (`dateModified`, `article:modified_time`, sitemap `lastmod`) are the day of the edit.
5. On `/automa/`: a notes paragraph and a history row at the top of "What's new" (house style, numbers from the
   docs, limits next to wins), the version count card (count the versions in release-history.ts), and the
   free-models table and FAQ if models changed. In `feed.xml`, a new item and `lastBuildDate`.
6. `python3 tools/automa-apk.py pages` must say OK. Style check, the pages in a browser, one commit on the session
   branch, `merge --no-ff` into main, one push (Vercel's daily limit), then the site-check workflow: the live APK's
   SHA-256 must match main, and so must the one /automa/ shows.

## Release workflow

- Work on the session's `claude/...` branch, then merge into `main` with `git merge --no-ff` and push.
- Page titles don't change.
- The site's address is `https://www.corx-labs.com` (Vercel redirects `corx-labs.com` there). Every absolute link
  in a page, the sitemap, llms.txt and feed links use www. Feed `<guid>` values stay as first published.
- FAQ answers must match their FAQPage JSON-LD text exactly.
- `python3 tools/seo-audit.py` before a commit: it must list no errors (a finding in brackets is a note). It checks
  canonicals, titles, descriptions, headings, links, share tags, JSON-LD and the sitemap.
  `python3 -I tools/jsonld-check.py <schema.d.ts>` checks the JSON-LD against schema.org; its docstring says where
  the file comes from.
- JSON-LD: Google rejects an app (`SoftwareApplication`, `MobileApplication`, `WebApplication`) that has no `offers`,
  and wants a real star rating before it shows one as a rich result. Never invent a rating or a review. A model in
  the benchmark catalogue is a `CreativeWork`, not an app. The lab's own products keep the app type and always
  carry `offers` (price 0). A headline is 110 characters at most. An `@id` has one `#`.
- A page's dates (`dateModified`, `article:modified_time`, sitemap `lastmod`) agree with each other.
- In `vercel.json` a redirect's `source` ends in `/`, unless it names a file. Vercel adds the `/` to an address
  before it reads the redirects, so `/docs` alone never matched: 43 short links answered 404 until 7 December 2026.
  Each one is listed twice now, with and without the `/`. The site check follows every redirect in the file.
- Check pages in a browser under the CSP in `_headers`, at 360, 390 and 1440 px, in light and dark.
- `models/pluvium/index.html` is generated: edit `tools/build-pluvium-page.py` and `tools/pluvium_scorecard.py`,
  then run `python3 tools/build-pluvium-page.py`. Benchmark pages come from `tools/build-benchmarks.py`, which
  keeps each page's last-changed date in `tools/benchmarks-lastmod.json` (commit it with the pages): a page
  whose text did not change keeps its date in `dateModified` and the sitemap (the site's header and footer do
  not count as its text). The compare tool takes its models
  as `#m=`, not `?m=`: robots.txt blocks every address with a `?`. One comparison page per pair: the catalogue
  refuses A-vs-B when B-vs-A is listed, because the two pages are duplicates. When a comparison is removed, redirect
  its address in `vercel.json` (with and without the last `/`) and in `_redirects`, and paste
  `tools/sitemap-benchmarks.xml` into `sitemap.xml` between the two benchmarks comments.
- `models/bantam/index.html` describes Bantam (PyPI `bantamtrain`; its docs are in Wisk-inc/AboxRebuildcode, branch
  `ccr-7311f534-ijbzpp`, folder `bantam/`). Its numbers come from the published package's README, so update the
  page, the products and home cards, the founder table, llms.txt and llms-full.txt when a new version is on PyPI.
- `models/tristream-2/index.html` describes TriStream-2 (its docs are in Wisk-inc/transformers, branch
  `claude/linear-context-architecture-a35c6h`: `helix-lm/docs/TRISTREAM.md`, `TRISTREAM_HANDOVER.md` and
  `src/helix_lm/music/tristream.py`). It was released on 9 December 2026 while its training continues (Nathan said so; this
  sandbox cannot open Hugging Face to check): the pages link `https://huggingface.co/CorxLabs/Tristream-V2-SVS`,
  count it as the seventh model and the fifth with trained weights, and say the licence of its weights is on its
  model card (the site does not name one). The numbers on the pages are TriStream-2.0's, after 25.8 hours. When a
  run reports new numbers or a model is released, update the page, the products and home cards, the home page's key
  fact and FAQ, the founder and developers tables, the HELIX page's helix-lm version, llms.txt and llms-full.txt.
  Its build notes are `blog/building-a-singing-voice-conversion-model/`. It has a line in every footer (hand-written
  pages and `tools/bm_common.py`).
- `scam-radar/index.html` is generated by `tools/build-scam-radar-page.py`, which writes real numbers into it from
  `assets/data/scam-radar.json`: refresh that copy from the `scam-radar-data` branch before building. The data is
  published by `.github/workflows/scam-radar.yml`: it scans around the clock and publishes after every cycle (300
  visits, then the export and the push: about 100 s in November 2026, longer as the data grows). Each run stops
  starting cycles after 55 minutes, by the clock, and starts the next; `scam-radar-keepalive.yml` restarts the
  chain if it stops. A run that has waited over 30 minutes without starting does not count as a scan, there or
  in the scan's own hand-over step: on 7 December 2026 one sat queued for 27 hours (GitHub will not cancel it), the
  keep-alive took it for a scan about to start, and the page showed day-old numbers. The hand-over step made the
  same mistake the next day and stopped the chain again. A cycle count instead of the clock ran every run into the step's 75-minute timeout.
  GitHub's own schedule skips most starts, so it is only the backstop. The status file says whether a scan is
  running (`scan.state`), and the snapshot keeps the last cycles (`recentCycles`) for the page's live chart.
  raw.githubusercontent.com can serve a branch's old files for minutes after a push, so the page and the map
  ask `api/scam-radar-status.js` for the branch's current commit and read files at that commit.
- Vercel's free plan allows 100 deployments a day, and every push to any branch can start one. The data branch
  gets a commit every minute or two, so it must never deploy: Vercel reads `vercel.json` from the commit it builds, so
  `publish.sh` writes one with deploys turned off into each data commit (main's setting does not reach that
  branch). Keep pushes to main few. If the site check shows "Deployment rate limited", the site stays on its
  last build until the limit resets; then push to main again, or redeploy main from Vercel.
- `.github/workflows/site-check.yml` (manual) checks the live site from a GitHub runner: host, which commit
  each live file matches, the APK, redirects, CSP, scan API, Radar data age, and the pages in a real browser.
  This sandbox cannot reach the site; run that workflow and read its log instead.
- What may be published is decided in `tools/scam-radar/sanitize.mjs` and `export.mjs`: a site is named only on
  strong evidence, defanged, and from a scam page only its title is kept, with phone numbers, emails and links
  removed. Never contacts, tracking IDs, page text or code. Contacts from named sites go out only as slow one-way
  keys (`contacts/xx.json`, PBKDF2-SHA256 with a million rounds, cached in `contact-keys.json` next to the database)
  so the page can match one a visitor pastes. A fast hash would let anyone hash every number in a country and
  get the list back. Jamaican numbers are counted, never listed. A real site hacked to host a scam page (domain registered a year or more
  before Radar first saw it, no borrowed brand in its name, not a hosting platform) is counted, never named.
- Each scan run starts `tools/scam-radar/hunt-jamaica.mjs --hunt` in the background (Scam Finder's `jamaica` and
  `lottery` hunt profiles, about eight minutes). Its leads are added between two cycles with `--add`, so only one
  process writes to Radar's database at a time.
- The link checker's deep dive is `GET /api/scam-finder?depth=2` (up to 40 s; `vercel.json` gives the function
  60 s), three per ten minutes per address. `?contact=` checks an email address or phone number. Breach checks
  need `HIBP_API_KEY` on the host. `guarded-request.mjs` checks every address Scam Finder connects to for the API.
  Never patch `dns.lookup` or the global `fetch` in the API: Vercel's runtime shares the process and talks to
  local addresses, and every request then fails with a 500.
- `scam-radar/map/index.html`, `assets/css/scam-map.css` and `assets/js/scam-map.js` come from
  `python3 tools/build-scam-map-page.py` (Scam Finder's viewer, unedited; this site's changes are in
  `assets/js/scam-map-boot.js`).
- `assets/js/scam-finder-core.js`, `api/scam-finder.js` and `netlify/functions/scam-finder.js` are bundles: after
  changing `tools/scam-radar/`, run `node tools/scam-radar/build-bundles.mjs` (it fetches esbuild through npx).
