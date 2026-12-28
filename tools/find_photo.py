#!/usr/bin/env python3
"""
Find a real, free-licence news photo on Wikimedia Commons and print the front-matter lines for it.

    python3 tools/find_photo.py category "Shreyas Iyer" "M. Chinnaswamy Stadium"
        Lists landscape photos in those Commons categories (exact category names, usually the person,
        place or thing in the story) and saves one preview sheet to /tmp/photos.jpg. Look at the sheet.
    python3 tools/find_photo.py search "Srinagar snow road"
        The same, using Commons search. Often busy from cloud machines; use category first.
    python3 tools/find_photo.py use "File:Some photo.jpg"
        Checks the licence and prints image, image_credit and image_source for the article.
    python3 tools/find_photo.py library cricket
        Photos already used on this site whose description or credit mentions the word. The fallback
        when Commons cannot be reached: reuse one of these, never a cartoon.

Only photos under CC0, public domain, CC BY, CC BY-SA or the Government of India open licence (GODL)
are accepted. The script waits when Commons asks it to slow down.
"""
import glob, html, io, json, os, re, sys, time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT = "KhabarViewsPhotoFinder/1.0 (https://www.khabarviews.in; viewskhabar@gmail.com)"  # Commons asks tools to say who runs them
SITE = "https://commons.wikimedia.org"
OK_LICENCE = re.compile(r"^(CC0|Public domain|PDM?\b|CC BY(-SA)? \d|GODL)", re.I)
SKIP = re.compile(r"\b(map|logo|diagram|chart|graph|poster|cartoon)\b", re.I)


def get(url, tries=8):
    """Fetch a page politely: on 429/503 wait as long as the server asks, then try again."""
    for n in range(tries):
        try:
            with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=40) as r:
                return r.read()
        except HTTPError as e:
            if e.code == 404:
                return b""
            if e.code not in (429, 503):
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(int(wait) + 1 if wait.isdigit() else 10, 90))
        except URLError:
            time.sleep(5)
    raise SystemExit("Wikimedia Commons is too busy right now. Try the 'category' or 'library' command, or wait a few minutes.")


def api(**params):
    for n in range(8):
        d = json.loads(get(SITE + "/w/api.php?" + urlencode({"action": "query", "format": "json", **params})))
        if "error" not in d:
            return d.get("query", {}).get("pages", {}).values()
        time.sleep(8)
    raise SystemExit("Commons search is too busy right now. Try the 'category' command instead.")


def upload_url(thumb):
    """A 500px preview from the image server (that size is a standard width)."""
    u = html.unescape(thumb).split("?")[0].replace("//thumb.wikimedia.org/", "//upload.wikimedia.org/")
    return re.sub(r"/\d+px-([^/]+)$", r"/500px-\1", u)


def in_category(name):
    page = get(f"{SITE}/wiki/Category:{quote(name.replace(' ', '_'))}").decode("utf-8", "replace")
    if not page:
        print(f"(no category called {name!r})")
    out = []
    for src, w, h in re.findall(r'<img[^>]+src="(https://[^"]+/commons/thumb/[^"]+)"[^>]*'
                                r'data-file-width="(\d+)" data-file-height="(\d+)"', page):
        u = upload_url(src)
        out.append(("File:" + unquote(u.split("/")[-2]).replace("_", " "), int(w), int(h), u))
    return out


def by_search(text):
    pages = api(generator="search", gsrnamespace=6, gsrlimit=30, gsrsearch=text + " filetype:bitmap",
                prop="imageinfo", iiprop="url|size", iiurlwidth=500)
    rows = sorted(pages, key=lambda p: p.get("index", 0))
    return [(p["title"], p["imageinfo"][0]["width"], p["imageinfo"][0]["height"],
             upload_url(p["imageinfo"][0]["thumburl"])) for p in rows if p.get("imageinfo")]


def landscape(rows):
    seen, out = set(), []
    for title, w, h, u in rows:
        if title in seen or w < 960 or not 1.15 <= w / h <= 2.6 or SKIP.search(title) \
                or not re.search(r"\.(jpe?g|png)$", title, re.I):
            continue
        seen.add(title)
        out.append((title, w, h, u))
    return out[:24]


def show(rows):
    if not rows:
        sys.exit("No usable landscape photos. Try a broader category (the place, building or activity).")
    for i, (title, w, h, _) in enumerate(rows, 1):
        print(f"{i:2}. {title}  ({w}x{h})")
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    sheet = Image.new("RGB", (4 * 320, -(-len(rows) // 4) * 200), "white")
    for i, (_, _, _, u) in enumerate(rows):
        try:
            im = Image.open(io.BytesIO(get(u))).convert("RGB")
        except Exception as e:
            print(f"(no preview for {i + 1}: {e})")
            continue
        im.thumbnail((316, 196))
        x, y = i % 4 * 320, i // 4 * 200
        sheet.paste(im, (x, y))
        d = ImageDraw.Draw(sheet)
        d.rectangle((x, y, x + 26, y + 16), fill="black")
        d.text((x + 5, y + 3), str(i + 1), fill="white")
    sheet.save("/tmp/photos.jpg", quality=85)
    print("\nPreview sheet: /tmp/photos.jpg")


def details(titles):
    """{title: front-matter dict} for photos with an accepted licence; the reason for the others."""
    out = {}
    for i in range(0, len(titles), 40):
        for p in api(titles="|".join(titles[i:i + 40]), prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=960,
                     iiextmetadatafilter="LicenseShortName|Artist|DateTimeOriginal|ImageDescription"):
            if not p.get("imageinfo"):
                out[p["title"]] = "not found"
                continue
            info = p["imageinfo"][0]
            meta = {k: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(v["value"])))).strip()
                    for k, v in info.get("extmetadata", {}).items()}
            lic, who = meta.get("LicenseShortName", ""), meta.get("Artist", "")
            if not OK_LICENCE.match(lic):
                out[p["title"]] = f"licence not accepted: {lic or 'none given'}"
                continue
            who = re.sub(r"^No machine-readable author provided\. (.+?) assumed.*$", r"\1", who)
            who = re.sub(r"^The original uploader was (.+?) at .*$", r"\1", who)
            who = re.sub(r"^This Photo was taken by (.+?) ?\. Feel.*$", r"\1", who, flags=re.I)
            if len(who) > 80:
                who = who[:80].rsplit(" ", 1)[0] + "…"
            thumb = info.get("thumburl", info["url"]).split("?")[0].replace("//thumb.wikimedia.org/", "//upload.wikimedia.org/")
            out[p["title"]] = {
                "image": thumb, "image_credit": f"File photo: {who or 'Unknown author'} / Wikimedia Commons ({lic})",
                "image_source": f"{SITE}/wiki/{quote(p['title'].replace(' ', '_'))}",
                "date": meta.get("DateTimeOriginal", ""), "about": meta.get("ImageDescription", "")[:300]}
    return out


def library(word):
    seen = set()
    for f in sorted(glob.glob(os.path.join(ROOT, "content", "articles", "*.html")), reverse=True):
        head = open(f, encoding="utf-8").read().split("\n---\n")[0]
        m = dict(re.findall(r"^(image\w*):[ \t]*(.*)$", head, re.M))
        if not m.get("image", "").startswith("https://") or m["image"] in seen or \
                word.lower() not in (m.get("image_alt", "") + m["image"]).lower():
            continue
        seen.add(m["image"])
        print("\n".join(f"{k}: {m.get(k, '')}" for k in ("image", "image_alt", "image_credit", "image_source")) + "\n")
    if not seen:
        print("Nothing in the library for that word. Try a broader one (cricket, bank, parliament, cinema).")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("category", "search", "use", "library"):
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "category":
        show(landscape([r for a in args for r in in_category(a)]))
    elif cmd == "search":
        show(landscape(by_search(" ".join(args))))
    elif cmd == "library":
        library(" ".join(args))
    else:
        for title, d in details([a if a.startswith("File:") else "File:" + a for a in args]).items():
            if isinstance(d, str):
                print(f"{title}: DO NOT USE, {d}")
                continue
            print(f"# {title} | taken: {d['date']} | {d['about']}")
            print(f"image: {d['image']}\nimage_alt: (describe what the photo shows)\n"
                  f"image_credit: {d['image_credit']}\nimage_source: {d['image_source']}\n")


if __name__ == "__main__":
    main()
