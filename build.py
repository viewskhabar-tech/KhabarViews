#!/usr/bin/env python3
"""
Static news-site generator. No libraries needed, only Python 3.8+.

    python3 build.py          -> writes the finished website into ./public

Edit site.json for your name, domain, AdSense ID and categories.
Add an article by creating a file in content/articles/ (copy _TEMPLATE.html).
"""
import hashlib, html, json, math, os, re, shutil
from urllib.parse import quote
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

try:  # Optional: with Pillow installed, thumbnails are resized to small WebP files (much faster pages).
    from PIL import Image
except ImportError:  # Without it the site still builds and uses the original images.
    Image = None

try:  # Optional: with fpdf2 installed, sections marked "pdf": true in site.json get a free PDF of every story.
    from fpdf import FPDF
except ImportError:  # Without it the site still builds; those stories just have no "Download PDF" button.
    FPDF = None

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "public")
SITE = json.load(open(os.path.join(ROOT, "site.json"), encoding="utf-8"))
BASE = SITE["url"].rstrip("/")
PREFIX = re.sub(r"^https?://[^/]+", "", BASE)   # e.g. "/khabarbrief" on GitHub Pages, "" on a custom domain
CATS = {c["slug"]: c for c in SITE["categories"]}
COLS = {c["slug"]: c for c in SITE.get("columns", [])}
YEAR = datetime.now().year
NEWS_CATS = {"india", "world", "business", "tech", "sports", "entertainment"}   # hard news, for the homepage lead
IST = timezone(timedelta(hours=5, minutes=30))   # story dates in content/ are India time
# Changes whenever the CSS or JS changes, so returning readers never see a new page with old styles.
ASSET_V = hashlib.md5(b"".join(open(os.path.join(ROOT, "static", f), "rb").read()
                               for f in ("style.css", "comedy.css", "main.js", "comedy.js"))).hexdigest()[:8]
PER_PAGE = 20                                     # stories per section page before "Older stories"
CAT_CSS = "".join(f'.ph-{c["slug"]}{{--pc:{c.get("color", "#334")}}}'
                  for c in SITE["categories"])
esc = html.escape


# ---------------------------------------------------------------- book covers
# content/book_covers.json maps a book title to an Open Library cover ID (or a full image URL).
# Covers are served by the free Open Library Covers API: https://openlibrary.org/dev/docs/api/covers
_COVERS_PATH = os.path.join(ROOT, "content", "book_covers.json")
COVERS = json.load(open(_COVERS_PATH, encoding="utf-8")) if os.path.exists(_COVERS_PATH) else {}
COVERS = {k: v for k, v in COVERS.items() if not k.startswith("_")}
BOOK_PALETTE = ["#c8102e", "#1f6feb", "#0f9d58", "#7c3aed", "#b7791f", "#0d9488", "#d63384", "#e8590c", "#5c7cfa"]


def _norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(t).lower().replace("&", " and ")).strip()


_COVER_KEYS = {_norm_title(k): v for k, v in COVERS.items()}


def cover_url(title, override="", size="M"):
    v = str(override or _COVER_KEYS.get(_norm_title(title), "")).strip()
    if not v:
        return ""
    if v.startswith("http"):
        return v
    return f"https://covers.openlibrary.org/b/id/{v}-{size}.jpg"


def book_cover(title, i=0, override="", cls="cover"):
    """A real cover when we have one; the coloured initials spine shows if it is missing or fails to load."""
    initials = "".join(w[0] for w in re.findall(r"[A-Za-z]+", html.unescape(title))[:2]).upper()
    src = cover_url(title, override)
    img = (f'<img src="{esc(src)}" alt="Cover of {esc(html.unescape(title))}" loading="lazy" decoding="async" '
           f'referrerpolicy="no-referrer" onerror="this.remove()">') if src else ""
    return (f'<span class="{cls}" style="--bc:{BOOK_PALETTE[i % len(BOOK_PALETTE)]}">'
            f'<span>{esc(initials)}</span>{img}</span>')


def add_article_covers(body):
    """In book stories, put a small cover beside each paragraph or list item that opens with a known book title."""
    if not _COVER_KEYS:
        return body
    n = 0

    def repl(m):
        nonlocal n
        tag, attrs, bold, rest = m.group(1), m.group(2), m.group(3), m.group(4)
        text = re.sub(r"^\s*\d+\.\s*", "", re.sub(r"<[^>]+>", "", bold))
        nt = _norm_title(text)
        hit = next((k for k in sorted(_COVER_KEYS, key=len, reverse=True)
                    if nt == k or nt.startswith(k + " by ")), None)
        if not hit:
            return m.group(0)
        n += 1
        title = next(t for t in COVERS if _norm_title(t) == hit)
        cov = book_cover(title, n, cls="cover bcov")
        return f'<{tag}{attrs} class="bookline">{cov}<span class="btext"><b>{bold}</b>{rest}</span></{tag}>'

    return re.sub(r"<(p|li)((?:\s(?!class=)[^>]*)?)>\s*<b>(.*?)</b>(.*?)</\1>", repl, body, flags=re.S)


# ---------------------------------------------------------------- content
DRAWN_CATS = {"comedy", "upsc"}  # only these may use drawn pictures
PHOTOS_FROM = "2026-12-31"        # stories dated from this day must carry a real photo


def check_thumbnail(fn, meta):
    """Every published story must have a thumbnail with alt text and a credit, or the build stops."""
    img = meta.get("image", "").strip()
    problems = []
    if not img:
        problems.append("no 'image:' line (every story needs a thumbnail)")
    elif img.startswith("/"):
        if not os.path.isfile(os.path.join(ROOT, img.lstrip("/"))):
            problems.append(f"image file {img} does not exist")
    elif not img.startswith("https://"):
        problems.append(f"image '{img}' must be a /static/... path or an https:// URL")
    if img and not meta.get("image_alt", "").strip():
        problems.append("no 'image_alt:' line (describe the picture)")
    if img and not meta.get("image_credit", "").strip():
        problems.append("no 'image_credit:' line (say who made or licensed the picture)")
    drawn = re.search(r"/(illustrations|cartoons)/", img) or meta.get("image_credit", "").startswith(("Illustration", "Graphic"))
    if drawn and meta.get("category", "").strip() not in DRAWN_CATS and meta.get("date", "") >= PHOTOS_FROM:
        problems.append("a drawing on a news story: use a real free-licence photo (python3 tools/find_photo.py)")
    if problems:
        raise SystemExit(f"{fn}: " + "; ".join(problems) + ". See 'Thumbnails' in README.md.")


def load_articles():
    arts = []
    folder = os.path.join(ROOT, "content", "articles")
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith(".html") or fn.startswith("_"):
            continue
        raw = open(os.path.join(folder, fn), encoding="utf-8").read()
        head, _, body = raw.partition("\n---\n")
        meta = {}
        for line in head.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        if meta.get("draft", "no").lower() == "yes":
            continue
        slug = fn[:-5]
        words = len(re.sub(r"<[^>]+>", " ", body).split())
        cat = meta.get("category", SITE["categories"][0]["slug"])
        if cat not in CATS:
            raise SystemExit(f"{fn}: unknown category '{cat}'. Add it to site.json.")
        col = meta.get("column", "").strip()
        if col and col not in COLS:
            raise SystemExit(f"{fn}: unknown column '{col}'. Add it to 'columns' in site.json.")
        if col and COLS[col]["category"] != cat:
            raise SystemExit(f"{fn}: column '{col}' belongs to category '{COLS[col]['category']}'.")
        check_thumbnail(fn, meta)
        arts.append({
            "slug": slug,
            "title": meta["title"],
            "summary": meta.get("summary", ""),
            "seo_title": meta.get("seo_title", ""),
            "meta_description": meta.get("meta_description", ""),
            "date": datetime.fromisoformat(meta.get("date", "2026-01-01")),
            "updated": datetime.fromisoformat(meta["updated"]) if meta.get("updated") else None,
            "category": cat,
            "column": col,
            "fufa": meta.get("fufa", ""),
            "author": meta.get("author", SITE["author"]),
            "image": meta.get("image", ""),
            "image_alt": meta.get("image_alt", meta["title"]),
            "image_credit": meta.get("image_credit", ""),
            "image_source": meta.get("image_source", ""),
            "tags": [t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
            "featured": meta.get("featured", "no").lower() == "yes",
            "trending": meta.get("trending", "no").lower() == "yes",
            "real_news": meta.get("real_news", "no").lower() == "yes",  # Comedy section, but true stories
            "sample": meta.get("sample", "no").lower() == "yes",
            "body": body.strip(),
            "minutes": max(1, math.ceil(words / 220)),
            "words": words,
            "url": f"/articles/{slug}.html",
        })
    arts.sort(key=lambda a: a["date"], reverse=True)
    # Daily running gag: every comedy piece carries a "fufa:" line. Number them oldest first (Day 1, Day 2...).
    for i, a in enumerate(sorted((a for a in arts if a["fufa"]), key=lambda a: a["date"]), 1):
        a["fufa_day"] = i
    return arts


def fufa_latest(arts, n=1):
    return [a for a in arts if a["fufa"]][:n]


def fufa_widget(arts):
    """Sidebar box on every page: today's reason Fufa ji is upset. Pulls readers into Comedy daily."""
    top = fufa_latest(arts)
    if not top:
        return ""
    a = top[0]
    return f'''<section class="widget fufa-w"><h2 class="wt">Aaj Fufa ji naraaz kyun hain?</h2>
    <p class="fday">Naraazgi Meter · Day {a["fufa_day"]} 😤</p><p>{esc(a["fufa"])}</p>
    <a href="{a["url"]}">Poora qissa padhiye →</a></section>'''


def fdate(d):
    return d.strftime("%d %b %Y").lstrip("0")


def iso(d):
    """Full timestamp with the India time zone, as Google News and schema.org expect."""
    return (d if d.tzinfo else d.replace(tzinfo=IST)).isoformat(timespec="minutes")


# ---------------------------------------------------------------- images
IMG_WIDTHS = (480, 960)
_RESP = {}


def responsive(src):
    """(src, srcset) for a thumbnail. Local PNG/JPG files get 480px and 960px WebP copies
    (a 1600px PNG card thumbnail is often 1 MB; the WebP is about 30 KB). The original file
    stays in place for og:image and Google Discover, which want 1200px or wider."""
    if src in _RESP:
        return _RESP[src]
    out = (src, "")
    if src.startswith("/static/img/") and Image and src.lower().endswith((".png", ".jpg", ".jpeg")):
        stem = os.path.splitext(src[len("/static/img/"):])[0]
        done = []
        try:
            with Image.open(os.path.join(ROOT, src.lstrip("/"))) as im:
                im.load()
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGBA" if im.mode in ("LA", "PA") or "transparency" in im.info else "RGB")
                for w in IMG_WIDTHS:
                    if im.width < w:
                        continue
                    rel = f"static/img/_r/{stem}-{w}.webp"
                    dst = os.path.join(OUT, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(dst, "WEBP", quality=78, method=4)
                    done.append((w, "/" + rel))
        except Exception as e:  # a broken image must never stop the daily publish
            print(f"warning: could not resize {src}: {e}")
        if done:
            out = (done[-1][1], ", ".join(f"{u} {w}w" for w, u in done))
    elif re.search(r"^https://(upload|thumb)\.wikimedia\.org/.*/thumb/.*/960px-[^/]+$", src):
        # Wikimedia serves standard thumbnail widths; 500px is one of them.
        small = re.sub(r"/960px-([^/]+)$", r"/500px-\1", src)
        out = (src, f"{small} 500w, {src} 960w")
    _RESP[src] = out
    return out


SIZES = {
    "lg": "(max-width:980px) 100vw, 680px",
    "top": "(max-width:720px) 100vw, 460px",
    "row": "130px",
    "list": "(max-width:720px) 120px, 240px",
    "sm": "(max-width:720px) 100vw, 300px",
    "hero": "(max-width:980px) 100vw, 780px",
    "box": "(max-width:720px) 100vw, 240px",
}


def related_for(a, arts, n=7):
    """Most relevant other stories: shared tags first, then same section, then how recent they are."""
    tags = {t.lower() for t in a["tags"]}

    def score(x):
        s = 3 * len(tags & {t.lower() for t in x["tags"]})
        s += 2 if x["category"] == a["category"] else 0
        s += max(0.0, 2 - abs((a["date"] - x["date"]).days) / 7)
        return s
    pool = [x for x in arts if x["slug"] != a["slug"]]
    return sorted(pool, key=lambda x: (-score(x), -x["date"].timestamp()))[:n]


def pager(base, n, pages):
    """Newer / Older links for long section pages. base is like /category/india"""
    if pages <= 1:
        return ""
    href = lambda i: f"{base}.html" if i == 1 else f"{base}-page-{i}.html"
    prev = f'<a rel="prev" href="{href(n - 1)}">← Newer stories</a>' if n > 1 else "<span></span>"
    nxt = f'<a rel="next" href="{href(n + 1)}">Older stories →</a>' if n < pages else "<span></span>"
    return f'<nav class="pager" aria-label="More stories">{prev}<span>Page {n} of {pages}</span>{nxt}</nav>'


# ---------------------------------------------------------------- pieces
def ad(slot_name, size_class="ad-box"):
    """Ad container. AdSense ID + slot ID -> real ad unit. Otherwise nothing: an empty box marked
    "Advertisement" makes the site look unfinished (and Auto ads places its own units)."""
    client = SITE.get("adsense_client", "").strip()
    slot = SITE.get("ad_slots", {}).get(slot_name, "").strip()
    if not client or not slot:
        return ""
    return (f'<div class="ad {size_class} live"><ins class="adsbygoogle" style="display:block" '
            f'data-ad-client="{esc(client)}" data-ad-slot="{esc(slot)}" data-ad-format="auto" '
            f'data-full-width-responsive="true"></ins>'
            f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></div>')


def thumb(a, cls="thumb", size="sm", eager=False):
    """eager=True for the one big picture at the top of a page (the LCP image): load it first, never lazily."""
    if a["image"]:
        src, srcset = responsive(a["image"])
        ss = f' srcset="{esc(srcset)}" sizes="{SIZES.get(size, SIZES["sm"])}"' if srcset else ""
        load = ' fetchpriority="high"' if eager else ' loading="lazy"'
        return (f'<img class="{cls}" src="{esc(src)}"{ss} alt="{esc(a["image_alt"])}"{load} '
                f'decoding="async" width="800" height="450">')
    return (f'<div class="{cls} ph ph-{a["category"]}" role="img" aria-label="{esc(a["title"])}">'
            f'<span>{esc(CATS[a["category"]]["name"])}</span></div>')


def card(a, size="md", show_summary=True, eager=False):
    c = CATS[a["category"]]
    s = f'<p class="sum">{esc(a["summary"])}</p>' if show_summary and a["summary"] else ""
    return f'''<article class="card card-{size}">
  <a class="tlink" href="{a["url"]}" tabindex="-1" aria-hidden="true">{thumb(a, size=size, eager=eager)}</a>
  <div class="cbody">
    <a class="kicker k-{c["slug"]}" href="/category/{c["slug"]}.html">{esc(c["name"])}</a>
    <h3><a href="{a["url"]}">{esc(a["title"])}</a></h3>
    {s}
    <p class="meta"><time datetime="{iso(a["date"])}" data-ago>{fdate(a["date"])}</time> · {a["minutes"]} min read</p>
  </div>
</article>'''


def nav(active=""):
    items = [f'<li><a href="/"{" class=on" if active == "home" else ""}>Home</a></li>']
    for c in SITE["categories"]:
        cls = " ".join(x for x in ("on" if active == c["slug"] else "", "hl" if c.get("highlight") else "") if x)
        on = f' class="{cls}"' if cls else ""
        items.append(f'<li><a href="/category/{c["slug"]}.html"{on}>{esc(c.get("nav", c["name"]))}</a></li>')
    return "\n".join(items)


def newsletter_box():
    """Only when a real sign-up service is set in site.json: a form that goes nowhere loses readers' trust."""
    action = SITE.get("newsletter_action", "").strip()
    if not action:
        return ""
    return f'''<section class="widget news-letter">
    <h2 class="wt">Get the weekly brief</h2>
    <p>The week's biggest stories and sharpest views, in one email.</p>
    <form action="{esc(action)}" method="post" class="nl">
      <label class="sr" for="nl-email">Email address</label>
      <input id="nl-email" type="email" name="email" placeholder="you@example.com" required>
      <button type="submit">Subscribe</button>
    </form>
  </section>'''


def sidebar(arts, exclude=(), comedy=False, just_in=True):
    """exclude: slugs already on the page. comedy=True (Comedy pages only) adds the Fufa ji box; news pages
    stay free of jokes. just_in=False on the homepage, where the main column is already the latest list."""
    pool = [a for a in arts if a["slug"] not in exclude and (comedy or a["category"] != "comedy")]
    recent = [a for a in pool if a["date"] >= arts[0]["date"] - timedelta(days=3)]
    trend = [a for a in recent if a["trending"] and a["category"] in NEWS_CATS and not a["column"]]
    trend += [a for a in pool if a not in trend and a["category"] in NEWS_CATS and not a["column"]]
    li = "".join(
        f'<li><span class="n">{i}</span><a href="{a["url"]}">{esc(a["title"])}</a></li>'
        for i, a in enumerate(trend[:5], 1))
    shown = {a["slug"] for a in trend[:5]}
    latest = "".join(
        f'<li><a href="{a["url"]}">{esc(a["title"])}</a>'
        f'<time datetime="{iso(a["date"])}" data-ago>{fdate(a["date"])}</time></li>'
        for a in [x for x in pool if x["slug"] not in shown][:5])
    just = f'<section class="widget"><h2 class="wt">Just in</h2><ul class="justin">{latest}</ul></section>' if just_in else ""
    return f'''<aside class="sidebar">
  {ad("sidebar", "ad-rect")}
  <section class="widget"><h2 class="wt">Top stories</h2><ol class="trend">{li}</ol></section>
  {fufa_widget(arts) if comedy else ""}
  {just}
  {newsletter_box()}
  {ad("sidebar2", "ad-tall")}
</aside>'''


def page(title, body, desc="", path="/", active="", og_type="website", image="", extra_head="",
         noindex=False, ticker=None, seo_title="", image_alt=""):
    full_title = f"{title} | {SITE['name']}" if title != SITE["name"] else f"{SITE['name']}: {SITE['tagline']}"
    if seo_title:
        # Search-result title: keyword-first, about 60 characters. Add the brand only if it still fits.
        branded = f"{seo_title} | {SITE['name']}"
        full_title = branded if len(branded) <= 65 else seo_title
    desc = desc or SITE["tagline"]
    canon = BASE + ("/" if path in ("/", "/index.html") else path)
    client = SITE.get("adsense_client", "").strip()
    ads_js = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(client)}" '
              f'crossorigin="anonymous"></script>') if client else ""
    ga = SITE.get("google_analytics_id", "").strip()
    ga_js = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(ga)}"></script>'
             f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}'
             f'{CONSENT_JS}gtag("js",new Date());gtag("config","{esc(ga)}");</script>') if ga else ""
    img = image or "/static/og-default.png"
    img = img if img.startswith("http") else BASE + img
    img_alt = f'<meta property="og:image:alt" content="{esc(image_alt)}">' if image_alt else ""
    # Open the connection to the image host early when the big picture comes from Wikimedia.
    pre = "".join(f'<link rel="preconnect" href="https://{h}">' for h in ("upload.wikimedia.org", "thumb.wikimedia.org")
                  if f"//{h}/" in body)
    tick = ""
    if ticker:
        items = "".join(f'<a href="{a["url"]}">{esc(a["title"])}</a>' for a in ticker)
        tick = f'<div class="ticker"><div class="wrap"><b>Latest</b><div class="tk">{items}</div></div></div>'
    today = datetime.now().strftime("%A, %d %B %Y")
    return f'''<!DOCTYPE html>
<html lang="{SITE["language"]}" data-base="{PREFIX}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
{'<meta name="robots" content="noindex">' if noindex else '<meta name="robots" content="index, follow, max-image-preview:large">'}
<meta property="og:site_name" content="{esc(SITE["name"])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{img}">{img_alt}
<meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{img}">{pre}
<link rel="alternate" type="application/rss+xml" title="{esc(SITE["name"])}" href="/rss.xml">
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/static/apple-touch-icon.png"><meta name="theme-color" content="#c8102e">
<link rel="preload" href="/static/fonts/source-serif-4-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/static/style.css?v={ASSET_V}">
<script>try{{if(localStorage.theme==="dark")document.documentElement.classList.add("dark")}}catch(e){{}}</script>
<style>{CAT_CSS}</style>
{ads_js}{ga_js}{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="topbar"><div class="wrap"><span class="today">{today}</span>
  <span class="tb-links"><a href="/about.html">About</a><a href="/contact.html">Contact</a><a href="/rss.xml">RSS</a>
  <button class="theme" type="button" aria-label="Toggle dark mode">◐</button></span></div></div>
<header class="masthead"><div class="wrap">
  <a class="logo" href="/" aria-label="{esc(SITE["name"])} home"><img class="lg-light" src="/static/logo/logo-light.svg" alt="{esc(SITE["name"])}" width="200" height="44"><img class="lg-dark" src="/static/logo/logo-dark.svg" alt="" width="200" height="44"></a>
  <p class="tagline">{esc(SITE["tagline"])}</p>
  <form class="search" action="/search.html" role="search"><label class="sr" for="q">Search</label>
    <input id="q" name="q" type="search" placeholder="Search stories"><button aria-label="Search">⌕</button></form>
</div></header>
<nav class="mainnav" aria-label="Sections"><div class="wrap">
  <ul id="navlist">{nav(active)}</ul></div></nav>
{tick}
<main id="main" class="wrap">
{body}
</main>
<footer class="footer"><div class="wrap">
  <div class="fcol"><a class="logo" href="/"><img src="/static/logo/logo-dark.svg" alt="{esc(SITE["name"])}" width="180" height="40"></a>
    <p>{esc(SITE["tagline"])}. News, explainers and opinion for readers in India.</p></div>
  <div class="fcol"><h3>Sections</h3><ul>{"".join(f'<li><a href="/category/{c["slug"]}.html">{esc(c["name"])}</a></li>' for c in SITE["categories"])}</ul></div>
  <div class="fcol"><h3>Company</h3><ul>
    <li><a href="/about.html">About us</a></li><li><a href="/editorial-policy.html">Editorial policy</a></li>
    <li><a href="/contact.html">Contact</a></li><li><a href="/contact.html#complaints">Complaints</a></li><li><a href="/privacy-policy.html">Privacy policy</a></li>
    <li><a href="/terms.html">Terms of use</a></li><li><a href="/disclaimer.html">Disclaimer</a></li></ul></div>
</div><div class="wrap copy">© {YEAR} {esc(SITE["name"])}. All rights reserved.</div></footer>
<script src="/static/main.js?v={ASSET_V}" defer></script>
</body>
</html>'''


# Visitors in the EEA, UK and Switzerland must agree before analytics or ad cookies are set. Until a consent
# message is live there (AdSense > Privacy & messaging), storage stays off for those countries only.
CONSENT_REGIONS = ("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE "
                   "IS LI NO GB CH").split()
CONSENT_JS = ('gtag("consent","default",{"ad_storage":"denied","ad_user_data":"denied","ad_personalization":"denied",'
              '"analytics_storage":"denied","region":' + json.dumps(CONSENT_REGIONS) + '});')


# ---------------------------------------------------------------- pages
def build_home(arts):
    # Lead story, from the last 24 hours: featured, else trending in India/World/Business, else the newest of those.
    # Old "featured: yes" stories must not pin the big slot for days. Opinion, comedy, books, UPSC notes and
    # the gossip column have their own rows further down and never open the page.
    news = [a for a in arts if a["category"] in NEWS_CATS and not a["column"]] or arts
    fresh = [a for a in news if a["date"] >= arts[0]["date"] - timedelta(hours=24)]
    lead = next((a for a in fresh if a["featured"]), None) or \
        next((a for a in fresh if a["trending"] and a["category"] in ("india", "world", "business")), None) or \
        next((a for a in fresh if a["category"] in ("india", "world", "business")), None) or news[0]
    # Side slots: the newest story of three other sections, so the top of the page shows the range of the day.
    side, seen = [], {lead["category"]}
    for a in news:
        if a is not lead and a["category"] not in seen:
            side.append(a)
            seen.add(a["category"])
        if len(side) == 3:
            break
    used = {lead["slug"], *[a["slug"] for a in side]}
    latest = [a for a in arts if a["slug"] not in used and a["category"] != "comedy"][:10]
    rows = ""
    for c in SITE["categories"]:
        ca = [a for a in arts if a["category"] == c["slug"]][:3]
        if not ca:
            continue
        rows += f'''<section class="catrow">
  <div class="sh"><h2><a href="/category/{c["slug"]}.html">{esc(c["name"])}</a></h2><a class="more" href="/category/{c["slug"]}.html">More {esc(c["name"])} →</a></div>
  <div class="grid3">{"".join(card(a, "sm", False) for a in ca)}</div></section>'''
    sideh = "".join(card(a, "row", False) for a in side)
    body = f'''<h1 class="sr">{esc(SITE["name"])}: {esc(SITE["tagline"])}</h1>
<section class="hero">
  <div class="lead">{card(lead, "lg", eager=True)}</div>
  <div class="hside">{sideh}</div>
</section>
{ad("header", "ad-leader")}
<div class="cols">
  <div class="maincol">
    <div class="sh"><h2>Latest</h2></div>
    <div class="list">{"".join(card(a, "list") for a in latest)}</div>
    {ad("infeed", "ad-leader")}
    {rows}
  </div>
  {sidebar(arts, exclude=used, just_in=False)}
</div>'''
    ld = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": BASE + "/",
          "potentialAction": {"@type": "SearchAction", "target": BASE + "/search.html?q={q}", "query-input": "required name=q"}}
    org = {"@context": "https://schema.org", "@type": "NewsMediaOrganization", "name": SITE["name"], "url": BASE + "/",
           "logo": BASE + "/static/logo.png", "publishingPrinciples": BASE + "/editorial-policy.html"}
    head = f'<script type="application/ld+json">{json.dumps(ld)}</script><script type="application/ld+json">{json.dumps(org)}</script>'
    return page(SITE["name"], body, path="/", active="home", extra_head=head, ticker=[a for a in latest if a["category"] in NEWS_CATS][:3] or latest[:3])


def books_hub():
    path = os.path.join(ROOT, "content", "books.json")
    if not os.path.exists(path):
        return ""
    data = json.load(open(path, encoding="utf-8"))
    label = data.get("button_label", "Buy now")
    any_link = False

    def bcard(b, i):
        nonlocal any_link
        buy = b.get("buy", "").strip()
        btn = ""
        title = esc(b["title"])
        if buy:
            any_link = True
            title = f'<a href="{esc(buy)}" target="_blank" rel="sponsored noopener">{title}</a>'
        return (f'<div class="book">{book_cover(b["title"], i, b.get("cover", ""))}'
                f'<div class="binfo"><h3>{title}</h3><p class="bauthor">{esc(b["author"])}</p>'
                f'<p class="bwhy">{esc(b["why"])}</p>{btn}</div></div>')

    def gcard(b, i):
        """A book a famous person recommended, with a link to where they said it."""
        src = ""
        if b.get("url"):
            src = (f'<p class="bsrc">Source: <a href="{esc(b["url"])}" target="_blank" rel="noopener">'
                   f'{esc(b.get("source", "link"))}</a></p>')
        return (f'<div class="book">{book_cover(b["title"], i, b.get("cover", ""))}'
                f'<div class="binfo"><h3>{esc(b["title"])}</h3><p class="bauthor">{esc(b["author"])}</p>'
                f'<p class="bwhy">{esc(b["why"])}</p>{src}</div></div>')

    shelves = data.get("shelves", [])
    great = data.get("great_people") or {}
    top = [b for sh in shelves for b in sh["books"] if b.get("top")]
    chips = "".join(f'<a href="#shelf-{esc(sh["slug"])}">{esc(sh["name"])}</a>' for sh in shelves)
    gchip = f'<a href="#shelf-great">{esc(great.get("name", "Recommended by great people"))}</a>' if great.get("people") else ""
    html_out = f'<nav class="shelfnav" aria-label="Book shelves"><a href="#shelf-top">Our top picks</a>{gchip}{chips}</nav>'
    if top:
        html_out += (f'<section class="shelf" id="shelf-top"><div class="sh"><h2>Our top picks</h2></div>'
                     f'<p class="sdesc">If you read only ten books this year, start here.</p>'
                     f'<div class="books">{"".join(bcard(b, i) for i, b in enumerate(top))}</div></section>')
    if great.get("people"):
        people = great["people"]
        pnav = "".join(f'<a href="#great-{esc(p["slug"])}">{esc(p["name"])}</a>' for p in people)
        html_out += (f'<section class="shelf great" id="shelf-great"><div class="sh"><h2>{esc(great.get("name", "Recommended by great people"))}</h2></div>'
                     f'<p class="sdesc">{esc(great.get("desc", ""))}</p><nav class="pnav" aria-label="People">{pnav}</nav>')
        for n, p in enumerate(people):
            html_out += (f'<div class="person" id="great-{esc(p["slug"])}"><h3 class="pname">{esc(p["name"])}'
                         f' <span class="prole">{esc(p.get("role", ""))}</span></h3>'
                         f'<p class="pintro">{esc(p.get("intro", ""))}</p>'
                         f'<div class="books">{"".join(gcard(b, i + n) for i, b in enumerate(p["books"]))}</div></div>')
        html_out += '</section>'
    for n, sh in enumerate(shelves):
        html_out += (f'<section class="shelf" id="shelf-{esc(sh["slug"])}"><div class="sh"><h2>{esc(sh["name"])}</h2></div>'
                     f'<p class="sdesc">{esc(sh.get("desc", ""))}</p>'
                     f'<div class="books">{"".join(bcard(b, i + n) for i, b in enumerate(sh["books"]))}</div></section>')
    if any_link and data.get("disclosure"):
        html_out += f'<p class="disclosure">{esc(data["disclosure"])}</p>'
    return html_out


def column_box(col, arts, limit=4):
    """Highlighted strip for a column (e.g. Bollywood Gupshup) at the top of its section page."""
    items = [a for a in arts if a["column"] == col["slug"]][:limit]
    if not items:
        return ""
    lis = "".join(
        f'<li><a class="tlink" href="{a["url"]}" tabindex="-1" aria-hidden="true">{thumb(a, size="box")}</a>'
        f'<div><h3><a href="{a["url"]}">{esc(a["title"])}</a></h3>'
        f'<p class="meta"><time datetime="{a["date"].date()}">{fdate(a["date"])}</time></p></div></li>' for a in items)
    return f'''<section class="colbox" aria-labelledby="col-{col["slug"]}">
  <div class="colhead"><h2 id="col-{col["slug"]}"><a href="/column/{col["slug"]}.html">{esc(col["name"])}</a></h2>
  <p>{esc(col["tagline"])}</p><a class="more" href="/column/{col["slug"]}.html">{esc(col.get("more", "Saare episodes →"))}</a></div>
  <ul>{lis}</ul>
</section>'''


COMEDY_HEAD = '<link rel="stylesheet" href="/static/comedy.css?v=' + ASSET_V + '"><script src="/static/comedy.js?v=' + ASSET_V + '" defer></script>'


def comedy_share(a):
    txt = quote(f'{a["title"]}\n{BASE}{a["url"]}')
    return f'<a class="cwa" href="https://wa.me/?text={txt}" target="_blank" rel="noopener">Family group mein bhejo</a>'


def comedy_hub(arts):
    """Top of the Comedy page: the Fufa ji game, then the newest scenes readable in place, then the weekly formats.
    A comedy story is shown in place when its body has a <!--more--> line; everything above that line is the scene."""
    fl = fufa_latest(arts)
    today = (f'<p><b>Aaj Fufa ji naraaz kyun hain?</b> {esc(fl[0]["fufa"])}</p>') if fl else ""
    out = f'''<section class="game" id="fufa" aria-labelledby="fufa-h"><div>
  <h2 id="fufa-h">Fufa ji ko manao</h2>
  <div class="gplay" hidden><p>Shaadi hai. Fufa ji gate pe hain. Aapke paas 4 mauke hain.</p>
  <svg class="gface" viewBox="0 0 240 200" role="img" aria-label="Fufa ji ka chehra"></svg>
  <div class="gcard"><div class="glab"></div><div class="gbar"><i></i></div><p class="gsay" aria-live="polite"></p><div class="gopt"></div></div></div>
  {today}
</div></section>'''
    scenes = [a for a in arts if a["category"] == "comedy" and "<!--more-->" in a["body"]][:3]
    for i, a in enumerate(scenes):
        scene = a["body"].split("<!--more-->")[0]
        out += f'''<section class="cstory"><h2><a href="{a["url"]}">{esc(a["title"])}</a></h2>
  <p class="meta"><time datetime="{iso(a["date"])}" data-ago>{fdate(a["date"])}</time></p>
  <div class="prose">{scene}</div>{comedy_share(a)}</section>'''
        if i == 0:
            out += ad("header", "ad-leader")
    cols = [c for c in COLS.values() if c["category"] == "comedy"]
    if cols:
        rows = "".join(f'<li><a href="/column/{c["slug"]}.html">{esc(c.get("day", ""))}: {esc(c["name"])}</a></li>' for c in cols)
        cast = SITE.get("comedy_cast_url", "")
        if cast:
            rows += f'<li><a href="{cast}">Kirdaaron se miliye</a></li>'
        out += f'<section class="ctable"><h2>Kis din kya aata hai</h2><ul>{rows}</ul></section>'
    return out


def build_column(col, arts):
    """Returns {file path: html}; long columns are split into pages of PER_PAGE stories."""
    c = CATS[col["category"]]
    ca = [a for a in arts if a["column"] == col["slug"]]
    base = f"/column/{col['slug']}"
    pages = max(1, math.ceil(len(ca) / PER_PAGE))
    out = {}
    for n in range(1, pages + 1):
        chunk = ca[(n - 1) * PER_PAGE:n * PER_PAGE]
        inner = "".join(card(a, "list") for a in chunk) or '<p class="empty">No stories here yet.</p>'
        name = col["name"] + (f" (page {n})" if n > 1 else "")
        path = f"{base}.html" if n == 1 else f"{base}-page-{n}.html"
        body = f'''<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/category/{c["slug"]}.html">{esc(c["name"])}</a> › <span>{esc(col["name"])}</span></nav>
<header class="cathead colpage"><h1>{esc(name)}</h1><p>{esc(col["desc"])}</p></header>
{ad("header", "ad-leader")}
<div class="cols"><div class="maincol"><div class="list">{inner}</div>{pager(base, n, pages)}</div>{sidebar(arts, comedy=c["slug"] == "comedy")}</div>'''
        out[path] = page(name, body, desc=col["desc"], path=path, active=c["slug"])
    return out


def build_category(c, arts):
    """Returns {file path: html}. Page 1 keeps the column box (and the Books shelves); older stories
    go to /category/<slug>-page-2.html and on, so section pages stay small and fast."""
    # Column pieces (Bollywood Gupshup) have their own box and pages, so they don't also fill the news list.
    ca = [a for a in arts if a["category"] == c["slug"] and (c["slug"] == "comedy" or not a["column"])]
    base = f"/category/{c['slug']}"
    pages = max(1, math.ceil(len(ca) / PER_PAGE))
    out = {}
    for n in range(1, pages + 1):
        chunk = ca[(n - 1) * PER_PAGE:n * PER_PAGE]
        # Page 1 opens with the newest story large, like a section front.
        inner = "".join(card(a, "top" if n == 1 and i == 0 and c["slug"] != "comedy" else "list",
                             eager=(n == 1 and i == 0 and c["slug"] != "comedy"))
                        for i, a in enumerate(chunk)) or '<p class="empty">No stories here yet.</p>'
        if n == 1:
            if c["slug"] == "comedy":
                boxes = comedy_hub(arts)
            else:
                boxes = "".join(column_box(col, arts) for col in COLS.values() if col["category"] == c["slug"])
            if boxes and c["slug"] == "comedy":
                inner = boxes + '<div class="sh"><h2>Aur comedy</h2></div>' + inner
            elif boxes:  # news first, then the column box, then the rest of the news
                first = card(chunk[0], "top", eager=True) if chunk else ""
                inner = first + boxes + '<div class="sh"><h2>Latest stories</h2></div>' + inner[len(first):]
            if c["slug"] == "books":
                # Stories go first so new posts are visible without scrolling past every shelf
                inner = '<div class="sh"><h2>Latest book stories and Authors Speak</h2></div>' + inner + pager(base, n, pages) + books_hub()
        pg = "" if (n == 1 and c["slug"] == "books") else pager(base, n, pages)
        name = c["name"] + (f" (page {n})" if n > 1 else "")
        path = f"{base}.html" if n == 1 else f"{base}-page-{n}.html"
        body = f'''<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> › <span>{esc(c["name"])}</span></nav>
<header class="cathead"><h1>{esc(name)}</h1><p>{esc(c["desc"])}</p></header>
{"" if c["slug"] == "comedy" and n == 1 else ad("header", "ad-leader")}
<div class="cols"><div class="maincol"><div class="list">{inner}</div>{pg}</div>{sidebar(arts, comedy=c["slug"] == "comedy")}</div>'''
        out[path] = page(name, body, desc=c["desc"], path=path, active=c["slug"],
                         extra_head=COMEDY_HEAD if c["slug"] == "comedy" else "")
    return out


def fufa_box(a):
    if not a["fufa"]:
        return ""
    return (f'<aside class="fufa-box"><p class="fk">Naraazgi Meter · Day {a["fufa_day"]} 😤</p>'
            f'<p><b>Aaj Fufa ji naraaz kyun hain?</b> {esc(a["fufa"])}</p>'
            f'<p class="fmore">Aap mana sakte ho? <a href="/category/comedy.html#fufa">Fufa ji ko manao →</a></p></aside>')


def episode_nav(a, arts):
    """Previous / next episode links for a story in a column, so readers can binge a series."""
    col = COLS.get(a["column"])
    if not col:
        return ""
    eps = sorted((x for x in arts if x["column"] == col["slug"]), key=lambda x: x["date"])
    i = next(k for k, x in enumerate(eps) if x["slug"] == a["slug"])
    prev = eps[i - 1] if i > 0 else None
    nxt = eps[i + 1] if i + 1 < len(eps) else None
    p = (f'<a class="prev" href="{prev["url"]}"><span>← Pichhla episode</span>{esc(prev["title"])}</a>' if prev else "")
    n = (f'<a class="next" href="{nxt["url"]}"><span>Agla episode →</span>{esc(nxt["title"])}</a>' if nxt else
         f'<a class="next" href="/column/{col["slug"]}.html"><span>Agla episode</span>Jald aa raha hai. Poori series dekhiye →</a>')
    return (f'<nav class="epnav" aria-label="{esc(col["name"])} episodes"><p class="eph"><a href="/column/{col["slug"]}.html">'
            f'{esc(col["name"])}</a> · Episode {i + 1}</p><div>{p}{n}</div></nav>')


# ---------------------------------------------------------------- PDFs
# Stories in a section with "pdf": true in site.json (UPSC Current Affairs) get a printable PDF at /pdf/<slug>.pdf.
_FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF",
              os.path.join(ROOT, "static", "fonts")]


def _pdf_font(pdf):
    """Use DejaVu Sans (has the ₹ sign) when the system has it, else the built-in Helvetica."""
    for d in _FONT_DIRS:
        reg, bold = os.path.join(d, "DejaVuSans.ttf"), os.path.join(d, "DejaVuSans-Bold.ttf")
        if os.path.isfile(reg) and os.path.isfile(bold):
            ital, boldital = os.path.join(d, "DejaVuSans-Oblique.ttf"), os.path.join(d, "DejaVuSans-BoldOblique.ttf")
            pdf.add_font("dv", "", reg)
            pdf.add_font("dv", "B", bold)
            pdf.add_font("dv", "I", ital if os.path.isfile(ital) else reg)
            pdf.add_font("dv", "BI", boldital if os.path.isfile(boldital) else bold)
            return "dv"
    return None


def _pdf_text(t, unicode_ok):
    if unicode_ok:
        return t
    for a, b in (("₹", "Rs "), ("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("…", "...")):
        t = t.replace(a, b)
    return t.encode("latin-1", "replace").decode("latin-1")


def build_pdf(a):
    """Render one story as a clean A4 PDF (title, date, source link, body). Returns bytes, or None."""
    if FPDF is None:
        return None
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 18)
    pdf.set_title(a["title"])
    pdf.set_author(SITE["name"])
    font = _pdf_font(pdf)
    uni = font is not None
    font = font or "helvetica"
    url = f'{BASE}{a["url"]}'

    def footer():
        pdf.set_y(-13)
        pdf.set_font(font, "", 8)
        pdf.set_text_color(110, 110, 110)
        pdf.cell(0, 6, _pdf_text(f'{SITE["name"]} · {url} · Page {pdf.page_no()}', uni), align="C")
    pdf.footer = footer
    pdf.add_page()
    color = CATS[a["category"]].get("color", "#c8102e").lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    pdf.set_font(font, "B", 10)
    pdf.set_text_color(r, g, b)
    pdf.cell(0, 6, _pdf_text(f'{SITE["name"].upper()} · {CATS[a["category"]]["name"].upper()}', uni),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 20, 20)
    pdf.set_font(font, "B", 17)
    pdf.multi_cell(0, 8, _pdf_text(a["title"], uni), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_font(font, "", 9)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(0, 5, _pdf_text(f'{fdate(a["date"])} · {a["author"]} · Read online: {url}', uni), align="L",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_draw_color(r, g, b)
    pdf.set_line_width(0.6)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(3)
    pdf.set_text_color(20, 20, 20)
    body = a["body"]
    body = re.sub(r"</?(div|aside|section|figure|span)[^>]*>", "", body)
    body = re.sub(r'\s(class|target|rel|id|style)="[^"]*"', "", body)
    body = re.sub(r'href="/', f'href="{BASE}/', body)
    body = f"<p><i>{esc(a['summary'])}</i></p>" + body
    body += (f'<p><font size="9">Free study notes from {esc(SITE["name"])}. Latest edition: '
             f'<a href="{BASE}/category/{a["category"]}.html">{BASE}/category/{a["category"]}.html</a>. '
             f'Please share the link rather than re-uploading this file.</font></p>')
    pdf.set_font(font, "", 10.5)
    pdf.write_html(_pdf_text(body, uni), font_family=font)
    return bytes(pdf.output())


def build_article(a, arts):
    c = CATS[a["category"]]
    col = COLS.get(a["column"])
    colk = (f' <span class="kicker">·</span> <a class="kicker colkick" href="/column/{col["slug"]}.html">'
            f'{esc(col["name"])}</a>') if col else ""
    url = BASE + a["url"]
    related = related_for(a, arts)
    also, related = (related[0], related[1:]) if len(related) > 3 else (None, related)
    rel = "".join(card(x, "sm", False) for x in related[:6])
    # put an ad after the 3rd paragraph
    abody = add_article_covers(a["body"]) if a["category"] == "books" else a["body"]
    parts = re.split(r"(?<=</p>)|(?<=</ol>)|(?<=</ul>)", abody)
    parts = [x for x in parts if x]
    if len(parts) > 4:
        # only at a point outside any <div> (e.g. not inside a WhatsApp-chat or key-points box)
        depth, spot = 0, None
        for i, part in enumerate(parts[:-1], 1):
            depth += len(re.findall(r"<div\b", part)) - len(re.findall(r"</div>", part))
            # never between a setup line and its punchline (comedy p.punch)
            if i >= 3 and depth == 0 and 'class="punch"' not in parts[i][:40]:
                spot = i
                break
        # One "Also read" link further down: at least 3 blocks after the ad spot, so it never sits next to an ad.
        if also is not None:
            start = (spot or 2) + 3
            depth, apos = 0, None
            for i, part in enumerate(parts[:-1], 1):
                depth += len(re.findall(r"<div\b", part)) - len(re.findall(r"</div>", part))
                if i >= start and depth == 0 and i <= len(parts) - 2 and 'class="punch"' not in parts[i][:40]:
                    apos = i
                    break
            if apos is not None:
                parts.insert(apos, f'<aside class="alsoread"><span>Also read</span>'
                                   f'<a href="{also["url"]}">{esc(also["title"])}</a></aside>')
            else:
                related.insert(0, also)
        if spot is not None:
            parts.insert(spot, ad("in_article", "ad-inline"))
    elif also is not None:
        related.insert(0, also)
    rel = "".join(card(x, "sm", False) for x in related[:6])
    body_html = "".join(parts)
    if a["category"] == "comedy" and not a["real_news"] and 'class="satire-note"' not in body_html:
        # Every made-up story says so on the page, so nobody takes it for news.
        body_html = '<p class="satire-note">Comedy / satire. Yeh khabar nahi hai.</p>' + body_html
    tags = "".join(f'<li>{esc(t)}</li>' for t in a["tags"])
    upd = (f' · Updated <time datetime="{iso(a["updated"])}">{fdate(a["updated"])}</time>' if a["updated"] else "")
    sample = ('<div class="notice"><b>Sample article.</b> This story shows the layout. Check every fact, '
              'rewrite it in your own words, or delete it before you publish the site.</div>') if a["sample"] else ""
    share_u = esc(url)
    share_t = esc(a["title"])
    credit = ""
    if a["image"] and a["image_credit"]:
        cr = esc(a["image_credit"])
        if a["image_source"]:
            cr = f'<a href="{esc(a["image_source"])}" target="_blank" rel="noopener">{cr}</a>'
        credit = f'<figcaption class="credit">{cr}</figcaption>'
    pdf_btn = pdf_box = ""
    if a.get("pdf"):
        pdf_btn = f'<a class="pdfbtn" href="{a["pdf"]}" download>Download PDF</a>'
        pdf_box = (f'<div class="pdfbox"><b>Save these notes</b><p>Get today\'s notes as a free, printable PDF.</p>'
                   f'<a class="pdfbtn" href="{a["pdf"]}" download>Download PDF</a></div>')
    hero = (f'<figure class="ahero">{thumb(a, "ahero-img", size="hero", eager=True)}{credit}</figure>')
    body = f'''<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/category/{c["slug"]}.html">{esc(c["name"])}</a></nav>
<div class="cols">
<article class="maincol story">
  <header>
    <a class="kicker k-{c["slug"]}" href="/category/{c["slug"]}.html">{esc(c["name"])}</a>{colk}
    <h1>{esc(a["title"])}</h1>
    <p class="dek">{esc(a["summary"])}</p>
    <div class="byline"><span class="avatar">{esc(a["author"][0])}</span>
      <div><b>By <a href="/about.html">{esc(a["author"])}</a></b><br>
      <time datetime="{iso(a["date"])}">{fdate(a["date"])}</time>{upd} · {a["minutes"]} min read</div>
      <div class="share">
        <a href="https://wa.me/?text={share_t}%20{share_u}" target="_blank" rel="noopener" aria-label="Share on WhatsApp">WhatsApp</a>
        <a href="https://twitter.com/intent/tweet?url={share_u}&text={share_t}" target="_blank" rel="noopener" aria-label="Share on X">X</a>
        <a href="https://www.linkedin.com/sharing/share-offsite/?url={share_u}" target="_blank" rel="noopener" aria-label="Share on LinkedIn">LinkedIn</a>
        <button type="button" class="copy" data-url="{share_u}">Copy link</button>
        {pdf_btn}
      </div>
    </div>
  </header>
  {hero}
  {sample}
  <div class="prose">{body_html}</div>
  {comedy_share(a) if a["category"] == "comedy" else ""}
  {pdf_box}
  {episode_nav(a, arts)}
  {fufa_box(a)}
  {f'<ul class="tags">{tags}</ul>' if tags else ""}
  <div class="authorbox"><span class="avatar lg">{esc(a["author"][0])}</span><div><b>{esc(a["author"])}</b>
    <p>{"This is satire. The characters and events are made up." if a["category"] == "comedy" and not a["real_news"] else 'Prepared with the help of AI tools from the sources linked in the story. <a href="/editorial-policy.html">How we work</a>.'}
    Spotted an error? <a href="/contact.html">Tell us</a> and we will correct it.</p></div></div>
  {ad("after_article", "ad-leader")}
  <section class="related"><div class="sh"><h2>Read next</h2><a class="more" href="/category/{c["slug"]}.html">More {esc(c["name"])} →</a></div><div class="grid3">{rel}</div></section>
</article>
{sidebar(arts, [a["slug"]], comedy=a["category"] == "comedy")}
</div>'''
    ld = {"@context": "https://schema.org", "@type": "Article" if a["category"] == "comedy" else "NewsArticle", "headline": a["title"][:110],
          "description": a["summary"], "datePublished": iso(a["date"]),
          "dateModified": iso(a["updated"] or a["date"]), "mainEntityOfPage": url,
          "inLanguage": SITE["language"], "isAccessibleForFree": True, "wordCount": a["words"],
          "author": {"@type": "Organization", "name": a["author"], "url": BASE + "/about.html"},
          "publisher": {"@type": "Organization", "name": SITE["name"],
                        "logo": {"@type": "ImageObject", "url": BASE + "/static/logo.png"}},
          "articleSection": c["name"], "keywords": ", ".join(a["tags"])}
    if a["image"]:
        ld["image"] = [a["image"] if a["image"].startswith("http") else BASE + a["image"]]
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": c["name"], "item": f"{BASE}/category/{c['slug']}.html"},
        {"@type": "ListItem", "position": 3, "name": a["title"], "item": url}]}
    head = (f'<meta property="article:published_time" content="{iso(a["date"])}">'
            f'<meta property="article:modified_time" content="{iso(a["updated"] or a["date"])}">'
            f'<meta property="article:section" content="{esc(c["name"])}">'
            + "".join(f'<meta property="article:tag" content="{esc(t)}">' for t in a["tags"]) +
            (COMEDY_HEAD if a["category"] == "comedy" else "") +
            f'<script type="application/ld+json">{json.dumps(ld)}</script>'
            f'<script type="application/ld+json">{json.dumps(crumbs)}</script>')
    return page(a["title"], body, desc=a["meta_description"] or a["summary"], path=a["url"], active=a["category"],
                og_type="article", image=a["image"], extra_head=head, seo_title=a["seo_title"],
                image_alt=a["image_alt"])


def build_static_pages(arts):
    folder = os.path.join(ROOT, "content", "pages")
    out = {}
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith(".html"):
            continue
        raw = open(os.path.join(folder, fn), encoding="utf-8").read()
        head, _, body = raw.partition("\n---\n")
        meta = dict((k.strip(), v.strip()) for k, v in
                    (l.split(":", 1) for l in head.strip().splitlines() if ":" in l))
        if not SITE.get("contact_form_action", "").strip():
            # No form service set up: show the email address only, not a form that goes nowhere.
            body = re.sub(r"<form\b.*?</form>\s*", "", body, flags=re.S).replace(" or use the form below", "")
        for key, val in (("{{name}}", SITE["name"]), ("{{email}}", SITE["email"]), ("{{url}}", BASE),
                         ("{{author}}", SITE["author"]), ("{{year}}", str(YEAR)),
                         ("{{form_action}}", SITE.get("contact_form_action", "") or f"mailto:{SITE['email']}")):
            body = body.replace(key, esc(val))
        wide = meta.get("layout") == "wide"
        inner = f'<article class="story static"><h1>{esc(meta["title"])}</h1><div class="prose">{body}</div></article>'
        if wide:
            html_body = inner
        else:
            html_body = f'<div class="cols"><div class="maincol">{inner}</div>{sidebar(arts)}</div>'
        out[fn] = page(meta["title"], html_body, desc=meta.get("description", ""), path="/" + fn,
                       noindex=meta.get("noindex") == "yes")
    return out


# ---------------------------------------------------------------- feeds
def build_sitemap(arts):
    urls = [(BASE + "/", datetime.now(), "hourly", "1.0")]
    urls += [(f"{BASE}/category/{c['slug']}.html", datetime.now(), "daily", "0.8") for c in SITE["categories"]]
    urls += [(f"{BASE}/column/{k}.html", datetime.now(), "daily", "0.7") for k in COLS]
    imgs = {}
    for a in arts:
        u = BASE + a["url"]
        urls.append((u, a["updated"] or a["date"], "weekly", "0.7"))
        if a["image"]:
            imgs[u] = a["image"] if a["image"].startswith("http") else BASE + a["image"]
    for p in ("about", "contact", "editorial-policy", "privacy-policy", "terms", "disclaimer"):
        urls.append((f"{BASE}/{p}.html", datetime.now(), "yearly", "0.3"))
    body = "".join(f"<url><loc>{esc(u)}</loc><lastmod>{d.date()}</lastmod><changefreq>{f}</changefreq>"
                   f"<priority>{p}</priority>"
                   + (f"<image:image><image:loc>{esc(imgs[u])}</image:loc></image:image>" if u in imgs else "")
                   + "</url>\n" for u, d, f, p in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + body + "</urlset>\n")


def build_news_sitemap(arts):
    """Google News sitemap: only articles from the last 2 days are allowed."""
    now = datetime.now()
    # Comedy is made up, so it must not be sent to Google as news.
    recent = [a for a in arts if (now - a["date"]).days <= 2 and a["category"] != "comedy"]
    body = "".join(
        f'<url><loc>{esc(BASE + a["url"])}</loc><news:news><news:publication><news:name>{esc(SITE["name"])}</news:name>'
        f'<news:language>en</news:language></news:publication><news:publication_date>{iso(a["date"])}</news:publication_date>'
        f'<news:title>{esc(a["title"])}</news:title></news:news></url>\n' for a in recent)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + body + "</urlset>\n")


def build_rss(arts):
    items = "".join(
        f"<item><title>{esc(a['title'])}</title><link>{BASE + a['url']}</link><guid>{BASE + a['url']}</guid>"
        f"<pubDate>{format_datetime(a['date'].replace(tzinfo=IST))}</pubDate>"
        f"<category>{esc(CATS[a['category']]['name'])}</category><description>{esc(a['summary'])}</description>"
        + (f'<media:content url="{esc(a["image"] if a["image"].startswith("http") else BASE + a["image"])}" medium="image"/>'
           if a["image"] else "") + "</item>\n"
        for a in arts[:30])
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>{esc(SITE["name"])}</title>'
            f'<link>{BASE}/</link><description>{esc(SITE["tagline"])}</description><language>{SITE["language"]}</language>\n'
            f'{items}</channel></rss>\n')


# ---------------------------------------------------------------- main
def fix_links(text):
    if not PREFIX:
        return text
    return re.sub(r'((?:href|src|action)=")/(?!/)', r"\1" + PREFIX + "/", text)


def write(rel, text):
    if rel.endswith(".html"):
        text = fix_links(text)
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


def main():
    arts = load_articles()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "static"), os.path.join(OUT, "static"))
    write("index.html", build_home(arts))
    for c in SITE["categories"]:
        for path, text in build_category(c, arts).items():
            write(path.lstrip("/"), text)
    for col in COLS.values():
        for path, text in build_column(col, arts).items():
            write(path.lstrip("/"), text)
    for a in arts:
        if CATS[a["category"]].get("pdf"):
            data = build_pdf(a)
            if data:
                os.makedirs(os.path.join(OUT, "pdf"), exist_ok=True)
                open(os.path.join(OUT, "pdf", a["slug"] + ".pdf"), "wb").write(data)
                a["pdf"] = f"/pdf/{a['slug']}.pdf"
    for a in arts:
        write(f"articles/{a['slug']}.html", build_article(a, arts))
    for fn, text in build_static_pages(arts).items():
        write(fn, text)
    write("sitemap.xml", build_sitemap(arts))
    write("news-sitemap.xml", build_news_sitemap(arts))
    write("rss.xml", build_rss(arts))
    write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /search.html\n\nSitemap: {BASE}/sitemap.xml\nSitemap: {BASE}/news-sitemap.xml\n")
    client = SITE.get("adsense_client", "").strip()
    pub = client.replace("ca-", "")
    write("ads.txt", f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n" if pub else
          "# Add your AdSense publisher ID in site.json, then rebuild.\n")
    index = [{"t": a["title"], "s": a["summary"], "u": PREFIX + a["url"], "c": CATS[a["category"]]["name"],
              "d": fdate(a["date"]), "k": " ".join(a["tags"])} for a in arts]
    write("search-index.json", json.dumps(index, ensure_ascii=False))
    write(".nojekyll", "")
    if SITE.get("custom_domain"):
        write("CNAME", SITE["custom_domain"] + "\n")
    print(f"Built {len(arts)} articles, {len(SITE['categories'])} categories -> {OUT}")


if __name__ == "__main__":
    main()
