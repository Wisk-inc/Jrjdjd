#!/usr/bin/env python3
"""SEO audit of the site as built. Run it from the repo root before a commit:

  python3 tools/seo-audit.py            summary, 12 examples per finding
  python3 tools/seo-audit.py -v         every example
  python3 tools/seo-audit.py --skip-benchmarks   leave the generated /benchmarks/ pages out of the per-page checks

It checks what Search Console and site-audit tools report: canonicals, titles, descriptions, headings, image
alts and files, internal links and their #fragments, link text, Open Graph and Twitter tags, hreflang, JSON-LD
(that it parses, and the properties Google requires for each type), duplicate ids, and the sitemap: its pages,
its dates and its images. A finding in brackets is a note, not an error. tools/jsonld-check.py checks the same
JSON-LD against the schema.org vocabulary.
"""
import datetime, html, json, re, sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(".")
SITE = "https://www.corx-labs.com"
SKIP = ("node_modules/", "tools/", ".git/", "netlify/", "api/")
VERBOSE = "-v" in sys.argv
SKIP_BM = "--skip-benchmarks" in sys.argv
TODAY = datetime.date.today().isoformat()
GENERIC = {"click here", "here", "read more", "learn more", "more", "link", "this", "details", "start", "go", "this page"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None; self.metas = []; self.links = []; self.h = []; self.imgs = []; self.anchors = []
        self.ids = []; self.jsonld = []; self.lang = None; self.stack = []; self._cap = None; self._buf = []
        self._a = None; self.text = []; self._skiptext = 0; self.iframes = []; self.in_head = True

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a and a["id"]: self.ids.append(a["id"])
        if tag == "html": self.lang = a.get("lang")
        if tag == "body": self.in_head = False
        if tag == "meta": self.metas.append(a)
        if tag == "link": self.links.append(a)
        if tag == "title" and self.in_head and self.title is None: self._cap = ("title", None); self._buf = []
        if re.fullmatch(r"h[1-6]", tag): self._cap = ("h", int(tag[1])); self._buf = []
        if tag == "script":
            self._skiptext += 1
            if a.get("type") == "application/ld+json": self._cap = ("ld", None); self._buf = []
        if tag in ("style", "noscript", "template", "svg"): self._skiptext += 1
        if tag == "img":
            self.imgs.append(a)
            if self._a is not None: self._a["text"].append(a.get("alt") or "")
            if self._cap and self._cap[0] == "h": self._buf.append(a.get("alt") or "")
        if tag == "iframe": self.iframes.append(a)
        if tag == "a":
            self._a = dict(attrs=a, text=[]); self.anchors.append(self._a)
        if tag == "svg" and self._a is not None:
            pass

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template", "svg"): self._skiptext = max(0, self._skiptext - 1)
        if self._cap:
            kind, lvl = self._cap
            if kind == "title" and tag == "title": self.title = "".join(self._buf).strip(); self._cap = None
            elif kind == "h" and tag == f"h{lvl}": self.h.append((lvl, " ".join("".join(self._buf).split()))); self._cap = None
            elif kind == "ld" and tag == "script": self.jsonld.append("".join(self._buf)); self._cap = None
        if tag == "a": self._a = None

    def handle_data(self, data):
        if self._cap: self._buf.append(data)
        if self._a is not None and not self._skiptext: self._a["text"].append(data)
        if not self._skiptext and not self.in_head: self.text.append(data)


def url_of(f):
    p = f.as_posix()
    if f.name == "index.html":
        return SITE + "/" + (f.parent.as_posix() + "/" if f.parent.as_posix() != "." else "")
    return SITE + "/" + p


pages = {}
for f in sorted(ROOT.rglob("*.html")):
    p = f.as_posix()
    if any(p.startswith(s) for s in SKIP): continue
    pg = Page(); pg.feed(f.read_text(encoding="utf-8", errors="replace")); pg.file = p
    pages[url_of(f)] = pg

find = defaultdict(list)
def add(kind, url, detail=""): find[kind].append((url.replace(SITE, "") or "/", detail))

def meta(pg, key, attr="name"):
    return [m.get("content") for m in pg.metas if (m.get(attr) or "").lower() == key]

def exists(path):
    """A site path (/x/y, /x/, /x.png) as a file or a directory index in the repo."""
    path = unquote(path.split("#")[0].split("?")[0])
    if not path.startswith("/"): return None
    t = ROOT / path.lstrip("/")
    if path.endswith("/"): return (t / "index.html").exists()
    if t.is_file(): return True
    if (ROOT / (path.lstrip("/") + ".html")).is_file(): return True      # cleanUrls
    return (t / "index.html").exists()

v = json.loads(Path("vercel.json").read_text())
redirect_src = {r["source"] for r in v.get("redirects", [])} | {r["source"] for r in v.get("rewrites", [])}
ids_of = {u: set(pg.ids) for u, pg in pages.items()}
inbound = defaultdict(set)

def walk_ld(node, out):
    if isinstance(node, dict):
        t = node.get("@type")
        if t: out.append(node)
        for val in node.values(): walk_ld(val, out)
    elif isinstance(node, list):
        for x in node: walk_ld(x, out)

REQ = {  # what Google's rich-result docs list as required (r) and recommended (w)
    "Article": (["headline", "image", "datePublished", "author"], ["dateModified", "publisher"]),
    "NewsArticle": (["headline", "image", "datePublished", "author"], ["dateModified", "publisher"]),
    "BlogPosting": (["headline", "image", "datePublished", "author"], ["dateModified", "publisher"]),
    "TechArticle": (["headline", "image", "datePublished", "author"], ["dateModified", "publisher"]),
    "FAQPage": (["mainEntity"], []),
    "BreadcrumbList": (["itemListElement"], []),
    "SoftwareApplication": (["name", "offers"], ["operatingSystem", "applicationCategory"]),
    "MobileApplication": (["name", "offers"], ["operatingSystem", "applicationCategory"]),
    "WebApplication": (["name", "offers"], ["operatingSystem", "applicationCategory"]),
    "Dataset": (["name", "description"], ["creator", "license"]),
    "Organization": (["name"], []),
    "Person": (["name"], []),
    "WebSite": (["name", "url"], []),
    "ImageObject": ([], []),
    "VideoObject": (["name", "thumbnailUrl", "uploadDate"], ["description"]),
    "ProfilePage": (["mainEntity"], []),
    "ItemList": (["itemListElement"], []),
}

for url, pg in pages.items():
    is_bm = "/benchmarks/" in url
    robots = " ".join(x or "" for x in meta(pg, "robots"))
    noindex = "noindex" in robots
    canon = [l.get("href") for l in pg.links if (l.get("rel") or "").lower() == "canonical"]
    if not (SKIP_BM and is_bm):
        # ---- head
        if not pg.title: add("title missing", url)
        else:
            n = len(pg.title)
            if n > 65: add("title over 65 characters", url, f"{n}: {pg.title}")
            if n < 15: add("title under 15 characters", url, f"{n}: {pg.title}")
        d = meta(pg, "description")
        if not d or not d[0]: add("description missing", url)
        else:
            n = len(d[0])
            if n > 160: add("description over 160 characters", url, f"{n}: {d[0][:90]}…")
            if n < 70 and not noindex: add("description under 70 characters", url, f"{n}: {d[0]}")
            if len(d) > 1: add("more than one meta description", url)
        if not pg.lang: add("html lang missing", url)
        if not meta(pg, "viewport"): add("viewport meta missing", url)
        if not any("charset" in m for m in pg.metas): add("charset meta missing", url)
        if len(canon) > 1: add("more than one canonical", url)
        # ---- headings
        h1 = [t for l, t in pg.h if l == 1]
        if len(h1) == 0: add("h1 missing", url)
        if len(h1) > 1: add("more than one h1", url, " | ".join(h1)[:140])
        if any(not t for l, t in pg.h): add("empty heading", url)
        prev = 0
        for l, t in pg.h:
            if prev and l > prev + 1: add("heading level skipped", url, f"h{prev} -> h{l}: {t[:60]}"); break
            prev = l
        # ---- images
        for im in pg.imgs:
            src = im.get("src") or ""
            if "alt" not in im: add("img without alt", url, src)
            if src.startswith("/") and exists(src) is False: add("img file missing", url, src)
            if src.startswith("http://"): add("http:// resource", url, src)
            if src and not src.startswith("data:") and not (im.get("width") and im.get("height")):
                add("img without width and height", url, src)
        # ---- social
        if not noindex:
            for k in ("og:title", "og:description", "og:image", "og:url", "og:type"):
                if not meta(pg, k, "property"): add(f"{k} missing", url)
            if not meta(pg, "twitter:card"): add("twitter:card missing", url)
            ogu = meta(pg, "og:url", "property")
            if ogu and canon and ogu[0] != canon[0]: add("og:url differs from canonical", url, f"{ogu[0]} vs {canon[0]}")
            for k, a in (("og:image", "property"), ("twitter:image", "name")):
                for im in meta(pg, k, a):
                    if im and im.startswith(SITE) and exists(im[len(SITE):]) is False: add(f"{k} file missing", url, im)
                    if im and not im.startswith("https://"): add(f"{k} not an absolute https URL", url, im)
            hl = [(l.get("hreflang"), l.get("href")) for l in pg.links if l.get("hreflang")]
            for lang, href in hl:
                if href != url and href in pages:
                    back = [h for l2, h in [(l.get("hreflang"), l.get("href")) for l in pages[href].links if l.get("hreflang")] if h == url]
                    if not back: add("hreflang without a return link", url, f"{lang} {href}")
                if href and href not in pages: add("hreflang to a page that is not here", url, f"{lang} {href}")
        # ---- structured data
        for raw in pg.jsonld:
            try: data = json.loads(raw)
            except Exception as e:
                add("JSON-LD does not parse", url, str(e)[:80]); continue
            nodes = []; walk_ld(data, nodes)
            for n in nodes:
                types = n["@type"] if isinstance(n["@type"], list) else [n["@type"]]
                for t in types:
                    if t not in REQ: continue
                    if set(n.keys()) <= {"@type", "@id", "name", "url"} and t not in ("WebSite",) and "@id" in n and len(n) <= 3:
                        continue   # a reference to a node defined elsewhere
                    req, rec = REQ[t]
                    for k in req:
                        if k not in n: add(f"JSON-LD {t} without {k}", url, n.get("@id", n.get("name", ""))[:80] if isinstance(n.get("@id", n.get("name", "")), str) else "")
                    for k in rec:
                        if k not in n: add(f"(recommended) JSON-LD {t} without {k}", url, str(n.get("@id", n.get("name", "")))[:80])
                    if t in ("Article", "NewsArticle", "BlogPosting", "TechArticle") and isinstance(n.get("headline"), str) and len(n["headline"]) > 110:
                        add("JSON-LD headline over 110 characters", url, f'{len(n["headline"])}: {n["headline"][:70]}')
                    if (t == types[0] and set(types) & {"SoftwareApplication", "MobileApplication", "WebApplication"} and "@id" in n
                            and len(n) > 4 and not ("aggregateRating" in n or "review" in n)):
                        add("(note) app markup with no star rating: Google's app rich result needs a real aggregateRating or review",
                            url, str(n.get("name", ""))[:60])
                for k in ("datePublished", "dateModified", "uploadDate"):
                    val = n.get(k)
                    if isinstance(val, str) and val[:10] > TODAY: add("JSON-LD date in the future", url, f"{k} {val}")
                for k in ("image", "logo", "thumbnailUrl", "contentUrl"):
                    val = n.get(k)
                    vals = val if isinstance(val, list) else [val]
                    for x in vals:
                        if isinstance(x, dict): x = x.get("url") or x.get("contentUrl")
                        if isinstance(x, str) and x.startswith(SITE) and exists(x[len(SITE):]) is False:
                            add("JSON-LD image file missing", url, x)
        # ---- ids
        seen = set(); dup = set()
        for i in pg.ids:
            if i in seen: dup.add(i)
            seen.add(i)
        if dup: add("duplicate id", url, ", ".join(sorted(dup))[:120])
        words = len(" ".join(pg.text).split())
        if words < 150 and not noindex: add("under 150 words of text", url, str(words))
    # ---- links (always, they are how pages are found)
    for a in pg.anchors:
        at = a["attrs"]; href = at.get("href")
        if href is None:
            if not (SKIP_BM and is_bm) and "name" not in at and "id" not in at and at.get("role") != "button":
                add("a without href", url, " ".join("".join(a["text"]).split())[:50])
            continue
        h = href.strip()
        if h.startswith(("mailto:", "tel:", "javascript:", "data:", "sms:")): continue
        text = " ".join("".join(a["text"]).split())
        label = text or at.get("aria-label") or at.get("title") or ""
        if not (SKIP_BM and is_bm):
            if not label: add("link with no text", url, h)
            elif text.lower().strip(" .→»›") in GENERIC and not at.get("aria-label"): add("generic link text", url, f"{text!r} -> {h}")
        if h.startswith("http://"):
            add("http:// link", url, h); continue
        if h.startswith("https://corx-labs.com"): add("link to the non-www host", url, h); continue
        if h.startswith(SITE): h = h[len(SITE):] or "/"
        if h.startswith("#"):
            frag = h[1:]
            if frag and frag not in ids_of[url] and frag != "top": add("#fragment that is not on the page", url, h)
            continue
        if not h.startswith("/"):
            if not h.startswith("https://"): add("relative link", url, h)
            continue
        path, _, frag = h.partition("#")
        path = path.split("?")[0]
        if path in redirect_src: continue
        if path.startswith("/api/"): continue
        ok = exists(path)
        if not ok: add("broken internal link", url, h); continue
        target = SITE + (path if path.endswith("/") or "." in path.rsplit("/", 1)[-1] else path + "/")
        if target in pages:
            if target != url: inbound[target].add(url)
            if frag and frag not in ids_of[target] and not frag.startswith("m="):   # #m= is the compare tool's selection
                add("#fragment that is not on the target page", url, h)
            if any("noindex" in (x or "") for x in meta(pages[target], "robots")) and target != url: pass

# ---- sitemap
sm = Path("sitemap.xml").read_text(encoding="utf-8")
for block in re.findall(r"<url>(.*?)</url>", sm, re.S):
    loc = re.search(r"<loc>([^<]+)</loc>", block).group(1)
    lm = re.search(r"<lastmod>([^<]+)</lastmod>", block)
    if lm and lm.group(1)[:10] > TODAY: add("sitemap lastmod in the future", loc, lm.group(1))
    if not lm: add("sitemap url without lastmod", loc)
    for img in re.findall(r"<image:loc>([^<]+)</image:loc>", block):
        if img.startswith(SITE) and exists(img[len(SITE):]) is False: add("sitemap image file missing", loc, img)
    if loc in pages and lm:
        dm = []
        for raw in pages[loc].jsonld:
            try: nodes = []; walk_ld(json.loads(raw), nodes)
            except Exception: continue
            dm += [n["dateModified"][:10] for n in nodes if isinstance(n.get("dateModified"), str)]
        if dm and max(dm) != lm.group(1)[:10]:
            add("sitemap lastmod differs from the page's newest dateModified", loc, f"sitemap {lm.group(1)} page {max(dm)}")
locs = set(re.findall(r"<loc>([^<]+)</loc>", sm))
for u in locs:
    if u in pages and not inbound[u] and u != SITE + "/": add("in the sitemap but no page links to it", u)

# ---- the index: one canonical per page, no two pages with one title or description, a complete sitemap
titles = defaultdict(list); descs = defaultdict(list)
for url, pg in pages.items():
    noindex = any("noindex" in (x or "") for x in meta(pg, "robots"))
    canon = [l.get("href") for l in pg.links if (l.get("rel") or "").lower() == "canonical"]
    if not noindex:
        if canon != [url]: add("canonical is not the page's own www address", url, str(canon))
        if url not in locs: add("indexable page missing from the sitemap", url)
        if pg.title: titles[pg.title].append(url)
        for d in meta(pg, "description")[:1]:
            if d: descs[d].append(url)
    elif url in locs: add("noindex page in the sitemap", url)
for kind, groups in (("title", titles), ("description", descs)):
    for text, urls in groups.items():
        if len(urls) > 1: add(f"{kind} used by more than one page", urls[0], f"{len(urls)} pages: {text[:70]}")
for u in sorted(locs):
    if u not in pages: add("sitemap address that is not a page here", u)
    if not u.startswith(SITE + "/"): add("sitemap address not on www", u)

order = sorted(find, key=lambda k: (k.startswith("("), -len(find[k])))
print(f"{len(pages)} pages, today {TODAY}\n")
for k in order:
    items = find[k]
    print(f"== {k}: {len(items)}")
    for u, d in (items if VERBOSE else items[:12]): print(f"     {u}  {d}")
errors = [k for k in find if not k.startswith("(")]
if not find: print("nothing found")
sys.exit(1 if errors else 0)
